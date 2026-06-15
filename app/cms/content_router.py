"""CMS content endpoints (CMS JWT) — wrap the existing content service."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cms_users.deps import get_current_cms_user, require_admin_or_super
from app.cms_users.models import CmsUser
from app.content import cloudinary_service, service
from app.content.models import MediaAsset
from app.content.schemas import CreateMediaRequest, MediaAssetResponse
from app.core.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/cms/content", tags=["cms-content"])


@router.post("", response_model=MediaAssetResponse)
async def create_content(
    payload: CreateMediaRequest,
    _: CmsUser = Depends(require_admin_or_super),
    db: AsyncSession = Depends(get_db),
) -> MediaAssetResponse:
    return await service.create_media(db, payload)


@router.post("/upload", response_model=MediaAssetResponse)
async def upload_content(
    file: UploadFile = File(...),
    duration_seconds: Optional[int] = Form(default=None),
    _: CmsUser = Depends(require_admin_or_super),
    db: AsyncSession = Depends(get_db),
) -> MediaAssetResponse:
    """Upload an image/video file directly to Cloudinary and create a MediaAsset.

    Type is auto-detected (image vs video). `duration_seconds` is optional —
    images fall back to the configured default, videos to the real clip length.
    """
    data = await file.read()
    return await cloudinary_service.upload_media(
        db, data, file.filename or "upload", duration_seconds
    )


@router.get("")
async def list_content(
    _: CmsUser = Depends(get_current_cms_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(MediaAsset).order_by(MediaAsset.created_at.desc()))
    return {"content": [service.to_response(a) for a in result.scalars().all()]}
