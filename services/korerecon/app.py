"""KoreRecon — HTTP surface (FastAPI).

Exposes three bounded contexts. Matching is deterministic read/compute; the only
externally-consequential action (a corrective adjustment posting) is propose-only
and gated:

  Profiles ........ create / retire / get + audit.
  Reconciliations . create / add internal record / add external record / run
      (deterministic matching) / get + audit.
  Breaks .......... open / investigate / PROPOSE adjustment (gated) / resolve /
      write off / get + audit.

DOCTRINE — nothing moves value. A break reaches ADJUSTMENT_PROPOSED and STOPS;
the corrective posting is a gated runbook-executor action (CONFIRM RUNBOOK
EXECUTION + PNR preflight). All money is exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# propose-adjustment/resolve/write-off transitions are internal outcomes
# that advance workflow — each is preceded by a durable
# InternalOutcomeDecision. This service compares caller-supplied snapshots
# and NEVER verifies settlement (settlementVerified=False is already
# asserted on every comparison result); payment-adjacent responses carry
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
    Break,
    MatchProfile,
    Reconciliation,
    ReconDomainError,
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
SERVICE = "korerecon"
ADJUST_RUNBOOK = "RB-RECON-ADJUST-001"

app = FastAPI(title="KoreRecon", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_profiles = Repository(_store, _publisher, MatchProfile.rehydrate)
_recons = Repository(_store, _publisher, Reconciliation.rehydrate)
_breaks = Repository(_store, _publisher, Break.rehydrate)

# Durable internal-outcome decisions (KORERECON_DECISION_LOG_PATH; in-memory
# only when unset/unavailable). Internal opinions — never settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KORERECON_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:korerecon",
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
        "runbooks": [ADJUST_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class CreateProfileReq(BaseModel):
    name: str
    currency: str
    tolerance: MoneyReq


class ReasonReq(BaseModel):
    reason: str = ""


class CreateReconReq(BaseModel):
    name: str
    currency: str
    tolerance: MoneyReq


class RecordReq(BaseModel):
    record_id: str
    key: str
    amount: MoneyReq


class OpenBreakReq(BaseModel):
    reconciliation_id: str
    reason: str
    side: str = ""
    amount: MoneyReq


class InvestigateReq(BaseModel):
    investigator: str


class ResolveReq(BaseModel):
    resolution_reference: str


# ================================================================= profiles


def _profile_or_404(pid: str) -> MatchProfile:
    p = _profiles.load(pid)
    if p is None:
        raise HTTPException(status_code=404, detail="profile not found")
    return p


@app.post("/api/v1/profiles")
def create_profile(
    req: CreateProfileReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    tol = _money(req.tolerance.amount, req.tolerance.currency)
    try:
        p, evt = MatchProfile.create(
            name=req.name, currency=req.currency, tolerance=tol, correlation_id=cid
        )
    except ReconDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _profiles.save_new(p.aggregate_id, [evt])
    return p.snapshot()


@app.post("/api/v1/profiles/{profile_id}/retire")
def retire_profile(
    profile_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_profile(
        profile_id, "retire", _cid(x_correlation_id), reason=req.reason
    )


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
    p = _profile_or_404(profile_id)
    version = p.version
    try:
        evt = getattr(p, command)(correlation_id=cid, **kwargs)
        _profiles.append(profile_id, [evt], version)
    except (ReconDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return p.snapshot()


# ================================================================= reconciliations


def _recon_or_404(rid: str) -> Reconciliation:
    r = _recons.load(rid)
    if r is None:
        raise HTTPException(status_code=404, detail="reconciliation not found")
    return r


@app.post("/api/v1/reconciliations")
def create_recon(
    req: CreateReconReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    tol = _money(req.tolerance.amount, req.tolerance.currency)
    try:
        r, evt = Reconciliation.create(
            name=req.name, currency=req.currency, tolerance=tol, correlation_id=cid
        )
    except ReconDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _recons.save_new(r.aggregate_id, [evt])
    return r.snapshot()


@app.post("/api/v1/reconciliations/{recon_id}/internal")
def add_internal(
    recon_id: str, req: RecordReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    amount = _money(req.amount.amount, req.amount.currency)
    return _mutate_recon(
        recon_id,
        "add_internal",
        _cid(x_correlation_id),
        record_id=req.record_id,
        key=req.key,
        amount=amount,
    )


@app.post("/api/v1/reconciliations/{recon_id}/external")
def add_external(
    recon_id: str, req: RecordReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    amount = _money(req.amount.amount, req.amount.currency)
    return _mutate_recon(
        recon_id,
        "add_external",
        _cid(x_correlation_id),
        record_id=req.record_id,
        key=req.key,
        amount=amount,
    )


@app.post("/api/v1/reconciliations/{recon_id}/run")
def run_recon(
    recon_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_recon(recon_id, "run", _cid(x_correlation_id))


@app.get("/api/v1/reconciliations/{recon_id}")
def get_recon(recon_id: str) -> Dict[str, Any]:
    return _recon_or_404(recon_id).snapshot()


@app.get("/api/v1/reconciliations/{recon_id}/audit")
def recon_audit(recon_id: str) -> Dict[str, Any]:
    _recon_or_404(recon_id)
    return {"reconciliationId": recon_id, "events": _recons.audit_trail(recon_id)}


def _mutate_recon(
    recon_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    r = _recon_or_404(recon_id)
    version = r.version
    try:
        evt = getattr(r, command)(correlation_id=cid, **kwargs)
        _recons.append(recon_id, [evt], version)
    except (ReconDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return r.snapshot()


# ================================================================= breaks


def _break_or_404(bid: str) -> Break:
    b = _breaks.load(bid)
    if b is None:
        raise HTTPException(status_code=404, detail="break not found")
    return b


@app.post("/api/v1/breaks")
def open_break(
    req: OpenBreakReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    amount = _money(req.amount.amount, req.amount.currency)
    try:
        b, evt = Break.open(
            reconciliation_id=req.reconciliation_id,
            reason=req.reason,
            side=req.side,
            amount=amount,
            correlation_id=cid,
        )
    except ReconDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _breaks.save_new(b.aggregate_id, [evt])
    return b.snapshot()


@app.post("/api/v1/breaks/{break_id}/investigate")
def investigate_break(
    break_id: str, req: InvestigateReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_break(
        break_id, "investigate", _cid(x_correlation_id), investigator=req.investigator
    )


@app.post("/api/v1/breaks/{break_id}/propose-adjustment")
def propose_adjustment(
    break_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_break(
        break_id,
        "propose_adjustment",
        _cid(x_correlation_id),
        runbook_id=ADJUST_RUNBOOK,
    )
    _record_decision(
        scope=f"korerecon:break:{break_id}",
        decision="accept_for_purpose",
        rule_id="recon.propose-adjustment",
        evidence_ref=ADJUST_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before adjustment",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        ADJUST_RUNBOOK,
        "Corrective adjustment is not posted here — confirm the runbook to adjust.",
    )
    return snap


@app.post("/api/v1/breaks/{break_id}/resolve")
def resolve_break(
    break_id: str, req: ResolveReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_break(
        break_id,
        "resolve",
        _cid(x_correlation_id),
        resolution_reference=req.resolution_reference,
    )
    _record_decision(
        scope=f"korerecon:break:{break_id}",
        decision="accept_for_purpose",
        rule_id="recon.resolve-break",
        evidence_ref=req.resolution_reference or "unspecified",
        next_action="confirm resolution evidence via break audit trail",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "resolved status is an internal claim against caller-supplied "
        "reference — not settlement evidence"
    )
    return snap


@app.post("/api/v1/breaks/{break_id}/write-off")
def write_off_break(
    break_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_break(
        break_id, "write_off", _cid(x_correlation_id), reason=req.reason
    )
    _record_decision(
        scope=f"korerecon:break:{break_id}",
        decision="accept_for_purpose",
        rule_id="recon.write-off-break",
        evidence_ref="break-write-off",
        next_action="written-off variance tracked via break audit trail",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "write-off is an internal recon state — not settlement evidence"
    )
    return snap


@app.get("/api/v1/breaks/{break_id}")
def get_break(break_id: str) -> Dict[str, Any]:
    return _break_or_404(break_id).snapshot()


@app.get("/api/v1/breaks/{break_id}/audit")
def break_audit(break_id: str) -> Dict[str, Any]:
    _break_or_404(break_id)
    return {"breakId": break_id, "events": _breaks.audit_trail(break_id)}


def _mutate_break(
    break_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    b = _break_or_404(break_id)
    version = b.version
    try:
        evt = getattr(b, command)(correlation_id=cid, **kwargs)
        _breaks.append(break_id, [evt], version)
    except (ReconDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return b.snapshot()
