"""CMS auth + user-management endpoints (CMS JWT)."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.cms_users import service
from app.cms_users.deps import (
    get_current_cms_user,
    require_admin_or_super,
    require_superadmin,
)
from app.cms_users.models import CmsUser
from app.cms_users.schemas import (
    CmsUserPublic,
    CreateUserRequest,
    LoginRequest,
    LoginResponse,
    UpdateUserRequest,
    UserListResponse,
)
from app.core.database import get_db
from app.core.security import create_cms_token

logger = logging.getLogger(__name__)

auth_router = APIRouter(prefix="/cms/auth", tags=["cms-auth"])
users_router = APIRouter(prefix="/cms/users", tags=["cms-users"])


@auth_router.post("/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest, db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    user = await service.authenticate(db, payload.username, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    token = create_cms_token(user.id, user.role)
    return LoginResponse(access_token=token, user=service.to_public(user))


@auth_router.get("/me", response_model=CmsUserPublic)
async def me(user: CmsUser = Depends(get_current_cms_user)) -> CmsUserPublic:
    return service.to_public(user)


@users_router.post("", response_model=CmsUserPublic)
async def create_user(
    payload: CreateUserRequest,
    actor: CmsUser = Depends(require_admin_or_super),
    db: AsyncSession = Depends(get_db),
) -> CmsUserPublic:
    return await service.create_user(db, payload, actor)


@users_router.get("", response_model=UserListResponse)
async def list_users(
    _: CmsUser = Depends(require_admin_or_super),
    db: AsyncSession = Depends(get_db),
) -> UserListResponse:
    return UserListResponse(users=await service.list_users(db))


@users_router.patch("/{user_id}", response_model=CmsUserPublic)
async def update_user(
    user_id: str,
    payload: UpdateUserRequest,
    actor: CmsUser = Depends(require_admin_or_super),
    db: AsyncSession = Depends(get_db),
) -> CmsUserPublic:
    return await service.update_user(db, user_id, payload, actor)


@users_router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    actor: CmsUser = Depends(require_superadmin),
    db: AsyncSession = Depends(get_db),
) -> None:
    await service.delete_user(db, user_id, actor)
