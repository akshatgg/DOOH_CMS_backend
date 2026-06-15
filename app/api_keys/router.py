"""CMS API-key management endpoints (CMS JWT, gated).

Creating a key requires superadmin OR an admin whose own can_manage_api_keys
is True. Listing/revoking is allowed for superadmin/admin.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api_keys import service
from app.api_keys.schemas import (
    ApiKeyListResponse,
    ApiKeyPublic,
    CreateApiKeyRequest,
    CreateApiKeyResponse,
)
from app.cms_users.deps import get_current_cms_user, require_admin_or_super
from app.cms_users.models import CmsUser
from app.core.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/cms/api-keys", tags=["cms-api-keys"])


def _require_can_manage(user: CmsUser) -> None:
    if user.role == "superadmin":
        return
    if user.role == "admin" and user.can_manage_api_keys:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not allowed to manage API keys",
    )


@router.post("", response_model=CreateApiKeyResponse)
async def create_api_key(
    payload: CreateApiKeyRequest,
    user: CmsUser = Depends(get_current_cms_user),
    db: AsyncSession = Depends(get_db),
) -> CreateApiKeyResponse:
    _require_can_manage(user)
    return await service.create_api_key(db, payload.label, created_by=user.id)


@router.get("", response_model=ApiKeyListResponse)
async def list_api_keys(
    _: CmsUser = Depends(require_admin_or_super),
    db: AsyncSession = Depends(get_db),
) -> ApiKeyListResponse:
    return ApiKeyListResponse(api_keys=await service.list_api_keys(db))


@router.delete("/{api_key_id}", response_model=ApiKeyPublic)
async def revoke_api_key(
    api_key_id: str,
    user: CmsUser = Depends(get_current_cms_user),
    db: AsyncSession = Depends(get_db),
) -> ApiKeyPublic:
    _require_can_manage(user)
    return await service.revoke_api_key(db, api_key_id)
