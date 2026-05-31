"""
Global Ledger Sync Service — HTTP wrapper for GlobalLedgerSyncOrchestrator.
Production FastAPI service exposing perpetual reconciliation results via REST.
Fail-closed: refuses to start without required env vars.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Path, Query
from fastapi.responses import JSONResponse

from global_ledger_sync_orchestrator import (
    DRIFT_AGREED,
    DRIFT_DIVERGED,
    DRIFT_ERROR,
    GlobalLedgerSyncError,
    GlobalLedgerSyncOrchestrator,
    TickResult,
    UetrStateStore,
    resolve_lick_hmac_key,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Fail-gate: validate all required env vars before app instantiation
# ---------------------------------------------------------------------------
_REQUIRED = [
    "LICK__HmacKey",
    "GLOBAL_SYNC_RAILS_ENDPOINT",
    "GLOBAL_SYNC_UV_ENDPOINT",
    "GLOBAL_SYNC_LEDGER_ENDPOINT",
    "GLOBAL_SYNC_UETR_FILE",
]

_missing = [v for v in _REQUIRED if not os.environ.get(v)]
if _missing:
    raise RuntimeError(
        f"[GLOBAL-SYNC-FATAL] Missing required env vars: {_missing}. "
        "Refusing to start without real service connectivity."
    )

# Optional but production-expected
if not (os.environ.get("DATABASE_CONNECTION_STRING") or os.environ.get("FABRIC_DB_CONNECTION_STRING")):
    raise RuntimeError(
        "[GLOBAL-SYNC-FATAL] DATABASE_CONNECTION_STRING is required. "
        "Refusing to start without real database connectivity."
    )

# ---------------------------------------------------------------------------
# Build orchestrator (fail-gate happens in constructor)
# ---------------------------------------------------------------------------
_state_store = UetrStateStore()
_orchestrator = GlobalLedgerSyncOrchestrator(state_store=_state_store)

app = FastAPI(
    title="KoreNet Global Ledger Sync",
    description="Perpetual reconciliation across rails, UV, and ledger by UETR",
    version="77.7.7",
)

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="sync-worker")
_background_task: Optional[asyncio.Task] = None
_is_running = False
_tick_count = 0
_last_tick_at: Optional[str] = None
_last_tick_summary: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Background sync loop
# ---------------------------------------------------------------------------

async def _run_sync_loop() -> None:
    global _is_running, _tick_count, _last_tick_at, _last_tick_summary

    loop = asyncio.get_event_loop()
    logger.info("[GLOBAL-SYNC] Background perpetual sync loop starting.")
    _is_running = True

    while True:
        try:
            tick_result: TickResult = await loop.run_in_executor(
                _executor,
                _orchestrator.run_tick,
            )
            _tick_count += 1
            _last_tick_at = datetime.now(timezone.utc).isoformat()
            _last_tick_summary = {
                "tick_number": _tick_count,
                "uetr_count": len(tick_result.reconciliations),
                "agreed": sum(1 for r in tick_result.reconciliations if r.drift == DRIFT_AGREED),
                "diverged": sum(1 for r in tick_result.reconciliations if r.drift == DRIFT_DIVERGED),
                "errors": sum(1 for r in tick_result.reconciliations if r.drift == DRIFT_ERROR),
                "at": _last_tick_at,
            }
        except GlobalLedgerSyncError as e:
            logger.error("[GLOBAL-SYNC] Fatal orchestrator error: %s", e)
            _is_running = False
            raise
        except Exception as e:
            logger.error("[GLOBAL-SYNC] Tick error (continuing): %s", e)

        await asyncio.sleep(float(os.environ.get("SYNC_INTERVAL_SECONDS", "10")))


@app.on_event("startup")
async def startup() -> None:
    global _background_task
    _background_task = asyncio.create_task(_run_sync_loop())
    logger.info("[GLOBAL-SYNC] Perpetual sync loop task created.")


@app.on_event("shutdown")
async def shutdown() -> None:
    if _background_task and not _background_task.done():
        _background_task.cancel()
        try:
            await _background_task
        except asyncio.CancelledError:
            pass
    _executor.shutdown(wait=False)


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/health")
async def health() -> JSONResponse:
    status = "healthy" if _is_running or _tick_count == 0 else "degraded"
    return JSONResponse(
        content={
            "status": status,
            "service": "global-ledger-sync",
            "version": "77.7.7",
            "sync_running": _is_running,
            "tick_count": _tick_count,
            "last_tick_at": _last_tick_at,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        status_code=200 if status == "healthy" else 503,
    )


# ---------------------------------------------------------------------------
# Sync Status Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/v1/sync/status")
async def sync_status() -> JSONResponse:
    """Current perpetual sync loop status and last tick summary."""
    return JSONResponse(
        content={
            "running": _is_running,
            "tick_count": _tick_count,
            "last_tick_at": _last_tick_at,
            "last_tick_summary": _last_tick_summary,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.get("/api/v1/sync/reconciliations")
async def list_reconciliations(
    limit: int = Query(100, ge=1, le=1000),
    drift_filter: Optional[str] = Query(None, description="Filter by drift: AGREED, DIVERGED, ERROR, etc."),
) -> JSONResponse:
    """List all tracked UETRs and their current reconciliation state."""
    items = _state_store.get_all()
    if drift_filter:
        items = [r for r in items if r.drift == drift_filter.upper()]
    results = [r.to_dict() for r in items[:limit]]
    return JSONResponse(
        content={
            "reconciliations": results,
            "total": len(items),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.get("/api/v1/sync/reconciliations/{uetr}")
async def get_reconciliation(
    uetr: str = Path(..., description="UETR to look up"),
) -> JSONResponse:
    """Get the current reconciliation state for a specific UETR."""
    rec = _state_store.get(uetr)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"UETR {uetr!r} not tracked")
    return JSONResponse(content=rec.to_dict())


@app.get("/api/v1/sync/diverged")
async def list_diverged(
    limit: int = Query(100, ge=1, le=1000),
) -> JSONResponse:
    """List all UETRs currently in a diverged state."""
    items = _state_store.get_all()
    diverged = [r.to_dict() for r in items if r.drift not in (DRIFT_AGREED,) and r.drift is not None]
    return JSONResponse(
        content={
            "diverged": diverged[:limit],
            "total": len(diverged),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.post("/api/v1/sync/tick")
async def trigger_tick() -> JSONResponse:
    """Manually trigger a single reconciliation tick (diagnostic use)."""
    loop = asyncio.get_event_loop()
    try:
        tick_result: TickResult = await loop.run_in_executor(
            _executor,
            _orchestrator.run_tick,
            _state_store,
        )
        return JSONResponse(
            content={
                "status": "ok",
                "uetr_count": len(tick_result.reconciliations),
                "agreed": sum(1 for r in tick_result.reconciliations if r.drift == DRIFT_AGREED),
                "diverged": sum(1 for r in tick_result.reconciliations if r.drift == DRIFT_DIVERGED),
                "errors": sum(1 for r in tick_result.reconciliations if r.drift == DRIFT_ERROR),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Entry-point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s — %(message)s")
    uvicorn.run("app:app", host="0.0.0.0", port=8080, log_level="info")
