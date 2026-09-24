"""koresettle — Settlement Modernization control plane (Top-50 #21–#30).

A thin, fail-closed HTTP surface over ``settlement_modernization.SettlementEngine``
(services/shared). It governs the settlement lifecycle and records an immutable,
double-anchored trace of every state change. It does NOT move money — settlement
release, ledger posting and payment execution remain gated in their own systems
(shadow-mode / NO_DIRECT_PAYMENT_EXECUTION_BYPASS).

Every authoritative action emits a mandatory structured event to stdout
(NO_EVENT_NO_ACTION); production wiring forwards these to Azure Service Bus.
All doctrine violations return an explicit error (NO_SILENT_FAILURES).
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any, Dict, List, Mapping, Optional

import settlement_modernization as sm
from fastapi import Body, FastAPI, HTTPException
from kore_pipeline_integration import (
    GateBlockedError,
    GatedSettlementInitiator,
    NullScreeningProvider,
    SettlementPreRoutingGate,
    StaticScreeningProvider,
)
from pydantic import BaseModel, Field
from settlement_modernization import (
    Decision,
    ExposureBreach,
    GovernanceGate,
    GovernanceRejected,
    IllegalTransition,
    Priority,
    SettlementEngine,
    SettlementError,
    SettlementState,
)

VERSION = "1.0.0"
SERVICE = "koresettle"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)

# ---------------------------------------------------- optional Service Bus fabric
_SB_FQDN = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
_SB_TOPIC = os.getenv("KORESETTLE_EVENT_TOPIC", "settlement-events").strip()
_sb_sender = None


def _init_bus() -> None:
    global _sb_sender
    if not _SB_FQDN:
        return
    try:
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient

        client = ServiceBusClient(_SB_FQDN, DefaultAzureCredential())
        _sb_sender = client.get_topic_sender(topic_name=_SB_TOPIC)
        _log.info(
            json.dumps(
                {
                    "korenet_event": {
                        "eventType": "koresettle.bus.connected",
                        "topic": _SB_TOPIC,
                    },
                    "service": SERVICE,
                }
            )
        )
    except Exception as exc:  # bus is optional; never block startup
        _log.warning(
            json.dumps(
                {
                    "korenet_event": {
                        "eventType": "koresettle.bus.unavailable",
                        "reason": str(exc),
                    },
                    "service": SERVICE,
                }
            )
        )
        _sb_sender = None


_init_bus()


def _event_sink(subject: str, body: Mapping[str, Any]) -> None:
    """Authoritative event emission: structured JSON to stdout (never raises)."""
    event = {"eventType": subject, **dict(body)}
    _log.info(
        json.dumps({"korenet_event": event, "service": SERVICE, "version": VERSION})
    )
    if _sb_sender is not None:
        try:
            from azure.servicebus import ServiceBusMessage

            _sb_sender.send_messages(
                ServiceBusMessage(json.dumps(event), subject=subject)
            )
        except Exception as exc:  # transient bus issues must not fail the action
            _log.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "koresettle.bus.publish_failed",
                            "reason": str(exc),
                        },
                        "service": SERVICE,
                    }
                )
            )


ENGINE = SettlementEngine(event_sink=_event_sink)

app = FastAPI(
    title="KoreNet Settlement Modernization",
    version=VERSION,
    description="Governed, fail-closed settlement lifecycle (Top-50 #21–#30).",
)


# ----------------------------------------------------------------- error mapping
@app.exception_handler(IllegalTransition)
async def _illegal(_req: Any, exc: IllegalTransition) -> Any:  # noqa: ANN401
    return _err(409, "illegal_transition", str(exc))


@app.exception_handler(GovernanceRejected)
async def _gov(_req: Any, exc: GovernanceRejected) -> Any:  # noqa: ANN401
    return _err(403, "governance_rejected", str(exc))


@app.exception_handler(ExposureBreach)
async def _exp(_req: Any, exc: ExposureBreach) -> Any:  # noqa: ANN401
    return _err(409, "exposure_breach", str(exc))


@app.exception_handler(SettlementError)
async def _settle_err(_req: Any, exc: SettlementError) -> Any:  # noqa: ANN401
    return _err(422, "settlement_error", str(exc))


@app.exception_handler(GateBlockedError)
async def _gate_blocked(_req: Any, exc: GateBlockedError) -> Any:  # noqa: ANN401
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=409,
        content={
            "error": "gate_blocked",
            "message": str(exc),
            "service": SERVICE,
            "gate": exc.result.as_dict(),
        },
    )


def _err(status: int, code: str, message: str) -> Any:
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status,
        content={"error": code, "message": message, "service": SERVICE},
    )


# ------------------------------------------------------------------- health
@app.get("/healthz")
def healthz() -> Dict[str, Any]:
    return {"status": "LIVE", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {
        "status": "READY",
        "service": SERVICE,
        "version": VERSION,
        "settlements": len(ENGINE.machine.all()),
        "queue_depth": len(ENGINE.queue),
        "bus": bool(_sb_sender),
    }


# ------------------------------------------------------------------- models
class InitiateRequest(BaseModel):
    debtor: str = Field(..., description="Debtor KoreID")
    creditor: str = Field(..., description="Creditor KoreID")
    amount: str = Field(..., description="Decimal amount as string")
    currency: str = Field(..., min_length=3, max_length=3)
    corridor: str
    rail: str
    priority: str = "NORMAL"
    uetr: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ScreeningListsModel(BaseModel):
    sanctioned_names: List[str] = Field(default_factory=list)
    pep_names: List[str] = Field(default_factory=list)
    high_risk_countries: List[str] = Field(default_factory=list)


class GatedInitiateRequest(BaseModel):
    """Initiate a settlement ONLY if the KoreID/AML pre-routing gate clears."""

    object: Dict[str, Any] = Field(..., description="KoreID / AML data object")
    corridor: str
    rail: str
    priority: str = "NORMAL"
    uetr: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    screening: Optional[ScreeningListsModel] = None


class RefRequest(BaseModel):
    actor: str
    reference_id: str


class ActorReason(BaseModel):
    actor: str
    reason: str


class DecisionModel(BaseModel):
    domain: str
    passed: bool
    reason: str = ""


class ReleaseRequest(BaseModel):
    actor: str
    funding_id: str
    funding: DecisionModel
    compliance: DecisionModel
    risk: DecisionModel


class LegModel(BaseModel):
    creditor: str
    amount: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SplitRequest(BaseModel):
    legs: List[LegModel]


class OptimizeRequest(BaseModel):
    settlement_ids: List[str]


class ObligationModel(BaseModel):
    id: str
    debtor: str
    creditor: str
    amount: str


class GridlockRequest(BaseModel):
    obligations: List[ObligationModel]
    liquidity: Dict[str, str]
    apply_netting: bool = True


class LimitRequest(BaseModel):
    scope_key: str
    limit: str


class SlaTargetRequest(BaseModel):
    scope: str
    to_state: str
    max_seconds: int


# ---------------------------------------------------------------- lifecycle API
@app.post("/api/v1/settlements", status_code=201)
def initiate(req: InitiateRequest) -> Dict[str, Any]:
    inst = ENGINE.initiate(
        debtor=req.debtor,
        creditor=req.creditor,
        amount=req.amount,
        currency=req.currency,
        corridor=req.corridor,
        rail=req.rail,
        priority=req.priority,
        uetr=req.uetr,
        metadata=req.metadata,
    )
    return inst.as_dict()


@app.post("/api/v1/settlements/gated", status_code=201)
def initiate_gated(req: GatedInitiateRequest) -> Dict[str, Any]:
    """AML-gated initiation: the KoreID/AML pre-routing gate MUST clear first.

    The gate validates the object, runs independent sanctions/PEP screening and
    cross-checks the declared compliance; only a CLEARED outcome reaches
    ``SettlementEngine.initiate``. HOLD_FOR_REVIEW / BLOCKED fail-closed (HTTP 409)
    and no settlement is created. Real sanctions/PEP list data stays gated; the
    optional in-memory ``screening`` lists are for dev/test only.
    """
    if req.screening is not None:
        provider = StaticScreeningProvider(
            sanctioned_names=req.screening.sanctioned_names,
            pep_names=req.screening.pep_names,
            high_risk_countries=req.screening.high_risk_countries,
        )
    else:
        provider = NullScreeningProvider()
    initiator = GatedSettlementInitiator(
        ENGINE.initiate,
        gate=SettlementPreRoutingGate(screening_provider=provider),
        event_sink=_event_sink,
    )
    result = initiator.initiate(
        req.object,
        corridor=req.corridor,
        rail=req.rail,
        priority=req.priority,
        uetr=req.uetr,
        metadata=req.metadata,
    )
    return result.as_dict()


@app.get("/api/v1/settlements")
def list_settlements() -> Dict[str, Any]:
    items = [i.as_dict() for i in ENGINE.machine.all()]
    return {"count": len(items), "settlements": items}


@app.get("/api/v1/settlements/{sid}")
def get_settlement(sid: str) -> Dict[str, Any]:
    return ENGINE.machine.get(sid).as_dict()


@app.post("/api/v1/settlements/{sid}/clear")
def clear(sid: str, req: RefRequest) -> Dict[str, Any]:
    return ENGINE.clear(sid, actor=req.actor, clearing_id=req.reference_id).as_dict()


@app.post("/api/v1/settlements/{sid}/reserve")
def reserve(sid: str, req: RefRequest) -> Dict[str, Any]:
    return ENGINE.reserve(
        sid, actor=req.actor, reservation_id=req.reference_id
    ).as_dict()


@app.post("/api/v1/settlements/{sid}/release")
def release(sid: str, req: ReleaseRequest) -> Dict[str, Any]:
    gate = GovernanceGate(
        funding=Decision(**req.funding.model_dump()),
        compliance=Decision(**req.compliance.model_dump()),
        risk=Decision(**req.risk.model_dump()),
    )
    inst = ENGINE.release_to_funded(
        sid, gate, actor=req.actor, funding_id=req.funding_id
    )
    return {"settlement": inst.as_dict(), "gate": gate.as_dict()}


@app.post("/api/v1/settlements/{sid}/settle")
def settle(sid: str, req: RefRequest) -> Dict[str, Any]:
    return ENGINE.settle(sid, actor=req.actor, settlement_id=req.reference_id).as_dict()


@app.post("/api/v1/settlements/{sid}/reconcile")
def reconcile(sid: str, req: RefRequest) -> Dict[str, Any]:
    return ENGINE.reconcile(
        sid, actor=req.actor, reconciliation_id=req.reference_id
    ).as_dict()


@app.post("/api/v1/settlements/{sid}/finalize")
def finalize(sid: str, req: Dict[str, str] = Body(...)) -> Dict[str, Any]:
    actor = req.get("actor")
    if not actor:
        raise SettlementError("actor is required to finalize")
    cert = ENGINE.finalize(sid, actor=actor)
    return {
        "certificate": cert.as_dict(),
        "settlement": ENGINE.machine.get(sid).as_dict(),
    }


@app.post("/api/v1/settlements/{sid}/cancel")
def cancel(sid: str, req: ActorReason) -> Dict[str, Any]:
    return ENGINE.cancel(sid, actor=req.actor, reason=req.reason).as_dict()


@app.post("/api/v1/settlements/{sid}/reject")
def reject(sid: str, req: ActorReason) -> Dict[str, Any]:
    return ENGINE.reject(sid, actor=req.actor, reason=req.reason).as_dict()


@app.get("/api/v1/settlements/{sid}/chain")
def verify_chain(sid: str) -> Dict[str, Any]:
    inst = ENGINE.machine.get(sid)
    return {
        "settlement_id": sid,
        "state": inst.state.value,
        "chain_verified": ENGINE.machine.verify_chain(sid),
        "history_head": inst.latest_anchor(),
        "events": len(inst.history),
    }


@app.get("/api/v1/settlements/{sid}/certificate")
def get_certificate(sid: str) -> Dict[str, Any]:
    cert = ENGINE.finality.certificate(sid)
    if cert is None:
        raise HTTPException(
            status_code=404, detail=f"no finality certificate for {sid}"
        )
    return cert.as_dict()


# --------------------------------------------------------------------- queue API
@app.get("/api/v1/queue")
def queue_snapshot() -> Dict[str, Any]:
    return {
        "depth": len(ENGINE.queue),
        "release_order": ENGINE.queue.releasable_order(),
        "entries": ENGINE.queue.snapshot(),
    }


@app.post("/api/v1/queue/{sid}/hold")
def hold(sid: str, req: Dict[str, str] = Body(default={})) -> Dict[str, Any]:
    ENGINE.queue.hold(sid, reason=req.get("reason", ""))
    _event_sink("settlement.queue.held", {"sid": sid})
    return {"sid": sid, "held": True}


@app.post("/api/v1/queue/{sid}/resume")
def resume(sid: str) -> Dict[str, Any]:
    ENGINE.queue.resume(sid)
    _event_sink("settlement.queue.resumed", {"sid": sid})
    return {"sid": sid, "held": False}


# --------------------------------------------------------------- multi-party API
@app.post("/api/v1/settlements/{sid}/split", status_code=201)
def split(sid: str, req: SplitRequest) -> Dict[str, Any]:
    parent = ENGINE.machine.get(sid)
    legs = [leg.model_dump() for leg in req.legs]
    children = ENGINE.multiparty.split(parent, legs)
    return {
        "parent": parent.id,
        "count": len(children),
        "children": [c.as_dict() for c in children],
    }


# ------------------------------------------------------------- funding / gridlock
@app.post("/api/v1/funding/optimize")
def optimize(req: OptimizeRequest) -> Dict[str, Any]:
    instructions = [ENGINE.machine.get(sid) for sid in req.settlement_ids]
    return ENGINE.funding.optimize(instructions).as_dict()


@app.post("/api/v1/gridlock/resolve")
def resolve_gridlock(req: GridlockRequest) -> Dict[str, Any]:
    obligations = [(o.id, o.debtor, o.creditor, o.amount) for o in req.obligations]
    report = ENGINE.gridlock.resolve(
        obligations, req.liquidity, apply_netting=req.apply_netting
    )
    return report.as_dict()


# ------------------------------------------------------------------ exposure API
@app.post("/api/v1/exposure/limits")
def set_limit(req: LimitRequest) -> Dict[str, Any]:
    ENGINE.exposure.set_limit(req.scope_key, req.limit)
    return {"scope_key": req.scope_key, "limit": req.limit}


@app.get("/api/v1/exposure")
def exposure_snapshot() -> Dict[str, Any]:
    return {"exposure": ENGINE.exposure.snapshot()}


# ----------------------------------------------------------------------- SLA API
@app.post("/api/v1/sla/targets", status_code=201)
def register_sla(req: SlaTargetRequest) -> Dict[str, Any]:
    target = ENGINE.sla.register(req.scope, req.to_state, req.max_seconds)
    return target.as_dict()


@app.get("/api/v1/settlements/{sid}/sla")
def evaluate_sla(sid: str) -> Dict[str, Any]:
    inst = ENGINE.machine.get(sid)
    evals = ENGINE.sla.evaluate(inst)
    return {
        "settlement_id": sid,
        "evaluations": [e.as_dict() for e in evals],
        "any_breached": any(e.breached for e in evals),
    }
