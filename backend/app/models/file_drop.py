"""File Drop 文件投递模型"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.media import Media


class FileDropPairing(Base):
    """手机配对会话

    配对凭证与手机投递 Token 都只保存 SHA-256 散列, 明文只在创建或兑换响应中返回一次
    """

    __tablename__ = "file_drop_pairings"
    __table_args__ = (
        Index("idx_filedrop_pair_user", "user_id"),
        Index("idx_filedrop_pair_status", "status"),
        Index("idx_filedrop_pair_expires", "expires_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    code_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    paired_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class FileDrop(Base):
    """收件箱中的一次文件投递

    FileDrop 状态与 Media 生命周期相互独立. 删除投递记录或收件箱过期都不会删除媒体
    """

    __tablename__ = "file_drops"
    __table_args__ = (
        UniqueConstraint("media_id", name="uk_filedrop_media"),
        Index("idx_filedrop_user_status", "user_id", "status"),
        Index("idx_filedrop_pairing", "pairing_id"),
        Index("idx_filedrop_status", "status"),
        Index("idx_filedrop_expires", "expires_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    media_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("media.id", ondelete="SET NULL"), nullable=True
    )
    pairing_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("file_drop_pairings.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    media: Mapped[Media | None] = relationship("Media", lazy="joined")
