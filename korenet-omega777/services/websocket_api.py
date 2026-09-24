"""WebSocket API — Real-time streaming endpoints for Omega777.

Provides live feeds via WebSocket:
- /ws/prices — Real-time aggregated price ticks
- /ws/nav — NAV updates
- /ws/executions — Trade execution notifications
- /ws/risk — Risk level changes
"""

from __future__ import annotations

import asyncio
import json
from decimal import Decimal

from fastapi import WebSocket, WebSocketDisconnect

import structlog

logger = structlog.get_logger(__name__)


class ConnectionManager:
    """Manages WebSocket connections for real-time streaming."""

    def __init__(self) -> None:
        self._connections: dict[str, list[WebSocket]] = {}

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        await websocket.accept()
        if channel not in self._connections:
            self._connections[channel] = []
        self._connections[channel].append(websocket)
        logger.info("ws_client_connected", channel=channel)

    def disconnect(self, channel: str, websocket: WebSocket) -> None:
        if channel in self._connections:
            self._connections[channel] = [
                ws for ws in self._connections[channel] if ws != websocket
            ]

    async def broadcast(self, channel: str, data: dict) -> None:
        """Broadcast data to all connected clients on a channel."""
        if channel not in self._connections:
            return

        message = json.dumps(data, default=str)
        disconnected: list[WebSocket] = []

        for ws in self._connections[channel]:
            try:
                await ws.send_text(message)
            except Exception:
                disconnected.append(ws)

        for ws in disconnected:
            self._connections[channel].remove(ws)

    @property
    def connection_count(self) -> dict[str, int]:
        return {k: len(v) for k, v in self._connections.items()}


# Global connection manager instance
ws_manager = ConnectionManager()


def register_ws_routes(app) -> None:
    """Register WebSocket endpoints on the FastAPI app."""

    @app.websocket("/ws/prices")
    async def ws_prices(websocket: WebSocket):
        await ws_manager.connect("prices", websocket)
        try:
            while True:
                # Keep connection alive; data is pushed via broadcast
                await websocket.receive_text()
        except WebSocketDisconnect:
            ws_manager.disconnect("prices", websocket)

    @app.websocket("/ws/nav")
    async def ws_nav(websocket: WebSocket):
        await ws_manager.connect("nav", websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            ws_manager.disconnect("nav", websocket)

    @app.websocket("/ws/executions")
    async def ws_executions(websocket: WebSocket):
        await ws_manager.connect("executions", websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            ws_manager.disconnect("executions", websocket)

    @app.websocket("/ws/risk")
    async def ws_risk(websocket: WebSocket):
        await ws_manager.connect("risk", websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            ws_manager.disconnect("risk", websocket)

    @app.get("/ws/status")
    async def ws_status():
        return {"connections": ws_manager.connection_count}
