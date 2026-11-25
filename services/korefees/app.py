"""KoreFees — HTTP surface (FastAPI).

Exposes three bounded contexts. Fee math (flat / percentage / tiered) is
exact-decimal; the only value-moving actions are propose-only and gated:

  Schedules ... create / add rule / publish / retire / quote (read-only) / get + audit.
  Assessments  create / add charge / assess (freeze total) / PROPOSE charge
      (gated) / mark charged / waive / get + audit.
  Rebates ..... create / approve / PROPOSE payout (gated) / settle / get + audit.

DOCTRINE — nothing moves value. An assessed set reaches CHARGE_PROPOSED and a
rebate reaches PAYOUT_PROPOSED; the actual collection / payout is a gated
runbook-executor action (CONFIRM RUNBOOK EXECUTION + PNR preflight). All money is
exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# propose/mark-charged/mark-settled transitions are internal outcomes that
# advance workflow — each is preceded by a durable InternalOutcomeDecision.
# These services NEVER hold settlement evidence: payment-adjacent responses
# carry canonicalEvidenceClass=None.
_shared_dir = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "shared")
)
if _shared_dir not in sys.path:
    sys.path.insert(0, _shared_dir)
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - shared not shipped in image
    _tw = None

from domain import (  # noqa: E402
    FeeAssessment,
    FeeDomainError,
    FeeSchedule,
    Rebate,
)
from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from money import Money, MoneyError  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from store import (  # noqa: E402
    ConcurrencyError,
    EventPublisher,
    EventStore,
    Repository,
    emit_error,
)

VERSION = "1.0.0"
SERVICE = "korefees"
CHARGE_RUNBOOK = "RB-FEES-CHARGE-001"
REBATE_RUNBOOK = "RB-FEES-REBATE-001"

app = FastAPI(title="KoreFees", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_schedules = Repository(_store, _publisher, FeeSchedule.rehydrate)
_assessments = Repository(_store, _publisher, FeeAssessment.rehydrate)
_rebates = Repository(_store, _publisher, Rebate.rehydrate)

# Durable internal-outcome decisions (KOREFEES_DECISION_LOG_PATH; in-memory
# only when unset/unavailable). Internal opinions — never settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KOREFEES_DECISION_LOG_PATH", "").strip() or None,
        decider="korenet:korefees",
    )
    if _tw is not None
    else None
)


def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str,
    next_action: str,
) -> Optional[Dict[str, Any]]:
    """Audit decision record; returns the recorded body (None on degrade)."""
    if _DECISIONS is None:
        return None
    try:
        return _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break the API
        return None


def _resolve_recorded_decision(
    decision: Any, *, context: str, scope: str
) -> Dict[str, Any]:
    """Return the durable decision record referenced by ``decision_id``.

    Caller-minted decision fields are never trusted: only the recorded
    record is returned. Anything that does not resolve to a recorded,
    in-scope, non-fail_closed decision fails closed (409/503).
    """
    if _tw is None or _DECISIONS is None:
        raise HTTPException(
            status_code=503, detail="payment-truth controls unavailable"
        )
    try:
        return _DECISIONS.resolve(decision, context=context, scope=scope)
    except _tw.DecisionResolutionError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)


def _cid(x: Optional[str]) -> str:
    return x or str(uuid.uuid4())


def _money(amount: str, currency: str) -> Money:
    try:
        return Money.of(amount, currency)
    except (MoneyError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=f"invalid money: {exc}")


def _gate(runbook_id: str, note: str) -> Dict[str, Any]:
    return {
        "runbookId": runbook_id,
        "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
        "note": note,
    }


@app.middleware("http")
async def correlation_mw(request: Request, call_next):
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    try:
        response = await call_next(request)
    except HTTPException:
        raise
    except Exception as exc:  # pragma: no cover - defensive
        emit_error(
            "infrastructure",
            "UNHANDLED",
            str(exc),
            correlation_id=cid,
            severity="CRITICAL",
        )
        return JSONResponse(
            status_code=500, content={"error": "internal", "correlationId": cid}
        )
    response.headers["X-Correlation-Id"] = cid
    return response


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {
        "status": "ready",
        "service": SERVICE,
        "executionMode": "propose-only",
        "runbooks": [CHARGE_RUNBOOK, REBATE_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class CreateScheduleReq(BaseModel):
    name: str
    currency: str


class AddRuleReq(BaseModel):
    code: str
    method: str
    params: Dict[str, Any]


class QuoteReq(BaseModel):
    code: str
    base: MoneyReq


class ReasonReq(BaseModel):
    reason: str = ""


class CreateAssessmentReq(BaseModel):
    reference: str
    currency: str


class AddChargeReq(BaseModel):
    code: str
    amount: MoneyReq


class ChargedReq(BaseModel):
    charge_reference: str


class CreateRebateReq(BaseModel):
    assessment_id: str
    amount: MoneyReq
    reason: str = ""


class ApproveReq(BaseModel):
    approver: str


class SettledReq(BaseModel):
    settlement_reference: str
    # Must carry ``decision_id`` of a server-recorded outcome decision —
    # caller-minted decision objects are rejected (fail-closed).
    decision: Dict[str, Any]


class OutcomeDecisionReq(BaseModel):
    """Request body for POST /api/v1/outcome-decisions."""

    decision: str
    scope: str
    rule_id: str = ""
    rule_version: str = "1"
    next_authorised_action: str
    evidence_ref: str = ""


# ================================================================= schedules


def _schedule_or_404(sid: str) -> FeeSchedule:
    s = _schedules.load(sid)
    if s is None:
        raise HTTPException(status_code=404, detail="schedule not found")
    return s


@app.post("/api/v1/schedules")
def create_schedule(
    req: CreateScheduleReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        sch, evt = FeeSchedule.create(
            name=req.name, currency=req.currency, correlation_id=cid
        )
    except FeeDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _schedules.save_new(sch.aggregate_id, [evt])
    return sch.snapshot()


@app.post("/api/v1/schedules/{schedule_id}/rules")
def add_rule(
    schedule_id: str, req: AddRuleReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_schedule(
        schedule_id,
        "add_rule",
        _cid(x_correlation_id),
        code=req.code,
        method=req.method,
        params=req.params,
    )


@app.post("/api/v1/schedules/{schedule_id}/publish")
def publish_schedule(
    schedule_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_schedule(schedule_id, "publish", _cid(x_correlation_id))


@app.post("/api/v1/schedules/{schedule_id}/retire")
def retire_schedule(
    schedule_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_schedule(
        schedule_id, "retire", _cid(x_correlation_id), reason=req.reason
    )


@app.post("/api/v1/schedules/{schedule_id}/quote")
def quote_schedule(schedule_id: str, req: QuoteReq) -> Dict[str, Any]:
    sch = _schedule_or_404(schedule_id)
    base = _money(req.base.amount, req.base.currency)
    try:
        fee = sch.quote(req.code, base)
    except FeeDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {
        "scheduleId": schedule_id,
        "code": req.code,
        "base": base.to_dict(),
        "fee": fee.to_dict(),
    }


@app.get("/api/v1/schedules/{schedule_id}")
def get_schedule(schedule_id: str) -> Dict[str, Any]:
    return _schedule_or_404(schedule_id).snapshot()


@app.get("/api/v1/schedules/{schedule_id}/audit")
def schedule_audit(schedule_id: str) -> Dict[str, Any]:
    _schedule_or_404(schedule_id)
    return {"scheduleId": schedule_id, "events": _schedules.audit_trail(schedule_id)}


def _mutate_schedule(
    schedule_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    sch = _schedule_or_404(schedule_id)
    version = sch.version
    try:
        evt = getattr(sch, command)(correlation_id=cid, **kwargs)
        _schedules.append(schedule_id, [evt], version)
    except (FeeDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return sch.snapshot()


# ================================================================= assessments


def _assessment_or_404(aid: str) -> FeeAssessment:
    a = _assessments.load(aid)
    if a is None:
        raise HTTPException(status_code=404, detail="assessment not found")
    return a


@app.post("/api/v1/assessments")
def create_assessment(
    req: CreateAssessmentReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        a, evt = FeeAssessment.create(
            reference=req.reference, currency=req.currency, correlation_id=cid
        )
    except FeeDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _assessments.save_new(a.aggregate_id, [evt])
    return a.snapshot()


@app.post("/api/v1/assessments/{assessment_id}/charges")
def add_charge(
    assessment_id: str,
    req: AddChargeReq,
    x_correlation_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    amount = _money(req.amount.amount, req.amount.currency)
    return _mutate_assessment(
        assessment_id,
        "add_charge",
        _cid(x_correlation_id),
        code=req.code,
        amount=amount,
    )


@app.post("/api/v1/assessments/{assessment_id}/assess")
def assess(
    assessment_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_assessment(assessment_id, "assess", _cid(x_correlation_id))


@app.post("/api/v1/assessments/{assessment_id}/propose-charge")
def propose_charge(
    assessment_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_assessment(
        assessment_id,
        "propose_charge",
        _cid(x_correlation_id),
        runbook_id=CHARGE_RUNBOOK,
    )
    _record_decision(
        scope=f"korefees:assessment:{assessment_id}",
        decision="accept_for_purpose",
        rule_id="fees.propose-charge",
        evidence_ref=CHARGE_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before charging",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        CHARGE_RUNBOOK,
        "Fee collection is not executed here — confirm the runbook to charge.",
    )
    return snap


@app.post("/api/v1/assessments/{assessment_id}/charged")
def mark_charged(
    assessment_id: str, req: ChargedReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_assessment(
        assessment_id,
        "mark_charged",
        _cid(x_correlation_id),
        charge_reference=req.charge_reference,
    )
    # charge_reference is a caller-supplied internal claim — this service
    # never sees settlement evidence, so the honest label is null.
    _record_decision(
        scope=f"korefees:assessment:{assessment_id}",
        decision="accept_for_purpose",
        rule_id="fees.mark-charged",
        evidence_ref=req.charge_reference or "unspecified",
        next_action="reconcile against settlement evidence via korerecon",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "charged status is an internal claim against caller-supplied "
        "reference — not verified settlement or beneficiary credit evidence"
    )
    return snap


@app.post("/api/v1/assessments/{assessment_id}/waive")
def waive(
    assessment_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_assessment(
        assessment_id, "waive", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/assessments/{assessment_id}")
def get_assessment(assessment_id: str) -> Dict[str, Any]:
    return _assessment_or_404(assessment_id).snapshot()


@app.get("/api/v1/assessments/{assessment_id}/audit")
def assessment_audit(assessment_id: str) -> Dict[str, Any]:
    _assessment_or_404(assessment_id)
    return {
        "assessmentId": assessment_id,
        "events": _assessments.audit_trail(assessment_id),
    }


def _mutate_assessment(
    assessment_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    a = _assessment_or_404(assessment_id)
    version = a.version
    try:
        evt = getattr(a, command)(correlation_id=cid, **kwargs)
        _assessments.append(assessment_id, [evt], version)
    except (FeeDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return a.snapshot()


# ================================================================= rebates


def _rebate_or_404(rid: str) -> Rebate:
    r = _rebates.load(rid)
    if r is None:
        raise HTTPException(status_code=404, detail="rebate not found")
    return r


@app.post("/api/v1/rebates")
def create_rebate(
    req: CreateRebateReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    amount = _money(req.amount.amount, req.amount.currency)
    try:
        r, evt = Rebate.create(
            assessment_id=req.assessment_id,
            amount=amount,
            reason=req.reason,
            correlation_id=cid,
        )
    except FeeDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _rebates.save_new(r.aggregate_id, [evt])
    return r.snapshot()


@app.post("/api/v1/rebates/{rebate_id}/approve")
def approve_rebate(
    rebate_id: str, req: ApproveReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_rebate(
        rebate_id, "approve", _cid(x_correlation_id), approver=req.approver
    )


@app.post("/api/v1/rebates/{rebate_id}/propose-payout")
def propose_payout(
    rebate_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_rebate(
        rebate_id, "propose_payout", _cid(x_correlation_id), runbook_id=REBATE_RUNBOOK
    )
    recorded = _record_decision(
        scope=f"korefees:rebate:{rebate_id}",
        decision="accept_for_purpose",
        rule_id="fees.propose-payout",
        evidence_ref=REBATE_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before payout",
    )
    if recorded:
        snap["decisionId"] = recorded["decision_id"]
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        REBATE_RUNBOOK,
        "Rebate payout is not executed here — confirm the runbook to pay out.",
    )
    return snap


@app.post("/api/v1/outcome-decisions")
def record_outcome_decision(
    req: OutcomeDecisionReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    """Record a durable InternalOutcomeDecision (KoreID-chained, JSONL).

    This is the ONLY way a ``decision_id`` becomes resolvable by the guarded
    completion endpoints (``/rebates/{id}/settled``) — decisions are never
    minted inline on the completion call itself. Use the aggregate scope
    (e.g. ``korefees:rebate:{id}``) so the decision binds to the object it
    authorises.
    """
    if _DECISIONS is None or not _DECISIONS.available:
        raise HTTPException(
            status_code=503, detail="payment-truth controls unavailable"
        )
    try:
        return _DECISIONS.record(
            scope=req.scope,
            decision=req.decision,
            rule_id=req.rule_id,
            rule_version=req.rule_version,
            next_authorised_action=req.next_authorised_action,
            evidence_ref=req.evidence_ref,
            strict=True,
        )
    except RuntimeError as exc:
        detail = str(exc)
        status = 422 if "rejected" in detail else 503
        raise HTTPException(status_code=status, detail=detail)


@app.post("/api/v1/rebates/{rebate_id}/settled")
def settle_rebate(
    rebate_id: str, req: SettledReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    recorded = _resolve_recorded_decision(
        req.decision,
        context="rebate.mark_settled",
        scope=f"korefees:rebate:{rebate_id}",
    )
    snap = _mutate_rebate(
        rebate_id,
        "mark_settled",
        _cid(x_correlation_id),
        settlement_reference=req.settlement_reference,
    )
    _record_decision(
        scope=f"korefees:rebate:{rebate_id}",
        decision="accept_for_purpose",
        rule_id="fees.mark-settled",
        evidence_ref=req.settlement_reference or "unspecified",
        next_action="reconcile against settlement evidence via korerecon",
    )
    snap["decisionId"] = recorded["decision_id"]
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "settled status is an internal claim against caller-supplied "
        "reference — not verified settlement or beneficiary credit evidence"
    )
    return snap


@app.get("/api/v1/rebates/{rebate_id}")
def get_rebate(rebate_id: str) -> Dict[str, Any]:
    return _rebate_or_404(rebate_id).snapshot()


@app.get("/api/v1/rebates/{rebate_id}/audit")
def rebate_audit(rebate_id: str) -> Dict[str, Any]:
    _rebate_or_404(rebate_id)
    return {"rebateId": rebate_id, "events": _rebates.audit_trail(rebate_id)}


def _mutate_rebate(
    rebate_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    r = _rebate_or_404(rebate_id)
    version = r.version
    try:
        evt = getattr(r, command)(correlation_id=cid, **kwargs)
        _rebates.append(rebate_id, [evt], version)
    except (FeeDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return r.snapshot()
