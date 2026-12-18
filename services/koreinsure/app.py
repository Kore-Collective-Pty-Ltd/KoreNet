"""KoreInsure — HTTP surface (FastAPI).

Exposes three bounded contexts, all propose-only for value movement:

  Policies ......... quote (real premium calc) / bind / activate / cancel
      (propose-only gated pro-rata refund) / lapse / expire + audit.
  Claims ........... report / set reserve / review / PROPOSE payout (gated) /
      deny / close + audit.
  Rating tables .... create / add rate / publish / supersede / rate lookup + audit.

DOCTRINE — nothing executes premium refunds or claim payouts. A cancelled policy
proposes a refund; an approved claim reaches PAYOUT_PROPOSED — the actual payment
is a gated runbook-executor action (CONFIRM RUNBOOK EXECUTION + PNR preflight).
Money is exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# propose-payout transition is an internal outcome that advances workflow —
# preceded by a durable InternalOutcomeDecision. This service NEVER holds
# settlement evidence: payment-adjacent responses carry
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

from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from domain import Claim, InsureError, Policy, RatingTable  # noqa: E402
from money import Money, MoneyError  # noqa: E402
from store import (
    ConcurrencyError,
    EventPublisher,
    EventStore,  # noqa: E402
    Repository,
    emit_error,
)

VERSION = "1.0.0"
SERVICE = "koreinsure"
REFUND_RUNBOOK = "RB-INSURE-REFUND-001"
PAYOUT_RUNBOOK = "RB-INSURE-PAYOUT-001"

app = FastAPI(title="KoreInsure", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_policies = Repository(_store, _publisher, Policy.rehydrate)
_claims = Repository(_store, _publisher, Claim.rehydrate)
_tables = Repository(_store, _publisher, RatingTable.rehydrate)

# Durable internal-outcome decisions (KOREINSURE_DECISION_LOG_PATH; in-memory
# only when unset/unavailable). Internal opinions — never settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KOREINSURE_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:koreinsure",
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


def _parse_date(s: str, label: str) -> date:
    try:
        return date.fromisoformat(s)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400, detail=f"invalid {label} (expected YYYY-MM-DD): {s!r}"
        )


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
        "runbooks": [REFUND_RUNBOOK, PAYOUT_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class QuotePolicyReq(BaseModel):
    insured: str
    product: str
    sum_insured: MoneyReq
    base_rate: str
    effective_date: str
    expiry_date: str
    factors: List[str] = []
    minimum_premium: Optional[MoneyReq] = None


class CancelReq(BaseModel):
    reason: str = ""
    as_of: str


class ReasonReq(BaseModel):
    reason: str = ""


class ReportClaimReq(BaseModel):
    policy_id: str
    loss_amount: MoneyReq
    description: str = ""


class ReserveReq(BaseModel):
    reserve: MoneyReq


class PayoutReq(BaseModel):
    approved_amount: MoneyReq


class DenyReq(BaseModel):
    reason: str = ""


class CreateTableReq(BaseModel):
    name: str
    product: str


class RateReq(BaseModel):
    peril: str
    base_rate: str


# ================================================================= policies


def _policy_or_404(policy_id: str) -> Policy:
    p = _policies.load(policy_id)
    if p is None:
        raise HTTPException(status_code=404, detail="policy not found")
    return p


@app.post("/api/v1/policies")
def quote_policy(
    req: QuotePolicyReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    sum_insured = _money(req.sum_insured.amount, req.sum_insured.currency)
    effective = _parse_date(req.effective_date, "effective_date")
    expiry = _parse_date(req.expiry_date, "expiry_date")
    min_prem = (
        _money(req.minimum_premium.amount, req.minimum_premium.currency)
        if req.minimum_premium
        else None
    )
    try:
        pol, evt = Policy.quote(
            insured=req.insured,
            product=req.product,
            sum_insured=sum_insured,
            base_rate=req.base_rate,
            effective_date=effective,
            expiry_date=expiry,
            factors=req.factors,
            minimum_premium=min_prem,
            correlation_id=cid,
        )
    except InsureError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _policies.save_new(pol.aggregate_id, [evt])
    return pol.snapshot()


@app.post("/api/v1/policies/{policy_id}/bind")
def bind_policy(
    policy_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_policy(policy_id, "bind", _cid(x_correlation_id))


@app.post("/api/v1/policies/{policy_id}/activate")
def activate_policy(
    policy_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_policy(policy_id, "activate", _cid(x_correlation_id))


@app.post("/api/v1/policies/{policy_id}/cancel")
def cancel_policy(
    policy_id: str, req: CancelReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    as_of = _parse_date(req.as_of, "as_of")
    snap = _mutate_policy(
        policy_id,
        "cancel",
        cid,
        reason=req.reason,
        as_of=as_of,
        runbook_id=REFUND_RUNBOOK,
    )
    snap["gatedExecution"] = _gate(
        REFUND_RUNBOOK,
        "Premium refund is not paid here — confirm the runbook to refund.",
    )
    return snap


@app.post("/api/v1/policies/{policy_id}/lapse")
def lapse_policy(
    policy_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_policy(policy_id, "lapse", _cid(x_correlation_id), reason=req.reason)


@app.post("/api/v1/policies/{policy_id}/expire")
def expire_policy(
    policy_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_policy(policy_id, "expire", _cid(x_correlation_id))


@app.get("/api/v1/policies/{policy_id}")
def get_policy(policy_id: str) -> Dict[str, Any]:
    return _policy_or_404(policy_id).snapshot()


@app.get("/api/v1/policies/{policy_id}/audit")
def policy_audit(policy_id: str) -> Dict[str, Any]:
    _policy_or_404(policy_id)
    return {"policyId": policy_id, "events": _policies.audit_trail(policy_id)}


def _mutate_policy(
    policy_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    pol = _policy_or_404(policy_id)
    version = pol.version
    try:
        evt = getattr(pol, command)(correlation_id=cid, **kwargs)
        _policies.append(policy_id, [evt], version)
    except (InsureError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return pol.snapshot()


# ================================================================= claims


def _claim_or_404(claim_id: str) -> Claim:
    c = _claims.load(claim_id)
    if c is None:
        raise HTTPException(status_code=404, detail="claim not found")
    return c


@app.post("/api/v1/claims")
def report_claim(
    req: ReportClaimReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    loss = _money(req.loss_amount.amount, req.loss_amount.currency)
    try:
        claim, evt = Claim.report(
            policy_id=req.policy_id,
            loss_amount=loss,
            description=req.description,
            correlation_id=cid,
        )
    except InsureError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _claims.save_new(claim.aggregate_id, [evt])
    return claim.snapshot()


@app.post("/api/v1/claims/{claim_id}/reserve")
def set_reserve(
    claim_id: str, req: ReserveReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    reserve = _money(req.reserve.amount, req.reserve.currency)
    return _mutate_claim(
        claim_id, "set_reserve", _cid(x_correlation_id), reserve=reserve
    )


@app.post("/api/v1/claims/{claim_id}/review")
def review_claim(
    claim_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_claim(claim_id, "review", _cid(x_correlation_id))


@app.post("/api/v1/claims/{claim_id}/propose-payout")
def propose_payout(
    claim_id: str, req: PayoutReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    approved = _money(req.approved_amount.amount, req.approved_amount.currency)
    snap = _mutate_claim(
        claim_id,
        "propose_payout",
        cid,
        approved_amount=approved,
        runbook_id=PAYOUT_RUNBOOK,
    )
    _record_decision(
        scope=f"koreinsure:claim:{claim_id}",
        decision="accept_for_purpose",
        rule_id="insure.propose-payout",
        evidence_ref=PAYOUT_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before payout",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        PAYOUT_RUNBOOK,
        "Claim indemnity is not paid here — confirm the runbook to pay out.",
    )
    return snap


@app.post("/api/v1/claims/{claim_id}/deny")
def deny_claim(
    claim_id: str, req: DenyReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_claim(claim_id, "deny", _cid(x_correlation_id), reason=req.reason)


@app.post("/api/v1/claims/{claim_id}/close")
def close_claim(
    claim_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_claim(claim_id, "close", _cid(x_correlation_id), reason=req.reason)


@app.get("/api/v1/claims/{claim_id}")
def get_claim(claim_id: str) -> Dict[str, Any]:
    return _claim_or_404(claim_id).snapshot()


@app.get("/api/v1/claims/{claim_id}/audit")
def claim_audit(claim_id: str) -> Dict[str, Any]:
    _claim_or_404(claim_id)
    return {"claimId": claim_id, "events": _claims.audit_trail(claim_id)}


def _mutate_claim(
    claim_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    claim = _claim_or_404(claim_id)
    version = claim.version
    try:
        evt = getattr(claim, command)(correlation_id=cid, **kwargs)
        _claims.append(claim_id, [evt], version)
    except (InsureError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return claim.snapshot()


# ================================================================= rating tables


def _table_or_404(table_id: str) -> RatingTable:
    t = _tables.load(table_id)
    if t is None:
        raise HTTPException(status_code=404, detail="rating table not found")
    return t


@app.post("/api/v1/rating-tables")
def create_table(
    req: CreateTableReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        table, evt = RatingTable.create(
            name=req.name, product=req.product, correlation_id=cid
        )
    except InsureError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _tables.save_new(table.aggregate_id, [evt])
    return table.snapshot()


@app.post("/api/v1/rating-tables/{table_id}/rates")
def add_rate(
    table_id: str, req: RateReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_table(
        table_id,
        "add_rate",
        _cid(x_correlation_id),
        peril=req.peril,
        base_rate=req.base_rate,
    )


@app.post("/api/v1/rating-tables/{table_id}/publish")
def publish_table(
    table_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_table(table_id, "publish", _cid(x_correlation_id))


@app.post("/api/v1/rating-tables/{table_id}/supersede")
def supersede_table(
    table_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_table(
        table_id, "supersede", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/rating-tables/{table_id}")
def get_table(table_id: str) -> Dict[str, Any]:
    return _table_or_404(table_id).snapshot()


@app.get("/api/v1/rating-tables/{table_id}/rate/{peril}")
def table_rate(table_id: str, peril: str) -> Dict[str, Any]:
    table = _table_or_404(table_id)
    try:
        rate = table.rate_for(peril)
    except InsureError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"tableId": table_id, "peril": peril.lower(), "baseRate": str(rate)}


@app.get("/api/v1/rating-tables/{table_id}/audit")
def table_audit(table_id: str) -> Dict[str, Any]:
    _table_or_404(table_id)
    return {"tableId": table_id, "events": _tables.audit_trail(table_id)}


def _mutate_table(
    table_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    table = _table_or_404(table_id)
    version = table.version
    try:
        evt = getattr(table, command)(correlation_id=cid, **kwargs)
        _tables.append(table_id, [evt], version)
    except (InsureError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return table.snapshot()
