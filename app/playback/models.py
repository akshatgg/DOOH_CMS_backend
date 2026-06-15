import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db_base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Heartbeat(Base):
    __tablename__ = "heartbeats"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    screen_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("screens.id", ondelete="CASCADE"), nullable=False
    )
    ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    cpu_percent: Mapped[float] = mapped_column(Float, nullable=False)
    storage_free_mb: Mapped[int] = mapped_column(Integer, nullable=False)
    uptime_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    now_playing_media_id: Mapped[str | None] = mapped_column(String(36), nullable=True)


class ProofOfPlay(Base):
    __tablename__ = "proof_of_play"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    screen_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("screens.id", ondelete="CASCADE"), nullable=False
    )
    media_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False
    )
    played_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    play_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
