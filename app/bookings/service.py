"""Booking business logic — create, list, detail/report, status updates."""

import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bookings.models import Booking
from app.bookings.schemas import (
    BookingDetailResponse,
    BookingListItem,
    BookingResponse,
    CreateBookingRequest,
    normalize_booking_fields,
)
from app.content.models import MediaAsset
from app.playback.models import ProofOfPlay
from app.realtime.manager import manager
from app.screens.models import Screen

logger = logging.getLogger(__name__)


def to_response(booking: Booking, pushed: Optional[bool] = None) -> BookingResponse:
    return BookingResponse(
        id=booking.id,
        name=booking.name,
        screen_id=booking.screen_id,
        media_id=booking.media_id,
        booked_by=booking.booked_by,
        schedule_type=booking.schedule_type,
        start_at=booking.start_at,
        end_at=booking.end_at,
        daily_start_minute=booking.daily_start_minute,
        daily_end_minute=booking.daily_end_minute,
        days_of_week=booking.days_of_week,
        target_plays_per_day=booking.target_plays_per_day,
        min_display_seconds=booking.min_display_seconds,
        status=booking.status,
        created_at=booking.created_at,
        pushed=pushed,
    )


async def create_booking(
    db: AsyncSession,
    payload: CreateBookingRequest,
    booked_by: Optional[str],
) -> BookingResponse:
    """Validate FKs, normalize friendly inputs, persist, then push reload over WS."""
    fields = normalize_booking_fields(payload)

    screen = (
        await db.execute(select(Screen).where(Screen.id == payload.screen_id))
    ).scalar_one_or_none()
    if screen is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Screen not found"
        )

    media = (
        await db.execute(select(MediaAsset).where(MediaAsset.id == payload.media_id))
    ).scalar_one_or_none()
    if media is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found"
        )

    booking = Booking(
        name=payload.name,
        screen_id=payload.screen_id,
        media_id=payload.media_id,
        booked_by=booked_by,
        status="active",
        **fields,
    )
    db.add(booking)
    await db.commit()
    await db.refresh(booking)

    pushed = await manager.push_to_screen(
        payload.screen_id, {"type": "reload_schedule"}
    )
    return to_response(booking, pushed=pushed)


async def list_bookings(db: AsyncSession) -> List[BookingListItem]:
    """All bookings joined to screen + media names."""
    stmt = (
        select(Booking, Screen, MediaAsset)
        .join(Screen, Screen.id == Booking.screen_id)
        .join(MediaAsset, MediaAsset.id == Booking.media_id)
        .order_by(Booking.created_at.desc())
    )
    result = await db.execute(stmt)
    items: List[BookingListItem] = []
    for booking, screen, media in result.all():
        items.append(
            BookingListItem(
                id=booking.id,
                name=booking.name,
                screen_id=booking.screen_id,
                screen_name=screen.name,
                media_id=booking.media_id,
                media_url=media.file_url,
                media_type=media.type,
                schedule_type=booking.schedule_type,
                start_at=booking.start_at,
                end_at=booking.end_at,
                status=booking.status,
                target_plays_per_day=booking.target_plays_per_day,
                created_at=booking.created_at,
            )
        )
    return items


async def get_booking(db: AsyncSession, booking_id: str) -> Booking:
    booking = (
        await db.execute(select(Booking).where(Booking.id == booking_id))
    ).scalar_one_or_none()
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found"
        )
    return booking


async def get_booking_detail(
    db: AsyncSession, booking_id: str
) -> BookingDetailResponse:
    """Booking detail plus a simple report — actual plays today vs target."""
    booking = await get_booking(db, booking_id)

    now = datetime.now(timezone.utc)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)

    plays_today = (
        await db.execute(
            select(func.coalesce(func.sum(ProofOfPlay.play_count), 0)).where(
                ProofOfPlay.screen_id == booking.screen_id,
                ProofOfPlay.media_id == booking.media_id,
                ProofOfPlay.played_at >= day_start,
                ProofOfPlay.played_at < day_end,
            )
        )
    ).scalar_one()

    return BookingDetailResponse(
        booking=to_response(booking),
        plays_today=int(plays_today or 0),
        target_plays_per_day=booking.target_plays_per_day,
    )


async def update_booking_status(
    db: AsyncSession, booking_id: str, new_status: str
) -> BookingResponse:
    booking = await get_booking(db, booking_id)
    booking.status = new_status
    await db.commit()
    await db.refresh(booking)
    # Tell the screen to re-fetch (a paused/cancelled booking should drop out).
    await manager.push_to_screen(booking.screen_id, {"type": "reload_schedule"})
    return to_response(booking)
