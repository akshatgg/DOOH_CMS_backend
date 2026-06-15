"""API-key business logic — minting, listing, revocation, verification."""

import logging
import secrets
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api_keys.models import ApiKey
from app.api_keys.schemas import ApiKeyPublic, CreateApiKeyResponse
from app.core.config import settings
from app.core.passwords import hash_password, verify_password

logger = logging.getLogger(__name__)


def to_public(key: ApiKey) -> ApiKeyPublic:
    return ApiKeyPublic(
        id=key.id,
        key_id=key.key_id,
        prefix=key.prefix,
        label=key.label,
        is_active=key.is_active,
        created_at=key.created_at,
        last_used_at=key.last_used_at,
    )


async def create_api_key(
    db: AsyncSession, label: str, created_by: Optional[str]
) -> CreateApiKeyResponse:
    """Mint a new API key. The plaintext secret is returned ONCE here only."""
    key_id = "mak_" + secrets.token_hex(8)  # 16 hex chars
    secret = secrets.token_urlsafe(32)

    key = ApiKey(
        key_id=key_id,
        secret_hash=hash_password(secret),
        prefix=settings.EXT_API_PREFIX,
        label=label,
        is_active=True,
        created_by=created_by,
    )
    db.add(key)
    await db.commit()
    await db.refresh(key)

    return CreateApiKeyResponse(
        id=key.id,
        key_id=key.key_id,
        secret=secret,
        prefix=key.prefix,
        label=key.label,
    )


async def list_api_keys(db: AsyncSession) -> List[ApiKeyPublic]:
    result = await db.execute(select(ApiKey).order_by(ApiKey.created_at.desc()))
    return [to_public(k) for k in result.scalars().all()]


async def revoke_api_key(db: AsyncSession, api_key_id: str) -> ApiKeyPublic:
    key = (
        await db.execute(select(ApiKey).where(ApiKey.id == api_key_id))
    ).scalar_one_or_none()
    if key is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="API key not found"
        )
    key.is_active = False
    await db.commit()
    await db.refresh(key)
    return to_public(key)


async def verify_api_key(
    db: AsyncSession, key_id: str, secret: str
) -> Optional[ApiKey]:
    """Look up an active key by key_id, verify its secret, bump last_used_at."""
    if not key_id or not secret:
        return None
    key = (
        await db.execute(
            select(ApiKey).where(ApiKey.key_id == key_id, ApiKey.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if key is None:
        return None
    if not verify_password(secret, key.secret_hash):
        return None
    key.last_used_at = datetime.now(timezone.utc)
    await db.commit()
    return key
