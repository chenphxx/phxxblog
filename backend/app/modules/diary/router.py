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
    DiaryLocationDeleteIn,
    DiaryLocationMergeIn,
    DiaryLocationOptionIn,
    DiaryOut,
    DiaryStatus,
    DiaryStatusDeleteIn,
    DiaryStatusMergeIn,
    DiaryStatusOptionIn,
)
from app.services.archive import (
    frontmatter_lines,
    normalize_content,
    pack_images,
    parse_frontmatter,
    rewrite_import_images,
)
from app.services.gezhi_import import parse_gezhi_files
from app.services.import_pipeline import run_import, run_import_plans
from app.services.log import write_operation_log
from app.services.markdown import render_markdown

router = APIRouter(prefix="/diaries", tags=["日记"])

WEATHER_OPTIONS = [
    {"value": "sunny", "label": "晴", "emoji": "☀️"},
    {"value": "partly_cloudy", "label": "多云", "emoji": "⛅"},
    {"value": "overcast", "label": "阴", "emoji": "☁️"},
    {"value": "light_rain", "label": "小雨", "emoji": "🌦️"},
    {"value": "rainy", "label": "下雨", "emoji": "☔"},
    {"value": "heavy_rain", "label": "大雨", "emoji": "🌧️"},
    {"value": "thunderstorm", "label": "雷雨", "emoji": "⛈️"},
    {"value": "snow", "label": "雪", "emoji": "❄️"},
    {"value": "fog", "label": "雾", "emoji": "🌫️"},
    {"value": "windy", "label": "风", "emoji": "💨"},
    {"value": "cool", "label": "凉爽", "emoji": "🍃"},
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
_OPTION_IMPACT_SAMPLE_LIMIT = 5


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


def _merge_sources(values: list[str], *, limit: int) -> list[str]:
    """规范化合并来源并去重"""
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = _text(value, limit=limit)
        if text and text not in seen:
            result.append(text)
            seen.add(text)
    if len(result) < 2:
        raise HTTPException(status_code=400, detail="请至少选择两个不同的选项")
    return result


def _replace_merged_option(
    rows: list[dict],
    *,
    key: str,
    sources: set[str],
    target: dict,
    missing_message: str,
) -> list[dict]:
    """用合并后的目标行替换来源行, 并保持首次出现的位置"""
    existing_values = {_text(row.get(key)) for row in rows if isinstance(row, dict)}
    if not sources.issubset(existing_values):
        raise HTTPException(status_code=400, detail=missing_message)

    target_value = _text(target.get(key))
    first_index = min(
        index
        for index, row in enumerate(rows)
        if _text(row.get(key)) in sources or _text(row.get(key)) == target_value
    )
    result: list[dict] = []
    inserted = False
    for index, row in enumerate(rows):
        value = _text(row.get(key))
        if index == first_index:
            result.append(target)
            inserted = True
        if value in sources or value == target_value:
            continue
        result.append(row)
    if not inserted:
        result.append(target)
    return result


def _merge_status_options(db: Session, data: DiaryStatusMergeIn) -> int:
    """合并状态选项, 并同步改写已有日记中的状态快照"""
    sources = _merge_sources(data.sources, limit=20)
    text = _text(data.text, limit=20)
    if not text:
        raise HTTPException(status_code=400, detail="合并后的状态文案不能为空")
    emoji = _text(data.emoji, limit=16)
    image_url = _normalize_image_url(data.image_url, strict=False) or ""
    spec = _diary_spec()
    config = module_config(db, spec)
    target_option = {"text": text, "emoji": emoji, "image_url": image_url}
    rows = _replace_merged_option(
        list(config.get("status_options", [])),
        key="text",
        sources=set(sources),
        target=target_option,
        missing_message="状态选项不存在或已被修改, 请刷新后重试",
    )

    source_set = set(sources)
    target_snapshot = {
        "text": text,
        "emoji": emoji or None,
        "image_url": image_url or None,
    }
    updated_entries = 0
    for entry in db.query(DiaryEntry).all():
        if not isinstance(entry.statuses, list):
            continue
        merged: list[dict] = []
        seen: set[str] = set()
        for item in entry.statuses:
            if not isinstance(item, dict):
                continue
            item_text = _text(item.get("text"), limit=20)
            if not item_text:
                continue
            current = (
                dict(target_snapshot)
                if item_text in source_set or item_text == text
                else dict(item)
            )
            current_text = _text(current.get("text"), limit=20)
            if current_text in seen:
                continue
            seen.add(current_text)
            merged.append(current)
        if merged != entry.statuses:
            entry.statuses = merged or None
            updated_entries += 1

    set_module_config(db, spec, {"status_options": rows})
    return updated_entries


def _merge_location_options(db: Session, data: DiaryLocationMergeIn) -> int:
    """合并常用地点, 并同步改写已有日记中的地点快照"""
    sources = _merge_sources(data.sources, limit=200)
    address = _text(data.address, limit=200)
    if not address:
        raise HTTPException(status_code=400, detail="合并后的地点文案不能为空")
    emoji = _text(data.emoji, limit=16)
    note = _text(data.note, limit=255)
    spec = _diary_spec()
    config = module_config(db, spec)
    target_option = {"address": address, "emoji": emoji, "note": note}
    rows = _replace_merged_option(
        list(config.get("locations", [])),
        key="address",
        sources=set(sources),
        target=target_option,
        missing_message="常用地点不存在或已被修改, 请刷新后重试",
    )

    source_set = set(sources)
    updated_entries = 0
    for entry in db.query(DiaryEntry).all():
        if entry.location_address not in source_set and entry.location_address != address:
            continue
        entry.location_address = address
        entry.location_note = note or None
        updated_entries += 1

    set_module_config(db, spec, {"locations": rows})
    return updated_entries


def _diary_excerpt(content: str, *, limit: int = 64) -> str:
    """提取纯文本摘要用于删除选项前预览受影响日记"""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " [图片] ", content or "")
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[#>*_`~-]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return "无正文预览"
    return text if len(text) <= limit else f"{text[:limit]}…"


def _status_option_entries(db: Session, text: str) -> list[DiaryEntry]:
    """查找引用了指定状态的日记(按时间倒序)"""
    entries = (
        db.query(DiaryEntry)
        .order_by(DiaryEntry.entry_date.desc(), DiaryEntry.created_at.desc())
        .all()
    )
    return [
        entry
        for entry in entries
        if isinstance(entry.statuses, list)
        and any(
            isinstance(item, dict) and _text(item.get("text"), limit=20) == text
            for item in entry.statuses
        )
    ]


def _location_option_entries(db: Session, address: str) -> list[DiaryEntry]:
    """查找引用了指定地点的日记(按时间倒序)"""
    entries = (
        db.query(DiaryEntry)
        .order_by(DiaryEntry.entry_date.desc(), DiaryEntry.created_at.desc())
        .all()
    )
    return [
        entry
        for entry in entries
        if _text(entry.location_address, limit=200) == address
    ]


def _option_impact_payload(entries: list[DiaryEntry], value: str) -> dict:
    """生成删除选项前的影响范围摘要"""
    samples = [
        {
            "id": entry.id,
            "entry_date": entry.entry_date.isoformat(),
            "kind_label": ENTRY_KIND_LABELS.get(entry.entry_kind, "日记"),
            "excerpt": _diary_excerpt(entry.content_md),
        }
        for entry in entries[:_OPTION_IMPACT_SAMPLE_LIMIT]
    ]
    return {
        "value": value,
        "affected_entries": len(entries),
        "samples": samples,
    }


def _remove_option_rows(
    rows: list[dict],
    *,
    key: str,
    target: str,
    limit: int,
    missing_message: str,
) -> list[dict]:
    """从配置行列表中删除目标选项, 不存在时提示刷新"""
    result: list[dict] = []
    removed = False
    for row in rows:
        if isinstance(row, dict) and _text(row.get(key), limit=limit) == target:
            removed = True
            continue
        result.append(row)
    if not removed:
        raise HTTPException(status_code=400, detail=missing_message)
    return result


def _delete_status_option(db: Session, text: str) -> int:
    """删除状态选项, 并同步从已有日记的状态快照中移除"""
    target = _text(text, limit=20)
    if not target:
        raise HTTPException(status_code=400, detail="要删除的状态文案不能为空")
    spec = _diary_spec()
    config = module_config(db, spec)
    rows = _remove_option_rows(
        list(config.get("status_options", [])),
        key="text",
        target=target,
        limit=20,
        missing_message="状态选项不存在或已被修改, 请刷新后重试",
    )

    updated_entries = 0
    for entry in _status_option_entries(db, target):
        remaining = [
            item
            for item in entry.statuses or []
            if not (isinstance(item, dict) and _text(item.get("text"), limit=20) == target)
        ]
        entry.statuses = remaining or None
        updated_entries += 1

    set_module_config(db, spec, {"status_options": rows})
    return updated_entries


def _delete_location_option(db: Session, address: str) -> int:
    """删除常用地点, 并清空已有日记中的地点地址与备注"""
    target = _text(address, limit=200)
    if not target:
        raise HTTPException(status_code=400, detail="要删除的地点地址不能为空")
    spec = _diary_spec()
    config = module_config(db, spec)
    rows = _remove_option_rows(
        list(config.get("locations", [])),
        key="address",
        target=target,
        limit=200,
        missing_message="常用地点不存在或已被修改, 请刷新后重试",
    )

    affected_entries = _location_option_entries(db, target)
    for entry in affected_entries:
        entry.location_address = None
        entry.location_note = None

    set_module_config(db, spec, {"locations": rows})
    return len(affected_entries)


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
    kind = plan.get("entry_kind", "day")
    return f"{ENTRY_KIND_LABELS.get(kind, '日记')} {plan['entry_date']} · {preview}"


def _gezhi_content_key(kind: str, entry_date: date, body: str) -> str:
    """格志内容查重键: 周期类型 + 日期 + 归一化正文"""
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", body or "")
    text = re.sub(r"(?m)^#{1,6}\s*", "", text)
    return f"gezhi-content:{kind}:{entry_date.isoformat()}:{normalize_content(text)}"


def _gezhi_source_key(source: object, source_id: object) -> str | None:
    """格志来源查重键"""
    if not source or not source_id:
        return None
    return f"gezhi-source:{source}:{source_id}"


def _gezhi_dedup_keys(plan: dict) -> set[str]:
    """同时按稳定来源与内容查重, 兼容重复导入和不同格式的同一篇内容"""
    keys = {
        _gezhi_content_key(plan["entry_kind"], plan["entry_date"], plan["body"]),
    }
    source_key = _gezhi_source_key(plan.get("source"), plan.get("source_id"))
    if source_key:
        keys.add(source_key)
    return keys


def _gezhi_existing_keys(db: Session, user: User) -> set[str]:
    """读取当前用户的格志来源键与全部日记内容键"""
    keys: set[str] = set()
    rows = db.query(
        DiaryEntry.content_md,
        DiaryEntry.entry_kind,
        DiaryEntry.entry_date,
        DiaryEntry.source,
        DiaryEntry.source_id,
    ).filter(DiaryEntry.user_id == user.id)
    for content, kind, entry_date, source, source_id in rows:
        if content:
            keys.add(_gezhi_content_key(kind or "day", entry_date, str(content)))
        source_key = _gezhi_source_key(source, source_id)
        if source_key:
            keys.add(source_key)
    return keys


def _find_gezhi_entry(db: Session, user: User, plan: dict) -> DiaryEntry | None:
    """查找同一来源或有相同内容的已有记录"""
    source = plan.get("source")
    source_id = plan.get("source_id")
    if source and source_id:
        entry = (
            db.query(DiaryEntry)
            .filter(
                DiaryEntry.user_id == user.id,
                DiaryEntry.source == source,
                DiaryEntry.source_id == source_id,
            )
            .first()
        )
        if entry is not None:
            return entry

    content_key = _gezhi_content_key(plan["entry_kind"], plan["entry_date"], plan["body"])
    rows = db.query(DiaryEntry).filter(DiaryEntry.user_id == user.id)
    for entry in rows:
        if _gezhi_content_key(entry.entry_kind or "day", entry.entry_date, entry.content_md) == content_key:
            return entry
    return None


def _apply_gezhi_plan(
    entry: DiaryEntry,
    *,
    user: User,
    plan: dict,
    image_map: dict[str, str] | None,
    preserve_created_at: bool,
) -> None:
    """把格志计划项写入新建或已有日记"""
    body = rewrite_import_images(plan["body"], image_map or {}).strip()
    entry.user_id = user.id
    entry.content_md = body
    entry.content_html = render_markdown(body)
    entry.entry_kind = plan["entry_kind"]
    entry.entry_date = _normalize_entry_date(plan["entry_kind"], plan["entry_date"])
    entry.statuses = plan.get("statuses") or None
    entry.weather = plan.get("weather")
    entry.location_address = plan.get("location_address")
    entry.location_note = plan.get("location_note")

    # "创建新记录"策略下的重复项不占用来源唯一键, 否则会被数据库唯一索引拒绝
    if plan.get("_duplicate") and plan.get("_on_duplicate") == "all":
        entry.source = None
        entry.source_id = None
    else:
        entry.source = plan.get("source")
        entry.source_id = plan.get("source_id")
    if not preserve_created_at and plan.get("created_at") is not None:
        entry.created_at = plan["created_at"]


def _create_gezhi_entry(
    db: Session,
    user: User,
    plan: dict,
    image_map: dict[str, str] | None,
) -> tuple[bool, str | None]:
    """新建一条格志导入记录"""
    entry = DiaryEntry()
    _apply_gezhi_plan(
        entry,
        user=user,
        plan=plan,
        image_map=image_map,
        preserve_created_at=False,
    )
    db.add(entry)
    return True, None


def _replace_gezhi_entry(
    db: Session,
    user: User,
    plan: dict,
    image_map: dict[str, str] | None,
) -> tuple[bool, str | None]:
    """覆盖同来源或同内容的已有记录; 查不到时退化为新建"""
    entry = _find_gezhi_entry(db, user, plan)
    if entry is None:
        return _create_gezhi_entry(db, user, plan, image_map)
    _apply_gezhi_plan(
        entry,
        user=user,
        plan=plan,
        image_map=image_map,
        preserve_created_at=True,
    )
    return True, None


def _sync_gezhi_context_options(db: Session, plans: list[dict]) -> None:
    """把格志备份中的状态、天气与地点补入现有选项配置

    只追加系统中不存在的选项, 不覆盖或删除用户已有配置. 天气由固定代码表约束,
    导入值必须先通过白名单; 状态和地点是可配置行, 需要把新值持久化后才能继续
    在后续编辑中使用
    """
    spec = _diary_spec()
    config = module_config(db, spec)

    status_rows = [
        dict(row)
        for row in config.get("status_options", [])
        if isinstance(row, dict)
    ]
    status_texts = {
        _text(row.get("text"), limit=20)
        for row in status_rows
        if _text(row.get("text"), limit=20)
    }
    location_rows = [
        dict(row)
        for row in config.get("locations", [])
        if isinstance(row, dict)
    ]
    location_addresses = {
        _text(row.get("address"), limit=200)
        for row in location_rows
        if _text(row.get("address"), limit=200)
    }
    changed = False

    for plan in plans:
        weather = _text(plan.get("weather"), limit=20)
        if weather and weather not in WEATHER_CODES:
            # 解析器会把未知 sticker 保留为状态; 这里仍做一次白名单校验,
            # 防止手工构造的计划项写入前端无法展示的天气代码
            continue

        for status in plan.get("statuses") or []:
            if not isinstance(status, dict):
                continue
            text = _text(status.get("text"), limit=20)
            if not text or text in status_texts:
                continue
            status_rows.append(
                {
                    "text": text,
                    "emoji": _text(status.get("emoji"), limit=16),
                    "image_url": _normalize_image_url(
                        status.get("image_url"),
                        strict=False,
                    )
                    or "",
                }
            )
            status_texts.add(text)
            changed = True

        address = _text(plan.get("location_address"), limit=200)
        if not address or address in location_addresses:
            continue
        location_rows.append(
            {
                "address": address,
                "emoji": _text(plan.get("location_emoji"), limit=16),
                "note": _text(plan.get("location_note"), limit=255),
            }
        )
        location_addresses.add(address)
        changed = True

    if changed:
        set_module_config(
            db,
            spec,
            {
                "status_options": status_rows,
                "locations": location_rows,
            },
        )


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


@router.post("/options/statuses/merge", response_model=dict)
def merge_status_options(
    data: DiaryStatusMergeIn,
    request: Request,
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """合并多个状态选项, 并同步更新已有日记中的状态快照"""
    updated_entries = _merge_status_options(db, data)
    db.commit()
    write_operation_log(
        db,
        request=request,
        user=user,
        module="diary",
        action="merge_status_options",
        detail={
            "sources": data.sources,
            "text": data.text,
            "updated_entries": updated_entries,
        },
    )
    return ok(
        {
            "options": _diary_options(db),
            "updated_entries": updated_entries,
        },
        "状态选项已合并",
    )


@router.get("/options/statuses/impact", response_model=dict)
def status_option_impact(
    text: str = Query(..., min_length=1, max_length=20),
    _: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """获取删除状态选项后会影响到的日记数据"""
    target = _text(text, limit=20)
    if not target:
        raise HTTPException(status_code=400, detail="状态文案不能为空")
    config = module_config(db, _diary_spec())
    if not any(
        isinstance(row, dict) and _text(row.get("text"), limit=20) == target
        for row in config.get("status_options", [])
    ):
        raise HTTPException(status_code=400, detail="状态选项不存在或已被修改, 请刷新后重试")
    return ok(_option_impact_payload(_status_option_entries(db, target), target))


@router.post("/options/statuses/delete", response_model=dict)
def delete_status_option(
    data: DiaryStatusDeleteIn,
    request: Request,
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """删除状态选项, 并同步更新已有日记中的状态快照"""
    updated_entries = _delete_status_option(db, data.text)
    db.commit()
    write_operation_log(
        db,
        request=request,
        user=user,
        module="diary",
        action="delete_status_option",
        detail={
            "text": _text(data.text, limit=20),
            "updated_entries": updated_entries,
        },
    )
    return ok(
        {
            "options": _diary_options(db),
            "updated_entries": updated_entries,
        },
        "状态选项已删除",
    )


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


@router.post("/options/locations/merge", response_model=dict)
def merge_location_options(
    data: DiaryLocationMergeIn,
    request: Request,
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """合并多个常用地点, 并同步更新已有日记中的地点快照"""
    updated_entries = _merge_location_options(db, data)
    db.commit()
    write_operation_log(
        db,
        request=request,
        user=user,
        module="diary",
        action="merge_location_options",
        detail={
            "sources": data.sources,
            "address": data.address,
            "updated_entries": updated_entries,
        },
    )
    return ok(
        {
            "options": _diary_options(db),
            "updated_entries": updated_entries,
        },
        "地点选项已合并",
    )


@router.get("/options/locations/impact", response_model=dict)
def location_option_impact(
    address: str = Query(..., min_length=1, max_length=200),
    _: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """获取删除常用地点后会影响到的日记数据"""
    target = _text(address, limit=200)
    if not target:
        raise HTTPException(status_code=400, detail="地点地址不能为空")
    config = module_config(db, _diary_spec())
    if not any(
        isinstance(row, dict) and _text(row.get("address"), limit=200) == target
        for row in config.get("locations", [])
    ):
        raise HTTPException(status_code=400, detail="常用地点不存在或已被修改, 请刷新后重试")
    return ok(_option_impact_payload(_location_option_entries(db, target), target))


@router.post("/options/locations/delete", response_model=dict)
def delete_location_option(
    data: DiaryLocationDeleteIn,
    request: Request,
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """删除常用地点, 并同步清空已有日记中的地点信息"""
    updated_entries = _delete_location_option(db, data.address)
    db.commit()
    write_operation_log(
        db,
        request=request,
        user=user,
        module="diary",
        action="delete_location_option",
        detail={
            "address": _text(data.address, limit=200),
            "updated_entries": updated_entries,
        },
    )
    return ok(
        {
            "options": _diary_options(db),
            "updated_entries": updated_entries,
        },
        "地点已删除",
    )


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


@router.post("/import/gezhi", response_model=dict)
def import_gezhi_diaries(
    request: Request,
    files: list[UploadFile] = File(...),
    mode: str = Query(
        "import", pattern="^(check|import)$", description="check=只解析查重, import=执行导入"
    ),
    on_duplicate: str = Query(
        "skip",
        pattern="^(skip|overwrite|all)$",
        description="重复时: skip=跳过, overwrite=覆盖已有记录, all=创建新记录",
    ),
    user: User = Depends(require_permission(Perm.DIARY_MANAGE)),
    db: Session = Depends(get_db),
):
    """导入格志备份, 并把缺失的状态与地点补入常用选项"""
    named_files = [
        (upload.filename or "untitled", upload.file.read())
        for upload in files
    ]
    groups, errors = parse_gezhi_files(named_files)
    total = sum(len(plans) for _entries, plans in groups)
    if total == 0:
        detail = errors[0] if errors else "未从上传内容中识别到格志日记"
        raise HTTPException(status_code=400, detail=detail)
    if mode == "import":
        _sync_gezhi_context_options(
            db,
            [plan for _entries, plans in groups for plan in plans],
        )

    payload, message = run_import_plans(
        db=db,
        user=user,
        request=request,
        groups=groups,
        errors=errors,
        mode=mode,
        on_duplicate=on_duplicate,
        module="diary",
        existing_keys=lambda: _gezhi_existing_keys(db, user),
        dedup_key=_gezhi_dedup_keys,
        label=_diary_import_label,
        create=lambda plan, image_map: _create_gezhi_entry(db, user, plan, image_map),
        replace=lambda plan, image_map: _replace_gezhi_entry(db, user, plan, image_map),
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
