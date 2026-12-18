import asyncio
from collections import defaultdict
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    """In-memory WebSocket room manager for track, display, and staff channels."""

    def __init__(self) -> None:
        self._rooms: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, room: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._rooms[room].add(websocket)

    async def disconnect(self, room: str, websocket: WebSocket) -> None:
        async with self._lock:
            conns = self._rooms.get(room)
            if conns:
                conns.discard(websocket)
                if not conns:
                    self._rooms.pop(room, None)

    async def broadcast(self, room: str, payload: dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._rooms.get(room, set()))

        if not targets:
            return

        stale: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)

        if stale:
            async with self._lock:
                conns = self._rooms.get(room)
                if conns:
                    for ws in stale:
                        conns.discard(ws)
                    if not conns:
                        self._rooms.pop(room, None)


ws_manager = ConnectionManager()
