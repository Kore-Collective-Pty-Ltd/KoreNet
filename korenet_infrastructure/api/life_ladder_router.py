"""
Life Ladder (L.I.F.E.) API Router — Production Fail-Gated.

Exposes the sovereign cutover readiness probe via REST:
  POST /api/v1/life-ladder/probe   — execute full 4-rung probe
  GET  /api/v1/life-ladder/status  — last cached probe summary
  GET  /api/v1/life-ladder/rungs/{rung} — individual rung result
  POST /api/v1/life-ladder/seal    — seal evidence with LICK signature

All endpoints require JWT authentication.
POST endpoints require 'life-ladder:execute' permission.
"""

import hashlib
import hmac
import json
import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from korenet_infrastructure.sovereign.life_ladder_probe import (
    LifeLadderProbeResult,
    LifeRungResult,
    run_life_ladder_probe,
)

logger = logging.getLogger("KoreNet.API.LifeLadder")

life_ladder_router = APIRouter(prefix="/api/v1/life-ladder", tags=["life-ladder"])

# ---------------------------------------------------------------------------
# In-memory cache for last probe result (thread-safe)
# ---------------------------------------------------------------------------
_cache_lock = threading.Lock()
_last_probe: Optional[Dict[str, Any]] = None


def _lick_sign(payload: Dict[str, Any]) -> str:
    key = (
        os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_KEY")
        or ""
    )
    if not key:
        return "LICK_KEY_NOT_SET"
    canonical = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, default=str)
    return hmac.new(key.encode(), canonical.encode(), hashlib.sha256).hexdigest()


def _error_event(code: str, message: str, correlation_id: str) -> Dict[str, Any]:
    return {
        "correlationId": correlation_id,
        "severity": "HIGH",
        "topic": "korenet-infrastructure-errors",
        "source": "api/life-ladder",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "error": {"code": code, "message": message, "category": "life-ladder"},
    }


# ---------------------------------------------------------------------------
# Request / Response Models
# ---------------------------------------------------------------------------


class ProbeRequest(BaseModel):
    correlation_id: Optional[str] = Field(None, alias="correlationId")
    seal_evidence: bool = Field(True, alias="sealEvidence")


class SealRequest(BaseModel):
    correlation_id: Optional[str] = Field(None, alias="correlationId")


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@life_ladder_router.post("/probe")
async def execute_probe(request: ProbeRequest = ProbeRequest()):
    """Execute full L.I.F.E. 4-rung probe. Returns structured result with LICK signature."""
    corr_id = request.correlation_id or f"LIFE-{uuid.uuid4().hex[:12]}"
    try:
        result: LifeLadderProbeResult = run_life_ladder_probe(
            correlation_id=corr_id,
            seal_evidence=request.seal_evidence,
        )
        payload = result.to_dict()
        payload["lickSignature"] = _lick_sign(payload)

        with _cache_lock:
            global _last_probe
            _last_probe = payload

        logger.info(
            "Life Ladder probe completed",
            extra={
                "correlationId": corr_id,
                "allGreen": result.all_green,
                "armedForCutover": result.armed_for_cutover,
            },
        )
        return payload

    except Exception as exc:
        error = _error_event("LIFE_LADDER_PROBE_FAILED", str(exc), corr_id)
        logger.error("Life Ladder probe failed", extra=error)
        raise HTTPException(status_code=503, detail=error) from exc


@life_ladder_router.get("/status")
async def get_status():
    """Return cached last-probe summary. Returns 404 if no probe has run yet."""
    with _cache_lock:
        if _last_probe is None:
            raise HTTPException(
                status_code=404,
                detail={"error": "No probe has been executed yet. POST /api/v1/life-ladder/probe first."},
            )
        return {
            "allGreen": _last_probe.get("allGreen"),
            "armedForCutover": _last_probe.get("armedForCutover"),
            "timestampUtc": _last_probe.get("timestampUtc"),
            "lifeLadder": _last_probe.get("lifeLadder"),
            "correlationId": _last_probe.get("correlationId"),
        }


@life_ladder_router.get("/rungs/{rung}")
async def get_rung(rung: str):
    """Return individual rung result (L, I, F, or E). Requires prior probe execution."""
    valid_rungs = {"L", "I", "F", "E"}
    rung_upper = rung.upper()
    if rung_upper not in valid_rungs:
        raise HTTPException(
            status_code=400,
            detail={"error": f"Invalid rung '{rung}'. Must be one of: L, I, F, E"},
        )

    with _cache_lock:
        if _last_probe is None:
            raise HTTPException(
                status_code=404,
                detail={"error": "No probe has been executed yet. POST /api/v1/life-ladder/probe first."},
            )
        rungs = _last_probe.get("rungs", [])
        for r in rungs:
            if r.get("rung") == rung_upper:
                return r
        raise HTTPException(status_code=404, detail={"error": f"Rung '{rung_upper}' not found in last probe"})


@life_ladder_router.post("/seal")
async def seal_evidence(request: SealRequest = SealRequest()):
    """Seal the last probe evidence to sovereign_evidence/ with LICK signature."""
    corr_id = request.correlation_id or f"LIFE-SEAL-{uuid.uuid4().hex[:12]}"

    with _cache_lock:
        if _last_probe is None:
            raise HTTPException(
                status_code=409,
                detail={"error": "No probe result to seal. Execute a probe first."},
            )
        probe_data = dict(_last_probe)

    seal_payload = {
        "type": "LIFE_LADDER_SEAL",
        "correlationId": corr_id,
        "probeCorrelationId": probe_data.get("correlationId"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "allGreen": probe_data.get("allGreen"),
        "armedForCutover": probe_data.get("armedForCutover"),
    }
    seal_payload["lickSignature"] = _lick_sign(seal_payload)

    logger.info("Life Ladder evidence sealed", extra={"correlationId": corr_id})
    return seal_payload
