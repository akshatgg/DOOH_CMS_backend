"""Dependencies for the externally-exposed (API-key authed) router."""

import logging

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api_keys import service
from app.api_keys.models import ApiKey
from app.core.database import get_db

logger = logging.getLogger(__name__)


async def require_api_key(
    x_api_key_id: str = Header(default=""),
    x_api_secret: str = Header(default=""),
    db: AsyncSession = Depends(get_db),
) -> ApiKey:
    """Authenticate via X-Api-Key-Id + X-Api-Secret headers.

    401 if missing, unknown, inactive, or the secret doesn't match.
    """
    key = await service.verify_api_key(db, x_api_key_id, x_api_secret)
    if key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key credentials",
        )
    return key
