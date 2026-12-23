"""Shared WebSocket connection and broadcast infrastructure."""

from __future__ import annotations

from collections import deque
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import WebSocket


class WebSocketHub:
    def __init__(self) -> None:
        self._connections: dict[str, tuple[WebSocket, set[str]]] = {}
        self._buffer: deque[dict] = deque(maxlen=100)

    async def connect(self, websocket: WebSocket, channels: set[str]) -> str:
        await websocket.accept()
        connection_id = uuid4().hex
        self._connections[connection_id] = (websocket, channels)
        return connection_id

    async def disconnect(self, connection_id: str) -> None:
        self._connections.pop(connection_id, None)

    async def disconnect_all(self) -> None:
        for connection_id in tuple(self._connections):
            websocket, _ = self._connections[connection_id]
            await websocket.close(code=1001)
            await self.disconnect(connection_id)

    async def broadcast(
        self, event_type: str, payload: dict, source: str = "gcs"
    ) -> dict:
        event = {
            "event_id": uuid4().hex,
            "event_type": event_type,
            "timestamp": datetime.now(UTC).isoformat(),
            "source": source,
            "entity_id": payload.get("entity_id"),
            "payload": payload,
            "schema_version": "1",
        }
        self._buffer.append(event)
        stale: list[str] = []
        for connection_id, (websocket, channels) in tuple(self._connections.items()):
            if "operations" in channels or event_type.split(".")[0] in channels:
                try:
                    await websocket.send_json(event)
                except (RuntimeError, OSError):
                    stale.append(connection_id)
        for connection_id in stale:
            await self.disconnect(connection_id)
        return event

    @property
    def connection_count(self) -> int:
        return len(self._connections)

    @property
    def recent_events(self) -> tuple[dict, ...]:
        return tuple(self._buffer)
