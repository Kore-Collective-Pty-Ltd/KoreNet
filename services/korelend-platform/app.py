"""KoreLend Deposits & Lending — HTTP surface (FastAPI).

Exposes two bounded contexts, both propose-only for money movement:

  Deposits ... open term deposit / accrue interest (projection) / mature (PROPOSE
      payout, gated) / close  + get + audit
  Lending .... apply / underwrite (deterministic affordability decision) / get
      amortization schedule / PROPOSE disbursement (gated) / cancel  + get + audit

DOCTRINE — nothing executes value movement. Deposit interest accrual is a
projection (no cash); maturity payout, loan disbursement and repayments are gated
runbook-executor actions (CONFIRM RUNBOOK EXECUTION + PNR preflight). Money is
exact Decimal; amortization schedules carry zero residual.
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# payout/disbursement proposals are internal outcomes that advance workflow
# — each is preceded by a durable InternalOutcomeDecision. These services
# NEVER hold settlement evidence: payment-adjacent responses carry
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

from fastapi import Body, FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from domain import DepositAccount, LendError, Loan  # noqa: E402
from money import Money, MoneyError  # noqa: E402
from store import EventPublisher, EventStore, Repository, emit_error  # noqa: E402
from underwrite import UnderwritingPolicy  # noqa: E402

VERSION = "1.0.0"
SERVICE = "korelend-platform"
DEPOSIT_PAYOUT_RUNBOOK = "RB-BANK-DEPOSIT-PAYOUT-001"
LOAN_DISBURSE_RUNBOOK = "RB-BANK-LOAN-DISBURSE-001"

app = FastAPI(title="KoreLend Deposits & Lending", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_deposits = Repository(_store, _publisher, DepositAccount.rehydrate)
_loans = Repository(_store, _publisher, Loan.rehydrate)

# Durable internal-outcome decisions (KORELEND_PLATFORM_DECISION_LOG_PATH;
# in-memory only when unset/unavailable). Internal opinions — never
# settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KORELEND_PLATFORM_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:korelend-platform",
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


def _money(d: Dict[str, Any]) -> Money:
    try:
        return Money.of(d["amount"], d["currency"])
    except (KeyError, MoneyError, TypeError) as exc:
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
        "runbooks": [DEPOSIT_PAYOUT_RUNBOOK, LOAN_DISBURSE_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class DepositOpenReq(BaseModel):
    holder: str
    principal: MoneyReq
    annual_rate_bps: int
    term_days: int
    start_date: str
    kore_id: str = ""
    day_count: int = 365


class AccrueReq(BaseModel):
    as_of: str


class MatureReq(BaseModel):
    as_of: str


class LoanApplyReq(BaseModel):
    borrower: str
    principal: MoneyReq
    annual_rate_bps: int
    term_months: int
    gross_monthly_income: MoneyReq
    existing_monthly_debt: MoneyReq
    credit_score: int
    collateral_value: Optional[MoneyReq] = None
    kore_id: str = ""


class UnderwriteReq(BaseModel):
    max_dti: Optional[str] = None
    max_ltv: Optional[str] = None
    min_credit_score: Optional[int] = None
    max_principal: Optional[MoneyReq] = None


# ================================================================= deposits


@app.post("/api/v1/deposits")
def open_deposit(req: DepositOpenReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    try:
        acct, evt = DepositAccount.open(
            holder=req.holder,
            principal=_money(req.principal.model_dump()),
            annual_rate_bps=req.annual_rate_bps,
            term_days=req.term_days,
            start_date=_parse_date(req.start_date, "start_date"),
            kore_id=req.kore_id,
            day_count=req.day_count,
            correlation_id=cid,
        )
        _deposits.save_new(acct.aggregate_id, [evt])
        return {"correlationId": cid, "deposit": acct.snapshot()}
    except LendError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/deposits/{deposit_id}/accrue")
def accrue_deposit(
    deposit_id: str, req: AccrueReq, x_correlation_id: Optional[str] = Header(None)
):
    cid = _cid(x_correlation_id)
    acct = _deposit_or_404(deposit_id)
    try:
        v = acct.version
        evt = acct.accrue(as_of=_parse_date(req.as_of, "as_of"), correlation_id=cid)
        _deposits.append(acct.aggregate_id, [evt], v)
        return {
            "correlationId": cid,
            "deposit": acct.snapshot(),
            "accruedThisPeriod": evt.interest,
        }
    except LendError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/deposits/{deposit_id}/mature")
def mature_deposit(
    deposit_id: str, req: MatureReq, x_correlation_id: Optional[str] = Header(None)
):
    cid = _cid(x_correlation_id)
    acct = _deposit_or_404(deposit_id)
    try:
        v = acct.version
        evt = acct.mature(
            as_of=_parse_date(req.as_of, "as_of"),
            runbook_id=DEPOSIT_PAYOUT_RUNBOOK,
            correlation_id=cid,
        )
        _deposits.append(acct.aggregate_id, [evt], v)
        _record_decision(
            scope=f"korelend-platform:deposit:{deposit_id}",
            decision="accept_for_purpose",
            rule_id="lend.mature-deposit",
            evidence_ref=DEPOSIT_PAYOUT_RUNBOOK,
            next_action="gated runbook-executor confirms runbook before payout",
        )
        return {
            "correlationId": cid,
            "deposit": acct.snapshot(),
            "executionMode": "propose-only",
            "canonicalEvidenceClass": None,
            "truthNote": (
                "internal proposal only — no settlement evidence class is asserted"
            ),
            "gatedExecution": _gate(
                DEPOSIT_PAYOUT_RUNBOOK,
                "Payout of principal + accrued interest at maturity is executed by the "
                "gated runbook-executor with PNR preflight. This service only proposes.",
            ),
        }
    except LendError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/deposits/{deposit_id}/close")
def close_deposit(
    deposit_id: str,
    reason: str = Body("", embed=True),
    x_correlation_id: Optional[str] = Header(None),
):
    cid = _cid(x_correlation_id)
    acct = _deposit_or_404(deposit_id)
    try:
        v = acct.version
        evt = acct.close(reason=reason, correlation_id=cid)
        _deposits.append(acct.aggregate_id, [evt], v)
        return {"correlationId": cid, "deposit": acct.snapshot()}
    except LendError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.get("/api/v1/deposits/{deposit_id}")
def get_deposit(deposit_id: str):
    return _deposit_or_404(deposit_id).snapshot()


@app.get("/api/v1/deposits/{deposit_id}/audit")
def deposit_audit(deposit_id: str):
    trail = _deposits.audit_trail(deposit_id)
    if not trail:
        raise HTTPException(status_code=404, detail="deposit not found")
    return {"depositId": deposit_id, "events": trail}


# ================================================================= loans


@app.post("/api/v1/loans")
def apply_loan(req: LoanApplyReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    try:
        loan, evt = Loan.apply_for(
            borrower=req.borrower,
            principal=_money(req.principal.model_dump()),
            annual_rate_bps=req.annual_rate_bps,
            term_months=req.term_months,
            gross_monthly_income=_money(req.gross_monthly_income.model_dump()),
            existing_monthly_debt=_money(req.existing_monthly_debt.model_dump()),
            credit_score=req.credit_score,
            collateral_value=(
                _money(req.collateral_value.model_dump())
                if req.collateral_value
                else None
            ),
            kore_id=req.kore_id,
            correlation_id=cid,
        )
        _loans.save_new(loan.aggregate_id, [evt])
        return {"correlationId": cid, "loan": loan.snapshot()}
    except LendError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/loans/{loan_id}/underwrite")
def underwrite_loan_ep(
    loan_id: str,
    req: UnderwriteReq = Body(default=UnderwriteReq()),
    x_correlation_id: Optional[str] = Header(None),
):
    from decimal import Decimal, InvalidOperation

    cid = _cid(x_correlation_id)
    loan = _loan_or_404(loan_id)
    try:
        policy = UnderwritingPolicy()
        overrides: Dict[str, Any] = {}
        try:
            if req.max_dti is not None:
                overrides["max_dti"] = Decimal(req.max_dti)
            if req.max_ltv is not None:
                overrides["max_ltv"] = Decimal(req.max_ltv)
        except InvalidOperation:
            raise HTTPException(
                status_code=400, detail="max_dti/max_ltv must be decimal strings"
            )
        if req.min_credit_score is not None:
            overrides["min_credit_score"] = req.min_credit_score
        if req.max_principal is not None:
            overrides["max_principal"] = _money(req.max_principal.model_dump())
        if overrides:
            policy = UnderwritingPolicy(**{**policy.__dict__, **overrides})
        v = loan.version
        evt = loan.underwrite(policy=policy, correlation_id=cid)
        _loans.append(loan.aggregate_id, [evt], v)
        return {
            "correlationId": cid,
            "approved": evt.approved,
            "decision": evt.decision,
            "loan": loan.snapshot(),
        }
    except LendError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.get("/api/v1/loans/{loan_id}/schedule")
def loan_schedule(loan_id: str):
    loan = _loan_or_404(loan_id)
    try:
        return {"loanId": loan_id, "schedule": loan.schedule()}
    except LendError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/loans/{loan_id}/propose-disbursement")
def propose_disbursement(loan_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    loan = _loan_or_404(loan_id)
    try:
        v = loan.version
        evt = loan.propose_disbursement(
            runbook_id=LOAN_DISBURSE_RUNBOOK, correlation_id=cid
        )
        _loans.append(loan.aggregate_id, [evt], v)
        _record_decision(
            scope=f"korelend-platform:loan:{loan_id}",
            decision="accept_for_purpose",
            rule_id="lend.propose-disbursement",
            evidence_ref=LOAN_DISBURSE_RUNBOOK,
            next_action="gated runbook-executor confirms runbook before disbursement",
        )
        return {
            "correlationId": cid,
            "loan": loan.snapshot(),
            "executionMode": "propose-only",
            "canonicalEvidenceClass": None,
            "truthNote": (
                "internal proposal only — no settlement evidence class is asserted"
            ),
            "gatedExecution": _gate(
                LOAN_DISBURSE_RUNBOOK,
                "Loan disbursement is executed by the gated runbook-executor with PNR "
                "preflight. This service only proposes.",
            ),
        }
    except LendError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/loans/{loan_id}/cancel")
def cancel_loan(
    loan_id: str,
    reason: str = Body("", embed=True),
    x_correlation_id: Optional[str] = Header(None),
):
    cid = _cid(x_correlation_id)
    loan = _loan_or_404(loan_id)
    try:
        v = loan.version
        evt = loan.cancel(reason=reason, correlation_id=cid)
        _loans.append(loan.aggregate_id, [evt], v)
        return {"correlationId": cid, "loan": loan.snapshot()}
    except LendError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.get("/api/v1/loans/{loan_id}")
def get_loan(loan_id: str):
    return _loan_or_404(loan_id).snapshot()


@app.get("/api/v1/loans/{loan_id}/audit")
def loan_audit(loan_id: str):
    trail = _loans.audit_trail(loan_id)
    if not trail:
        raise HTTPException(status_code=404, detail="loan not found")
    return {"loanId": loan_id, "events": trail}


# ================================================================= helpers


def _deposit_or_404(deposit_id: str) -> DepositAccount:
    acct = _deposits.load(deposit_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="deposit not found")
    return acct


def _loan_or_404(loan_id: str) -> Loan:
    loan = _loans.load(loan_id)
    if loan is None:
        raise HTTPException(status_code=404, detail="loan not found")
    return loan
