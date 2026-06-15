"""CMS dashboard stats endpoint (CMS JWT, all roles)."""

import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bookings.models import Booking
from app.cms_users.deps import get_current_cms_user
from app.cms_users.models import CmsUser
from app.core.config import settings
from app.core.database import get_db
from app.playback.models import ProofOfPlay
from app.screens.models import Screen

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/cms/dashboard", tags=["cms-dashboard"])


class DashboardStats(BaseModel):
    screens_total: int
    screens_online: int
    bookings_active: int
    plays_today: int


@router.get("/stats", response_model=DashboardStats)
async def dashboard_stats(
    _: CmsUser = Depends(get_current_cms_user),
    db: AsyncSession = Depends(get_db),
) -> DashboardStats:
    now = datetime.now(timezone.utc)
    online_threshold = now - timedelta(seconds=settings.ONLINE_THRESHOLD_SECONDS)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    screens_total = (
        await db.execute(select(func.count()).select_from(Screen))
    ).scalar_one()
    screens_online = (
        await db.execute(
            select(func.count())
            .select_from(Screen)
            .where(Screen.last_seen_at.is_not(None), Screen.last_seen_at >= online_threshold)
        )
    ).scalar_one()
    bookings_active = (
        await db.execute(
            select(func.count()).select_from(Booking).where(Booking.status == "active")
        )
    ).scalar_one()
    plays_today = (
        await db.execute(
            select(func.coalesce(func.sum(ProofOfPlay.play_count), 0)).where(
                ProofOfPlay.played_at >= day_start
            )
        )
    ).scalar_one()

    return DashboardStats(
        screens_total=int(screens_total or 0),
        screens_online=int(screens_online or 0),
        bookings_active=int(bookings_active or 0),
        plays_today=int(plays_today or 0),
    )
