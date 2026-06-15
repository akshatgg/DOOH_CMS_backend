"""WebSocket endpoint for signage screens.

    WS /ws/screen/{screen_id}?token=<jwt>

The token is validated and must belong to the screen_id in the path. The
socket is registered with the ConnectionManager so the CMS can push commands.

server -> client : {"type":"play_now","media_id":...} | {"type":"reload_schedule"} | {"type":"ping"}
client -> server : {"type":"now_playing","media_id":...,"started_at":...} | {"type":"pong"}
"""

import logging
from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import update

from app.core.database import AsyncSessionLocal
from app.core.security import decode_screen_token
from app.realtime.manager import manager
from app.screens.models import Screen

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws/screen/{screen_id}")
async def screen_socket(
    websocket: WebSocket,
    screen_id: str,
    token: str = Query(default=""),
) -> None:
    # Validate the token before accepting the connection.
    if not token:
        await websocket.close(code=4401)  # unauthorized
        return
    try:
        payload = decode_screen_token(token)
    except jwt.PyJWTError:
        await websocket.close(code=4401)
        return

    if payload.get("screen_id") != screen_id:
        # Token doesn't match the screen it's trying to control.
        await websocket.close(code=4403)  # forbidden
        return

    await manager.connect(screen_id, websocket)
    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")

            if msg_type == "pong":
                continue

            if msg_type == "now_playing":
                media_id = data.get("media_id")
                # Persist now-playing so the CMS status reflects reality.
                async with AsyncSessionLocal() as db:
                    await db.execute(
                        update(Screen)
                        .where(Screen.id == screen_id)
                        .values(
                            now_playing_media_id=media_id,
                            last_seen_at=datetime.now(timezone.utc),
                        )
                    )
                    await db.commit()
                continue

            logger.debug("Screen %s sent unhandled message type: %s", screen_id, msg_type)
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("WebSocket error for screen %s", screen_id)
    finally:
        await manager.disconnect(screen_id, websocket)
