"""Playback endpoints — heartbeat + proof-of-play (screen-authenticated)."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.service import get_current_screen
from app.core.database import get_db
from app.playback import service
from app.playback.schemas import (
    HeartbeatRequest,
    HeartbeatResponse,
    ProofRequest,
    ProofResponse,
)
from app.screens.models import Screen

router = APIRouter(prefix="/playback", tags=["playback"])


@router.post("/heartbeat", response_model=HeartbeatResponse)
async def heartbeat(
    payload: HeartbeatRequest,
    screen: Screen = Depends(get_current_screen),
    db: AsyncSession = Depends(get_db),
) -> HeartbeatResponse:
    """Record a heartbeat and update the screen's liveness/now-playing."""
    await service.record_heartbeat(db, screen.id, payload)
    return HeartbeatResponse(ok=True)


@router.post("/proof", response_model=ProofResponse)
async def proof(
    payload: ProofRequest,
    screen: Screen = Depends(get_current_screen),
    db: AsyncSession = Depends(get_db),
) -> ProofResponse:
    """Ingest a batch of proof-of-play records for the calling screen."""
    accepted = await service.record_proof(db, screen.id, payload)
    return ProofResponse(accepted=accepted)
