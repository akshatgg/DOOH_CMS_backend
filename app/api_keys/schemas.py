from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class CreateApiKeyRequest(BaseModel):
    label: str


class CreateApiKeyResponse(BaseModel):
    """Returned ONCE at creation — the only time the secret is exposed."""

    id: str
    key_id: str
    secret: str
    prefix: str
    label: str


class ApiKeyPublic(BaseModel):
    id: str
    key_id: str
    prefix: str
    label: str
    is_active: bool
    created_at: datetime
    last_used_at: Optional[datetime] = None


class ApiKeyListResponse(BaseModel):
    api_keys: List[ApiKeyPublic] = Field(default_factory=list)
