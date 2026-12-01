"""KoreLimit — HTTP surface (FastAPI).

Exposes three bounded contexts. Exposure tracking and classification are exact
read/compute; the value-consequential actions (override approval, breach
remediation) are propose-only and gated:

  Limits ..... create / adjust / draw (fail-closed on hard breach) / repay /
      suspend / reactivate / close / classify (read-only) / get + audit.
  Overrides .. request / PROPOSE approval (gated) / approve / reject / get + audit.
  Breaches ... open / acknowledge / PROPOSE remediation (gated) / resolve / get + audit.

DOCTRINE — nothing moves value. A hard-enforced limit DECLINES an over-cap
drawdown (fail-closed); permitting it requires a gated override, and breach
remediation is a gated runbook-executor action (CONFIRM RUNBOOK EXECUTION + PNR
preflight). All money is exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# propose-approval/propose-remediation transitions are internal outcomes
# that advance workflow — each is preceded by a durable
# InternalOutcomeDecision. These services NEVER hold settlement evidence:
# payment-adjacent responses carry canonicalEvidenceClass=None.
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
    BreachEvent,
    CreditLimit,
    LimitDomainError,
    LimitOverride,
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
SERVICE = "korelimit"
OVERRIDE_RUNBOOK = "RB-LIMIT-OVERRIDE-001"
REMEDIATE_RUNBOOK = "RB-LIMIT-REMEDIATE-001"

app = FastAPI(title="KoreLimit", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_limits = Repository(_store, _publisher, CreditLimit.rehydrate)
_overrides = Repository(_store, _publisher, LimitOverride.rehydrate)
_breaches = Repository(_store, _publisher, BreachEvent.rehydrate)

# Durable internal-outcome decisions (KORELIMIT_DECISION_LOG_PATH; in-memory
# only when unset/unavailable). Internal opinions — never settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KORELIMIT_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:korelimit",
    )
    if _tw is not None
    else None
)

# Durable idempotency guard for exposure mutations (draw / repay):
# X-Idempotency-Key is required; a replayed key returns the stored response
# without re-executing, and the same key with a different payload fails
# closed (KORELIMIT_IDEMPOTENCY_PATH; in-memory when unset).
_IDEM = (
    _tw.IdempotencyGuard(
        SERVICE,
        log_path=os.environ.get("KORELIMIT_IDEMPOTENCY_PATH", "").strip() or None,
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
) -> None:
    """Audit-only decision record; never blocks the domain transition."""
    if _DECISIONS is None:
        return
    try:
        _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break the API
        pass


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
        "runbooks": [OVERRIDE_RUNBOOK, REMEDIATE_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class CreateLimitReq(BaseModel):
    counterparty: str
    currency: str
    limit: MoneyReq
    soft_pct: str = "80"
    hard_enforced: bool = True


class AdjustReq(BaseModel):
    limit: MoneyReq
    reason: str = ""


class MovementReq(BaseModel):
    amount: MoneyReq
    reference: str = ""


class ReasonReq(BaseModel):
    reason: str = ""


class RequestOverrideReq(BaseModel):
    limit_id: str
    amount: MoneyReq
    reason: str


class ApproveReq(BaseModel):
    approver: str


class OpenBreachReq(BaseModel):
    limit_id: str
    breach_type: str
    exposure: MoneyReq


class AckReq(BaseModel):
    acknowledged_by: str


class ResolveReq(BaseModel):
    resolution_reference: str


# ================================================================= limits


def _limit_or_404(lid: str) -> CreditLimit:
    lim = _limits.load(lid)
    if lim is None:
        raise HTTPException(status_code=404, detail="limit not found")
    return lim


@app.post("/api/v1/limits")
def create_limit(
    req: CreateLimitReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    lim_money = _money(req.limit.amount, req.limit.currency)
    try:
        lim, evt = CreditLimit.create(
            counterparty=req.counterparty,
            currency=req.currency,
            limit=lim_money,
            soft_pct=req.soft_pct,
            hard_enforced=req.hard_enforced,
            correlation_id=cid,
        )
    except LimitDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _limits.save_new(lim.aggregate_id, [evt])
    return lim.snapshot()


@app.post("/api/v1/limits/{limit_id}/adjust")
def adjust_limit(
    limit_id: str, req: AdjustReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    lim_money = _money(req.limit.amount, req.limit.currency)
    return _mutate_limit(
        limit_id,
        "adjust_limit",
        _cid(x_correlation_id),
        limit=lim_money,
        reason=req.reason,
    )


def _require_idem_key(x_idempotency_key: Optional[str]) -> str:
    key = (x_idempotency_key or "").strip()
    if not key:
        raise HTTPException(
            status_code=400,
            detail="X-Idempotency-Key header is required for exposure "
            "mutations (fail-closed)",
        )
    if _IDEM is None or not _IDEM.available:
        raise HTTPException(
            status_code=503, detail="idempotency controls unavailable"
        )
    return key


def _require_movement_reference(reference: str, *, context: str) -> str:
    """A draw/repay is a money claim — it must cite its movement reference.

    An empty reference is an assertion, not evidence: refuse (fail-closed).
    """
    ref = (reference or "").strip()
    if not ref:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{context}: a non-empty movement reference is required — "
                "exposure mutations without an evidence pointer are refused "
                "(fail-closed)"
            ),
        )
    return ref


def _guarded_mutation(
    *,
    scope: str,
    idem_key: str,
    fingerprint_payload: Dict[str, Any],
    execute,
):
    """Run ``execute`` under the idempotency guard.

    ``execute`` performs the domain mutation + store append and returns the
    response body. A replayed (key, payload) returns the stored response
    with ``duplicate``/``replayed`` markers; a conflicting key fails closed.
    """
    fingerprint = _IDEM.fingerprint(fingerprint_payload)
    try:
        with _IDEM.exclusive():
            prior = _IDEM.lookup(scope, idem_key, fingerprint)
            if prior is not None:
                body = dict(prior)
                body["duplicate"] = True
                body["replayed"] = True
                return body
            body = execute()
            _IDEM.complete(scope, idem_key, fingerprint, body)
            return body
    except _tw.IdempotencyConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.post("/api/v1/limits/{limit_id}/draw")
def draw_limit(
    limit_id: str,
    req: MovementReq,
    x_idempotency_key: Optional[str] = Header(None),
    x_correlation_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    idem_key = _require_idem_key(x_idempotency_key)
    reference = _require_movement_reference(req.reference, context="limit.draw")
    amount = _money(req.amount.amount, req.amount.currency)
    cid = _cid(x_correlation_id)

    def _execute() -> Dict[str, Any]:
        snap = _mutate_limit(
            limit_id, "draw", cid, amount=amount, reference=reference
        )
        _record_decision(
            scope=f"korelimit:limit:{limit_id}",
            decision="accept_for_purpose",
            rule_id="limit.draw",
            evidence_ref=reference,
            next_action="reconcile exposure via korerecon",
        )
        snap["canonicalEvidenceClass"] = None
        snap["truthNote"] = (
            "drawdown is an internal exposure state against a caller-supplied "
            "reference — not verified settlement or beneficiary credit "
            "evidence"
        )
        return snap

    return _guarded_mutation(
        scope=SERVICE,
        idem_key=idem_key,
        fingerprint_payload={
            "limit": limit_id,
            "op": "draw",
            "amount": req.amount.amount,
            "currency": req.amount.currency,
            "reference": reference,
        },
        execute=_execute,
    )


@app.post("/api/v1/limits/{limit_id}/repay")
def repay_limit(
    limit_id: str,
    req: MovementReq,
    x_idempotency_key: Optional[str] = Header(None),
    x_correlation_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    idem_key = _require_idem_key(x_idempotency_key)
    reference = _require_movement_reference(req.reference, context="limit.repay")
    amount = _money(req.amount.amount, req.amount.currency)
    cid = _cid(x_correlation_id)

    def _execute() -> Dict[str, Any]:
        snap = _mutate_limit(
            limit_id, "repay", cid, amount=amount, reference=reference
        )
        _record_decision(
            scope=f"korelimit:limit:{limit_id}",
            decision="accept_for_purpose",
            rule_id="limit.repay",
            evidence_ref=reference,
            next_action="reconcile exposure via korerecon",
        )
        snap["canonicalEvidenceClass"] = None
        snap["truthNote"] = (
            "repayment is an internal exposure state against a caller-supplied "
            "reference — not verified settlement or beneficiary credit "
            "evidence"
        )
        return snap

    return _guarded_mutation(
        scope=SERVICE,
        idem_key=idem_key,
        fingerprint_payload={
            "limit": limit_id,
            "op": "repay",
            "amount": req.amount.amount,
            "currency": req.amount.currency,
            "reference": reference,
        },
        execute=_execute,
    )


@app.post("/api/v1/limits/{limit_id}/suspend")
def suspend_limit(
    limit_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_limit(limit_id, "suspend", _cid(x_correlation_id), reason=req.reason)


@app.post("/api/v1/limits/{limit_id}/reactivate")
def reactivate_limit(
    limit_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_limit(limit_id, "reactivate", _cid(x_correlation_id))


@app.post("/api/v1/limits/{limit_id}/close")
def close_limit(
    limit_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_limit(limit_id, "close", _cid(x_correlation_id), reason=req.reason)


@app.get("/api/v1/limits/{limit_id}/classify")
def classify_limit(limit_id: str) -> Dict[str, Any]:
    lim = _limit_or_404(limit_id)
    return {"limitId": limit_id, **lim.classify()}


@app.get("/api/v1/limits/{limit_id}")
def get_limit(limit_id: str) -> Dict[str, Any]:
    return _limit_or_404(limit_id).snapshot()


@app.get("/api/v1/limits/{limit_id}/audit")
def limit_audit(limit_id: str) -> Dict[str, Any]:
    _limit_or_404(limit_id)
    return {"limitId": limit_id, "events": _limits.audit_trail(limit_id)}


def _mutate_limit(
    limit_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    lim = _limit_or_404(limit_id)
    version = lim.version
    try:
        evt = getattr(lim, command)(correlation_id=cid, **kwargs)
        _limits.append(limit_id, [evt], version)
    except (LimitDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return lim.snapshot()


# ================================================================= overrides


def _override_or_404(oid: str) -> LimitOverride:
    o = _overrides.load(oid)
    if o is None:
        raise HTTPException(status_code=404, detail="override not found")
    return o


@app.post("/api/v1/overrides")
def request_override(
    req: RequestOverrideReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    amount = _money(req.amount.amount, req.amount.currency)
    try:
        o, evt = LimitOverride.request(
            limit_id=req.limit_id, amount=amount, reason=req.reason, correlation_id=cid
        )
    except LimitDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _overrides.save_new(o.aggregate_id, [evt])
    return o.snapshot()


@app.post("/api/v1/overrides/{override_id}/propose-approval")
def propose_override_approval(
    override_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_override(
        override_id,
        "propose_approval",
        _cid(x_correlation_id),
        runbook_id=OVERRIDE_RUNBOOK,
    )
    _record_decision(
        scope=f"korelimit:override:{override_id}",
        decision="accept_for_purpose",
        rule_id="limit.propose-approval",
        evidence_ref=OVERRIDE_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before override",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        OVERRIDE_RUNBOOK,
        "Limit override is not approved here — confirm the runbook to permit the breach.",
    )
    return snap


@app.post("/api/v1/overrides/{override_id}/approve")
def approve_override(
    override_id: str, req: ApproveReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_override(
        override_id, "approve", _cid(x_correlation_id), approver=req.approver
    )


@app.post("/api/v1/overrides/{override_id}/reject")
def reject_override(
    override_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_override(
        override_id, "reject", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/overrides/{override_id}")
def get_override(override_id: str) -> Dict[str, Any]:
    return _override_or_404(override_id).snapshot()


@app.get("/api/v1/overrides/{override_id}/audit")
def override_audit(override_id: str) -> Dict[str, Any]:
    _override_or_404(override_id)
    return {"overrideId": override_id, "events": _overrides.audit_trail(override_id)}


def _mutate_override(
    override_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    o = _override_or_404(override_id)
    version = o.version
    try:
        evt = getattr(o, command)(correlation_id=cid, **kwargs)
        _overrides.append(override_id, [evt], version)
    except (LimitDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return o.snapshot()


# ================================================================= breaches


def _breach_or_404(bid: str) -> BreachEvent:
    b = _breaches.load(bid)
    if b is None:
        raise HTTPException(status_code=404, detail="breach not found")
    return b


@app.post("/api/v1/breaches")
def open_breach(
    req: OpenBreachReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    exposure = _money(req.exposure.amount, req.exposure.currency)
    try:
        b, evt = BreachEvent.open(
            limit_id=req.limit_id,
            breach_type=req.breach_type,
            exposure=exposure,
            correlation_id=cid,
        )
    except LimitDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _breaches.save_new(b.aggregate_id, [evt])
    return b.snapshot()


@app.post("/api/v1/breaches/{breach_id}/acknowledge")
def acknowledge_breach(
    breach_id: str, req: AckReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_breach(
        breach_id,
        "acknowledge",
        _cid(x_correlation_id),
        acknowledged_by=req.acknowledged_by,
    )


@app.post("/api/v1/breaches/{breach_id}/propose-remediation")
def propose_remediation(
    breach_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_breach(
        breach_id,
        "propose_remediation",
        _cid(x_correlation_id),
        runbook_id=REMEDIATE_RUNBOOK,
    )
    _record_decision(
        scope=f"korelimit:breach:{breach_id}",
        decision="accept_for_purpose",
        rule_id="limit.propose-remediation",
        evidence_ref=REMEDIATE_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before remediation",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        REMEDIATE_RUNBOOK,
        "Breach remediation is not executed here — confirm the runbook to remediate.",
    )
    return snap


@app.post("/api/v1/breaches/{breach_id}/resolve")
def resolve_breach(
    breach_id: str, req: ResolveReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_breach(
        breach_id,
        "resolve",
        _cid(x_correlation_id),
        resolution_reference=req.resolution_reference,
    )


@app.get("/api/v1/breaches/{breach_id}")
def get_breach(breach_id: str) -> Dict[str, Any]:
    return _breach_or_404(breach_id).snapshot()


@app.get("/api/v1/breaches/{breach_id}/audit")
def breach_audit(breach_id: str) -> Dict[str, Any]:
    _breach_or_404(breach_id)
    return {"breachId": breach_id, "events": _breaches.audit_trail(breach_id)}


def _mutate_breach(
    breach_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    b = _breach_or_404(breach_id)
    version = b.version
    try:
        evt = getattr(b, command)(correlation_id=cid, **kwargs)
        _breaches.append(breach_id, [evt], version)
    except (LimitDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return b.snapshot()
