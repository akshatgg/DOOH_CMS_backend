"""Schedule (booking) endpoints — CMS only."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.service import require_admin
from app.core.database import get_db
from app.schedule import service
from app.schedule.schemas import CreateScheduleRequest, ScheduleResponse

router = APIRouter(prefix="/schedule", tags=["schedule"])


@router.post("", response_model=ScheduleResponse, dependencies=[Depends(require_admin)])
async def create_booking(
    payload: CreateScheduleRequest,
    db: AsyncSession = Depends(get_db),
) -> ScheduleResponse:
    """Book a media slot on a screen and notify the screen over WS to reload."""
    return await service.create_booking(db, payload)
