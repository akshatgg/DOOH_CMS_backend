"""FastAPI dependencies for CMS user authentication and role gating."""

import logging

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cms_users.models import CmsUser
from app.core.database import get_db
from app.core.security import decode_cms_token

logger = logging.getLogger(__name__)


async def get_current_cms_user(
    authorization: str = Header(default=""),
    db: AsyncSession = Depends(get_db),
) -> CmsUser:
    """Resolve the authenticated CMS user from the Bearer JWT.

    401 on a missing/invalid/non-CMS token, or an unknown/inactive user.
    """
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Authorization header",
        )
    token = authorization[len("bearer ") :].strip()

    try:
        payload = decode_cms_token(token)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing user identity",
        )

    user = (
        await db.execute(select(CmsUser).where(CmsUser.id == user_id))
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )
    return user


def require_roles(*roles: str):
    """Dependency factory: require the current CMS user to hold one of *roles*."""

    async def _dep(user: CmsUser = Depends(get_current_cms_user)) -> CmsUser:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role for this action",
            )
        return user

    return _dep


require_superadmin = require_roles("superadmin")
require_admin_or_super = require_roles("superadmin", "admin")
