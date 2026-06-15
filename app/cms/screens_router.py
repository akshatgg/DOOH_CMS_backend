"""CMS screen + reporting endpoints (CMS JWT, all roles)."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cms_users.deps import get_current_cms_user
from app.cms_users.models import CmsUser
from app.core.database import get_db
from app.screens import service
from app.screens.models import Screen
from app.screens.schemas import ProofOfPlayListResponse, ScreenListResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/cms/screens", tags=["cms-screens"])


@router.get("", response_model=ScreenListResponse)
async def list_screens(
    _: CmsUser = Depends(get_current_cms_user),
    db: AsyncSession = Depends(get_db),
) -> ScreenListResponse:
    """List all screens (full device_info included) with computed status."""
    return ScreenListResponse(screens=await service.list_screens(db))


@router.get("/{screen_id}/proof-of-play", response_model=ProofOfPlayListResponse)
async def proof_of_play(
    screen_id: str,
    _: CmsUser = Depends(get_current_cms_user),
    db: AsyncSession = Depends(get_db),
) -> ProofOfPlayListResponse:
    exists = (
        await db.execute(select(Screen).where(Screen.id == screen_id))
    ).scalar_one_or_none()
    if exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Screen not found"
        )
    plays = await service.get_proof_of_play(db, screen_id)
    return ProofOfPlayListResponse(screen_id=screen_id, plays=plays)
