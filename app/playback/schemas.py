from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class HeartbeatRequest(BaseModel):
    status: str = "online"
    cpu_percent: float
    storage_free_mb: int
    uptime_seconds: int
    now_playing_media_id: Optional[str] = None


class HeartbeatResponse(BaseModel):
    ok: bool


class PlayRecord(BaseModel):
    media_id: str
    played_at: datetime
    duration_seconds: int
    play_count: int = 1


class ProofRequest(BaseModel):
    plays: List[PlayRecord]


class ProofResponse(BaseModel):
    accepted: int
