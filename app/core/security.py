"""JWT minting / verification for signage screens.

Screens authenticate with a long-lived Bearer JWT issued at registration.
HS256, signed with settings.JWT_SECRET. The payload carries:
    sub        -> screen_id (str)
    screen_id  -> screen_id (str, explicit for convenience)
    iat / exp  -> issued-at / expiry
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import jwt

from app.core.config import settings


def create_screen_token(screen_id: str) -> str:
    """Mint a long-lived device JWT for the given screen."""
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": screen_id,
        "screen_id": screen_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=settings.JWT_EXPIRE_DAYS)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_screen_token(token: str) -> Dict[str, Any]:
    """
    Decode and verify a screen JWT.

    Raises jwt.PyJWTError (or a subclass) on an invalid/expired token.
    """
    return jwt.decode(
        token,
        settings.JWT_SECRET,
        algorithms=[settings.JWT_ALGORITHM],
    )


def create_cms_token(user_id: str, role: str) -> str:
    """Mint a short-lived CMS (dashboard user) JWT.

    Distinct from device tokens by the ``type="cms"`` claim, so a device token
    can never be used on a CMS endpoint and vice-versa.
    """
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "type": "cms",
        "sub": user_id,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(
            (now + timedelta(hours=settings.CMS_JWT_EXPIRE_HOURS)).timestamp()
        ),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_cms_token(token: str) -> Dict[str, Any]:
    """Decode and verify a CMS JWT, asserting the ``type="cms"`` claim.

    Raises jwt.PyJWTError (or a subclass) on an invalid/expired token, or
    jwt.InvalidTokenError if it is not a CMS token.
    """
    payload = jwt.decode(
        token,
        settings.JWT_SECRET,
        algorithms=[settings.JWT_ALGORITHM],
    )
    if payload.get("type") != "cms":
        raise jwt.InvalidTokenError("Not a CMS token")
    return payload
