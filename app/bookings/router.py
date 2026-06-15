"""CMS booking endpoints (CMS JWT).

- Create / pause-cancel: admin or superadmin.
- List / detail: all roles (incl. view-only 'user').
"""

import logging

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.bookings import service
from app.bookings.schemas import (
    BookingDetailResponse,
    BookingListResponse,
    BookingResponse,
    CreateBookingRequest,
    UpdateBookingRequest,
)
from app.cms_users.deps import get_current_cms_user, require_admin_or_super
from app.cms_users.models import CmsUser
from app.core.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/cms/bookings", tags=["cms-bookings"])


@router.post("", response_model=BookingResponse)
async def create_booking(
    payload: CreateBookingRequest,
    actor: CmsUser = Depends(require_admin_or_super),
    db: AsyncSession = Depends(get_db),
) -> BookingResponse:
    return await service.create_booking(db, payload, booked_by=actor.id)


@router.get("", response_model=BookingListResponse)
async def list_bookings(
    _: CmsUser = Depends(get_current_cms_user),
    db: AsyncSession = Depends(get_db),
) -> BookingListResponse:
    return BookingListResponse(bookings=await service.list_bookings(db))


@router.get("/{booking_id}", response_model=BookingDetailResponse)
async def booking_detail(
    booking_id: str,
    _: CmsUser = Depends(get_current_cms_user),
    db: AsyncSession = Depends(get_db),
) -> BookingDetailResponse:
    return await service.get_booking_detail(db, booking_id)


@router.patch("/{booking_id}", response_model=BookingResponse)
async def update_booking(
    booking_id: str,
    payload: UpdateBookingRequest,
    _: CmsUser = Depends(require_admin_or_super),
    db: AsyncSession = Depends(get_db),
) -> BookingResponse:
    return await service.update_booking_status(db, booking_id, payload.status)
