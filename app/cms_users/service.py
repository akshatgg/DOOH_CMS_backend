"""CMS user business logic — auth, seeding, CRUD with role rules."""

import logging
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cms_users.models import CmsUser
from app.cms_users.schemas import (
    CmsUserPublic,
    CreateUserRequest,
    UpdateUserRequest,
)
from app.core.config import settings
from app.core.passwords import hash_password, verify_password

logger = logging.getLogger(__name__)

ROLES = ("superadmin", "admin", "user")


def to_public(user: CmsUser) -> CmsUserPublic:
    return CmsUserPublic(
        id=user.id,
        username=user.username,
        role=user.role,
        can_manage_api_keys=user.can_manage_api_keys,
        is_active=user.is_active,
        created_at=user.created_at,
    )


async def seed_superadmin(db: AsyncSession) -> Optional[CmsUser]:
    """Create the seeded superadmin if no CMS user exists. Idempotent.

    Returns the created user, or None if one already existed.
    """
    existing = (await db.execute(select(CmsUser).limit(1))).scalar_one_or_none()
    if existing is not None:
        return None

    user = CmsUser(
        username=settings.SEED_SUPERADMIN_USERNAME,
        password_hash=hash_password(settings.SEED_SUPERADMIN_PASSWORD),
        role="superadmin",
        can_manage_api_keys=True,
        is_active=True,
        created_by=None,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    logger.info(
        "Seeded CMS superadmin user '%s' (no prior CMS users existed).",
        user.username,
    )
    return user


async def authenticate(
    db: AsyncSession, username: str, password: str
) -> Optional[CmsUser]:
    """Return the user if credentials are valid and the user is active."""
    user = (
        await db.execute(select(CmsUser).where(CmsUser.username == username))
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


async def get_user(db: AsyncSession, user_id: str) -> CmsUser:
    user = (
        await db.execute(select(CmsUser).where(CmsUser.id == user_id))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )
    return user


async def list_users(db: AsyncSession) -> List[CmsUserPublic]:
    result = await db.execute(select(CmsUser).order_by(CmsUser.created_at.desc()))
    return [to_public(u) for u in result.scalars().all()]


async def create_user(
    db: AsyncSession, payload: CreateUserRequest, actor: CmsUser
) -> CmsUserPublic:
    """Create a CMS user, enforcing role rules.

    - superadmin can create any role.
    - admin can create only 'admin' or 'user' (never superadmin).
    - Setting can_manage_api_keys is SUPERADMIN-only; an admin's request to
      enable it is rejected.
    """
    if actor.role == "admin" and payload.role == "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admins cannot create superadmin users",
        )

    want_api_keys = bool(payload.can_manage_api_keys)
    if want_api_keys and actor.role != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a superadmin can grant can_manage_api_keys",
        )

    exists = (
        await db.execute(select(CmsUser).where(CmsUser.username == payload.username))
    ).scalar_one_or_none()
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Username already exists"
        )

    user = CmsUser(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=payload.role,
        can_manage_api_keys=want_api_keys,
        is_active=True,
        created_by=actor.id,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return to_public(user)


async def update_user(
    db: AsyncSession, user_id: str, payload: UpdateUserRequest, actor: CmsUser
) -> CmsUserPublic:
    """Update a user. Toggling can_manage_api_keys is superadmin-only.

    Admins may update is_active and password on non-superadmin users; they may
    not toggle can_manage_api_keys.
    """
    user = await get_user(db, user_id)

    if actor.role != "superadmin":
        # Admin path — restricted.
        if user.role == "superadmin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admins cannot modify a superadmin",
            )
        if payload.can_manage_api_keys is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only a superadmin can toggle can_manage_api_keys",
            )

    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.can_manage_api_keys is not None:
        user.can_manage_api_keys = payload.can_manage_api_keys
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)

    await db.commit()
    await db.refresh(user)
    return to_public(user)


async def delete_user(db: AsyncSession, user_id: str, actor: CmsUser) -> None:
    user = await get_user(db, user_id)
    if user.id == actor.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete yourself",
        )
    await db.delete(user)
    await db.commit()
