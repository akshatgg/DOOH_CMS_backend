"""Externally-exposed API (API-key auth) — mounted at settings.EXT_API_PREFIX.

Anyone can call these given the correct prefix + X-Api-Key-Id + X-Api-Secret.
"""

import logging
from typing import List

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api_keys.deps import require_api_key
from app.api_keys.models import ApiKey
from app.bookings import service as booking_service
from app.bookings.schemas import (
    BookingDetailResponse,
    BookingResponse,
    CreateBookingRequest,
)
from app.core.database import get_db
from app.screens import service as screen_service

logger = logging.getLogger(__name__)

# tags only; the prefix is applied at include-time in main.py.
router = APIRouter(prefix="/ext", tags=["external-api"])


class ExtScreen(BaseModel):
    id: str
    name: str
    location: str | None = None
    status: str


class ExtScreenListResponse(BaseModel):
    screens: List[ExtScreen]


@router.get("/screens", response_model=ExtScreenListResponse)
async def ext_list_screens(
    _: ApiKey = Depends(require_api_key),
    db: AsyncSession = Depends(get_db),
) -> ExtScreenListResponse:
    summaries = await screen_service.list_screens(db)
    return ExtScreenListResponse(
        screens=[
            ExtScreen(
                id=s.screen_id, name=s.name, location=s.location, status=s.status
            )
            for s in summaries
        ]
    )


@router.post("/bookings", response_model=BookingResponse)
async def ext_create_booking(
    payload: CreateBookingRequest,
    _: ApiKey = Depends(require_api_key),
    db: AsyncSession = Depends(get_db),
) -> BookingResponse:
    return await booking_service.create_booking(db, payload, booked_by=None)


@router.get("/bookings/{booking_id}", response_model=BookingDetailResponse)
async def ext_get_booking(
    booking_id: str,
    _: ApiKey = Depends(require_api_key),
    db: AsyncSession = Depends(get_db),
) -> BookingDetailResponse:
    return await booking_service.get_booking_detail(db, booking_id)
