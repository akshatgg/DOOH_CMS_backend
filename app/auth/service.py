"""Auth dependencies for screen JWT and CMS admin key."""

import logging

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_screen_token
from app.screens.models import Screen

logger = logging.getLogger(__name__)


async def get_current_screen(
    authorization: str = Header(default=""),
    db: AsyncSession = Depends(get_db),
) -> Screen:
    """
    Resolve the authenticated screen from the Bearer JWT.

    Raises 401 on a missing/invalid token or a screen that no longer exists.
    """
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Authorization header",
        )
    token = authorization[len("bearer ") :].strip()

    try:
        payload = decode_screen_token(token)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    screen_id = payload.get("screen_id") or payload.get("sub")
    if not screen_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing screen identity",
        )

    result = await db.execute(select(Screen).where(Screen.id == screen_id))
    screen = result.scalar_one_or_none()
    if screen is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Screen not found",
        )
    return screen


async def require_admin(x_admin_key: str = Header(default="")) -> None:
    """Guard CMS/admin endpoints with the X-Admin-Key header."""
    if not x_admin_key or x_admin_key != settings.ADMIN_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Admin-Key",
        )
