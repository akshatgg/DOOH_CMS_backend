"""Media asset business logic."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.content.models import MediaAsset
from app.content.schemas import CreateMediaRequest, MediaAssetResponse


def to_response(asset: MediaAsset) -> MediaAssetResponse:
    return MediaAssetResponse(
        id=asset.id,
        type=asset.type,
        file_url=asset.file_url,
        duration_seconds=asset.duration_seconds,
        checksum=asset.checksum,
        created_at=asset.created_at,
    )


async def create_media(db: AsyncSession, payload: CreateMediaRequest) -> MediaAssetResponse:
    asset = MediaAsset(
        type=payload.type,
        file_url=payload.file_url,
        duration_seconds=payload.duration_seconds,
        checksum=payload.checksum,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return to_response(asset)
