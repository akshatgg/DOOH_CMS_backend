"""Auth-related schemas (token verification helpers / responses)."""

from pydantic import BaseModel


class TokenVerifyResponse(BaseModel):
    valid: bool
    screen_id: str
