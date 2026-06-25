"""Unified-API router for the L.I.F.E. Ladder go-live readiness probe.

Exposes the in-process `life_ladder_probe` as REST endpoints:
- POST /api/v1/life-ladder/probe       — run all four rungs (L, I, F, E)
- GET  /api/v1/life-ladder/status      — last probe summary (cached)
- GET  /api/v1/life-ladder/rungs/{rung} — single rung result from last probe
- POST /api/v1/life-ladder/seal        — re-run probe + seal evidence

Production fail-gating:
- The probe itself is fail-closed: any rung that cannot reach its target
  returns RED (handled inside life_ladder_probe), never a synthetic GREEN.
- Results are LICK-signed before return.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, HTTPException, status

from korenet_infrastructure.api.sovereign_gate import error_event, lick_headers, now_iso
from korenet_infrastructure.sovereign.life_ladder_probe import (
    LifeLadderProbeResult,
    run_life_ladder_probe,
)

logger = logging.getLogger("KoreNet.LifeLadderRouter")

life_ladder_router = APIRouter(prefix="/api/v1/life-ladder", tags=["life-ladder"])

_VALID_RUNGS = {"L", "I", "F", "E"}

# Last-probe cache (process-local) for cheap status/rung reads.
_last_result: Optional[LifeLadderProbeResult] = None


def _run(correlation_id: Optional[str], seal: bool) -> Dict[str, Any]:
    global _last_result
    try:
        result = run_life_ladder_probe(correlation_id=correlation_id, seal_evidence=seal)
    except Exception as exc:
        ev = error_event(
            "LIFE_LADDER_PROBE_FAILED",
            f"Life Ladder probe raised: {exc}",
            correlation_id or "LIFE-UNKNOWN",
        )
        logger.error("Life Ladder probe failed: %s", ev)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=ev
        ) from exc
    _last_result = result
    body = result.to_dict()
    # LICK-sign the summary so downstream consumers can verify provenance.
    sig = lick_headers(
        {
            "correlationId": result.correlation_id,
            "allGreen": result.all_green,
            "armedForCutover": result.armed_for_cutover,
        }
    )
    body["lick"] = sig
    return body


@life_ladder_router.post("/probe")
async def run_probe(
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    """Execute all four LIFE rungs and return the aggregated result."""
    correlation_id = body.get("correlationId")
    seal = bool(body.get("sealEvidence", False))
    return _run(correlation_id, seal)


@life_ladder_router.post("/seal")
async def probe_and_seal(
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    """Execute the probe and seal evidence to the sovereign evidence dir."""
    correlation_id = body.get("correlationId")
    return _run(correlation_id, True)


@life_ladder_router.get("/status")
async def status_summary() -> Dict[str, Any]:
    """Return the last probe summary, or NOT_RUN if no probe yet."""
    if _last_result is None:
        return {
            "status": "NOT_RUN",
            "message": "No Life Ladder probe has run in this process",
            "timestamp": now_iso(),
        }
    r = _last_result
    return {
        "status": "ARMED" if r.armed_for_cutover else "BLOCKED",
        "correlationId": r.correlation_id,
        "timestampUtc": r.timestamp_utc,
        "allGreen": r.all_green,
        "armedForCutover": r.armed_for_cutover,
        "lifeLadder": {rung.rung: rung.status for rung in r.rungs},
        "blockingFindings": r.blocking_findings,
        "evidencePath": r.evidence_path,
    }


@life_ladder_router.get("/rungs/{rung}")
async def rung_detail(rung: str) -> Dict[str, Any]:
    """Return a single rung result (L, I, F, or E) from the last probe."""
    rung_key = rung.strip().upper()
    if rung_key not in _VALID_RUNGS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_event(
                "INVALID_RUNG",
                f"Rung must be one of {sorted(_VALID_RUNGS)}; got '{rung}'",
                "LIFE-RUNG",
            ),
        )
    if _last_result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_event(
                "NO_PROBE_RESULT",
                "No Life Ladder probe has run in this process",
                "LIFE-RUNG",
            ),
        )
    for r in _last_result.rungs:
        if r.rung == rung_key:
            return {
                "rung": r.rung,
                "name": r.name,
                "status": r.status,
                "healthy": r.healthy,
                "findings": r.findings,
                "metrics": r.metrics,
            }
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=error_event(
            "RUNG_NOT_FOUND",
            f"Rung '{rung_key}' not present in last probe result",
            "LIFE-RUNG",
        ),
    )
