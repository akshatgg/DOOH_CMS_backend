"""Cloudinary integration — upload media files and create MediaAsset rows.

Files uploaded from the CMS go straight to Cloudinary; we store the returned
secure_url as the MediaAsset.file_url, which is what the player downloads/plays.
"""

import logging
from typing import Optional

import cloudinary
import cloudinary.uploader
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.models import MediaAsset
from app.content.schemas import MediaAssetResponse
from app.content.service import to_response
from app.core.config import settings

logger = logging.getLogger(__name__)

_configured = False


def _ensure_configured() -> None:
    """Configure the Cloudinary SDK once from settings."""
    global _configured
    if not settings.cloudinary_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Cloudinary is not configured. Set CLOUDINARY_CLOUD_NAME, "
                "CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET in the backend .env."
            ),
        )
    if not _configured:
        cloudinary.config(
            cloud_name=settings.CLOUDINARY_CLOUD_NAME,
            api_key=settings.CLOUDINARY_API_KEY,
            api_secret=settings.CLOUDINARY_API_SECRET,
            secure=True,
        )
        _configured = True


async def upload_media(
    db: AsyncSession,
    file_bytes: bytes,
    filename: str,
    duration_seconds: Optional[int] = None,
) -> MediaAssetResponse:
    """Upload a file to Cloudinary (auto-detecting image vs video) and persist it.

    - The media `type` is derived from Cloudinary's resource_type.
    - For videos, duration_seconds defaults to the actual clip length Cloudinary
      reports; for images it falls back to the provided value or the configured
      default image duration.
    """
    _ensure_configured()

    try:
        result = cloudinary.uploader.upload(
            file_bytes,
            resource_type="auto",
            folder="markai/media",
            use_filename=True,
            unique_filename=True,
        )
    except Exception as exc:  # cloudinary raises various error types
        logger.exception("Cloudinary upload failed for %s", filename)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Cloudinary upload failed: {exc}",
        ) from exc

    resource_type = result.get("resource_type")  # 'image' | 'video' | 'raw'
    media_type = "video" if resource_type == "video" else "image"

    if media_type == "video":
        # Cloudinary returns float seconds for videos.
        raw = result.get("duration")
        duration = int(round(raw)) if raw else (duration_seconds or 0)
        if duration <= 0:
            duration = duration_seconds or 0
    else:
        duration = duration_seconds or settings.DEFAULT_IMAGE_DURATION_SECONDS

    asset = MediaAsset(
        type=media_type,
        file_url=result["secure_url"],
        duration_seconds=duration,
        checksum=result.get("etag"),
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    logger.info(
        "Uploaded %s media to Cloudinary: %s (%ss)", media_type, asset.file_url, duration
    )
    return to_response(asset)
