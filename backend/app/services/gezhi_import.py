"""格志日记备份解析

支持格志导出的 JSON, 快照, Markdown 文件夹与纯文本文件夹. 解析器只负责把不同
备份格式还原成统一的日记计划项, 查重, 图片落盘和数据库写入仍复用导入管线
"""

import base64
import hashlib
import io
import json
import mimetypes
import re
import sqlite3
import tempfile
import zipfile
from datetime import date, datetime
from pathlib import Path

from app.services.archive import IMPORT_IMAGE_EXTS, normalize_rel

SOURCE_JSON = "gezhi_json"
SOURCE_SNAPSHOT = "gezhi_snapshot"
SOURCE_MARKDOWN = "gezhi_markdown"
SOURCE_TEXT = "gezhi_text"

ParsedBatch = tuple[list[tuple[str, bytes]], list[dict]]

_WEEK_HEADING_RE = re.compile(r"^(\d{1,2})周,\s*(\d{4})$")
_MONTH_HEADING_RE = re.compile(r"^(\d{1,2})月,\s*(\d{4})$")
_DAY_HEADING_RE = re.compile(r"^(\d{4})年(\d{1,2})月(\d{1,2})日$")
_YEAR_HEADING_RE = re.compile(r"^(\d{4})$")
_MD_QUESTION_HEADING_RE = re.compile(r"(?m)^#{1,2}(?!#)\s+(.+?)\s*$")

_CONTENT_TYPE_EXTS = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/svg+xml": ".svg",
    "image/bmp": ".bmp",
    "image/avif": ".avif",
}

_WEATHER_STICKERS = {
    "sunny": "sunny",
    "partly cloudy": "partly_cloudy",
    "cloudy": "overcast",
    "light rainy": "light_rain",
    "rainy": "rainy",
    "foggy": "fog",
    "cool": "cool",
}

_MOOD_STICKERS = {
    "neutral": {"text": "平静", "emoji": "🙂"},
    "happy": {"text": "开心", "emoji": "😄"},
    "very happy": {"text": "超开心", "emoji": "🤩"},
    "unhappy": {"text": "低落", "emoji": "😔"},
    "cry": {"text": "难过", "emoji": "😢"},
    "angry": {"text": "生气", "emoji": "😠"},
    "in love": {"text": "心动", "emoji": "😍"},
    "love with mask": {"text": "暗自喜欢", "emoji": "🥰"},
}


def _safe_ext(content_type: object, filename: str = "") -> str:
    """按 MIME 或原文件名选择图片后缀"""
    mime = str(content_type or "").split(";", 1)[0].strip().lower()
    if mime in _CONTENT_TYPE_EXTS:
        return _CONTENT_TYPE_EXTS[mime]
    guessed = mimetypes.guess_extension(mime) if mime else None
    if guessed:
        return guessed
    suffix = Path(filename).suffix.lower()
    return suffix if suffix in IMPORT_IMAGE_EXTS else ".jpg"


def _parse_datetime(value: object) -> datetime | None:
    """解析格志 ISO 时间, 保留原时区的墙上时间"""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=None)


def _period_date(kind: str, year: int, month: int | None = None, day: int | None = None) -> date | None:
    """把格志的日/周/月/年槽位归一到统一时间轴日期"""
    try:
        if kind == "day":
            return date(year, month or 1, day or 1)
        if kind == "week":
            return date.fromisocalendar(year, month or 1, 1)
        if kind == "month":
            return date(year, month or 1, 1)
        if kind == "year":
            return date(year, 1, 1)
    except ValueError:
        return None
    return None


def _slot_from_dict(slot: object) -> tuple[str, date] | None:
    """从 JSON / 快照的 slot 对象解析记录类型与归属日期"""
    if not isinstance(slot, dict):
        return None
    try:
        year = int(slot.get("year"))
    except (TypeError, ValueError):
        return None
    if "day" in slot:
        value = _period_date("day", year, int(slot["month"]), int(slot["day"]))
        return ("day", value) if value else None
    if "week" in slot:
        value = _period_date("week", year, int(slot["week"]))
        return ("week", value) if value else None
    if "month" in slot:
        value = _period_date("month", year, int(slot["month"]))
        return ("month", value) if value else None
    value = _period_date("year", year)
    return ("year", value) if value else None


def _slot_from_heading(line: str, *, markdown: bool) -> tuple[str, date] | None:
    """从 Markdown / 纯文本的周期标题解析记录类型与日期"""
    text = line.strip()
    if markdown:
        if not text.startswith("# ") or text.startswith("## "):
            return None
        text = text[2:].strip()
    match = _DAY_HEADING_RE.fullmatch(text)
    if match:
        value = _period_date("day", int(match.group(1)), int(match.group(2)), int(match.group(3)))
        return ("day", value) if value else None
    match = _WEEK_HEADING_RE.fullmatch(text)
    if match:
        value = _period_date("week", int(match.group(2)), int(match.group(1)))
        return ("week", value) if value else None
    match = _MONTH_HEADING_RE.fullmatch(text)
    if match:
        value = _period_date("month", int(match.group(2)), int(match.group(1)))
        return ("month", value) if value else None
    match = _YEAR_HEADING_RE.fullmatch(text)
    if match:
        value = _period_date("year", int(match.group(1)))
        return ("year", value) if value else None
    return None


def _weather_and_statuses(stickers: object) -> tuple[str | None, list[dict]]:
    """把格志 sticker 拆成项目中的天气与状态快照"""
    weather: str | None = None
    statuses: list[dict] = []
    seen: set[str] = set()
    if not isinstance(stickers, list):
        return weather, statuses
    for raw in stickers:
        value = str(raw or "").strip()
        key = value.lower()
        if not key:
            continue
        if key in _WEATHER_STICKERS:
            weather = weather or _WEATHER_STICKERS[key]
            continue
        mood = _MOOD_STICKERS.get(key)
        if mood is None:
            mood = {"text": value, "emoji": "🏷️"}
        text = str(mood["text"])
        if text in seen:
            continue
        seen.add(text)
        statuses.append(dict(mood))
    return weather, statuses


def _source_hash(*parts: object) -> str:
    """为没有稳定 UUID 的文本记录生成可重复的来源 ID"""
    digest = hashlib.sha1()
    for part in parts:
        digest.update(str(part).encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()


def _build_body(
    grids: list[dict],
    attachment_targets: dict[str, list[str]],
) -> str:
    """把格志问题卡片拼接为正文, 问题转为三级标题"""
    blocks: list[str] = []
    for grid in grids:
        title = str(grid.get("title") or "").strip()
        content = str(grid.get("content") or "").strip()
        key = str(grid.get("uuid") or grid.get("_docid") or "")
        targets = attachment_targets.get(key, [])
        if not content and not targets:
            continue
        block: list[str] = []
        if title:
            clean_title = re.sub(r"\s+", " ", title)
            block.append(f"### {clean_title}")
        if content:
            block.append(content)
        block.extend(
            f"![格志图片]({target})"
            for target in targets
            if target not in content
        )
        if block:
            blocks.append("\n\n".join(block))
    return "\n\n".join(blocks).strip()


def _make_plan(
    *,
    kind: str,
    entry_date: date,
    body: str,
    source: str,
    source_id: str,
    created_at: datetime | None,
    stickers: object,
) -> dict | None:
    """构造统一导入计划项, 空正文不进入流水线"""
    body = body.strip()
    if not body:
        return None
    weather, statuses = _weather_and_statuses(stickers)
    return {
        "body": body,
        "entry_kind": kind,
        "entry_date": entry_date,
        "created_at": created_at,
        "statuses": statuses,
        "weather": weather,
        "location_address": None,
        "location_note": None,
        "source": source,
        "source_id": source_id[:128],
    }


def _parse_json_archive(name: str, raw: bytes, errors: list[str]) -> ParsedBatch:
    """解析 GD-JSON 备份"""
    plans: list[dict] = []
    image_entries: list[tuple[str, bytes]] = []
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            member = next(
                (item for item in archive.namelist() if Path(item).name == "GridDiary.json"),
                None,
            )
            if member is None:
                errors.append(f"{name}: 未找到 GridDiary.json")
                return ([], [])
            data = json.loads(archive.read(member).decode("utf-8-sig"))
            if not isinstance(data, dict):
                errors.append(f"{name}: JSON 根结构不是对象")
                return ([], [])
            attachment_blobs = {
                Path(item.filename).name: archive.read(item)
                for item in archive.infolist()
                if not item.is_dir() and "attachments" in item.filename.lower()
            }
    except (zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"{name}: JSON 备份无法读取 ({exc})")
        return ([], [])

    used_attachments: set[str] = set()
    for journal in data.get("journals", []):
        for entry in journal.get("entries", []):
            parsed_slot = _slot_from_dict(entry.get("slot"))
            if parsed_slot is None:
                continue
            kind, entry_date = parsed_slot
            attachment_targets: dict[str, list[str]] = {}
            for grid in entry.get("grids", []):
                if not isinstance(grid, dict):
                    continue
                grid_key = str(grid.get("uuid") or "")
                for attachment in grid.get("attachments", []):
                    if not isinstance(attachment, dict):
                        continue
                    blob = str(attachment.get("blob") or "").strip()
                    if not blob:
                        continue
                    suffix = _safe_ext(attachment.get("contentType"))
                    stored_name = f"Attachments/{blob}{suffix}"
                    if blob not in used_attachments:
                        payload = attachment_blobs.get(blob)
                        if payload is None:
                            errors.append(f"{name}: 条目 {entry.get('uuid', '未知')} 的附件 {blob} 缺失")
                        else:
                            image_entries.append((stored_name, payload))
                            used_attachments.add(blob)
                    attachment_targets.setdefault(grid_key, []).append(
                        f"attachment://{blob}{suffix}"
                    )
            body = _build_body(
                [grid for grid in entry.get("grids", []) if isinstance(grid, dict)],
                attachment_targets,
            )
            plan = _make_plan(
                kind=kind,
                entry_date=entry_date,
                body=body,
                source=SOURCE_JSON,
                source_id=str(entry.get("uuid") or _source_hash(kind, entry_date, body)),
                created_at=_parse_datetime(entry.get("createdAt")),
                stickers=entry.get("stickers"),
            )
            if plan:
                plans.append(plan)
    return image_entries, plans


def _digest_hex(digest: object) -> str:
    """把 Couchbase Lite 的 sha1-base64 digest 转为附件文件名"""
    value = str(digest or "").strip()
    if value.startswith("sha1-"):
        try:
            return base64.b64decode(value[5:]).hex().upper()
        except ValueError:
            return value[5:].replace("/", "_").replace("+", "-")
    return value


def _parse_snapshot(name: str, raw: bytes, errors: list[str]) -> ParsedBatch:
    """解析 GD-SNAPSHOT 的 Couchbase Lite SQLite 快照"""
    plans: list[dict] = []
    image_entries: list[tuple[str, bytes]] = []
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            db_name = next(
                (item.filename for item in archive.infolist() if Path(item.filename).name == "db.sqlite3"),
                None,
            )
            if db_name is None:
                errors.append(f"{name}: 快照中未找到 db.sqlite3")
                return ([], [])
            blobs = {
                Path(item.filename).name.lower(): archive.read(item)
                for item in archive.infolist()
                if not item.is_dir() and "/attachments/" in f"/{item.filename.lower()}"
            }
            db_bytes = archive.read(db_name)
    except zipfile.BadZipFile as exc:
        errors.append(f"{name}: 快照无法读取 ({exc})")
        return ([], [])

    temp_dir = tempfile.TemporaryDirectory()
    db_path = Path(temp_dir.name) / "gezhi-snapshot.sqlite3"
    db_path.write_bytes(db_bytes)
    connection: sqlite3.Connection | None = None
    try:
        connection = sqlite3.connect(db_path)
        documents: dict[str, dict[str, dict]] = {}
        rows = connection.execute(
            """
            SELECT d.docid, r.doc_type, r.json
            FROM revs AS r
            JOIN docs AS d ON d.doc_id = r.doc_id
            WHERE r.current = 1 AND r.deleted = 0
              AND r.doc_type IN ('Entry', 'Grid', 'Attachment')
            """
        )
        for docid, doc_type, payload in rows:
            if not docid or not doc_type or not payload:
                continue
            try:
                parsed = json.loads(payload.decode("utf-8") if isinstance(payload, bytes) else payload)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            documents.setdefault(str(doc_type), {})[str(docid)] = parsed

        attachment_targets: dict[str, list[str]] = {}
        used_attachments: set[str] = set()
        for attachment in documents.get("Attachment", {}).values():
            grid_id = str(attachment.get("grid") or "")
            nested = attachment.get("_attachments") or {}
            raw_attachment = nested.get("raw") or nested.get("proxy") or {}
            digest = _digest_hex(raw_attachment.get("digest"))
            if not grid_id or not digest:
                continue
            suffix = _safe_ext(raw_attachment.get("content_type") or attachment.get("contentType"))
            payload = blobs.get(f"{digest}.blob".lower())
            stored_name = f"attachments/{digest}{suffix}"
            if payload is None:
                errors.append(f"{name}: 快照附件 {digest} 缺失")
            elif digest not in used_attachments:
                image_entries.append((stored_name, payload))
                used_attachments.add(digest)
            attachment_targets.setdefault(grid_id, []).append(f"attachment://{digest}{suffix}")

        for entry_id, entry in documents.get("Entry", {}).items():
            parsed_slot = _slot_from_dict(entry.get("slot"))
            if parsed_slot is None:
                continue
            kind, entry_date = parsed_slot
            grids: list[dict] = []
            for grid_id in entry.get("grids", []):
                grid = documents.get("Grid", {}).get(str(grid_id))
                if isinstance(grid, dict):
                    grids.append({**grid, "_docid": str(grid_id)})
            body = _build_body(grids, attachment_targets)
            plan = _make_plan(
                kind=kind,
                entry_date=entry_date,
                body=body,
                source=SOURCE_SNAPSHOT,
                source_id=entry_id,
                created_at=_parse_datetime(entry.get("createdAt")),
                stickers=entry.get("stickers"),
            )
            if plan:
                plans.append(plan)
    except sqlite3.DatabaseError as exc:
        errors.append(f"{name}: 快照数据库无法读取 ({exc})")
    finally:
        if connection is not None:
            connection.close()
        temp_dir.cleanup()
    return image_entries, plans


def _parse_markdown_document(name: str, text: str, errors: list[str]) -> list[dict]:
    """解析格志导出的单个合并 Markdown 文件"""
    plans: list[dict] = []
    current: tuple[str, date] | None = None
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current, current_lines
        if current is None:
            return
        body = "\n".join(current_lines).strip()
        body = re.sub(r"^\s*(?:-\s*){3,}\s*", "", body).strip()
        body = _MD_QUESTION_HEADING_RE.sub(lambda match: f"### {match.group(1).strip()}", body)
        kind, entry_date = current
        plan = _make_plan(
            kind=kind,
            entry_date=entry_date,
            body=body,
            source=SOURCE_MARKDOWN,
            source_id=_source_hash(SOURCE_MARKDOWN, kind, entry_date, body),
            created_at=None,
            stickers=[],
        )
        if plan:
            plans.append(plan)
        current = None
        current_lines = []

    for line in text.splitlines():
        parsed_slot = _slot_from_heading(line, markdown=True)
        if parsed_slot is not None:
            flush()
            current = parsed_slot
            continue
        if current is not None:
            current_lines.append(line)
    flush()
    if not plans:
        errors.append(f"{name}: 未识别到格志日期标题")
    return plans


def _parse_text_document(name: str, text: str, errors: list[str]) -> list[dict]:
    """解析格志导出的纯文本文件"""
    plans: list[dict] = []
    current: tuple[str, date] | None = None
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current, current_lines
        if current is None:
            return
        body = "\n".join(current_lines).strip()
        kind, entry_date = current
        plan = _make_plan(
            kind=kind,
            entry_date=entry_date,
            body=body,
            source=SOURCE_TEXT,
            source_id=_source_hash(SOURCE_TEXT, kind, entry_date, body),
            created_at=None,
            stickers=[],
        )
        if plan:
            plans.append(plan)
        current = None
        current_lines = []

    for line in text.splitlines():
        parsed_slot = _slot_from_heading(line, markdown=False)
        if parsed_slot is not None:
            flush()
            current = parsed_slot
            continue
        if current is not None:
            current_lines.append(line)
    flush()
    if not plans:
        errors.append(f"{name}: 未识别到格志日期标题")
    return plans


def _decode_text(raw: bytes) -> str:
    """兼容 UTF-8 BOM 与 Windows 导出的 GB18030 文本"""
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _archive_members(raw: bytes) -> list[tuple[str, bytes]]:
    """读取 zip 内的普通文件条目"""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        return [
            (item.filename, archive.read(item))
            for item in archive.infolist()
            if not item.is_dir()
        ]


def parse_gezhi_files(named_files: list[tuple[str, bytes]]) -> tuple[list[ParsedBatch], list[str]]:
    """解析一次上传中的所有格志文件与文件夹文件

    同一请求包含多种格式时, 结果按 JSON, 快照, Markdown, 纯文本的顺序进入
    导入管线. 因此重复内容会优先保留信息最完整的 JSON 版本
    """
    errors: list[str] = []
    json_batches: list[ParsedBatch] = []
    snapshot_batches: list[ParsedBatch] = []
    markdown_files: list[tuple[str, bytes]] = []
    text_files: list[tuple[str, bytes]] = []
    image_files: list[tuple[str, bytes]] = []

    for name, raw in named_files:
        if Path(name).name.startswith("."):
            continue
        suffix = Path(name).suffix.lower()
        if suffix in IMPORT_IMAGE_EXTS:
            image_files.append((name, raw))
            continue
        if zipfile.is_zipfile(io.BytesIO(raw)):
            try:
                members = _archive_members(raw)
            except zipfile.BadZipFile:
                errors.append(f"{name}: 压缩文件无法读取")
                continue
            member_names = {Path(member).name for member, _data in members}
            if "GridDiary.json" in member_names:
                json_batches.append(_parse_json_archive(name, raw, errors))
            elif "db.sqlite3" in member_names:
                snapshot_batches.append(_parse_snapshot(name, raw, errors))
            else:
                markdown_files.extend(
                    (member, data) for member, data in members if member.lower().endswith(".md")
                )
                text_files.extend(
                    (member, data) for member, data in members if member.lower().endswith(".txt")
                )
                image_files.extend(
                    (member, data)
                    for member, data in members
                    if Path(member).suffix.lower() in IMPORT_IMAGE_EXTS
                )
            continue
        if suffix == ".md":
            markdown_files.append((name, raw))
            continue
        if suffix == ".txt":
            text_files.append((name, raw))
            continue
        errors.append(f"{name}: 不是可识别的格志备份文件")

    groups: list[ParsedBatch] = []
    groups.extend(json_batches)
    groups.extend(snapshot_batches)

    markdown_plans: list[dict] = []
    for name, raw in markdown_files:
        markdown_plans.extend(_parse_markdown_document(name, _decode_text(raw), errors))
    if markdown_plans:
        markdown_dirs = {
            normalize_rel(str(Path(name).parent))
            for name, _raw in markdown_files
        }
        markdown_images = [
            (name, raw)
            for name, raw in image_files
            if not markdown_dirs
            or "" in markdown_dirs
            or any(
                normalize_rel(name).startswith(f"{directory.rstrip('/')}/")
                for directory in markdown_dirs
                if directory
            )
        ]
        available_images = {Path(name).name for name, _raw in markdown_images}
        for plan in markdown_plans:
            for target in re.findall(r"attachment://([^)\s]+)", plan["body"]):
                if Path(target).name not in available_images:
                    errors.append(f"Markdown 图片 {target} 缺失")
        groups.append((markdown_images, markdown_plans))

    text_plans: list[dict] = []
    for name, raw in text_files:
        text_plans.extend(_parse_text_document(name, _decode_text(raw), errors))
    if text_plans:
        groups.append(([], text_plans))

    return groups, errors
