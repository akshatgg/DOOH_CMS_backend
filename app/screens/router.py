"""Screen endpoints — registration, identity, schedule, CMS listing/proof."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.service import get_current_screen, require_admin
from app.core.config import settings
from app.core.database import get_db
from app.screens import service
from app.screens.models import Screen
from app.screens.schemas import (
    ProofOfPlayListResponse,
    RegisterRequest,
    RegisterResponse,
    ScheduleResponse,
    ScreenListResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/screens", tags=["screens"])


@router.post("/register", response_model=RegisterResponse)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> RegisterResponse:
    """Register a device. Idempotent on device_uid. 403 on bad provisioning key."""
    if payload.provisioning_key != settings.PROVISIONING_KEY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid provisioning key",
        )
    return await service.register_screen(db, payload.device_uid, payload.device_info)


@router.get("/me/schedule", response_model=ScheduleResponse)
async def my_schedule(
    screen: Screen = Depends(get_current_screen),
    db: AsyncSession = Depends(get_db),
) -> ScheduleResponse:
    """Schedule for the calling (authenticated) screen."""
    items = await service.get_schedule_items(db, screen.id)
    return ScheduleResponse(generated_at=datetime.now(timezone.utc), items=items)


# ── CMS / admin (X-Admin-Key) ───────────────────────────────────────────────


@router.get("", response_model=ScreenListResponse, dependencies=[Depends(require_admin)])
async def list_all_screens(db: AsyncSession = Depends(get_db)) -> ScreenListResponse:
    """List all screens with computed online/offline status."""
    return ScreenListResponse(screens=await service.list_screens(db))


@router.get(
    "/{screen_id}/proof-of-play",
    response_model=ProofOfPlayListResponse,
    dependencies=[Depends(require_admin)],
)
async def screen_proof_of_play(
    screen_id: str, db: AsyncSession = Depends(get_db)
) -> ProofOfPlayListResponse:
    """Proof-of-play rows reported by a screen."""
    result = await db.execute(select(Screen).where(Screen.id == screen_id))
    if result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Screen not found")
    plays = await service.get_proof_of_play(db, screen_id)
    return ProofOfPlayListResponse(screen_id=screen_id, plays=plays)
