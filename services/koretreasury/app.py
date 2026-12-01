"""KoreTreasury — HTTP surface (FastAPI).

Exposes three bounded contexts, all propose-only for value-moving actions:

  Cash accounts ...... open / credit / debit / freeze / unfreeze / close + audit.
  Liquidity profiles . configure / update buffers / assess (read-only) / PROPOSE
      rebalance (gated) + audit.
  Sweeps ............. create / approve / PROPOSE settlement (gated) / mark
      settled / cancel + audit.

DOCTRINE — nothing moves value. An approved sweep reaches SETTLEMENT_PROPOSED and
a rebalance reaches REBALANCE_PROPOSED; the actual cash movement is a gated
runbook-executor action (CONFIRM RUNBOOK EXECUTION + PNR preflight). All money is
exact Decimal — no float. Account credits/debits mutate an internal ledger only.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import uuid
from typing import Any, Dict, Mapping, Optional

sys.path.insert(0, os.path.dirname(__file__))

from domain import (  # noqa: E402
    AccountOpened,
    CashAccount,
    LiquidityProfile,
    ProfileConfigured,
    SweepCreated,
    SweepInstruction,
    TreasuryError,
)
from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from mirror import build_treasury_snapshot  # noqa: E402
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
SERVICE = "koretreasury"
SWEEP_RUNBOOK = "RB-TREASURY-SWEEP-001"
REBALANCE_RUNBOOK = "RB-TREASURY-REBALANCE-001"

app = FastAPI(title="KoreTreasury", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_accounts = Repository(_store, _publisher, CashAccount.rehydrate, AccountOpened)
_profiles = Repository(
    _store, _publisher, LiquidityProfile.rehydrate, ProfileConfigured
)
_sweeps = Repository(_store, _publisher, SweepInstruction.rehydrate, SweepCreated)


# ------------------------------------------- durable outcome-decision log ---
# Settlement truth (BYPASS remediation): ``mark_settled`` must resolve a
# decision that was RECORDED server-side — a decision object minted inline in
# the request body is never trusted (and previously the ``decision`` field was
# missing from ``SettledReq`` entirely, so the endpoint could never succeed).
# Decisions are appended to an ``OutcomeDecisionLog`` (KoreID-chained) via
# ``POST /api/v1/outcome-decisions`` and persisted to a JSONL file
# (``KORETREASURY_DECISION_LOG_PATH``) so they survive restarts;
# ``mark_settled`` looks the ``decision_id`` up in this durable index and
# rejects anything that does not resolve — caller-minted decisions fail closed.
try:
    import payment_truth as _pt  # noqa: E402
except ImportError:  # pragma: no cover - dev checkout layout fallback
    _pt_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "shared")
    )
    if _pt_dir not in sys.path:
        sys.path.insert(0, _pt_dir)
    try:
        import payment_truth as _pt  # type: ignore[no-redef]  # noqa: E402
    except ImportError:
        _pt = None

_DECISION_LOG_PATH = os.environ.get("KORETREASURY_DECISION_LOG_PATH", "").strip()
_AUTHORISED_DECIDERS = {
    d.strip()
    for d in os.environ.get("KORETREASURY_AUTHORISED_DECIDERS", "").split(",")
    if d.strip()
}
_decisions_lock = threading.Lock()
_outcome_decisions = _pt.OutcomeDecisionLog() if _pt is not None else None
_decision_index: Dict[str, Dict[str, Any]] = {}
_decisions_loaded = False


def _load_decision_index() -> None:
    """Hydrate the durable decision index from the JSONL log (once)."""
    global _decisions_loaded
    with _decisions_lock:
        if _decisions_loaded:
            return
        _decisions_loaded = True
        if not _DECISION_LOG_PATH or not os.path.isfile(_DECISION_LOG_PATH):
            return
        try:
            with open(_DECISION_LOG_PATH, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        continue
                    did = str(rec.get("decision_id") or "").strip()
                    if did:
                        _decision_index[did] = rec
        except OSError as exc:
            emit_error(
                "infrastructure",
                "DECISION_LOG_LOAD_FAILED",
                str(exc),
                correlation_id="startup",
                severity="CRITICAL",
            )
            _decision_index.clear()  # fail closed: nothing resolves


def _record_outcome_decision(
    *,
    decision: str,
    scope: str,
    rule_id: str,
    decider: str,
    next_authorised_action: str,
    rule_version: str = "1",
    evidence_ref: str = "",
) -> Dict[str, Any]:
    """Record a KoreID-chained InternalOutcomeDecision and persist it."""
    if _outcome_decisions is None or _pt is None:
        raise HTTPException(
            status_code=503, detail="payment-truth controls unavailable"
        )
    if _AUTHORISED_DECIDERS and decider not in _AUTHORISED_DECIDERS:
        raise HTTPException(
            status_code=403,
            detail="decider is not an authorised outcome decider",
        )
    with _decisions_lock:
        try:
            rec = _outcome_decisions.record(
                decision=decision,
                scope=scope,
                rule_id=rule_id,
                rule_version=rule_version,
                decider=decider,
                next_authorised_action=next_authorised_action,
                evidence_ref=evidence_ref,
            )
        except _pt.PaymentTruthError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        body = rec.as_dict()
        _decision_index[rec.decision_id] = body
        if _DECISION_LOG_PATH:
            try:
                parent = os.path.dirname(_DECISION_LOG_PATH)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with open(_DECISION_LOG_PATH, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(body, sort_keys=True) + "\n")
            except OSError as exc:
                emit_error(
                    "infrastructure",
                    "DECISION_LOG_APPEND_FAILED",
                    str(exc),
                    correlation_id=rec.decision_id,
                    severity="CRITICAL",
                )
                raise HTTPException(
                    status_code=503, detail="decision log is not durable"
                )
        return body


def _resolve_recorded_decision(decision: Any, *, context: str) -> Dict[str, Any]:
    """Return the durable decision record referenced by ``decision_id``.

    Caller-minted decision fields are never trusted: only the recorded record
    is returned. Any decision fields the caller echoed alongside the id must
    match the record exactly — a mismatch is a tamper attempt (fail closed).
    """
    _load_decision_index()
    if not isinstance(decision, Mapping):
        raise HTTPException(
            status_code=409,
            detail=(
                f"{context}: decision must be an object carrying the "
                "decision_id of a server-recorded outcome decision"
            ),
        )
    did = str(
        decision.get("decision_id") or decision.get("decisionId") or ""
    ).strip()
    if not did:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{context}: decision_id of a recorded outcome decision is "
                "required — inline/caller-minted decisions are rejected "
                "(fail-closed)"
            ),
        )
    rec = _decision_index.get(did)
    if rec is None:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{context}: decision_id {did!r} does not resolve to a "
                "recorded outcome decision"
            ),
        )
    aliases = {
        "decision": ("decision", "verdict"),
        "scope": ("scope",),
        "rule_id": ("rule_id", "rule"),
        "rule_version": ("rule_version", "ruleVersion"),
        "evidence_ref": ("evidence_ref", "evidence"),
        "decider": ("decider",),
        "next_authorised_action": ("next_authorised_action", "nextAction"),
    }
    for canonical, names in aliases.items():
        supplied = ""
        for name in names:
            value = str(decision.get(name) or "").strip()
            if value:
                supplied = value
                break
        recorded = str(rec.get(canonical) or "").strip()
        if supplied and recorded and supplied != recorded:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"{context}: decision field {canonical!r} does not match "
                    "the recorded decision — refusing caller-amended "
                    "authority (fail-closed)"
                ),
            )
    if str(rec.get("decision")) == "fail_closed":
        raise HTTPException(
            status_code=409,
            detail=(
                f"{context}: recorded decision {did} is fail_closed — "
                "refusing to mark this outcome; reconciliation continues"
            ),
        )
    return rec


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
def readyz(x_correlation_id: Optional[str] = Header(None)) -> JSONResponse:
    cid = _cid(x_correlation_id)
    persistence = _store.persistence_health(cid)
    return JSONResponse(status_code=200 if persistence["ready"] else 503, content={
        "status": "ready" if persistence["ready"] else "not-ready",
        "service": SERVICE,
        "executionMode": "propose-only",
        "runbooks": [SWEEP_RUNBOOK, REBALANCE_RUNBOOK],
        "correlationId": cid,
        "persistence": persistence,
    })


def _treasury_mirror_snapshot(correlation_id: Optional[str]) -> Dict[str, Any]:
    cid = _cid(correlation_id)
    return build_treasury_snapshot(
        _accounts.list_all(), _profiles.list_all(), _sweeps.list_all(), cid
    )


@app.get("/api/v1/treasury-mirror/snapshot")
def treasury_mirror_snapshot(
    x_correlation_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    return _treasury_mirror_snapshot(x_correlation_id)


@app.get("/api/v1/korenet/treasury/snapshot")
def treasury_snapshot_compatibility(
    x_correlation_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    return _treasury_mirror_snapshot(x_correlation_id)


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class OpenAccountReq(BaseModel):
    name: str
    currency: str
    account_type: str = "operating"
    opening_balance: Optional[MoneyReq] = None


class MovementReq(BaseModel):
    amount: MoneyReq
    reference: str = ""


class ReasonReq(BaseModel):
    reason: str = ""


class ConfigureProfileReq(BaseModel):
    currency: str
    target_buffer: MoneyReq
    minimum: MoneyReq


class BuffersReq(BaseModel):
    target_buffer: MoneyReq
    minimum: MoneyReq


class AvailableReq(BaseModel):
    available: MoneyReq


class CreateSweepReq(BaseModel):
    from_account: str
    to_account: str
    amount: MoneyReq
    purpose: str = ""


class ApproveSweepReq(BaseModel):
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
    decider: str
    next_authorised_action: str
    evidence_ref: str = ""


# ================================================================= cash accounts


def _account_or_404(account_id: str) -> CashAccount:
    a = _accounts.load(account_id)
    if a is None:
        raise HTTPException(status_code=404, detail="account not found")
    return a


@app.post("/api/v1/accounts")
def open_account(
    req: OpenAccountReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    opening = (
        _money(req.opening_balance.amount, req.opening_balance.currency)
        if req.opening_balance
        else None
    )
    try:
        acct, evt = CashAccount.open(
            name=req.name,
            currency=req.currency,
            account_type=req.account_type,
            opening_balance=opening,
            correlation_id=cid,
        )
    except TreasuryError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _accounts.save_new(acct.aggregate_id, [evt])
    return acct.snapshot()


@app.post("/api/v1/accounts/{account_id}/credit")
def credit_account(
    account_id: str, req: MovementReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    amount = _money(req.amount.amount, req.amount.currency)
    return _mutate_account(
        account_id,
        "credit",
        _cid(x_correlation_id),
        amount=amount,
        reference=req.reference,
    )


@app.post("/api/v1/accounts/{account_id}/debit")
def debit_account(
    account_id: str, req: MovementReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    amount = _money(req.amount.amount, req.amount.currency)
    return _mutate_account(
        account_id,
        "debit",
        _cid(x_correlation_id),
        amount=amount,
        reference=req.reference,
    )


@app.post("/api/v1/accounts/{account_id}/freeze")
def freeze_account(
    account_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_account(
        account_id, "freeze", _cid(x_correlation_id), reason=req.reason
    )


@app.post("/api/v1/accounts/{account_id}/unfreeze")
def unfreeze_account(
    account_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_account(account_id, "unfreeze", _cid(x_correlation_id))


@app.post("/api/v1/accounts/{account_id}/close")
def close_account(
    account_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_account(
        account_id, "close", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/accounts/{account_id}")
def get_account(account_id: str) -> Dict[str, Any]:
    return _account_or_404(account_id).snapshot()


@app.get("/api/v1/accounts/{account_id}/audit")
def account_audit(account_id: str) -> Dict[str, Any]:
    _account_or_404(account_id)
    return {"accountId": account_id, "events": _accounts.audit_trail(account_id)}


def _mutate_account(
    account_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    acct = _account_or_404(account_id)
    version = acct.version
    try:
        evt = getattr(acct, command)(correlation_id=cid, **kwargs)
        _accounts.append(account_id, [evt], version)
    except (TreasuryError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return acct.snapshot()


# ================================================================= liquidity profiles


def _profile_or_404(profile_id: str) -> LiquidityProfile:
    p = _profiles.load(profile_id)
    if p is None:
        raise HTTPException(status_code=404, detail="profile not found")
    return p


@app.post("/api/v1/profiles")
def configure_profile(
    req: ConfigureProfileReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    target = _money(req.target_buffer.amount, req.target_buffer.currency)
    minimum = _money(req.minimum.amount, req.minimum.currency)
    try:
        prof, evt = LiquidityProfile.configure(
            currency=req.currency,
            target_buffer=target,
            minimum=minimum,
            correlation_id=cid,
        )
    except TreasuryError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _profiles.save_new(prof.aggregate_id, [evt])
    return prof.snapshot()


@app.post("/api/v1/profiles/{profile_id}/buffers")
def update_buffers(
    profile_id: str, req: BuffersReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    target = _money(req.target_buffer.amount, req.target_buffer.currency)
    minimum = _money(req.minimum.amount, req.minimum.currency)
    return _mutate_profile(
        profile_id,
        "update_buffers",
        _cid(x_correlation_id),
        target_buffer=target,
        minimum=minimum,
    )


@app.post("/api/v1/profiles/{profile_id}/assess")
def assess_profile(profile_id: str, req: AvailableReq) -> Dict[str, Any]:
    prof = _profile_or_404(profile_id)
    available = _money(req.available.amount, req.available.currency)
    try:
        return prof.assess(available)
    except TreasuryError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/v1/profiles/{profile_id}/propose-rebalance")
def propose_rebalance(
    profile_id: str, req: AvailableReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    available = _money(req.available.amount, req.available.currency)
    prof = _profile_or_404(profile_id)
    version = prof.version
    try:
        evt = prof.propose_rebalance(
            available, runbook_id=REBALANCE_RUNBOOK, correlation_id=cid
        )
        _profiles.append(profile_id, [evt], version)
    except (TreasuryError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    snap = prof.snapshot()
    snap["gatedExecution"] = _gate(
        REBALANCE_RUNBOOK,
        "Liquidity rebalance is not executed here — confirm the runbook to move cash.",
    )
    return snap


@app.get("/api/v1/profiles/{profile_id}")
def get_profile(profile_id: str) -> Dict[str, Any]:
    return _profile_or_404(profile_id).snapshot()


@app.get("/api/v1/profiles/{profile_id}/audit")
def profile_audit(profile_id: str) -> Dict[str, Any]:
    _profile_or_404(profile_id)
    return {"profileId": profile_id, "events": _profiles.audit_trail(profile_id)}


def _mutate_profile(
    profile_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    prof = _profile_or_404(profile_id)
    version = prof.version
    try:
        evt = getattr(prof, command)(correlation_id=cid, **kwargs)
        _profiles.append(profile_id, [evt], version)
    except (TreasuryError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return prof.snapshot()


# ================================================================= sweeps


def _sweep_or_404(sweep_id: str) -> SweepInstruction:
    s = _sweeps.load(sweep_id)
    if s is None:
        raise HTTPException(status_code=404, detail="sweep not found")
    return s


@app.post("/api/v1/sweeps")
def create_sweep(
    req: CreateSweepReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    amount = _money(req.amount.amount, req.amount.currency)
    try:
        sweep, evt = SweepInstruction.create(
            from_account=req.from_account,
            to_account=req.to_account,
            amount=amount,
            purpose=req.purpose,
            correlation_id=cid,
        )
    except TreasuryError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _sweeps.save_new(sweep.aggregate_id, [evt])
    return sweep.snapshot()


@app.post("/api/v1/sweeps/{sweep_id}/approve")
def approve_sweep(
    sweep_id: str, req: ApproveSweepReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_sweep(
        sweep_id, "approve", _cid(x_correlation_id), approver=req.approver
    )


@app.post("/api/v1/sweeps/{sweep_id}/propose-settlement")
def propose_settlement(
    sweep_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    snap = _mutate_sweep(sweep_id, "propose_settlement", cid, runbook_id=SWEEP_RUNBOOK)
    snap["gatedExecution"] = _gate(
        SWEEP_RUNBOOK,
        "Sweep settlement is not executed here — confirm the runbook to move cash.",
    )
    return snap


@app.post("/api/v1/outcome-decisions")
def record_outcome_decision(
    req: OutcomeDecisionReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    """Record a durable InternalOutcomeDecision (KoreID-chained).

    This is the ONLY way a decision becomes visible to ``mark_settled`` —
    decisions are never minted inline on the settlement call itself.
    """
    return _record_outcome_decision(
        decision=req.decision,
        scope=req.scope,
        rule_id=req.rule_id,
        rule_version=req.rule_version,
        decider=req.decider,
        next_authorised_action=req.next_authorised_action,
        evidence_ref=req.evidence_ref,
    )


@app.post("/api/v1/sweeps/{sweep_id}/settled")
def mark_settled(
    sweep_id: str, req: SettledReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    recorded = _resolve_recorded_decision(
        req.decision, context="sweep.mark_settled"
    )
    return _mutate_sweep(
        sweep_id,
        "mark_settled",
        _cid(x_correlation_id),
        settlement_reference=req.settlement_reference,
        decision=recorded,
    )


@app.post("/api/v1/sweeps/{sweep_id}/cancel")
def cancel_sweep(
    sweep_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_sweep(sweep_id, "cancel", _cid(x_correlation_id), reason=req.reason)


@app.get("/api/v1/sweeps/{sweep_id}")
def get_sweep(sweep_id: str) -> Dict[str, Any]:
    return _sweep_or_404(sweep_id).snapshot()


@app.get("/api/v1/sweeps/{sweep_id}/audit")
def sweep_audit(sweep_id: str) -> Dict[str, Any]:
    _sweep_or_404(sweep_id)
    return {"sweepId": sweep_id, "events": _sweeps.audit_trail(sweep_id)}


def _mutate_sweep(
    sweep_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    sweep = _sweep_or_404(sweep_id)
    version = sweep.version
    try:
        evt = getattr(sweep, command)(correlation_id=cid, **kwargs)
        _sweeps.append(sweep_id, [evt], version)
    except (TreasuryError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return sweep.snapshot()
