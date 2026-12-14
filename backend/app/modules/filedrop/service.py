"""File Drop 配对、令牌与文件投递服务"""

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from mimetypes import guess_type
from urllib.parse import quote

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import Perm
from app.core.security import hash_token
from app.models.file_drop import FileDrop, FileDropPairing
from app.models.media import Media
from app.models.user import User
from app.modules.registry import registry
from app.modules.state import module_config
from app.schemas.file_drop import (
    DropTokenOut,
    FileDropOut,
    MobileSessionOut,
    PairedDeviceOut,
    PairingCreatedOut,
    PairingStatusOut,
)
from app.services.upload import resolve_max_upload_size, resolve_upload_file, save_upload

MODULE_ID = "filedrop"

PAIRING_PENDING = "pending"
PAIRING_PAIRED = "paired"
PAIRING_EXPIRED = "expired"
PAIRING_REVOKED = "revoked"

DROP_PENDING = "pending"
DROP_CONSUMED = "consumed"
DROP_EXPIRED = "expired"
DROP_DELETED = "deleted"

CODE_PREFIX = "pair_"
TOKEN_PREFIX = "fd_"


@dataclass(frozen=True)
class FileDropAccess:
    """受限投递令牌对应的会话与用户"""

    pairing_id: int
    user: User
    token_hash: str
    expires_at: datetime


def _now() -> datetime:
    """当前本地时间, 与现有 DateTime 字段的写入方式保持一致"""
    return datetime.now()


def _config(db: Session) -> dict:
    """读取模块配置"""
    spec = registry.get(MODULE_ID)
    if spec is None:
        raise RuntimeError("File Drop 模块尚未注册")
    return module_config(db, spec)


def _can_use_filedrop(user: User) -> bool:
    """用户是否具备使用文件投递的业务权限"""
    return bool({Perm.POST_CREATE, Perm.MEDIA_MANAGE} & user.permission_codes)


def _require_active_user(user: User | None) -> User:
    """校验投递令牌对应的账号仍可使用"""
    if user is None or user.status == 0:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="投递令牌无效或已过期")
    if not _can_use_filedrop(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已无文件投递权限")
    return user


def _expire_pairings(db: Session, user_id: int, now: datetime) -> None:
    """把该用户已经到期的配对凭证与投递令牌标记为 expired"""
    pending_ids = db.scalars(
        select(FileDropPairing.id).where(
            FileDropPairing.user_id == user_id,
            FileDropPairing.status == PAIRING_PENDING,
            FileDropPairing.expires_at <= now,
        )
    ).all()
    if pending_ids:
        db.execute(
            update(FileDropPairing)
            .where(
                FileDropPairing.id.in_(pending_ids),
                FileDropPairing.status == PAIRING_PENDING,
                FileDropPairing.expires_at <= now,
            )
            .values(status=PAIRING_EXPIRED)
            .execution_options(synchronize_session=False)
        )
    paired_ids = db.scalars(
        select(FileDropPairing.id).where(
            FileDropPairing.user_id == user_id,
            FileDropPairing.status == PAIRING_PAIRED,
            or_(
                FileDropPairing.token_expires_at.is_(None),
                FileDropPairing.token_expires_at <= now,
            ),
        )
    ).all()
    if paired_ids:
        db.execute(
            update(FileDropPairing)
            .where(
                FileDropPairing.id.in_(paired_ids),
                FileDropPairing.status == PAIRING_PAIRED,
                or_(
                    FileDropPairing.token_expires_at.is_(None),
                    FileDropPairing.token_expires_at <= now,
                ),
            )
            .values(status=PAIRING_EXPIRED)
            .execution_options(synchronize_session=False)
        )


def _mark_file_drops_expired(db: Session, user_id: int, now: datetime) -> None:
    """把该用户收件箱中超过保留时间的未使用文件标记为 expired"""
    expired_ids = db.scalars(
        select(FileDrop.id).where(
            FileDrop.user_id == user_id,
            FileDrop.status == DROP_PENDING,
            FileDrop.expires_at <= now,
        )
    ).all()
    if expired_ids:
        db.execute(
            update(FileDrop)
            .where(
                FileDrop.id.in_(expired_ids),
                FileDrop.status == DROP_PENDING,
                FileDrop.expires_at <= now,
            )
            .values(status=DROP_EXPIRED)
            .execution_options(synchronize_session=False)
        )
        db.commit()


def _cleanup_inactive_pairings(
    db: Session, user_id: int, now: datetime, retention_days: int
) -> None:
    """清理超过保留期且已失效的配对会话, FileDrop 记录通过外键置空继续保留"""
    cutoff = now - timedelta(days=retention_days)
    terminal_at = func.coalesce(
        FileDropPairing.revoked_at,
        FileDropPairing.token_expires_at,
        FileDropPairing.expires_at,
    )
    cleanup_ids = db.scalars(
        select(FileDropPairing.id).where(
            FileDropPairing.user_id == user_id,
            FileDropPairing.status.in_((PAIRING_EXPIRED, PAIRING_REVOKED)),
            terminal_at <= cutoff,
        )
    ).all()
    if cleanup_ids:
        db.execute(
            delete(FileDropPairing)
            .where(FileDropPairing.id.in_(cleanup_ids))
            .execution_options(synchronize_session=False)
        )


def _safe_mime_type(info: dict) -> str | None:
    """避免客户端伪造的超长或换行 Content-Type 进入媒体记录"""
    value = str(info.get("mime_type") or "").strip()
    if value and len(value) <= 100 and "/" in value and "\r" not in value and "\n" not in value:
        return value
    guessed = guess_type(info["original_name"])[0]
    return guessed or "application/octet-stream"


def create_pairing(db: Session, user: User) -> PairingCreatedOut:
    """创建一次性配对会话并返回二维码所需的 URL

    明文配对凭证只出现在返回的 URL 中, 数据库仅保存散列
    """
    locked_user = db.get(User, user.id, with_for_update=True)
    if locked_user is None or locked_user.status == 0:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号不可用")

    config = _config(db)
    now = _now()
    _expire_pairings(db, user.id, now)
    _cleanup_inactive_pairings(db, user.id, now, int(config["retention_days"]))
    active_devices = db.scalar(
        select(func.count(FileDropPairing.id)).where(
            FileDropPairing.user_id == user.id,
            FileDropPairing.status == PAIRING_PAIRED,
            FileDropPairing.token_expires_at > now,
        )
    )
    if (active_devices or 0) >= int(config["max_paired_devices"]):
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="已达到同时有效配对设备数量上限",
        )

    code = f"{CODE_PREFIX}{secrets.token_urlsafe(32)}"
    expires_at = now + timedelta(minutes=int(config["pair_ttl_minutes"]))
    pairing = FileDropPairing(
        user_id=user.id,
        code_hash=hash_token(code),
        status=PAIRING_PENDING,
        created_at=now,
        expires_at=expires_at,
    )
    db.add(pairing)
    db.commit()
    db.refresh(pairing)

    site_url = settings.site_url.rstrip("/")
    pairing_url = f"{site_url}/#/drop?code={quote(code, safe='')}"
    return PairingCreatedOut(
        pairing_id=pairing.id,
        pairing_url=pairing_url,
        expires_at=expires_at,
    )


def consume_pairing(db: Session, raw_code: str) -> DropTokenOut:
    """原子消耗一次性配对凭证并签发仅限该会话使用的随机令牌"""
    code_hash = hash_token(raw_code)
    now = _now()
    pairing = db.scalar(
        select(FileDropPairing).where(FileDropPairing.code_hash == code_hash).with_for_update()
    )
    if pairing is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="配对凭证无效或已过期")
    if pairing.status == PAIRING_PAIRED:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="配对凭证已使用")
    if pairing.status == PAIRING_REVOKED:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="配对凭证无效或已过期")
    if pairing.status == PAIRING_EXPIRED or pairing.expires_at <= now:
        if pairing.status == PAIRING_PENDING:
            pairing.status = PAIRING_EXPIRED
            db.commit()
        else:
            db.rollback()
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="配对凭证已过期")

    # 所有签发令牌的路径按 pairing -> user 的顺序加锁, 保证设备数上限不会被并发绕过
    user = db.scalar(select(User).where(User.id == pairing.user_id).with_for_update())
    _require_active_user(user)

    config = _config(db)
    active_devices = db.scalar(
        select(func.count(FileDropPairing.id)).where(
            FileDropPairing.user_id == pairing.user_id,
            FileDropPairing.status == PAIRING_PAIRED,
            FileDropPairing.token_expires_at > now,
        )
    )
    if (active_devices or 0) >= int(config["max_paired_devices"]):
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="已达到同时有效配对设备数量上限",
        )

    token = f"{TOKEN_PREFIX}{secrets.token_urlsafe(32)}"
    token_expires_at = now + timedelta(hours=int(config["token_ttl_hours"]))
    pairing.status = PAIRING_PAIRED
    pairing.paired_at = now
    pairing.token_hash = hash_token(token)
    pairing.token_expires_at = token_expires_at
    db.commit()
    return DropTokenOut(
        pairing_id=pairing.id,
        token=token,
        expires_at=token_expires_at,
    )


def authenticate_drop_token(db: Session, token: str) -> FileDropAccess:
    """校验随机投递令牌; 普通博客 JWT 不会命中这里的散列查询"""
    token_hash = hash_token(token)
    now = _now()
    pairing = db.scalar(select(FileDropPairing).where(FileDropPairing.token_hash == token_hash))
    if pairing is None or pairing.status == PAIRING_REVOKED:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="投递令牌无效或已过期")
    if pairing.status == PAIRING_PAIRED and (
        pairing.token_expires_at is None or pairing.token_expires_at <= now
    ):
        pairing.status = PAIRING_EXPIRED
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="投递令牌无效或已过期")
    if (
        pairing.status != PAIRING_PAIRED
        or pairing.token_expires_at is None
        or pairing.token_expires_at <= now
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="投递令牌无效或已过期")

    user = db.get(User, pairing.user_id)
    if user is None or user.status == 0:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="投递令牌无效或已过期")
    return FileDropAccess(
        pairing_id=pairing.id,
        user=user,
        token_hash=token_hash,
        expires_at=pairing.token_expires_at,
    )


def mobile_session(access: FileDropAccess) -> MobileSessionOut:
    """返回手机端当前有效的配对会话"""
    return MobileSessionOut(
        pairing_id=access.pairing_id,
        status=PAIRING_PAIRED,
        expires_at=access.expires_at,
    )


def _cleanup_saved_files(infos: list[dict]) -> None:
    """数据库回滚后清理本次请求已经写入磁盘的文件"""
    for info in infos:
        target = resolve_upload_file(info["path"])
        if target is not None:
            try:
                target.unlink(missing_ok=True)
            except OSError:
                # 文件清理是异常回滚的补偿动作, 不覆盖真正导致上传失败的异常
                pass


def upload_files(
    db: Session,
    access: FileDropAccess,
    files: list[UploadFile],
) -> list[FileDropOut]:
    """把手机文件保存到现有媒体目录并原子创建 Media 与 FileDrop 记录"""
    config = _config(db)
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择要上传的文件")
    if len(files) > int(config["max_upload_count"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"单次最多上传 {int(config['max_upload_count'])} 个文件",
        )

    pairing = db.scalar(
        select(FileDropPairing).where(FileDropPairing.id == access.pairing_id).with_for_update()
    )
    now = _now()
    if (
        pairing is None
        or pairing.status != PAIRING_PAIRED
        or pairing.token_hash is None
        or not secrets.compare_digest(pairing.token_hash, access.token_hash)
        or pairing.token_expires_at is None
        or pairing.token_expires_at <= now
    ):
        if pairing is not None and pairing.status == PAIRING_PAIRED:
            pairing.status = PAIRING_EXPIRED
            db.commit()
        else:
            db.rollback()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="投递令牌无效或已过期")

    user = db.scalar(select(User).where(User.id == pairing.user_id).with_for_update())
    _require_active_user(user)

    max_size = resolve_max_upload_size(db)
    expires_at = now + timedelta(days=int(config["retention_days"]))
    saved: list[dict] = []
    drops: list[FileDrop] = []
    try:
        for upload in files:
            original_name = upload.filename or "unnamed"
            if len(original_name) > 255 or "\x00" in original_name:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="文件名过长或包含非法字符",
                )
            info = save_upload(upload, max_size)
            saved.append(info)
            if info["size"] == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="不允许上传空文件",
                )
            info["mime_type"] = _safe_mime_type(info)
            media = Media(
                uploader_id=user.id,
                related_type=MODULE_ID,
                related_id=pairing.id,
                **info,
            )
            db.add(media)
            db.flush()
            drop = FileDrop(
                user_id=user.id,
                pairing_id=pairing.id,
                media=media,
                status=DROP_PENDING,
                created_at=now,
                expires_at=expires_at,
            )
            db.add(drop)
            db.flush()
            drops.append(drop)
        db.commit()
    except Exception:
        db.rollback()
        _cleanup_saved_files(saved)
        raise

    return [_to_file_drop_out(drop) for drop in drops]


def _to_file_drop_out(drop: FileDrop) -> FileDropOut:
    """把 ORM 记录转换为收件箱文件信息"""
    media = drop.media
    return FileDropOut(
        id=drop.id,
        pairing_id=drop.pairing_id,
        media_id=drop.media_id,
        name=media.original_name if media is not None else "媒体已删除",
        url=media.url if media is not None else "",
        mime_type=media.mime_type if media is not None else None,
        size=media.size if media is not None else 0,
        type=media.type if media is not None else "file",
        status=drop.status,
        available=media is not None,
        created_at=drop.created_at,
        consumed_at=drop.consumed_at,
        expires_at=drop.expires_at,
    )


def _owned_pairing(
    db: Session,
    user_id: int,
    pairing_id: int,
) -> FileDropPairing:
    """取当前用户拥有的指定配对会话, 不存在与无权限使用同一响应"""
    pairing = db.scalar(
        select(FileDropPairing).where(
            FileDropPairing.id == pairing_id,
            FileDropPairing.user_id == user_id,
        )
    )
    if pairing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="配对会话不存在")
    return pairing


def list_inbox(
    db: Session,
    user_id: int,
    *,
    pairing_id: int | None,
    drop_status: str | None,
    page: int,
    page_size: int,
) -> tuple[list[FileDropOut], int]:
    """查询当前用户的收件箱文件"""
    now = _now()
    config = _config(db)
    _mark_file_drops_expired(db, user_id, now)
    _expire_pairings(db, user_id, now)
    _cleanup_inactive_pairings(db, user_id, now, int(config["retention_days"]))
    db.commit()

    if pairing_id is not None:
        pairing = _owned_pairing(db, user_id, pairing_id)
    else:
        pairing = db.scalar(
            select(FileDropPairing)
            .where(
                FileDropPairing.user_id == user_id,
                FileDropPairing.status.in_((PAIRING_PENDING, PAIRING_PAIRED)),
            )
            .order_by(FileDropPairing.id.desc())
            .limit(1)
        )
    if pairing is None:
        return [], 0

    query = select(FileDrop).where(
        FileDrop.user_id == user_id,
        FileDrop.pairing_id == pairing.id,
    )
    if drop_status is not None:
        query = query.where(FileDrop.status == drop_status)
    else:
        query = query.where(FileDrop.status != DROP_DELETED)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(FileDrop.created_at.desc(), FileDrop.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return [_to_file_drop_out(row) for row in rows], total


def _pairing_status_out(
    db: Session, pairing: FileDropPairing | None, now: datetime
) -> PairingStatusOut:
    """把配对会话转换为电脑端状态"""
    if pairing is None:
        return PairingStatusOut(
            pairing_id=None,
            status=None,
            created_at=None,
            expires_at=None,
            paired_at=None,
            can_upload=False,
            pending_count=0,
            devices=[],
        )
    expires_at = pairing.token_expires_at or pairing.expires_at
    pending_count = db.scalar(
        select(func.count(FileDrop.id)).where(
            FileDrop.user_id == pairing.user_id,
            FileDrop.pairing_id == pairing.id,
            FileDrop.status == DROP_PENDING,
            FileDrop.expires_at > now,
        )
    )
    device_rows = db.scalars(
        select(FileDropPairing)
        .where(
            FileDropPairing.user_id == pairing.user_id,
            FileDropPairing.status == PAIRING_PAIRED,
            FileDropPairing.token_expires_at.is_not(None),
            FileDropPairing.token_expires_at > now,
        )
        .order_by(FileDropPairing.paired_at.desc(), FileDropPairing.id.desc())
    ).all()
    latest_device_id = device_rows[0].id if device_rows else None
    devices = [
        PairedDeviceOut(
            pairing_id=row.id,
            paired_at=row.paired_at,
            expires_at=row.token_expires_at,
            is_latest=row.id == latest_device_id,
        )
        for row in device_rows
        if row.token_expires_at is not None
    ]
    return PairingStatusOut(
        pairing_id=pairing.id,
        status=pairing.status,
        created_at=pairing.created_at,
        expires_at=expires_at,
        paired_at=pairing.paired_at,
        can_upload=(
            pairing.status == PAIRING_PAIRED
            and pairing.token_expires_at is not None
            and pairing.token_expires_at > now
        ),
        pending_count=pending_count or 0,
        devices=devices,
    )


def get_pairing_status(
    db: Session,
    user_id: int,
    *,
    pairing_id: int | None = None,
) -> PairingStatusOut:
    """查询指定或最近一次配对会话的状态"""
    now = _now()
    config = _config(db)
    _mark_file_drops_expired(db, user_id, now)
    _expire_pairings(db, user_id, now)
    _cleanup_inactive_pairings(db, user_id, now, int(config["retention_days"]))
    db.commit()
    if pairing_id is not None:
        pairing = _owned_pairing(db, user_id, pairing_id)
    else:
        pairing = db.scalar(
            select(FileDropPairing)
            .where(FileDropPairing.user_id == user_id)
            .order_by(FileDropPairing.id.desc())
            .limit(1)
        )
    return _pairing_status_out(db, pairing, now)


def _owned_file_drop(db: Session, user_id: int, drop_id: int) -> FileDrop:
    """取当前用户拥有的投递记录, 不通过 ID 泄露其他用户的数据"""
    drop = db.scalar(select(FileDrop).where(FileDrop.id == drop_id, FileDrop.user_id == user_id))
    if drop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="投递记录不存在")
    return drop


def consume_file_drop(db: Session, user_id: int, drop_id: int) -> FileDropOut:
    """把未使用的投递记录标记为已使用, 幂等返回当前记录"""
    drop = _owned_file_drop(db, user_id, drop_id)
    now = _now()
    if drop.status == DROP_PENDING and drop.expires_at <= now:
        drop.status = DROP_EXPIRED
        db.commit()
    if drop.status == DROP_CONSUMED:
        return _to_file_drop_out(drop)
    if drop.status != DROP_PENDING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="投递记录已不可使用")
    drop.status = DROP_CONSUMED
    drop.consumed_at = now
    db.commit()
    return _to_file_drop_out(drop)


def delete_file_drop(db: Session, user_id: int, drop_id: int) -> None:
    """从收件箱标记删除投递记录, 保留对应媒体资源"""
    drop = _owned_file_drop(db, user_id, drop_id)
    if drop.status == DROP_DELETED:
        return
    drop.status = DROP_DELETED
    drop.deleted_at = _now()
    db.commit()


def revoke_pairing(db: Session, user_id: int, pairing_id: int) -> PairingStatusOut:
    """撤销指定配对会话并使投递令牌立即失效"""
    pairing = _owned_pairing(db, user_id, pairing_id)
    now = _now()
    if pairing.status != PAIRING_REVOKED:
        pairing.status = PAIRING_REVOKED
        pairing.revoked_at = now
        db.commit()
    return _pairing_status_out(db, pairing, now)
