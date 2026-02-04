"""
WebSocket Manager for DTUMOS API.

Provides:
- Connection management
- Broadcast capabilities
- Room-based messaging (per simulation/task)
"""

from typing import Dict, List, Set
from fastapi import WebSocket
import asyncio
import json
import logging

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    WebSocket connection manager.

    Manages connections and provides broadcast functionality.
    """

    def __init__(self):
        # Active connections per room
        self._rooms: Dict[str, Set[WebSocket]] = {}
        # All active connections
        self._connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket, room: str = "default"):
        """Accept connection and add to room."""
        await websocket.accept()
        self._connections.add(websocket)

        if room not in self._rooms:
            self._rooms[room] = set()
        self._rooms[room].add(websocket)

        logger.debug(f"WebSocket connected to room: {room}")

    def disconnect(self, websocket: WebSocket, room: str = "default"):
        """Remove connection from room."""
        self._connections.discard(websocket)

        if room in self._rooms:
            self._rooms[room].discard(websocket)
            if not self._rooms[room]:
                del self._rooms[room]

        logger.debug(f"WebSocket disconnected from room: {room}")

    async def send_personal(self, websocket: WebSocket, message: dict):
        """Send message to specific connection."""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Failed to send message: {e}")

    async def broadcast_to_room(self, room: str, message: dict):
        """Broadcast message to all connections in a room."""
        if room not in self._rooms:
            return

        disconnected = []
        for websocket in self._rooms[room]:
            try:
                await websocket.send_json(message)
            except Exception:
                disconnected.append(websocket)

        # Clean up disconnected
        for ws in disconnected:
            self.disconnect(ws, room)

    async def broadcast_all(self, message: dict):
        """Broadcast to all connections."""
        disconnected = []
        for websocket in self._connections:
            try:
                await websocket.send_json(message)
            except Exception:
                disconnected.append(websocket)

        # Clean up
        for ws in disconnected:
            self._connections.discard(ws)

    def get_room_count(self, room: str) -> int:
        """Get number of connections in a room."""
        return len(self._rooms.get(room, set()))

    def get_rooms(self) -> List[str]:
        """Get list of active rooms."""
        return list(self._rooms.keys())


# Global connection manager
manager = ConnectionManager()


class ProgressStreamer:
    """
    Stream progress updates to WebSocket connections.

    Usage:
        streamer = ProgressStreamer(room="simulation_123")
        await streamer.update(progress=0.5, status="running")
        await streamer.complete(result={...})
    """

    def __init__(self, room: str):
        self.room = room
        self._progress = 0.0
        self._status = "pending"
        self._messages: List[str] = []

    async def update(
        self,
        progress: float = None,
        status: str = None,
        message: str = None,
        data: dict = None,
    ):
        """Send progress update."""
        if progress is not None:
            self._progress = progress
        if status is not None:
            self._status = status
        if message:
            self._messages.append(message)

        await manager.broadcast_to_room(self.room, {
            "type": "progress",
            "progress": self._progress,
            "status": self._status,
            "message": message,
            "data": data,
        })

    async def log(self, message: str, level: str = "info"):
        """Send log message."""
        await manager.broadcast_to_room(self.room, {
            "type": "log",
            "level": level,
            "message": message,
        })

    async def complete(self, result: dict = None):
        """Send completion message."""
        self._status = "completed"
        self._progress = 1.0

        await manager.broadcast_to_room(self.room, {
            "type": "complete",
            "status": "completed",
            "result": result,
        })

    async def error(self, error: str):
        """Send error message."""
        self._status = "failed"

        await manager.broadcast_to_room(self.room, {
            "type": "error",
            "status": "failed",
            "error": error,
        })
