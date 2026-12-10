"""导入管线: 文章, 日记与互联网纪事共用的"上传 -> 解析 -> 查重 -> 落库"流程

为什么单独抽一个模块:
    文章与日记的导入骨架此前是逐行重复的两份实现, 连"同一份压缩包共用一次图片落盘"
    的闭包与注释都一样, 真正不同的只有三件事: 怎么解析, 拿什么查重, 怎么落库
    两份实现改一处忘一处是迟早的事, 所以把骨架收敛到这里, 差异由调用方以函数注入
"""

from collections import Counter
from datetime import datetime
from typing import Callable

from fastapi import Request, UploadFile
from sqlalchemy.orm import Session

from app.models.user import User
from app.services.archive import save_import_images, split_import_archive
from app.services.log import write_operation_log

# 解析单个 md 文件: 返回计划项(调用方自定义字段), 内容不可用时返回 None
ParseFunc = Callable[[str, str], dict | None]
# 查重键 / 重复项提示文案: 都从计划项里取
PlanFunc = Callable[[dict], str]
KeyFunc = Callable[[dict], str | set[str]]
# 落库一条计划项: 返回 (是否导入, 错误信息); 两者都是 False/None 表示计入跳过
CreateFunc = Callable[[dict, dict[str, str] | None], tuple[bool, str | None]]
# 一个解析完成的批次: 压缩包/文件夹内的图片, 以及对应的计划项
ParsedBatch = tuple[list[tuple[str, bytes]], list[dict]]


def _plan_keys(value: str | set[str]) -> set[str]:
    """把单个或多个查重键统一成集合"""
    if isinstance(value, str):
        return {value} if value else set()
    return {key for key in value if key}


def run_import_plans(
    *,
    db: Session,
    user: User,
    request: Request,
    groups: list[ParsedBatch],
    errors: list[str],
    mode: str,
    on_duplicate: str,
    module: str,
    existing_keys: Callable[[], set[str]],
    dedup_key: KeyFunc,
    label: PlanFunc,
    create: CreateFunc,
    replace: CreateFunc | None = None,
) -> tuple[dict, str]:
    """执行已经解析完成的导入计划

    格志的 JSON / 快照 / Markdown / 纯文本由各自解析器读取, 但查重, 重复策略,
    附件落盘与操作日志仍和普通导入共用这里的同一套流程
    """
    existing_known = existing_keys()
    batch_known: set[str] = set()
    plans: list[dict] = []
    for group_index, (_entries, parsed_plans) in enumerate(groups):
        for parsed in parsed_plans:
            keys = _plan_keys(dedup_key(parsed))
            duplicated = bool(keys & existing_known) or bool(keys & batch_known)
            batch_duplicated = bool(keys & batch_known)
            batch_known.update(keys)
            plans.append(
                {
                    **parsed,
                    "_group": group_index,
                    "_duplicated": duplicated,
                    "_batch_duplicated": batch_duplicated,
                    "_dedup_keys": keys,
                }
            )

    duplicates = [label(plan) for plan in plans if plan["_duplicated"]]
    source_counts = Counter(
        str(plan.get("source"))
        for plan in plans
        if plan.get("source")
    )
    if mode == "check":
        return {
            "total": len(plans),
            "duplicates_count": len(duplicates),
            "duplicates": duplicates[:50],
            "sources": dict(source_counts),
            "errors": errors[:20],
        }, "查重完成"

    image_maps: dict[int, dict[str, str]] = {}

    def image_map_of(group_index: int) -> dict[str, str]:
        """同一份压缩包或同一个文件夹内的记录共用一次图片落盘结果"""
        if group_index not in image_maps:
            entries = groups[group_index][0]
            image_maps[group_index] = (
                save_import_images(
                    entries,
                    datetime.now().strftime("%Y/%m"),
                    db=db,
                    uploader_id=user.id,
                    module=module,
                    errors=errors,
                )
                if entries
                else {}
            )
        return image_maps[group_index]

    imported = 0
    skipped = 0
    for plan in plans:
        duplicated = bool(plan["_duplicated"])
        # 同一批同时上传多种格式时, 后面的低优先级格式不能覆盖前面的 JSON 记录
        if duplicated and plan["_batch_duplicated"] and on_duplicate == "overwrite":
            skipped += 1
            continue
        if duplicated and on_duplicate == "skip":
            skipped += 1
            continue
        create_func = replace if duplicated and on_duplicate == "overwrite" else create
        if create_func is None:
            errors.append(f"{label(plan)}: 当前导入方式不支持覆盖")
            continue
        plan["_duplicate"] = duplicated
        plan["_on_duplicate"] = on_duplicate
        created, err = create_func(plan, image_map_of(plan["_group"]))
        if created:
            imported += 1
        elif err:
            errors.append(err)
        else:
            skipped += 1
    db.commit()
    write_operation_log(
        db,
        request=request,
        user=user,
        module=module,
        action="import",
        detail={
            "imported": imported,
            "skipped": skipped,
            "duplicates": len(duplicates),
            "sources": dict(source_counts),
        },
    )
    return {
        "imported": imported,
        "skipped": skipped,
        "errors": errors[:20],
        "duplicates_count": len(duplicates),
        "sources": dict(source_counts),
    }, "导入完成"


def run_import(
    *,
    db: Session,
    user: User,
    request: Request,
    files: list[UploadFile],
    mode: str,
    on_duplicate: str,
    module: str,
    parse: ParseFunc,
    invalid_message: Callable[[str], str],
    existing_keys: Callable[[], set[str]],
    dedup_key: KeyFunc,
    label: PlanFunc,
    create: CreateFunc,
    replace: CreateFunc | None = None,
) -> tuple[dict, str]:
    """执行一次导入请求, 返回 (响应数据, 提示文案)

    流程: 拆分上传文件 -> 逐个解析 -> 交给 run_import_plans 查重并落库

    @param db 数据库会话
    @param user 发起导入的用户(新建记录的归属人)
    @param request 当前请求(写操作日志用)
    @param files 上传的 .md 或 .zip 文件
    @param mode check=只查重不写入, import=执行导入
    @param on_duplicate skip=重复项跳过, overwrite=覆盖已有记录, all=创建新记录
    @param module 操作日志的模块名(post / diary / chronicles)
    @param parse (文件名, 内容) -> 计划项; 不可用时返回 None
    @param invalid_message 解析失败时拼错误提示的函数
    @param existing_keys 返回库中已有内容的查重键集合
    @param dedup_key 计划项 -> 查重键
    @param label 计划项 -> 重复提示文案
    @param create (计划项, 图片映射) -> (是否导入, 错误信息)
    @param replace 覆盖重复项时的落库函数; 不传时 overwrite 策略会返回警告
    @return (响应数据, 提示文案), 提示文案随 mode 变化
    """
    errors: list[str] = []
    # 每个上传文件拆成 (压缩包内的原始条目, 其中的 md 文件), 便于后续按包共用图片落盘结果
    groups: list[tuple[list[tuple[str, bytes]], list[tuple[str, str]]]] = []
    for upload in files:
        name = upload.filename or "untitled"
        md_files, entries, err = split_import_archive(name, upload.file.read())
        if err:
            errors.append(err)
            continue
        groups.append((entries, md_files))

    groups_with_plans: list[ParsedBatch] = []
    for _group_index, (_entries, md_files) in enumerate(groups):
        parsed_plans: list[dict] = []
        for fname, content in md_files:
            parsed = parse(fname, content)
            if parsed is None:
                errors.append(invalid_message(fname))
                continue
            parsed["filename"] = fname
            parsed_plans.append(parsed)
        groups_with_plans.append((_entries, parsed_plans))

    return run_import_plans(
        db=db,
        request=request,
        user=user,
        groups=groups_with_plans,
        errors=errors,
        mode=mode,
        on_duplicate=on_duplicate,
        module=module,
        existing_keys=existing_keys,
        dedup_key=dedup_key,
        label=label,
        create=create,
        replace=replace,
    )
