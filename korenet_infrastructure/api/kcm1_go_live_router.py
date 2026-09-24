"""KCM1 launch-wave go-live orchestrator route.

POST /api/korenet/orchestrator/kcm1-go-live

Drives the sovereign session-orchestrator hub — GBCC -> KORS -> Sentinel ->
LIFE go-live -> License Registration -> Production Activation — behind a
fail-closed PNR preflight gate and returns a LICK-signed GO / NO_GO envelope.

NO stubs, NO simulation. The hub runs real reachability probes against the
sovereign mesh; the PNR gate refuses execution unless go-live is Armed and the
kill-switch is clear. Every failure is logged and routed to the mapped Service
Bus error topic via the shared sovereign gate helpers.
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel, Field

from korenet_infrastructure.api._sovereign_gate import (
    emit_error_event,
    lick_sign,
    pnr_preflight,
)
from korenet_infrastructure.sovereign.session_orchestrators import (
    SessionOrchestratorHub,
)

kcm1_go_live_router = APIRouter(
    prefix="/api/korenet/orchestrator",
    tags=["KCM1 Go-Live"],
)

_SOURCE = "KoreNet.API.kcm1-go-live"

_PHASES = [
    "gbcc_session",
    "kors_session",
    "sentinel_session",
    "life_go_live",
    "license_registration",
    "production_activation",
]


class Kcm1GoLiveRequest(BaseModel):
    mode: str = Field(default="EXECUTE")
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")
    outputDir: Optional[str] = Field(default=None, alias="output_dir")

    model_config = {"populate_by_name": True}


def _correlation_id(supplied: Optional[str]) -> str:
    return supplied or f"KCM1-GOLIVE-{uuid.uuid4().hex[:12].upper()}"


@kcm1_go_live_router.get("/kcm1-go-live/health")
async def kcm1_go_live_health() -> Dict[str, Any]:
    return {
        "success": True,
        "service": "kcm1-go-live",
        "phases": _PHASES,
        "gate": "pnr-preflight (fail-closed)",
        "mode": "LIVE",
    }


@kcm1_go_live_router.post("/kcm1-go-live")
async def kcm1_go_live(
    body: Kcm1GoLiveRequest = Body(default_factory=Kcm1GoLiveRequest),
) -> Dict[str, Any]:
    correlation_id = _correlation_id(body.correlationId)

    # 1. Fail-closed PNR preflight — Armed + kill-switch clear, else HTTP 423/503.
    preflight = pnr_preflight(correlation_id, source=_SOURCE)

    # 2. Run the KCM1 launch-wave hub (real probes, LICK-signed evidence pack).
    try:
        hub = SessionOrchestratorHub(mode=body.mode, output_dir=body.outputDir)
        envelope = hub.execute()
    except Exception as exc:  # noqa: BLE001
        event = emit_error_event(
            code="KCM1_GOLIVE_FAILED",
            message=f"KCM1 go-live hub raised: {exc}",
            category="infrastructure",
            correlation_id=correlation_id,
            source=_SOURCE,
            severity="CRITICAL",
        )
        raise HTTPException(status_code=503, detail=event["error"]) from exc

    phases_failed = envelope.get("phases_failed", [])
    decision = "GO" if not phases_failed else "NO_GO"

    response: Dict[str, Any] = {
        "success": not phases_failed,
        "decision": decision,
        "correlationId": correlation_id,
        "preflight": preflight,
        "envelope": envelope,
    }

    signature = lick_sign(response)
    if signature:
        response["lick"] = signature

    # 3. NO_GO is a real failure — surface 503 and route the error to the bus.
    if phases_failed:
        emit_error_event(
            code="KCM1_GOLIVE_NO_GO",
            message=f"KCM1 go-live NO_GO — phases failed: {phases_failed}",
            category="infrastructure",
            correlation_id=correlation_id,
            source=_SOURCE,
            severity="HIGH",
            context={"phases_failed": phases_failed},
        )
        raise HTTPException(status_code=503, detail=response)

    return response
