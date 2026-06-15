"""Schedule (booking) business logic."""

import logging

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.models import MediaAsset
from app.realtime.manager import manager
from app.schedule.models import Schedule
from app.schedule.schemas import CreateScheduleRequest, ScheduleResponse
from app.screens.models import Screen

logger = logging.getLogger(__name__)


async def create_booking(
    db: AsyncSession, payload: CreateScheduleRequest
) -> ScheduleResponse:
    """
    Book a media slot on a screen, then push a reload_schedule over WS to that
    screen if it's connected so it re-fetches immediately.
    """
    if payload.end_at <= payload.start_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_at must be after start_at",
        )

    # Validate FK targets exist for clean 404s instead of an opaque DB error.
    screen = (
        await db.execute(select(Screen).where(Screen.id == payload.screen_id))
    ).scalar_one_or_none()
    if screen is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Screen not found")

    media = (
        await db.execute(select(MediaAsset).where(MediaAsset.id == payload.media_id))
    ).scalar_one_or_none()
    if media is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found")

    booking = Schedule(
        screen_id=payload.screen_id,
        media_id=payload.media_id,
        start_at=payload.start_at,
        end_at=payload.end_at,
        day_part=payload.day_part,
        status="booked",
    )
    db.add(booking)
    await db.commit()
    await db.refresh(booking)

    pushed = await manager.push_to_screen(
        payload.screen_id, {"type": "reload_schedule"}
    )

    return ScheduleResponse(
        id=booking.id,
        screen_id=booking.screen_id,
        media_id=booking.media_id,
        start_at=booking.start_at,
        end_at=booking.end_at,
        day_part=booking.day_part,
        status=booking.status,
        created_at=booking.created_at,
        pushed=pushed,
    )
