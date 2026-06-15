from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class CmsUserPublic(BaseModel):
    id: str
    username: str
    role: str
    can_manage_api_keys: bool
    is_active: bool = True
    created_at: Optional[datetime] = None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: CmsUserPublic


class CreateUserRequest(BaseModel):
    username: str
    password: str = Field(min_length=4)
    role: Literal["superadmin", "admin", "user"]
    can_manage_api_keys: Optional[bool] = False


class UpdateUserRequest(BaseModel):
    is_active: Optional[bool] = None
    can_manage_api_keys: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=4)


class UserListResponse(BaseModel):
    users: List[CmsUserPublic] = Field(default_factory=list)
