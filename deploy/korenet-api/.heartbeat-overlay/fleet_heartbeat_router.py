"""
Fleet heartbeat endpoints for the KoreNet Python API (korenet-api).

The MSTeamsNotification fleet reporter POSTs a heartbeat per agent to
`POST /api/v1/fleet/agents/{agent_id}/heartbeat` and reads the snapshot from
`GET /api/v1/fleet/agents/heartbeats`. The .NET KoreNet.API exposes an
equivalent `FleetHeartbeatController`, but the deployed `korenet-api` is this
FastAPI app, which previously did not define these routes -- so every reporter
POST returned 404 (observed as `Fleet heartbeats reported: http=0/43`).

This router restores the contract. It is intentionally anonymous (the .NET
controller is `[AllowAnonymous]`).

Split-brain hardening: the in-memory store is per-pod, so a heartbeat posted to
replica A used to be invisible to a reader on replica B. Records are now
written through to the shared scaffold store (Azure SQL, Redis-mirrored) when
available, and the snapshot merges shared + local state, keeping only the
freshest record per agent. If the shared backend is unavailable the router
degrades to per-pod memory — the same behaviour as before, never a hard fail
on a telemetry path.
"""

from __future__ import annotations

import asyncio
import logging
import os
import threading
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Request

logger = logging.getLogger("korenet.fleet_heartbeat")

fleet_heartbeat_router = APIRouter(prefix="/api/v1/fleet/agents", tags=["Fleet Heartbeat"])

_SHARED_SERVICE = "fleet-heartbeats"
_shared_store: Any = None
_shared_store_broken = False
_shared_lock = threading.Lock()


def _get_shared_store():
    """Lazily resolve the shared scaffold store; None when unconfigured."""
    global _shared_store, _shared_store_broken
    if _shared_store is not None or _shared_store_broken:
        return _shared_store
    with _shared_lock:
        if _shared_store is not None or _shared_store_broken:
            return _shared_store
        try:
            from korenet_infrastructure.services.scaffold_persistence import (
                ScaffoldStore,
            )

            _shared_store = ScaffoldStore(_SHARED_SERVICE)
        except Exception as exc:  # noqa: BLE001 - telemetry must not hard-fail
            logger.warning("fleet heartbeat shared store unavailable: %s", exc)
            _shared_store_broken = True
    return _shared_store


def _shared_put(agent_id: str, entry: dict) -> None:
    store = _get_shared_store()
    if store is None:
        return
    try:
        store.upsert(agent_id, entry)
    except Exception as exc:  # noqa: BLE001 - local record already landed
        logger.debug("fleet heartbeat shared upsert skipped: %s", exc)


def _shared_list() -> list[dict]:
    store = _get_shared_store()
    if store is None:
        return []
    try:
        return store.list_all()
    except Exception as exc:  # noqa: BLE001 - degrade to local snapshot
        logger.debug("fleet heartbeat shared list skipped: %s", exc)
        return []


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

_SWEPT_HEARTBEAT_SOURCES = {"msteams-notification", "roster-sweep", "fleet-seed", "seed"}
_STALE_AFTER_SECONDS = 30 * 60


def _liveness_class(source: Optional[str]) -> str:
    if source is None:
        return "none"
    lowered = source.lower()
    if lowered.startswith("roster-sweep:") or lowered in _SWEPT_HEARTBEAT_SOURCES:
        return "roster-swept"
    if lowered.startswith("unverified:"):
        return "unverified"
    return "agent-reported"


def _has_lick_auth(request: Request) -> bool:
    return bool(
        request.headers.get("x-lick-sig")
        or request.headers.get("X-Kore-LICK-Signature")
        or request.headers.get("x-kore-lick-signature")
    )


def _entry_timestamp_seconds(entry: dict[str, Any], now: datetime) -> Optional[float]:
    raw = entry.get("lastHeartbeat") or entry.get("last_heartbeat")
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return max(0.0, (now - parsed).total_seconds())
    except (TypeError, ValueError):
        return None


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
    synthetic = request.headers.get("X-Heartbeat-Synthetic")
    if synthetic:
        source = f"roster-sweep:{synthetic}:{source}"
    elif not _has_lick_auth(request) and source.lower() not in _SWEPT_HEARTBEAT_SOURCES:
        source = f"unverified:{source}"
    error_count = _int_header(request, "X-Agent-Error-Count", 0)
    entry = _store.record(agent_id, source, error_count, load=0.05)
    # Write-through to the shared store (best-effort, off the event loop).
    await asyncio.to_thread(_shared_put, agent_id, entry)
    return {
        "agentId": agent_id,
        "shortName": agent_id,
        "lastHeartbeat": entry["lastHeartbeat"],
        "source": source,
    }


@fleet_heartbeat_router.get("/heartbeats")
async def get_heartbeats(request: Request) -> dict[str, Any]:
    """Read-only snapshot of every recorded agent heartbeat.

    Merges the shared store (all replicas) with this pod's local view, keeping
    the freshest record per agent.
    """
    correlation_id = request.headers.get("X-Correlation-Id")
    merged: dict[str, dict[str, Any]] = {}

    remote = await asyncio.to_thread(_shared_list)
    for item in remote:
        agent_id = item.get("agentId") or item.get("agent_id")
        if agent_id:
            merged[str(agent_id)] = item

    for item in _store.snapshot():
        agent_id = str(item.get("agentId", ""))
        existing = merged.get(agent_id)
        # Freshest wins: local entries carry ISO timestamps; compare when both exist.
        if (
            existing is None
            or str(item.get("lastHeartbeat", "")) >= str(existing.get("lastHeartbeat", ""))
        ):
            merged[agent_id] = item

    now = datetime.now(timezone.utc)
    entries = []
    for item in merged.values():
        entry = dict(item)
        source = entry.get("source")
        age_seconds = _entry_timestamp_seconds(entry, now)
        entry["ageSeconds"] = age_seconds
        entry["isStale"] = age_seconds is not None and age_seconds > _STALE_AFTER_SECONDS
        entry["livenessClass"] = _liveness_class(source)
        entries.append(entry)

    seen_count = len(entries)
    stale_count = sum(1 for entry in entries if entry["isStale"])
    fresh_entries = [entry for entry in entries if not entry["isStale"]]
    agent_reported_count = sum(
        1 for entry in fresh_entries if entry["livenessClass"] == "agent-reported"
    )
    roster_swept_count = sum(
        1 for entry in fresh_entries if entry["livenessClass"] == "roster-swept"
    )
    unverified_count = sum(
        1 for entry in fresh_entries if entry["livenessClass"] == "unverified"
    )
    registered_count = int(os.getenv("FLEET_REGISTERED_AGENT_COUNT", str(max(seen_count, 1))))
    threshold = float(os.getenv("FLEET_SELF_REPORT_THRESHOLD", "0.8"))
    agent_ratio = agent_reported_count / max(registered_count, 1)
    communication_green = seen_count > 0 and any(
        entry["livenessClass"] in {"agent-reported", "roster-swept"} for entry in fresh_entries
    )
    agents_green = agent_ratio >= threshold
    registry_green = registered_count > 0

    return {
        "correlationId": correlation_id,
        "count": len(entries),
        "agents": entries,
        "totalCount": len(entries),
        "seenCount": seen_count,
        "staleCount": stale_count,
        "agentReportedCount": agent_reported_count,
        "rosterSweptCount": roster_swept_count,
        "unverifiedCount": unverified_count,
        "staleThresholdSeconds": _STALE_AFTER_SECONDS,
        "planes": {
            "communication": {
                "status": "GREEN" if communication_green else "RED",
                "seenCount": seen_count,
                "freshCount": len(fresh_entries),
                "rosterSweptCount": roster_swept_count,
            },
            "agents": {
                "status": "GREEN" if agents_green else "RED",
                "agentReportedCount": agent_reported_count,
                "registeredCount": registered_count,
                "ratio": agent_ratio,
                "threshold": threshold,
            },
            "registry": {
                "status": "GREEN" if registry_green else "RED",
                "registeredCount": registered_count,
            },
        },
        "lifeFinality": "GREEN" if communication_green and agents_green and registry_green else "RED",
        "timestamp": now.isoformat(),
    }
