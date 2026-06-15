from datetime import datetime, timedelta, timezone
from typing import List, Literal, Optional

from fastapi import HTTPException, status
from pydantic import BaseModel, Field

SCHEDULE_TYPES = ("continuous", "hourly", "specific_time", "times_per_day", "custom")


class CreateBookingRequest(BaseModel):
    """Booking payload accepting friendly inputs.

    Either provide an explicit ``end_at``, or a ``duration_days`` from
    ``start_at``. The daily window may be given as ``daily_start`` / ``daily_end``
    "HH:MM" strings (or the raw minute fields). ``days_of_week`` is a list of
    weekday ints (Mon=0).
    """

    name: str
    screen_id: str
    media_id: str
    schedule_type: Literal[
        "continuous", "hourly", "specific_time", "times_per_day", "custom"
    ] = "continuous"

    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    duration_days: Optional[int] = Field(default=None, ge=1)

    # Daily time-of-day window — friendly "HH:MM" form or raw minutes.
    daily_start: Optional[str] = None  # "HH:MM"
    daily_end: Optional[str] = None  # "HH:MM"
    daily_start_minute: Optional[int] = Field(default=None, ge=0, le=1439)
    daily_end_minute: Optional[int] = Field(default=None, ge=0, le=1439)

    days_of_week: Optional[List[int]] = None  # [0..6], Mon=0; None = every day

    target_plays_per_day: Optional[int] = Field(default=None, ge=1)
    min_display_seconds: Optional[int] = Field(default=None, ge=1)


def _parse_hhmm(value: str) -> int:
    try:
        hh, mm = value.split(":")
        minutes = int(hh) * 60 + int(mm)
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid time '{value}', expected HH:MM",
        )
    if not (0 <= minutes <= 1439):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Time '{value}' out of range",
        )
    return minutes


def normalize_booking_fields(payload: CreateBookingRequest) -> dict:
    """Resolve friendly inputs into the concrete columns of Booking.

    Validates per schedule_type and returns a dict of model field values
    (excluding screen_id/media_id/name which the caller passes through).
    """
    if payload.schedule_type not in SCHEDULE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid schedule_type; must be one of {SCHEDULE_TYPES}",
        )

    start_at = payload.start_at or datetime.now(timezone.utc)
    if start_at.tzinfo is None:
        start_at = start_at.replace(tzinfo=timezone.utc)

    end_at = payload.end_at
    if end_at is None and payload.duration_days is not None:
        end_at = start_at + timedelta(days=payload.duration_days)
    if end_at is None:
        # Default open-ended-ish window: a year out.
        end_at = start_at + timedelta(days=365)
    if end_at.tzinfo is None:
        end_at = end_at.replace(tzinfo=timezone.utc)

    if end_at <= start_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_at must be after start_at",
        )

    daily_start_minute = payload.daily_start_minute
    daily_end_minute = payload.daily_end_minute
    if payload.daily_start is not None:
        daily_start_minute = _parse_hhmm(payload.daily_start)
    if payload.daily_end is not None:
        daily_end_minute = _parse_hhmm(payload.daily_end)

    if (daily_start_minute is None) != (daily_end_minute is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="daily window requires both start and end (or neither)",
        )

    days_csv: Optional[str] = None
    if payload.days_of_week is not None:
        if not payload.days_of_week:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="days_of_week, if provided, must be non-empty",
            )
        for d in payload.days_of_week:
            if not (0 <= d <= 6):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="days_of_week values must be 0..6 (Mon=0)",
                )
        days_csv = ",".join(str(d) for d in sorted(set(payload.days_of_week)))

    # Per-type validation.
    if payload.schedule_type == "specific_time" and daily_start_minute is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="specific_time requires a daily window (daily_start/daily_end)",
        )
    if payload.schedule_type == "times_per_day" and payload.target_plays_per_day is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="times_per_day requires target_plays_per_day",
        )

    return {
        "schedule_type": payload.schedule_type,
        "start_at": start_at,
        "end_at": end_at,
        "daily_start_minute": daily_start_minute,
        "daily_end_minute": daily_end_minute,
        "days_of_week": days_csv,
        "target_plays_per_day": payload.target_plays_per_day,
        "min_display_seconds": payload.min_display_seconds,
    }


class BookingResponse(BaseModel):
    id: str
    name: str
    screen_id: str
    media_id: str
    booked_by: Optional[str] = None
    schedule_type: str
    start_at: datetime
    end_at: datetime
    daily_start_minute: Optional[int] = None
    daily_end_minute: Optional[int] = None
    days_of_week: Optional[str] = None
    target_plays_per_day: Optional[int] = None
    min_display_seconds: Optional[int] = None
    status: str
    created_at: datetime
    pushed: Optional[bool] = None


class BookingListItem(BaseModel):
    id: str
    name: str
    screen_id: str
    screen_name: Optional[str] = None
    media_id: str
    media_url: Optional[str] = None
    media_type: Optional[str] = None
    schedule_type: str
    start_at: datetime
    end_at: datetime
    status: str
    target_plays_per_day: Optional[int] = None
    created_at: datetime


class BookingListResponse(BaseModel):
    bookings: List[BookingListItem] = Field(default_factory=list)


class BookingDetailResponse(BaseModel):
    booking: BookingResponse
    plays_today: int
    target_plays_per_day: Optional[int] = None


class UpdateBookingRequest(BaseModel):
    status: Literal["active", "paused", "completed", "cancelled"]
