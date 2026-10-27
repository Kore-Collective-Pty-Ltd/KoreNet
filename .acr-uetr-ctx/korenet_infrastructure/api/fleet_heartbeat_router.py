"""
Fleet heartbeat endpoints for the KoreNet Python API (korenet-api).

The MSTeamsNotification fleet reporter POSTs a heartbeat per agent to
`POST /api/v1/fleet/agents/{agent_id}/heartbeat` and reads the snapshot from
`GET /api/v1/fleet/agents/heartbeats`. The .NET KoreNet.API exposes an
equivalent `FleetHeartbeatController`, but the deployed `korenet-api` is this
FastAPI app, which previously did not define these routes -- so every reporter
POST returned 404 (observed as `Fleet heartbeats reported: http=0/43`).

This router restores the contract. It is intentionally anonymous (the .NET
controller is `[AllowAnonymous]`) and keeps an in-memory store; heartbeats are
ephemeral operational telemetry, not persisted state.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Request

fleet_heartbeat_router = APIRouter(prefix="/api/v1/fleet/agents", tags=["Fleet Heartbeat"])


class _HeartbeatStore:
    """Thread-safe in-memory heartbeat store keyed by agentId."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[str, dict[str, Any]] = {}

    def record(self, agent_id: str, source: str, error_count: int, load: float) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        entry = {
            "agentId": agent_id,
            "lastHeartbeat": now.isoformat(),
            "source": source,
            "errorCount": error_count,
            "load": load,
        }
        with self._lock:
            self._entries[agent_id] = entry
        return entry

    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._entries.values())


_store = _HeartbeatStore()


def _int_header(request: Request, name: str, default: int = 0) -> int:
    raw = request.headers.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default


@fleet_heartbeat_router.post("/{agent_id}/heartbeat")
async def record_heartbeat(agent_id: str, request: Request) -> dict[str, Any]:
    """Record a single agent heartbeat. Anonymous, matches the .NET contract."""
    source = request.headers.get("X-Heartbeat-Source") or "external"
    error_count = _int_header(request, "X-Agent-Error-Count", 0)
    entry = _store.record(agent_id, source, error_count, load=0.05)
    return {
        "agentId": agent_id,
        "shortName": agent_id,
        "lastHeartbeat": entry["lastHeartbeat"],
        "source": source,
    }


@fleet_heartbeat_router.get("/heartbeats")
async def get_heartbeats(request: Request) -> dict[str, Any]:
    """Read-only snapshot of every recorded agent heartbeat."""
    correlation_id = request.headers.get("X-Correlation-Id")
    entries = _store.snapshot()
    return {
        "correlationId": correlation_id,
        "count": len(entries),
        "agents": entries,
    }
