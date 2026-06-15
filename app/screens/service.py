"""Screen domain business logic — registration, status, schedule."""

import logging
from datetime import datetime, timedelta, timezone
from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bookings.models import Booking
from app.content.models import MediaAsset
from app.core.config import settings
from app.core.security import create_screen_token
from app.playback.models import ProofOfPlay
from app.schedule.models import Schedule
from app.screens.models import Screen
from app.screens.schemas import (
    ProofOfPlayRow,
    RegisterResponse,
    ScheduleItem,
    ScreenSummary,
)

logger = logging.getLogger(__name__)


def _default_name(device_info: dict) -> str:
    """Derive a human-ish default name from whatever the device reported."""
    parts = [p for p in (device_info.get("manufacturer"), device_info.get("model")) if p]
    return " ".join(parts) if parts else "Mark AI Screen"


def compute_status(last_seen_at: datetime | None) -> str:
    """A screen is online if its last heartbeat is within the threshold."""
    if last_seen_at is None:
        return "offline"
    threshold = datetime.now(timezone.utc) - timedelta(
        seconds=settings.ONLINE_THRESHOLD_SECONDS
    )
    # last_seen_at may be naive if a driver dropped tzinfo; normalise.
    if last_seen_at.tzinfo is None:
        last_seen_at = last_seen_at.replace(tzinfo=timezone.utc)
    return "online" if last_seen_at >= threshold else "offline"


async def register_screen(
    db: AsyncSession, device_uid: str, device_info: dict
) -> RegisterResponse:
    """
    Register (or re-register) a device. Idempotent on device_uid: the same
    device always maps to the same screen row, but every call mints a fresh
    auth token. The entire device_info payload is stored verbatim; a few known
    keys are also lifted into typed columns for the dashboard.
    """
    result = await db.execute(select(Screen).where(Screen.device_uid == device_uid))
    screen = result.scalar_one_or_none()

    if screen is None:
        screen = Screen(
            device_uid=device_uid,
            name=_default_name(device_info),
            device_info=device_info,
            resolution=device_info.get("resolution"),
            model=device_info.get("model"),
            manufacturer=device_info.get("manufacturer"),
            android_version=device_info.get("android_version"),
            status="offline",
        )
        db.add(screen)
    else:
        # Refresh the full device profile + typed extracts on re-registration.
        screen.device_info = device_info
        screen.resolution = device_info.get("resolution")
        screen.model = device_info.get("model")
        screen.manufacturer = device_info.get("manufacturer")
        screen.android_version = device_info.get("android_version")

    await db.commit()
    await db.refresh(screen)

    token = create_screen_token(screen.id)
    return RegisterResponse(screen_id=screen.id, name=screen.name, auth_token=token)


def to_summary(screen: Screen) -> ScreenSummary:
    return ScreenSummary(
        screen_id=screen.id,
        name=screen.name,
        location=screen.location,
        status=compute_status(screen.last_seen_at),
        last_seen_at=screen.last_seen_at,
        now_playing_media_id=screen.now_playing_media_id,
        resolution=screen.resolution,
        model=screen.model,
        manufacturer=screen.manufacturer,
        android_version=screen.android_version,
        device_info=screen.device_info,
        registered_at=screen.registered_at,
    )


async def list_screens(db: AsyncSession) -> List[ScreenSummary]:
    result = await db.execute(select(Screen).order_by(Screen.created_at.desc()))
    return [to_summary(s) for s in result.scalars().all()]


def _ensure_aware(dt: datetime) -> datetime:
    """Normalise to tz-aware UTC (some DB drivers drop tzinfo)."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _booking_active_now(booking: Booking, now: datetime) -> bool:
    """A booking plays right now if its window, weekday and daily-time all match."""
    if booking.status != "active":
        return False
    start_at = _ensure_aware(booking.start_at)
    end_at = _ensure_aware(booking.end_at)
    if not (start_at <= now <= end_at):
        return False

    if booking.days_of_week:
        allowed = {int(d) for d in booking.days_of_week.split(",") if d != ""}
        if now.weekday() not in allowed:
            return False

    if booking.daily_start_minute is not None and booking.daily_end_minute is not None:
        minute_of_day = now.hour * 60 + now.minute
        ds, de = booking.daily_start_minute, booking.daily_end_minute
        if ds <= de:
            if not (ds <= minute_of_day <= de):
                return False
        else:
            # Window wraps past midnight.
            if not (minute_of_day >= ds or minute_of_day <= de):
                return False
    return True


def _booking_duration_seconds(booking: Booking, media: MediaAsset) -> int:
    """Images use min_display_seconds (or the configured default); videos use
    their full length (min_display ignored)."""
    if media.type == "image":
        return booking.min_display_seconds or settings.DEFAULT_IMAGE_DURATION_SECONDS
    return media.duration_seconds


async def get_schedule_items(db: AsyncSession, screen_id: str) -> List[ScheduleItem]:
    """Current + upcoming schedule for a screen.

    Composed from BOTH legacy Schedule rows AND active CMS Bookings. The
    returned ScheduleItem shape is unchanged — the player just loops the list,
    so multiple active bookings naturally round-robin with no player change.
    """
    now = datetime.now(timezone.utc)
    items: List[ScheduleItem] = []

    # Legacy schedules — unchanged behaviour (use the media's own duration).
    sched_stmt = (
        select(Schedule, MediaAsset)
        .join(MediaAsset, MediaAsset.id == Schedule.media_id)
        .where(
            Schedule.screen_id == screen_id,
            Schedule.status == "booked",
            Schedule.end_at >= now,
        )
        .order_by(Schedule.start_at.asc())
    )
    for sched, media in (await db.execute(sched_stmt)).all():
        items.append(
            ScheduleItem(
                schedule_id=sched.id,
                media_id=media.id,
                media_url=media.file_url,
                media_type=media.type,
                duration_seconds=media.duration_seconds,
                start_at=sched.start_at,
                end_at=sched.end_at,
            )
        )

    # Active CMS bookings — computed duration; filtered to "active now".
    booking_stmt = (
        select(Booking, MediaAsset)
        .join(MediaAsset, MediaAsset.id == Booking.media_id)
        .where(
            Booking.screen_id == screen_id,
            Booking.status == "active",
            Booking.end_at >= now,
        )
        .order_by(Booking.start_at.asc())
    )
    for booking, media in (await db.execute(booking_stmt)).all():
        if not _booking_active_now(booking, now):
            continue
        items.append(
            ScheduleItem(
                schedule_id=booking.id,
                media_id=media.id,
                media_url=media.file_url,
                media_type=media.type,
                duration_seconds=_booking_duration_seconds(booking, media),
                start_at=_ensure_aware(booking.start_at),
                end_at=_ensure_aware(booking.end_at),
            )
        )

    return items


async def get_proof_of_play(db: AsyncSession, screen_id: str) -> List[ProofOfPlayRow]:
    stmt = (
        select(ProofOfPlay)
        .where(ProofOfPlay.screen_id == screen_id)
        .order_by(ProofOfPlay.played_at.desc())
    )
    result = await db.execute(stmt)
    return [
        ProofOfPlayRow(
            id=row.id,
            media_id=row.media_id,
            played_at=row.played_at,
            duration_seconds=row.duration_seconds,
            play_count=row.play_count,
            created_at=row.created_at,
        )
        for row in result.scalars().all()
    ]
