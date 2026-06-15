"""In-memory WebSocket connection manager.

Tracks one live socket per screen_id. Structured so a Redis-backed pub/sub
fan-out could be slotted in later (push_to_screen would publish to a channel;
a per-process subscriber would deliver to the local socket) without changing
callers. For now everything is in-process.
"""

import asyncio
import logging
from typing import Dict

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        # screen_id -> active WebSocket
        self._connections: Dict[str, WebSocket] = {}
        self._lock = asyncio.Lock()

    async def connect(self, screen_id: str, websocket: WebSocket) -> None:
        """Accept and register a socket. Replaces any prior socket for the screen."""
        await websocket.accept()
        async with self._lock:
            existing = self._connections.get(screen_id)
            if existing is not None:
                try:
                    await existing.close()
                except Exception:
                    pass
            self._connections[screen_id] = websocket
        logger.info("Screen %s connected (live screens: %d)", screen_id, len(self._connections))

    async def disconnect(self, screen_id: str, websocket: WebSocket) -> None:
        """Deregister a socket, but only if it's still the registered one."""
        async with self._lock:
            if self._connections.get(screen_id) is websocket:
                self._connections.pop(screen_id, None)
        logger.info("Screen %s disconnected (live screens: %d)", screen_id, len(self._connections))

    def is_connected(self, screen_id: str) -> bool:
        return screen_id in self._connections

    async def push_to_screen(self, screen_id: str, message: dict) -> bool:
        """
        Send a JSON message to a connected screen.

        Returns True if delivered, False if the screen isn't connected (or the
        send failed and the socket was dropped).
        """
        websocket = self._connections.get(screen_id)
        if websocket is None:
            return False
        try:
            await websocket.send_json(message)
            return True
        except Exception:
            logger.warning("Failed to push to screen %s; dropping socket", screen_id)
            async with self._lock:
                if self._connections.get(screen_id) is websocket:
                    self._connections.pop(screen_id, None)
            return False


# Module-level singleton — imported wherever a push is needed.
manager = ConnectionManager()
