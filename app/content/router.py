"""Content (media asset) endpoints — CMS only."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.service import require_admin
from app.content import service
from app.content.schemas import CreateMediaRequest, MediaAssetResponse
from app.core.database import get_db

router = APIRouter(prefix="/content", tags=["content"])


@router.post("", response_model=MediaAssetResponse, dependencies=[Depends(require_admin)])
async def create_media(
    payload: CreateMediaRequest,
    db: AsyncSession = Depends(get_db),
) -> MediaAssetResponse:
    """Register a media asset (video/image) the CMS can schedule."""
    return await service.create_media(db, payload)
