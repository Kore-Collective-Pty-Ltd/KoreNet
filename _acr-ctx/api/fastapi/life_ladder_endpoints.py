"""LIFE ladder (L/I/F/E) probe endpoints - fail-closed sovereign readiness gate."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, Header, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/sovereign/life-ladder", tags=["LIFE Ladder"])

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))


class LifeRungSummary(BaseModel):
    rung: str
    name: str
    status: str
    healthy: bool
    findings: list[str] = Field(default_factory=list)


class LifeLadderProbeResponse(BaseModel):
    correlationId: str
    timestampUtc: str
    allGreen: bool
    armedForCutover: bool
    lifeLadder: Dict[str, str]
    rungs: list[LifeRungSummary]
    blockingFindings: list[str]
    evidencePath: str = ""


def _run_probe(
    *,
    correlation_id: Optional[str],
    allow_amber: bool,
) -> LifeLadderProbeResponse:
    from korenet_infrastructure.sovereign.life_ladder_probe import (
        bootstrap_life_ladder_env,
        run_life_ladder_probe,
    )

    env = dict(os.environ)
    bootstrap_life_ladder_env(env)
    if allow_amber:
        env["LIFE_ALLOW_AMBER"] = "1"

    result = run_life_ladder_probe(
        correlation_id=correlation_id,
        env=env,
        seal_evidence=True,
    )
    payload = result.to_dict()
    return LifeLadderProbeResponse(
        correlationId=str(payload.get("correlationId", "")),
        timestampUtc=str(payload.get("timestampUtc", "")),
        allGreen=bool(payload.get("allGreen")),
        armedForCutover=bool(payload.get("armedForCutover")),
        lifeLadder=dict(payload.get("lifeLadder") or {}),
        rungs=[LifeRungSummary(**r) for r in payload.get("rungs", [])],
        blockingFindings=list(payload.get("blockingFindings") or []),
        evidencePath=str(payload.get("evidencePath") or ""),
    )


@router.get("/probe", response_model=LifeLadderProbeResponse)
async def life_ladder_probe(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
    allow_amber: bool = Query(default=False, alias="allowAmber"),
    x_correlation_id: Optional[str] = Header(default=None, alias="X-Correlation-Id"),
) -> LifeLadderProbeResponse:
    corr = correlation_id or x_correlation_id
    return _run_probe(correlation_id=corr, allow_amber=allow_amber)


@router.get("/health")
async def life_ladder_health(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
    x_correlation_id: Optional[str] = Header(default=None, alias="X-Correlation-Id"),
) -> Dict[str, Any]:
    corr = correlation_id or x_correlation_id
    probe = _run_probe(correlation_id=corr, allow_amber=False)
    status = "healthy" if probe.armedForCutover else "blocked"
    body: Dict[str, Any] = {
        "service": "life-ladder",
        "status": status,
        "allGreen": probe.allGreen,
        "armedForCutover": probe.armedForCutover,
        "lifeLadder": probe.lifeLadder,
        "blockingFindings": probe.blockingFindings[:10],
        "correlationId": probe.correlationId,
    }
    if probe.armedForCutover:
        return body
    return JSONResponse(status_code=503, content=body)
