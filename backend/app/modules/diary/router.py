"""日记接口(仅管理员)"""

import html
import io
import json
import re
import zipfile
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_permission
from app.core.pagination import paginate
from app.core.permissions import Perm
from app.core.response import ok
from app.models.diary import DiaryEntry
from app.models.user import User
from app.modules.deps import permission_or_module_public
from app.modules.registry import registry
from app.modules.state import module_config, set_module_config
from app.schemas.diary import (
    DiaryIn,
    DiaryLocationOptionIn,
    DiaryOut,
    DiaryStatus,
    DiaryStatusOptionIn,
)
from app.services.archive import (
    frontmatter_lines,
    normalize_content,
    pack_images,
    parse_frontmatter,
    rewrite_import_images,
)
from app.services.import_pipeline import run_import
from app.services.log import write_operation_log
from app.services.markdown import render_markdown

router = APIRouter(prefix="/diaries", tags=["日记"])

WEATHER_OPTIONS = [
    {"value": "sunny", "label": "晴", "emoji": "☀️"},
    {"value": "partly_cloudy", "label": "多云", "emoji": "⛅"},
    {"value": "overcast", "label": "阴", "emoji": "☁️"},
    {"value": "light_rain", "label": "小雨", "emoji": "🌦️"},
    {"value": "heavy_rain", "label": "大雨", "emoji": "🌧️"},
    {"value": "thunderstorm", "label": "雷雨", "emoji": "⛈️"},
    {"value": "snow", "label": "雪", "emoji": "❄️"},
    {"value": "fog", "label": "雾", "emoji": "🌫️"},
    {"value": "windy", "label": "风", "emoji": "💨"},
]
WEATHER_CODES = {item["value"] for item in WEATHER_OPTIONS}
ENTRY_KIND_LABELS = {
    "day": "日记",
    "week": "周总结",
    "month": "月总结",
    "year": "年总结",
}

# 文件名中的日期前缀(导出后可直接再导入)
_DATE_PREFIX_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")


def _diary_spec():
    """获取运行时已注册的日记模块定义

    router 在模块注册前就被 spec.py 导入, 因此不能在模块顶层读取注册表
    """
    spec = registry.get("diary")
    if spec is None:
        raise RuntimeError("日记模块尚未注册")
    return spec


def _text(value: object, *, limit: int | None = None) -> str:
    """把配置/导入值规范成去空格文本"""
    result = "" if value is None else str(value).strip()
    return result[:limit] if limit is not None else result


def _normalize_image_url(value: object, *, strict: bool = True) -> str | None:
    """校验状态图标地址, 只允许媒体库相对地址或 http(s) URL"""
    url = _text(value)
    if not url:
        return None
    parsed = urlparse(url)
    if url.startswith("/assets/") and not url.startswith("/assets/../"):
        return url
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return url
    if strict:
        raise HTTPException(status_code=400, detail="状态图标地址必须是媒体库地址或 http(s) URL")
    return None


def _normalize_statuses(statuses: list[DiaryStatus] | None) -> list[dict]:
    """规范化状态快照并按文本去重"""
    result: list[dict] = []
    seen: set[str] = set()
    for item in statuses or []:
        text = item.text.strip()
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(
            {
                "text": text,
                "emoji": _text(item.emoji) or None,
                "image_url": _normalize_image_url(item.image_url),
            }
        )
    return result


def _normalize_entry_date(kind: str, value: date | None) -> date:
    """按记录类型把日期归一到周一, 月初或年初"""
    current = value or date.today()
    if kind == "week":
        return current - timedelta(days=current.weekday())
    if kind == "month":
        return current.replace(day=1)
    if kind == "year":
        return current.replace(month=1, day=1)
    return current


def _diary_options(db: Session) -> dict:
    """返回管理员写日记所需的选项及地点展示配置"""
    config = module_config(db, _diary_spec())

    statuses: list[dict] = []
    status_texts: set[str] = set()
    for row in config.get("status_options", []):
        text = _text(row.get("text"), limit=20)
        if not text or text in status_texts:
            continue
        status_texts.add(text)
        statuses.append(
            {
                "text": text,
                "emoji": _text(row.get("emoji"), limit=16) or None,
                "image_url": _normalize_image_url(row.get("image_url"), strict=False),
            }
        )

    locations: list[dict] = []
    location_addresses: set[str] = set()
    for row in config.get("locations", []):
        address = _text(row.get("address"), limit=200)
        if not address or address in location_addresses:
            continue
        location_addresses.add(address)
        locations.append(
            {
                "address": address,
                "emoji": _text(row.get("emoji"), limit=16) or None,
                "note": _text(row.get("note"), limit=255),
            }
        )

    def question_rows(key: str) -> list[str]:
        """读取一组写作引导问题并按文本去重"""
        questions: list[str] = []
        seen_questions: set[str] = set()
        for row in config.get(key, []):
            question = _text(row.get("question"), limit=300)
            if question and question not in seen_questions:
                questions.append(question)
                seen_questions.add(question)
        return questions

    return {
        "statuses": statuses,
        "locations": locations,
        "questions": question_rows("questions"),
        "summary_questions": {
            "week": question_rows("week_questions"),
            "month": question_rows("month_questions"),
            "year": question_rows("year_questions"),
        },
        "weather": WEATHER_OPTIONS,
        "privacy": {
            "show_location_address": bool(config.get("show_location_address")),
            "show_location_note": bool(config.get("show_location_note")),
            "location_public": bool(config.get("location_public")),
        },
    }


def _location_emojis(config: dict) -> tuple[dict[str, str], dict[str, str]]:
    """从常用地点配置中提取地址与唯一备注到 Emoji 的映射"""
    by_address: dict[str, str] = {}
    by_note: dict[str, str] = {}
    duplicate_notes: set[str] = set()
    for row in config.get("locations", []):
        address = _text(row.get("address"), limit=200)
        emoji = _text(row.get("emoji"), limit=16)
        note = _text(row.get("note"), limit=255)
        if not emoji:
            continue
        if address:
            by_address.setdefault(address, emoji)
        if note:
            if note in by_note:
                duplicate_notes.add(note)
            by_note[note] = emoji
    for note in duplicate_notes:
        by_note.pop(note, None)
    return by_address, by_note


def _diary_view(
    entry: DiaryEntry,
    *,
    user: User | None,
    privacy: dict | None = None,
    location_emojis: tuple[dict[str, str], dict[str, str]] | None = None,
) -> dict:
    """序列化日记, 并按当前访问者裁剪地点信息"""
    payload = DiaryOut.model_validate(entry).model_dump()
    is_manager = user is not None and Perm.DIARY_MANAGE in user.permission_codes
    if not is_manager and privacy is not None:
        can_read_location = bool(privacy.get("location_public"))
        if not can_read_location or not privacy.get("show_location_address"):
            payload["location_address"] = None
        if not can_read_location or not privacy.get("show_location_note"):
            payload["location_note"] = None
    address = payload.get("location_address")
    note = payload.get("location_note")
    by_address, by_note = location_emojis or ({}, {})
    emoji = by_address.get(address) if address else None
    if not emoji and note:
        emoji = by_note.get(note)
    payload["location_emoji"] = emoji
    return payload


def _weather_meta(code: str | None) -> dict | None:
    """按天气代码查找展示信息"""
    return next((item for item in WEATHER_OPTIONS if item["value"] == code), None)


def _diary_context_html(entry: DiaryEntry) -> str:
    """导出 HTML 时展示日记情境"""
    items: list[str] = []
    statuses = [item for item in (entry.statuses or []) if isinstance(item, dict) and item.get("text")]
    if statuses:
        parts = []
        for item in statuses:
            emoji = html.escape(str(item.get("emoji") or ""))
            text = html.escape(str(item.get("text") or ""))
            image_url = html.escape(str(item.get("image_url") or ""), quote=True)
            icon = f"<img src='{image_url}' alt='' width='16' height='16'>" if image_url else emoji
            parts.append(f"{icon} {text}".strip())
        items.append(f"<dt>状态</dt><dd>{' · '.join(parts)}</dd>")
    weather = _weather_meta(entry.weather)
    if weather:
        items.append(
            f"<dt>天气</dt><dd>{html.escape(str(weather['emoji']))} "
            f"{html.escape(str(weather['label']))}</dd>"
        )
    if entry.location_address or entry.location_note:
        location_parts = [
            html.escape(value) for value in (entry.location_address, entry.location_note) if value
        ]
        items.append(f"<dt>地点</dt><dd>{' · '.join(location_parts)}</dd>")
    return f"<dl class='diary-context'>{''.join(items)}</dl>" if items else ""


def _diary_to_markdown(entry: DiaryEntry) -> str:
    """将日记序列化为带 YAML frontmatter 的 Markdown 文本"""
    lines = frontmatter_lines(
        [
            ("date", entry.entry_date.strftime("%Y-%m-%d")),
            ("entry_kind", entry.entry_kind),
            ("created_at", entry.created_at.strftime("%Y-%m-%d %H:%M:%S")),
            ("statuses", entry.statuses or []),
            ("weather", entry.weather),
            (
                "location",
                {
                    "address": entry.location_address,
                    "note": entry.location_note,
                }
                if entry.location_address or entry.location_note
                else None,
            ),
        ]
    )
    lines.append("")
    lines.append(entry.content_md)
    return "\n".join(lines)


def _diary_to_html(entry: DiaryEntry) -> str:
    """将日记序列化为完整 HTML 文档"""
    content = entry.content_html or render_markdown(entry.content_md)
    context = _diary_context_html(entry)
    kind_label = ENTRY_KIND_LABELS.get(entry.entry_kind, "日记")
    return (
        "<!DOCTYPE html>\n<html lang='zh-CN'>\n<head>\n<meta charset='utf-8'>\n"
        f"<title>{entry.entry_date.strftime('%Y-%m-%d')} {kind_label}</title>\n</head>\n<body>\n"
        f"{context}\n{content}\n</body>\n</html>"
    )


def _parse_diary_date(value: object) -> date | None:
    """解析日期, 支持 YYYY-MM-DD 与 YYYY-MM-DD HH:MM:SS"""
    text = str(value or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _parse_diary_datetime(value: object) -> datetime | None:
    """解析 created_at(YYYY-MM-DD HH:MM:SS), 解析失败返回 None"""
    text = str(value or "").strip()
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _parse_import_statuses(value: object) -> list[dict]:
    """解析导入文件里的状态快照"""
    raw = value
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return []
    if not isinstance(raw, list):
        return []
    statuses: list[DiaryStatus] = []
    for item in raw:
        try:
            if isinstance(item, str):
                statuses.append(DiaryStatus(text=item))
            elif isinstance(item, dict):
                statuses.append(DiaryStatus.model_validate(item))
        except (TypeError, ValueError):
            continue
    return _normalize_statuses(statuses)


def _parse_import_location(value: object) -> tuple[str | None, str | None]:
    """解析导入文件里的地点对象"""
    raw = value
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return None, None
    if not isinstance(raw, dict):
        return None, None
    address = _text(raw.get("address"), limit=200) or None
    note = _text(raw.get("note"), limit=255) or None
    return address, note


def _parse_diary_import(filename: str, content: str) -> dict | None:
    """解析导入内容, 返回正文, 日期与情境快照; 正文为空返回 None"""
    meta, body = parse_frontmatter(content)
    body = body.strip()
    if not body:
        return None
    entry_date = _parse_diary_date(meta.get("date"))
    if entry_date is None:
        match = _DATE_PREFIX_RE.match(filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1])
        entry_date = _parse_diary_date(match.group(1)) if match else None
    location_address, location_note = _parse_import_location(meta.get("location"))
    weather = _text(meta.get("weather")) or None
    kind = _text(meta.get("entry_kind")) or "day"
    if kind not in ENTRY_KIND_LABELS:
        kind = "day"
    return {
        "body": body,
        "entry_kind": kind,
        "entry_date": _normalize_entry_date(kind, entry_date or date.today()),
        "created_at": _parse_diary_datetime(meta.get("created_at")),
        "statuses": _parse_import_statuses(meta.get("statuses")),
        "weather": weather if weather in WEATHER_CODES else None,
        "location_address": location_address,
        "location_note": location_note,
    }


def _create_diary(
    db: Session,
    user: User,
    plan: dict,
    image_map: dict[str, str] | None = None,
) -> DiaryEntry:
    """按解析结果创建一条日记, 并把正文中的图片相对路径改写为可访问地址"""
    body = rewrite_import_images(plan["body"], image_map or {}).strip()
    entry = DiaryEntry(
        user_id=user.id,
        content_md=body,
        content_html=render_markdown(body),
        entry_kind=plan.get("entry_kind", "day"),
        entry_date=_normalize_entry_date(plan.get("entry_kind", "day"), plan["entry_date"]),
        statuses=plan.get("statuses") or None,
        weather=plan.get("weather"),
        location_address=plan.get("location_address"),
        location_note=plan.get("location_note"),
    )
    if plan["created_at"] is not None:
        entry.created_at = plan["created_at"]
    db.add(entry)
    db.flush()
    return entry


def _existing_diary_keys(db: Session) -> set[str]:
    """已有日记正文的查重键"""
    rows = db.query(DiaryEntry.content_md).all()
    return {normalize_content(str(content)) for (content,) in rows if content}


def _diary_import_label(plan: dict) -> str:
    """重复提示用的日记摘要: 日期 + 正文前 20 个字"""
    preview = re.sub(r"\s+", " ", plan["body"]).strip()[:20]
    return f"{plan['entry_date']} · {preview}"


@router.get("", response_model=dict)
def list_diaries(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User | None = Depends(permission_or_module_public(Perm.DIARY_MANAGE, "diary")),
    db: Session = Depends(get_db),
):
    """日记列表(按日期倒序)

    管理员随时可读; 日记模块的可见范围配成公开时, 访客也能读(前端据此展示日记页)
    """
    query = db.query(DiaryEntry).order_by(
        DiaryEntry.entry_date.desc(), DiaryEntry.created_at.desc()
    )
    payload = paginate(query, page, page_size)
    config = module_config(db, _diary_spec())
    location_emojis = _location_emojis(config)
    privacy = {
        "show_location_address": bool(config.get("show_location_address")),
        "show_location_note": bool(config.get("show_location_note")),
        "location_public": bool(config.get("location_public")),
    }
    payload["items"] = [
        _diary_view(entry, user=user, privacy=privacy, location_emojis=location_emojis)
        for entry in payload["items"]
    ]
    return ok(payload)


@router.get("/options", response_model=dict)
def get_diary_options(
    _: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """获取写日记与总结所需的状态、地点、问题与展示配置"""
    return ok(_diary_options(db))


@router.post("/options/statuses", response_model=dict)
def create_status_option(
    data: DiaryStatusOptionIn,
    request: Request,
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """在日记编辑器中快速新增状态选项"""
    text = data.text.strip()
    emoji = _text(data.emoji) or None
    image_url = _normalize_image_url(data.image_url)
    if not emoji and not image_url:
        raise HTTPException(status_code=400, detail="请选择 Emoji 或上传状态图标")

    spec = _diary_spec()
    config = module_config(db, spec)
    rows = list(config.get("status_options", []))
    if any(_text(row.get("text")) == text for row in rows):
        raise HTTPException(status_code=400, detail="状态选项已存在")
    rows.append({"text": text, "emoji": emoji or "", "image_url": image_url or ""})
    set_module_config(db, spec, {"status_options": rows})
    db.commit()
    write_operation_log(
        db,
        request=request,
        user=user,
        module="diary",
        action="create_status_option",
        detail={"text": text},
    )
    return ok(_diary_options(db), "状态选项已添加")


@router.post("/options/locations", response_model=dict)
def create_location_option(
    data: DiaryLocationOptionIn,
    request: Request,
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """在日记编辑器中快速新增地点选项"""
    address = data.address.strip()
    emoji = _text(data.emoji, limit=16) or None
    note = _text(data.note)
    spec = _diary_spec()
    config = module_config(db, spec)
    rows = list(config.get("locations", []))
    if any(_text(row.get("address")) == address for row in rows):
        raise HTTPException(status_code=400, detail="地点地址已存在")
    rows.append({"address": address, "emoji": emoji or "", "note": note})
    set_module_config(db, spec, {"locations": rows})
    db.commit()
    write_operation_log(
        db,
        request=request,
        user=user,
        module="diary",
        action="create_location_option",
        detail={"address": address},
    )
    return ok(_diary_options(db), "地点已添加")


@router.get("/export", response_model=None)
def export_diaries(
    ids: str | None = Query(None, description="逗号分隔的日记ID, 不传则导出全部"),
    fmt: str = Query(
        "markdown", pattern="^(markdown|html)$", description="导出格式: markdown / html"
    ),
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """导出日记压缩包(markdown/html, 正文引用的图片一并打包; 仅管理员)"""
    query = db.query(DiaryEntry)
    if ids:
        id_list = [int(i) for i in ids.split(",") if i.strip().isdigit()]
        if id_list:
            query = query.filter(DiaryEntry.id.in_(id_list))
    entries = query.order_by(DiaryEntry.entry_date.asc(), DiaryEntry.created_at.asc()).all()

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        used: set[str] = set()
        for entry in entries:
            stem = entry.entry_date.strftime("%Y-%m-%d")
            name = stem
            index = 2
            while name in used:
                # 同一天写多条日记时追加序号, 避免同名覆盖
                name = f"{stem}-{index}"
                index += 1
            used.add(name)
            if fmt == "html":
                body = _diary_to_html(entry)
                filename = f"{name}.html"
            else:
                body = _diary_to_markdown(entry)
                filename = f"{name}.md"
            body = pack_images(zf, body, body, f"images/{name}")
            zf.writestr(filename, body)
    buf.seek(0)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    return Response(
        buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="phxxblog-diaries-{stamp}.zip"'},
    )


@router.post("/import", response_model=dict)
def import_diaries(
    request: Request,
    files: list[UploadFile] = File(...),
    mode: str = Query(
        "import", pattern="^(check|import)$", description="check=只查重不写入, import=执行导入"
    ),
    on_duplicate: str = Query(
        "skip", pattern="^(skip|all)$", description="重复时: skip=仅导入不重复, all=一并导入"
    ),
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """导入日记: 支持 .md 文件或包含 .md 的 zip 压缩包; mode=check 只返回查重结果"""

    def _create(plan: dict, image_map: dict[str, str] | None) -> tuple[bool, str | None]:
        """落库一条日记: 解析通过的计划项总是导入成功, 不产生错误信息"""
        _create_diary(db, user, plan, image_map)
        return True, None

    payload, message = run_import(
        db=db,
        user=user,
        request=request,
        files=files,
        mode=mode,
        on_duplicate=on_duplicate,
        module="diary",
        parse=_parse_diary_import,
        invalid_message=lambda fname: f"{fname}: 内容为空, 已跳过",
        existing_keys=lambda: _existing_diary_keys(db),
        dedup_key=lambda plan: normalize_content(plan["body"]),
        label=_diary_import_label,
        create=_create,
    )
    return ok(payload, message)


@router.post("", response_model=dict)
def create_diary(
    data: DiaryIn,
    request: Request,
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """新增日记"""
    entry = DiaryEntry(
        user_id=user.id,
        content_md=data.content_md,
        content_html=render_markdown(data.content_md),
        entry_kind=data.entry_kind,
        entry_date=_normalize_entry_date(data.entry_kind, data.entry_date),
        statuses=_normalize_statuses(data.statuses) or None,
        weather=data.weather,
        location_address=_text(data.location_address) or None,
        location_note=_text(data.location_note) or None,
    )
    db.add(entry)
    db.commit()
    write_operation_log(
        db,
        request=request,
        user=user,
        module="diary",
        action="create",
        target_type="diary",
        target_id=entry.id,
    )
    return ok(
        DiaryOut.model_validate(entry),
        f"{ENTRY_KIND_LABELS.get(data.entry_kind, '日记')}已保存",
    )


@router.put("/{diary_id}", response_model=dict)
def update_diary(
    diary_id: int,
    data: DiaryIn,
    request: Request,
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """编辑日记"""
    entry = db.get(DiaryEntry, diary_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="日记不存在")
    entry.content_md = data.content_md
    entry.content_html = render_markdown(data.content_md)
    fields = data.model_fields_set
    if "entry_kind" in fields:
        entry.entry_kind = data.entry_kind
    if data.entry_date or "entry_kind" in fields:
        entry.entry_date = _normalize_entry_date(
            entry.entry_kind,
            data.entry_date or entry.entry_date,
        )
    if "statuses" in fields:
        entry.statuses = _normalize_statuses(data.statuses) or None
    if "weather" in fields:
        entry.weather = data.weather
    if "location_address" in fields:
        entry.location_address = _text(data.location_address) or None
    if "location_note" in fields:
        entry.location_note = _text(data.location_note) or None
    db.commit()
    write_operation_log(
        db,
        request=request,
        user=user,
        module="diary",
        action="update",
        target_type="diary",
        target_id=diary_id,
    )
    return ok(DiaryOut.model_validate(entry), "保存成功")


@router.delete("/{diary_id}", response_model=dict)
def delete_diary(
    diary_id: int,
    request: Request,
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """删除日记"""
    entry = db.get(DiaryEntry, diary_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="日记不存在")
    db.delete(entry)
    db.commit()
    write_operation_log(
        db,
        request=request,
        user=user,
        module="diary",
        action="delete",
        target_type="diary",
        target_id=diary_id,
    )
    return ok(message="删除成功")
