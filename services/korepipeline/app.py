"""korepipeline — Kore Financial Pipeline control plane (KoreID/AML + gate).

A thin, fail-closed HTTP surface over the pipeline validator
(``kore_financial_pipeline``) and the integration controls
(``kore_pipeline_integration``): validate a KoreID/AML object, produce an AML
clearance decision, run independent sanctions/PEP screening, and evaluate the
settlement pre-routing gate. Shadow-mode: it validates, screens and decides — it
moves no money, touches no vault, executes no settlement.

Screening uses an in-memory StaticScreeningProvider seeded per-request for
dev/test ONLY; a live sanctions/PEP provider is a separate, gated integration
(no real list data is bundled here). All doctrine violations return an explicit
error (NO_SILENT_FAILURES).
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any, Dict, List, Mapping, Optional

# Canonical payment-truth controls (services/shared), optional import: the
# gate verdict is an internal outcome that can advance routing — it is now
# preceded by a durable InternalOutcomeDecision. When shared modules are not
# shipped in the image the decision recorder degrades to a logged no-op
# (the gate itself remains fail-closed on its own verdicts).
_shared_dir = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "shared")
)
if _shared_dir not in sys.path:
    sys.path.insert(0, _shared_dir)
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - shared not shipped in image
    _tw = None

from fastapi import FastAPI
from kore_financial_pipeline import KoreFinancialPipelineError, KoreIdAmlValidator
from kore_pipeline_integration import (
    NullScreeningProvider,
    SettlementPreRoutingGate,
    StaticScreeningProvider,
)
from kore_pipeline_reporting import (
    PipelineReporter,
    PipelineTraceRecord,
    StageRecord,
    StageStatus,
)
from kore_pipeline_risk import DynamicRiskEngine
from pydantic import BaseModel, Field

VERSION = "1.0.0"
SERVICE = "korepipeline"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)


def _event(subject: str, body: Mapping[str, Any]) -> None:
    _log.info(
        json.dumps(
            {"korenet_event": {"eventType": subject, **dict(body)}, "service": SERVICE}
        )
    )


VALIDATOR = KoreIdAmlValidator()
RISK_ENGINE = DynamicRiskEngine(validator=VALIDATOR)

# Durable internal-outcome decisions for gate verdicts
# (KOREPIPELINE_DECISION_LOG_PATH; in-memory only when unset/unavailable).
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KOREPIPELINE_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:korepipeline",
    )
    if _tw is not None
    else None
)


def _record_gate_decision(result: Any, kore_id: str) -> None:
    """Record the pre-routing gate verdict as an InternalOutcomeDecision.

    The verdict is an internal opinion for routing scope only — it is NOT
    settlement evidence and never satisfies beneficiary_credit/end_to_end.
    BLOCKED/HOLD_FOR_REVIEW record fail_closed; CLEARED records
    accept_for_purpose citing the gate anchor. Recording failure never
    changes the gate's own fail-closed verdict (audit, not a gate).
    """
    if _DECISIONS is None:
        return
    may_route = bool(getattr(result, "may_route", False))
    outcome = getattr(getattr(result, "outcome", None), "value", None) or str(
        getattr(result, "outcome", "")
    )
    _DECISIONS.record(
        scope=f"korepipeline:gate:{kore_id}",
        decision="accept_for_purpose" if may_route else "fail_closed",
        rule_id="KORENET.PIPELINE.PRE_ROUTING_GATE",
        evidence_ref=str(getattr(result, "anchor", "") or f"gate:{outcome}"),
        next_authorised_action="route_to_rail" if may_route else "hold_or_block",
    )

app = FastAPI(
    title="KoreNet Financial Pipeline",
    version=VERSION,
    description="KoreID/AML validation, screening & settlement pre-routing gate (shadow-mode).",
)


def _err(status: int, code: str, message: str) -> Any:
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status,
        content={"error": code, "message": message, "service": SERVICE},
    )


@app.exception_handler(KoreFinancialPipelineError)
async def _pipe_err(_req: Any, exc: KoreFinancialPipelineError) -> Any:  # noqa: ANN401
    return _err(422, "pipeline_error", str(exc))


# --------------------------------------------------------------------- health
@app.get("/healthz")
def healthz() -> Dict[str, Any]:
    return {"status": "LIVE", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {
        "status": "READY",
        "service": SERVICE,
        "version": VERSION,
        "screening": "static-dev-only (live provider gated)",
    }


# --------------------------------------------------------------------- models
class KoreAmlRequest(BaseModel):
    """The KoreID / AML data object (board-spec schema)."""

    model_config = {"extra": "allow"}
    koreId: str
    entityType: str
    legalName: str
    jurisdiction: str
    account: Dict[str, Any]
    transaction: Dict[str, Any]
    routing: Dict[str, Any]
    risk: Dict[str, Any]
    compliance: Dict[str, Any]


class ScreeningLists(BaseModel):
    sanctioned_names: List[str] = Field(default_factory=list)
    pep_names: List[str] = Field(default_factory=list)
    high_risk_countries: List[str] = Field(default_factory=list)


class GateRequest(BaseModel):
    object: KoreAmlRequest
    settlement_amount: Optional[str] = None
    settlement_currency: Optional[str] = None
    # optional in-memory screening lists (dev/test only); omit to skip screening
    screening: Optional[ScreeningLists] = None
    # opt-in independent dynamic-risk cross-check against the declared riskScore
    use_risk: bool = False


class TraceRequest(BaseModel):
    object: KoreAmlRequest
    settlement_id: Optional[str] = None
    # optional in-memory screening lists (dev/test only); omit to skip screening
    screening: Optional[ScreeningLists] = None


def _provider(screening: Optional["ScreeningLists"]):
    if screening is None:
        return NullScreeningProvider()
    return StaticScreeningProvider(
        sanctioned_names=screening.sanctioned_names,
        pep_names=screening.pep_names,
        high_risk_countries=screening.high_risk_countries,
    )


# --------------------------------------------------------------------- endpoints
@app.post("/api/v1/koreaml/validate")
def validate(req: KoreAmlRequest) -> Dict[str, Any]:
    obj = VALIDATOR.validate(req.model_dump())
    return {"valid": True, "object": obj.as_dict()}


@app.post("/api/v1/koreaml/assess")
def assess(req: KoreAmlRequest) -> Dict[str, Any]:
    d = VALIDATOR.assess(req.model_dump())
    _event("pipeline.aml.assessed", {"clearance": d.clearance.value})
    return d.as_dict()


@app.post("/api/v1/risk/assess")
def risk_assess(req: KoreAmlRequest) -> Dict[str, Any]:
    """Independent dynamic-risk score for a KoreID/AML object (explainable factors)."""
    a = RISK_ENGINE.assess(req.model_dump())
    _event(
        "pipeline.risk.assessed",
        {"band": a.band.value, "score": str(a.score), "anchor": a.anchor},
    )
    return a.as_dict()


@app.post("/api/v1/gate/pre-routing")
def pre_routing(req: GateRequest) -> Dict[str, Any]:
    if req.screening is not None:
        provider = StaticScreeningProvider(
            sanctioned_names=req.screening.sanctioned_names,
            pep_names=req.screening.pep_names,
            high_risk_countries=req.screening.high_risk_countries,
        )
    else:
        provider = NullScreeningProvider()
    gate = SettlementPreRoutingGate(
        validator=VALIDATOR,
        screening_provider=provider,
        risk_engine=RISK_ENGINE if req.use_risk else None,
    )
    result = gate.evaluate(
        req.object.model_dump(),
        settlement_amount=req.settlement_amount,
        settlement_currency=req.settlement_currency,
    )
    _record_gate_decision(result, req.object.koreId)
    _event(
        "pipeline.gate.evaluated",
        {"outcome": result.outcome.value, "may_route": result.may_route},
    )
    return result.as_dict()


@app.post("/api/v1/pipeline/trace")
def pipeline_trace(req: TraceRequest) -> Dict[str, Any]:
    """Reporting stage: build the full, KoreID-anchored end-to-end pipeline trace.

    Runs validate + AML assess + independent screening + the pre-routing gate and
    stitches every stage's anchor into one verifiable record. Read-only: no money
    movement, no settlement is initiated (pass an already-created settlement id to
    have it recorded on the settlement stage).
    """
    reporter = PipelineReporter(
        gate=SettlementPreRoutingGate(
            validator=VALIDATOR, screening_provider=_provider(req.screening)
        )
    )
    settlement = (
        type("S", (), {"id": req.settlement_id})() if req.settlement_id else None
    )
    record = reporter.build_trace(req.object.model_dump(), settlement=settlement)
    _event(
        "pipeline.trace.built",
        {"overall": record.overall.value, "anchor": record.anchor},
    )
    return record.as_dict()


@app.post("/api/v1/pipeline/trace/verify")
def pipeline_trace_verify(record: Dict[str, Any]) -> Dict[str, Any]:
    """Recompute a trace's reporting anchor to confirm the chain is untampered."""
    try:
        stages = tuple(
            StageRecord(
                stage=s["stage"],
                status=StageStatus(s["status"]),
                anchor=s["anchor"],
                detail=s.get("detail", ""),
                refs=tuple(s.get("refs", [])),
            )
            for s in record.get("stages", [])
        )
        rec = PipelineTraceRecord(
            kore_id=record["koreId"],
            overall=StageStatus(record["overall"]),
            stages=stages,
            trace_chain=tuple(record.get("traceChain", [])),
            anchor=record["anchor"],
        )
    except (KeyError, ValueError, TypeError):
        return {"verified": False, "reason": "malformed trace record"}
    verified = PipelineReporter().verify(rec)
    return {"verified": verified, "anchor": rec.anchor}
