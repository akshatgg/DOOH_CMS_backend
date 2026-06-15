"""Auth router — token introspection for screens."""

from fastapi import APIRouter, Depends

from app.auth.schemas import TokenVerifyResponse
from app.auth.service import get_current_screen
from app.screens.models import Screen

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/verify", response_model=TokenVerifyResponse)
async def verify_token(screen: Screen = Depends(get_current_screen)) -> TokenVerifyResponse:
    """Lightweight token check — confirms the Bearer JWT maps to a live screen."""
    return TokenVerifyResponse(valid=True, screen_id=screen.id)
