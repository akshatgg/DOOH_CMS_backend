import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db_base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Booking(Base):
    """A CMS campaign booking — richer than a legacy Schedule row.

    Supports several schedule_type modes: continuous, hourly, specific_time,
    times_per_day, custom. The campaign window is [start_at, end_at]; an optional
    daily time-of-day window and days-of-week mask further restrict when it plays.
    """

    __tablename__ = "bookings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    screen_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("screens.id", ondelete="CASCADE"), nullable=False
    )
    media_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False
    )
    booked_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("cms_users.id", ondelete="SET NULL"), nullable=True
    )
    schedule_type: Mapped[str] = mapped_column(String(32), nullable=False)

    # Campaign window.
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Optional time-of-day window (minutes 0..1439).
    daily_start_minute: Mapped[int | None] = mapped_column(Integer, nullable=True)
    daily_end_minute: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # CSV of weekdays (Mon=0). Null = every day.
    days_of_week: Mapped[str | None] = mapped_column(String(32), nullable=True)

    target_plays_per_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Images only — how long each play should last.
    min_display_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    status: Mapped[str] = mapped_column(
        String(32), default="active", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
