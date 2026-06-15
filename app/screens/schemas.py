from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    device_uid: str
    provisioning_key: str
    # Free-form: the screen sends EVERYTHING it can read about itself and we
    # store the whole thing. Any new key flows through with no schema change.
    # Known keys (model, manufacturer, android_version, resolution) are also
    # lifted into typed columns for the dashboard.
    device_info: Dict[str, Any] = Field(default_factory=dict)


class RegisterResponse(BaseModel):
    screen_id: str
    name: str
    auth_token: str


class ScreenSummary(BaseModel):
    screen_id: str
    name: str
    location: Optional[str] = None
    status: str  # online | offline (computed)
    last_seen_at: Optional[datetime] = None
    now_playing_media_id: Optional[str] = None
    resolution: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    android_version: Optional[str] = None
    device_info: Optional[Dict[str, Any]] = None  # full raw device profile
    registered_at: datetime


class ScreenListResponse(BaseModel):
    screens: List[ScreenSummary]


class ScheduleItem(BaseModel):
    schedule_id: str
    media_id: str
    media_url: str
    media_type: str  # video | image
    duration_seconds: int
    start_at: datetime
    end_at: datetime


class ScheduleResponse(BaseModel):
    generated_at: datetime
    items: List[ScheduleItem] = Field(default_factory=list)


class ProofOfPlayRow(BaseModel):
    id: str
    media_id: str
    played_at: datetime
    duration_seconds: int
    play_count: int
    created_at: datetime


class ProofOfPlayListResponse(BaseModel):
    screen_id: str
    plays: List[ProofOfPlayRow] = Field(default_factory=list)
