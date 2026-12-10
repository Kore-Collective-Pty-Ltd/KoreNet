"""KoreCollect — HTTP surface (FastAPI).

Exposes three bounded contexts. Aging/dunning classification and instalment
scheduling are exact read/compute; the value-consequential actions (debt
write-off, dunning-notice dispatch) are propose-only and gated:

  Cases ..... open / escalate dunning / record payment / PROPOSE write-off
      (gated) / write off / aging (read-only) / get + audit.
  Plans ..... create (equal-instalment schedule) / activate / record instalment /
      mark default / get + audit.
  Notices ... draft / approve / PROPOSE dispatch (gated) / mark sent / get + audit.

DOCTRINE — nothing moves value. A case reaches WRITEOFF_PROPOSED and a notice
reaches DISPATCH_PROPOSED; the write-off / dispatch is a gated runbook-executor
action (CONFIRM RUNBOOK EXECUTION + PNR preflight). All money is exact Decimal.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# payment/write-off/dispatch transitions are internal outcomes that advance
# workflow — each is preceded by a durable InternalOutcomeDecision. These
# services NEVER hold settlement evidence: payment-adjacent responses carry
# canonicalEvidenceClass=None.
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
    CollectError,
    CollectionCase,
    DunningNotice,
    PaymentPlan,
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
SERVICE = "korecollect"
WRITEOFF_RUNBOOK = "RB-COLLECT-WRITEOFF-001"
DISPATCH_RUNBOOK = "RB-COLLECT-DISPATCH-001"

app = FastAPI(title="KoreCollect", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_cases = Repository(_store, _publisher, CollectionCase.rehydrate)
_plans = Repository(_store, _publisher, PaymentPlan.rehydrate)
_notices = Repository(_store, _publisher, DunningNotice.rehydrate)

# Durable internal-outcome decisions (KORECOLLECT_DECISION_LOG_PATH; in-memory
# only when unset/unavailable). Internal opinions — never settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KORECOLLECT_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:korecollect",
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
        "runbooks": [WRITEOFF_RUNBOOK, DISPATCH_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class OpenCaseReq(BaseModel):
    debtor: str
    currency: str
    amount: MoneyReq
    days_past_due: int


class MovementReq(BaseModel):
    amount: MoneyReq
    reference: str = ""
    # Must carry ``decision_id`` of a server-recorded outcome decision —
    # caller-minted decision objects are rejected (fail-closed).
    decision: Dict[str, Any]


class ReasonReq(BaseModel):
    reason: str = ""


class ReferenceReq(BaseModel):
    reference: str
    # Optional here because mark_sent shares this model; the write-off
    # endpoint resolves it fail-closed (absent => 409).
    decision: Optional[Dict[str, Any]] = None


class OutcomeDecisionReq(BaseModel):
    """Request body for POST /api/v1/outcome-decisions."""

    decision: str
    scope: str
    rule_id: str = ""
    rule_version: str = "1"
    next_authorised_action: str
    evidence_ref: str = ""


class CreatePlanReq(BaseModel):
    case_id: str
    principal: MoneyReq
    installment_count: int


class InstallmentReq(BaseModel):
    amount: MoneyReq


class DraftNoticeReq(BaseModel):
    case_id: str
    stage: str
    amount_due: MoneyReq
    channel: str = "EMAIL"


class ApproveReq(BaseModel):
    approver: str


# ================================================================= cases


def _case_or_404(cid_: str) -> CollectionCase:
    c = _cases.load(cid_)
    if c is None:
        raise HTTPException(status_code=404, detail="case not found")
    return c


@app.post("/api/v1/cases")
def open_case(
    req: OpenCaseReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    amount = _money(req.amount.amount, req.amount.currency)
    try:
        c, evt = CollectionCase.open(
            debtor=req.debtor,
            currency=req.currency,
            amount=amount,
            days_past_due=req.days_past_due,
            correlation_id=cid,
        )
    except CollectError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _cases.save_new(c.aggregate_id, [evt])
    return c.snapshot()


@app.post("/api/v1/cases/{case_id}/escalate")
def escalate_case(
    case_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_case(case_id, "escalate", _cid(x_correlation_id))


@app.post("/api/v1/cases/{case_id}/payment")
def record_payment(
    case_id: str, req: MovementReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    recorded = _resolve_recorded_decision(
        req.decision,
        context="case.record_payment",
        scope=f"korecollect:case:{case_id}",
    )
    amount = _money(req.amount.amount, req.amount.currency)
    snap = _mutate_case(
        case_id,
        "record_payment",
        _cid(x_correlation_id),
        amount=amount,
        reference=req.reference,
    )
    # req.reference is a caller-supplied internal claim — this service never
    # sees settlement evidence, so the honest label is null.
    _record_decision(
        scope=f"korecollect:case:{case_id}",
        decision="accept_for_purpose",
        rule_id="collect.record-payment",
        evidence_ref=req.reference or "unspecified",
        next_action="reconcile against settlement evidence via korerecon",
    )
    snap["decisionId"] = recorded["decision_id"]
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "payment recorded is an internal claim against caller-supplied "
        "reference — not verified settlement or beneficiary credit evidence"
    )
    return snap


@app.post("/api/v1/outcome-decisions")
def record_outcome_decision(
    req: OutcomeDecisionReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    """Record a durable InternalOutcomeDecision (KoreID-chained, JSONL).

    This is the ONLY way a ``decision_id`` becomes resolvable by the guarded
    completion endpoints (``/cases/{id}/payment``, ``/cases/{id}/writeoff``)
    — decisions are never minted inline on the completion call itself. Use
    the aggregate scope (e.g. ``korecollect:case:{id}``) so the decision
    binds to the object it authorises.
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


@app.post("/api/v1/cases/{case_id}/propose-writeoff")
def propose_writeoff(
    case_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_case(
        case_id,
        "propose_writeoff",
        _cid(x_correlation_id),
        runbook_id=WRITEOFF_RUNBOOK,
        reason=req.reason,
    )
    recorded = _record_decision(
        scope=f"korecollect:case:{case_id}",
        decision="accept_for_purpose",
        rule_id="collect.propose-writeoff",
        evidence_ref=WRITEOFF_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before write-off",
    )
    if recorded:
        snap["decisionId"] = recorded["decision_id"]
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        WRITEOFF_RUNBOOK,
        "Debt write-off is not executed here — confirm the runbook to write off.",
    )
    return snap


@app.post("/api/v1/cases/{case_id}/writeoff")
def write_off_case(
    case_id: str, req: ReferenceReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    # Aligned with the gated propose-writeoff twin: execution of the
    # write-off requires a server-recorded outcome decision for this case —
    # a bare caller-supplied reference is never sufficient (fail-closed).
    recorded = _resolve_recorded_decision(
        req.decision,
        context="case.write_off",
        scope=f"korecollect:case:{case_id}",
    )
    snap = _mutate_case(
        case_id, "write_off", _cid(x_correlation_id), reference=req.reference
    )
    _record_decision(
        scope=f"korecollect:case:{case_id}",
        decision="accept_for_purpose",
        rule_id="collect.write-off",
        evidence_ref=req.reference or "unspecified",
        next_action="reconcile written-off balance via korerecon",
    )
    snap["decisionId"] = recorded["decision_id"]
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "write-off is an internal ledger state — not settlement evidence"
    )
    return snap


@app.get("/api/v1/cases/{case_id}/aging")
def case_aging(case_id: str) -> Dict[str, Any]:
    c = _case_or_404(case_id)
    return {"caseId": case_id, **c.aging()}


@app.get("/api/v1/cases/{case_id}")
def get_case(case_id: str) -> Dict[str, Any]:
    return _case_or_404(case_id).snapshot()


@app.get("/api/v1/cases/{case_id}/audit")
def case_audit(case_id: str) -> Dict[str, Any]:
    _case_or_404(case_id)
    return {"caseId": case_id, "events": _cases.audit_trail(case_id)}


def _mutate_case(case_id: str, command: str, cid: str, **kwargs: Any) -> Dict[str, Any]:
    c = _case_or_404(case_id)
    version = c.version
    try:
        evt = getattr(c, command)(correlation_id=cid, **kwargs)
        _cases.append(case_id, [evt], version)
    except (CollectError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return c.snapshot()


# ================================================================= plans


def _plan_or_404(pid: str) -> PaymentPlan:
    p = _plans.load(pid)
    if p is None:
        raise HTTPException(status_code=404, detail="plan not found")
    return p


@app.post("/api/v1/plans")
def create_plan(
    req: CreatePlanReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    principal = _money(req.principal.amount, req.principal.currency)
    try:
        p, evt = PaymentPlan.create(
            case_id=req.case_id,
            principal=principal,
            installment_count=req.installment_count,
            correlation_id=cid,
        )
    except CollectError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _plans.save_new(p.aggregate_id, [evt])
    return p.snapshot()


@app.post("/api/v1/plans/{plan_id}/activate")
def activate_plan(
    plan_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_plan(plan_id, "activate", _cid(x_correlation_id))


@app.post("/api/v1/plans/{plan_id}/installment")
def record_installment(
    plan_id: str, req: InstallmentReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    amount = _money(req.amount.amount, req.amount.currency)
    snap = _mutate_plan(
        plan_id, "record_installment", _cid(x_correlation_id), amount=amount
    )
    _record_decision(
        scope=f"korecollect:plan:{plan_id}",
        decision="accept_for_purpose",
        rule_id="collect.record-installment",
        evidence_ref="installment-schedule",
        next_action="reconcile against settlement evidence via korerecon",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "installment recorded is an internal schedule state — not verified "
        "settlement or beneficiary credit evidence"
    )
    return snap


@app.post("/api/v1/plans/{plan_id}/default")
def default_plan(
    plan_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_plan(
        plan_id, "mark_default", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/plans/{plan_id}")
def get_plan(plan_id: str) -> Dict[str, Any]:
    return _plan_or_404(plan_id).snapshot()


@app.get("/api/v1/plans/{plan_id}/audit")
def plan_audit(plan_id: str) -> Dict[str, Any]:
    _plan_or_404(plan_id)
    return {"planId": plan_id, "events": _plans.audit_trail(plan_id)}


def _mutate_plan(plan_id: str, command: str, cid: str, **kwargs: Any) -> Dict[str, Any]:
    p = _plan_or_404(plan_id)
    version = p.version
    try:
        result = getattr(p, command)(correlation_id=cid, **kwargs)
        # record_installment emits InstallmentRecorded + (on the final one)
        # PlanCompleted; persist EVERY emitted event so the aggregate version
        # and terminal state stay consistent with the store.
        events = result if isinstance(result, list) else [result]
        _plans.append(plan_id, events, version)
    except (CollectError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return p.snapshot()


# ================================================================= notices


def _notice_or_404(nid: str) -> DunningNotice:
    n = _notices.load(nid)
    if n is None:
        raise HTTPException(status_code=404, detail="notice not found")
    return n


@app.post("/api/v1/notices")
def draft_notice(
    req: DraftNoticeReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    amount_due = _money(req.amount_due.amount, req.amount_due.currency)
    try:
        n, evt = DunningNotice.draft(
            case_id=req.case_id,
            stage=req.stage,
            amount_due=amount_due,
            channel=req.channel,
            correlation_id=cid,
        )
    except CollectError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _notices.save_new(n.aggregate_id, [evt])
    return n.snapshot()


@app.post("/api/v1/notices/{notice_id}/approve")
def approve_notice(
    notice_id: str, req: ApproveReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_notice(
        notice_id, "approve", _cid(x_correlation_id), approver=req.approver
    )


@app.post("/api/v1/notices/{notice_id}/propose-dispatch")
def propose_dispatch(
    notice_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_notice(
        notice_id,
        "propose_dispatch",
        _cid(x_correlation_id),
        runbook_id=DISPATCH_RUNBOOK,
    )
    _record_decision(
        scope=f"korecollect:notice:{notice_id}",
        decision="accept_for_purpose",
        rule_id="collect.propose-dispatch",
        evidence_ref=DISPATCH_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before dispatch",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        DISPATCH_RUNBOOK,
        "Notice dispatch is not executed here — confirm the runbook to send.",
    )
    return snap


@app.post("/api/v1/notices/{notice_id}/sent")
def mark_sent(
    notice_id: str, req: ReferenceReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_notice(
        notice_id, "mark_sent", _cid(x_correlation_id), reference=req.reference
    )
    _record_decision(
        scope=f"korecollect:notice:{notice_id}",
        decision="accept_for_purpose",
        rule_id="collect.mark-sent",
        evidence_ref=req.reference or "unspecified",
        next_action="confirm dispatch evidence via notification channel",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "sent status is an internal claim against caller-supplied reference — "
        "not delivery evidence"
    )
    return snap


@app.get("/api/v1/notices/{notice_id}")
def get_notice(notice_id: str) -> Dict[str, Any]:
    return _notice_or_404(notice_id).snapshot()


@app.get("/api/v1/notices/{notice_id}/audit")
def notice_audit(notice_id: str) -> Dict[str, Any]:
    _notice_or_404(notice_id)
    return {"noticeId": notice_id, "events": _notices.audit_trail(notice_id)}


def _mutate_notice(
    notice_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    n = _notice_or_404(notice_id)
    version = n.version
    try:
        evt = getattr(n, command)(correlation_id=cid, **kwargs)
        _notices.append(notice_id, [evt], version)
    except (CollectError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return n.snapshot()
