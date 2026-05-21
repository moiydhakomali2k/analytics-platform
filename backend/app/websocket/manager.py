import asyncio
import json
from typing import Dict, Set
from uuid import UUID

from fastapi import WebSocket

from app.core.logging import get_logger

logger = get_logger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self.active: Dict[str, Set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(
        self, websocket: WebSocket, org_id: UUID, channels: list[str] | None = None
    ) -> None:
        await websocket.accept()
        org_key = str(org_id)
        async with self._lock:
            if org_key not in self.active:
                self.active[org_key] = set()
            self.active[org_key].add(websocket)

        if channels:
            for ch in channels:
                await self.subscribe(websocket, org_id, ch)

        logger.info("ws_connected", org_id=org_key)

    async def disconnect(self, websocket: WebSocket, org_id: UUID) -> None:
        org_key = str(org_id)
        async with self._lock:
            if org_key in self.active:
                self.active[org_key].discard(websocket)
                if not self.active[org_key]:
                    del self.active[org_key]
        logger.info("ws_disconnected", org_id=org_key)

    async def subscribe(self, websocket: WebSocket, org_id: UUID, channel: str) -> None:
        await websocket.send_json({"type": "subscribed", "channel": channel})

    async def broadcast(self, org_id: UUID, message: dict, channel: str | None = None) -> None:
        org_key = str(org_id)
        payload = {"type": "event", "channel": channel, "payload": message}
        text = json.dumps(payload)

        async with self._lock:
            connections = list(self.active.get(org_key, []))

        dead = []
        for ws in connections:
            try:
                await ws.send_text(text)
            except Exception:
                dead.append(ws)

        for ws in dead:
            await self.disconnect(ws, org_id)

    async def send_ping(self, websocket: WebSocket) -> None:
        await websocket.send_json({"type": "ping"})


ws_manager = ConnectionManager()
