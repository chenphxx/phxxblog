"""日记模型"""

from datetime import date, datetime

from sqlalchemy import JSON, BigInteger, Date, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class DiaryEntry(Base):
    """日记表(仅管理员可见/可写)"""

    __tablename__ = "diaries"
    __table_args__ = (
        Index(
            "uq_diary_source",
            "user_id",
            "source",
            "source_id",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    content_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    entry_kind: Mapped[str] = mapped_column(String(10), nullable=False, default="day")
    entry_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    statuses: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    weather: Mapped[str | None] = mapped_column(String(20), nullable=True)
    location_address: Mapped[str | None] = mapped_column(String(200), nullable=True)
    location_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[str | None] = mapped_column(String(20), nullable=True)
    source_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    user: Mapped["User"] = relationship("User", lazy="joined")
