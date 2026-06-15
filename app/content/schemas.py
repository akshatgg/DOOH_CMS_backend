from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel


class CreateMediaRequest(BaseModel):
    type: Literal["video", "image"]
    file_url: str
    duration_seconds: int
    checksum: Optional[str] = None


class MediaAssetResponse(BaseModel):
    id: str
    type: str
    file_url: str
    duration_seconds: int
    checksum: Optional[str] = None
    created_at: datetime
