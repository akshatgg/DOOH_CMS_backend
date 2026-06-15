"""Playback business logic — heartbeats and proof-of-play ingest."""

import logging
from datetime import datetime, timezone

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.playback.models import Heartbeat, ProofOfPlay
from app.playback.schemas import HeartbeatRequest, ProofRequest
from app.screens.models import Screen
from app.screens.service import compute_status

logger = logging.getLogger(__name__)


async def record_heartbeat(
    db: AsyncSession, screen_id: str, payload: HeartbeatRequest
) -> None:
    """
    Insert a heartbeat row and update the screen's last_seen_at / now_playing /
    status. Run as a single transaction.
    """
    now = datetime.now(timezone.utc)

    hb = Heartbeat(
        screen_id=screen_id,
        cpu_percent=payload.cpu_percent,
        storage_free_mb=payload.storage_free_mb,
        uptime_seconds=payload.uptime_seconds,
        now_playing_media_id=payload.now_playing_media_id,
    )
    db.add(hb)

    await db.execute(
        update(Screen)
        .where(Screen.id == screen_id)
        .values(
            last_seen_at=now,
            now_playing_media_id=payload.now_playing_media_id,
            status=compute_status(now),  # "online"
        )
    )
    await db.commit()


async def record_proof(
    db: AsyncSession, screen_id: str, payload: ProofRequest
) -> int:
    """Bulk-insert proof-of-play rows. Returns the count accepted."""
    if not payload.plays:
        return 0

    rows = [
        ProofOfPlay(
            screen_id=screen_id,
            media_id=p.media_id,
            played_at=p.played_at,
            duration_seconds=p.duration_seconds,
            play_count=p.play_count,
        )
        for p in payload.plays
    ]
    db.add_all(rows)
    await db.commit()
    return len(rows)
