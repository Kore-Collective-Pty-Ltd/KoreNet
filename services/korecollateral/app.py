"""KoreCollateral — HTTP surface (FastAPI).

Exposes three bounded contexts, all propose-only for collateral movement:

  Agreements ....... draft / activate / set haircut / amend terms / terminate + audit.
  Positions ........ open / pledge (post-haircut valuation) / update exposure /
      live margin status / PROPOSE margin call (gated) / close + audit.
  Margin calls ..... issue / agree / PROPOSE settlement (gated) / dispute /
      cancel + audit.

DOCTRINE — nothing executes collateral movement. A margin call reaches
SETTLEMENT_PROPOSED and STOPS; the actual collateral transfer is a gated
runbook-executor action (CONFIRM RUNBOOK EXECUTION + PNR preflight). Money is
exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# propose-margin-call/propose-settlement transitions are internal outcomes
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

from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from domain import (
    CollateralAgreement,
    CollateralError,  # noqa: E402
    CollateralPosition,
    MarginCall,
)
from money import Money, MoneyError  # noqa: E402
from store import (
    ConcurrencyError,
    EventPublisher,
    EventStore,  # noqa: E402
    Repository,
    emit_error,
)

VERSION = "1.0.0"
SERVICE = "korecollateral"
MARGIN_CALL_RUNBOOK = "RB-COLLATERAL-MARGINCALL-001"
CALL_SETTLE_RUNBOOK = "RB-COLLATERAL-SETTLE-001"

app = FastAPI(title="KoreCollateral", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_agreements = Repository(_store, _publisher, CollateralAgreement.rehydrate)
_positions = Repository(_store, _publisher, CollateralPosition.rehydrate)
_calls = Repository(_store, _publisher, MarginCall.rehydrate)

# Durable internal-outcome decisions (KORECOLLATERAL_DECISION_LOG_PATH;
# in-memory only when unset/unavailable). Internal opinions — never
# settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KORECOLLATERAL_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:korecollateral",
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
        "runbooks": [MARGIN_CALL_RUNBOOK, CALL_SETTLE_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class DraftAgreementReq(BaseModel):
    party_a: str
    party_b: str
    base_currency: str
    threshold: MoneyReq
    mta: MoneyReq


class HaircutReq(BaseModel):
    asset_class: str
    haircut: str


class AmendReq(BaseModel):
    threshold: MoneyReq
    mta: MoneyReq


class ReasonReq(BaseModel):
    reason: str = ""


class OpenPositionReq(BaseModel):
    agreement_id: str
    base_currency: str
    exposure: MoneyReq
    threshold: MoneyReq
    mta: MoneyReq


class PledgeReq(BaseModel):
    asset_class: str
    market_value: MoneyReq
    haircut: str


class ExposureReq(BaseModel):
    exposure: MoneyReq


class IssueCallReq(BaseModel):
    agreement_id: str
    position_id: str
    direction: str
    call_amount: MoneyReq


class DisputeReq(BaseModel):
    reason: str = ""
    disputed_amount: MoneyReq


# ================================================================= agreements


def _agreement_or_404(agreement_id: str) -> CollateralAgreement:
    a = _agreements.load(agreement_id)
    if a is None:
        raise HTTPException(status_code=404, detail="agreement not found")
    return a


@app.post("/api/v1/agreements")
def draft_agreement(
    req: DraftAgreementReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    threshold = _money(req.threshold.amount, req.threshold.currency)
    mta = _money(req.mta.amount, req.mta.currency)
    try:
        agr, evt = CollateralAgreement.draft(
            party_a=req.party_a,
            party_b=req.party_b,
            base_currency=req.base_currency,
            threshold=threshold,
            mta=mta,
            correlation_id=cid,
        )
    except CollateralError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _agreements.save_new(agr.aggregate_id, [evt])
    return agr.snapshot()


@app.post("/api/v1/agreements/{agreement_id}/activate")
def activate_agreement(
    agreement_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_agreement(agreement_id, "activate", _cid(x_correlation_id))


@app.post("/api/v1/agreements/{agreement_id}/haircut")
def set_haircut(
    agreement_id: str, req: HaircutReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_agreement(
        agreement_id,
        "set_haircut",
        _cid(x_correlation_id),
        asset_class=req.asset_class,
        haircut=req.haircut,
    )


@app.post("/api/v1/agreements/{agreement_id}/amend")
def amend_agreement(
    agreement_id: str, req: AmendReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    threshold = _money(req.threshold.amount, req.threshold.currency)
    mta = _money(req.mta.amount, req.mta.currency)
    return _mutate_agreement(
        agreement_id,
        "amend_terms",
        _cid(x_correlation_id),
        threshold=threshold,
        mta=mta,
    )


@app.post("/api/v1/agreements/{agreement_id}/terminate")
def terminate_agreement(
    agreement_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_agreement(
        agreement_id, "terminate", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/agreements/{agreement_id}")
def get_agreement(agreement_id: str) -> Dict[str, Any]:
    return _agreement_or_404(agreement_id).snapshot()


@app.get("/api/v1/agreements/{agreement_id}/audit")
def agreement_audit(agreement_id: str) -> Dict[str, Any]:
    _agreement_or_404(agreement_id)
    return {
        "agreementId": agreement_id,
        "events": _agreements.audit_trail(agreement_id),
    }


def _mutate_agreement(
    agreement_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    agr = _agreement_or_404(agreement_id)
    version = agr.version
    try:
        evt = getattr(agr, command)(correlation_id=cid, **kwargs)
        _agreements.append(agreement_id, [evt], version)
    except (CollateralError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return agr.snapshot()


# ================================================================= positions


def _position_or_404(position_id: str) -> CollateralPosition:
    p = _positions.load(position_id)
    if p is None:
        raise HTTPException(status_code=404, detail="position not found")
    return p


@app.post("/api/v1/positions")
def open_position(
    req: OpenPositionReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    exposure = _money(req.exposure.amount, req.exposure.currency)
    threshold = _money(req.threshold.amount, req.threshold.currency)
    mta = _money(req.mta.amount, req.mta.currency)
    try:
        pos, evt = CollateralPosition.open(
            agreement_id=req.agreement_id,
            base_currency=req.base_currency,
            exposure=exposure,
            threshold=threshold,
            mta=mta,
            correlation_id=cid,
        )
    except CollateralError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _positions.save_new(pos.aggregate_id, [evt])
    return pos.snapshot()


@app.post("/api/v1/positions/{position_id}/pledge")
def pledge_asset(
    position_id: str, req: PledgeReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    market_value = _money(req.market_value.amount, req.market_value.currency)
    return _mutate_position(
        position_id,
        "pledge",
        _cid(x_correlation_id),
        asset_class=req.asset_class,
        market_value=market_value,
        haircut=req.haircut,
    )


@app.post("/api/v1/positions/{position_id}/exposure")
def update_exposure(
    position_id: str, req: ExposureReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    exposure = _money(req.exposure.amount, req.exposure.currency)
    return _mutate_position(
        position_id, "update_exposure", _cid(x_correlation_id), exposure=exposure
    )


@app.post("/api/v1/positions/{position_id}/propose-margin-call")
def propose_margin_call(
    position_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    snap = _mutate_position(
        position_id, "propose_margin_call", cid, runbook_id=MARGIN_CALL_RUNBOOK
    )
    _record_decision(
        scope=f"korecollateral:position:{position_id}",
        decision="accept_for_purpose",
        rule_id="collateral.propose-margin-call",
        evidence_ref=MARGIN_CALL_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before collateral movement",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        MARGIN_CALL_RUNBOOK,
        "Margin call is not settled here — confirm the runbook to move collateral.",
    )
    return snap


@app.post("/api/v1/positions/{position_id}/close")
def close_position(
    position_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_position(
        position_id, "close", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/positions/{position_id}")
def get_position(position_id: str) -> Dict[str, Any]:
    return _position_or_404(position_id).snapshot()


@app.get("/api/v1/positions/{position_id}/audit")
def position_audit(position_id: str) -> Dict[str, Any]:
    _position_or_404(position_id)
    return {"positionId": position_id, "events": _positions.audit_trail(position_id)}


def _mutate_position(
    position_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    pos = _position_or_404(position_id)
    version = pos.version
    try:
        evt = getattr(pos, command)(correlation_id=cid, **kwargs)
        _positions.append(position_id, [evt], version)
    except (CollateralError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return pos.snapshot()


# ================================================================= margin calls


def _call_or_404(call_id: str) -> MarginCall:
    c = _calls.load(call_id)
    if c is None:
        raise HTTPException(status_code=404, detail="margin call not found")
    return c


@app.post("/api/v1/margin-calls")
def issue_call(
    req: IssueCallReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    call_amount = _money(req.call_amount.amount, req.call_amount.currency)
    try:
        call, evt = MarginCall.issue(
            agreement_id=req.agreement_id,
            position_id=req.position_id,
            direction=req.direction,
            call_amount=call_amount,
            correlation_id=cid,
        )
    except CollateralError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _calls.save_new(call.aggregate_id, [evt])
    return call.snapshot()


@app.post("/api/v1/margin-calls/{call_id}/agree")
def agree_call(
    call_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_call(call_id, "agree", _cid(x_correlation_id))


@app.post("/api/v1/margin-calls/{call_id}/propose-settlement")
def propose_call_settlement(
    call_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    snap = _mutate_call(
        call_id, "propose_settlement", cid, runbook_id=CALL_SETTLE_RUNBOOK
    )
    _record_decision(
        scope=f"korecollateral:margin-call:{call_id}",
        decision="accept_for_purpose",
        rule_id="collateral.propose-settlement",
        evidence_ref=CALL_SETTLE_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before collateral movement",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        CALL_SETTLE_RUNBOOK,
        "Collateral movement is not executed here — confirm the runbook to settle.",
    )
    return snap


@app.post("/api/v1/margin-calls/{call_id}/dispute")
def dispute_call(
    call_id: str, req: DisputeReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    disputed = _money(req.disputed_amount.amount, req.disputed_amount.currency)
    return _mutate_call(
        call_id,
        "dispute",
        _cid(x_correlation_id),
        reason=req.reason,
        disputed_amount=disputed,
    )


@app.post("/api/v1/margin-calls/{call_id}/cancel")
def cancel_call(
    call_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_call(call_id, "cancel", _cid(x_correlation_id), reason=req.reason)


@app.get("/api/v1/margin-calls/{call_id}")
def get_call(call_id: str) -> Dict[str, Any]:
    return _call_or_404(call_id).snapshot()


@app.get("/api/v1/margin-calls/{call_id}/audit")
def call_audit(call_id: str) -> Dict[str, Any]:
    _call_or_404(call_id)
    return {"marginCallId": call_id, "events": _calls.audit_trail(call_id)}


def _mutate_call(call_id: str, command: str, cid: str, **kwargs: Any) -> Dict[str, Any]:
    call = _call_or_404(call_id)
    version = call.version
    try:
        evt = getattr(call, command)(correlation_id=cid, **kwargs)
        _calls.append(call_id, [evt], version)
    except (CollateralError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return call.snapshot()
