from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class CreateScheduleRequest(BaseModel):
    screen_id: str
    media_id: str
    start_at: datetime
    end_at: datetime
    day_part: Optional[str] = None


class ScheduleResponse(BaseModel):
    id: str
    screen_id: str
    media_id: str
    start_at: datetime
    end_at: datetime
    day_part: Optional[str] = None
    status: str
    created_at: datetime
    pushed: bool  # whether a reload_schedule was delivered over WS
