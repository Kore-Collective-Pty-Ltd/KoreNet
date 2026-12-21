"""KoreCard Issuing — HTTP surface (FastAPI).

Exposes card lifecycle, real-time authorization decisioning, and disputes — all
propose-only for money movement:

  Cards ........... request / issue (PAN returned ONCE, never stored) / activate /
      freeze / unfreeze / set controls / close  + get + audit
  Authorizations .. authorize (deterministic controls decision: APPROVE/DECLINE) /
      PROPOSE capture (gated) / reverse  + get + audit
  Disputes ........ open / submit evidence / resolve (cardholder resolution
      PROPOSES a gated refund)  + get + audit

DOCTRINE — an authorization is a *decision* + available-balance hold; it moves no
money. Capture/clearing and dispute refunds are gated runbook-executor actions
(CONFIRM RUNBOOK EXECUTION + PNR preflight). Money is exact Decimal. The clear
PAN is generated once at issuance, returned once, and NEVER persisted or logged.
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))

from fastapi import Body, FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from controls import AuthorizationContext, AuthorizationRequest  # noqa: E402
from domain import Authorization, Card, CardError, Dispute  # noqa: E402
from money import Money, MoneyError  # noqa: E402
from store import EventPublisher, EventStore, Repository, emit_error  # noqa: E402

VERSION = "1.0.0"
SERVICE = "korecard-issuing"
CAPTURE_RUNBOOK = "RB-CARD-CAPTURE-001"
REFUND_RUNBOOK = "RB-CARD-REFUND-001"

app = FastAPI(title="KoreCard Issuing", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_cards = Repository(_store, _publisher, Card.rehydrate)
_auths = Repository(_store, _publisher, Authorization.rehydrate)
_disputes = Repository(_store, _publisher, Dispute.rehydrate)


def _cid(x: Optional[str]) -> str:
    return x or str(uuid.uuid4())


def _money(d: Dict[str, Any]) -> Money:
    try:
        return Money.of(d["amount"], d["currency"])
    except (KeyError, MoneyError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=f"invalid money: {exc}")


def _gate(runbook_id: str, note: str) -> Dict[str, Any]:
    return {"runbookId": runbook_id,
            "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {runbook_id}", "note": note}


@app.middleware("http")
async def correlation_mw(request: Request, call_next):
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    try:
        response = await call_next(request)
    except HTTPException:
        raise
    except Exception as exc:  # pragma: no cover - defensive
        emit_error("infrastructure", "UNHANDLED", str(exc), correlation_id=cid, severity="CRITICAL")
        return JSONResponse(status_code=500, content={"error": "internal", "correlationId": cid})
    response.headers["X-Correlation-Id"] = cid
    return response


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {"status": "ready", "service": SERVICE, "executionMode": "propose-only",
            "runbooks": [CAPTURE_RUNBOOK, REFUND_RUNBOOK]}


# ================================================================= models

class MoneyReq(BaseModel):
    amount: str
    currency: str


class CardRequestReq(BaseModel):
    cardholder: str
    currency: str
    bin: str
    kore_id: str = ""
    card_type: str = "virtual"
    scheme: str = "visa"


class IssueReq(BaseModel):
    issue_date: Optional[str] = None
    validity_years: int = 3
    pan_length: int = 16


class AuthorizeReq(BaseModel):
    amount: MoneyReq
    mcc: str
    country: str
    channel: str
    merchant: str = ""
    available_balance: MoneyReq
    daily_spent: Optional[MoneyReq] = None
    monthly_spent: Optional[MoneyReq] = None
    daily_count: int = 0


class DisputeOpenReq(BaseModel):
    authorization_id: str
    amount: MoneyReq
    reason_code: str


# ================================================================= cards

@app.post("/api/v1/cards")
def request_card(req: CardRequestReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    try:
        card, evt = Card.request(
            cardholder=req.cardholder, currency=req.currency, bin=req.bin, kore_id=req.kore_id,
            card_type=req.card_type, scheme=req.scheme, correlation_id=cid)
        _cards.save_new(card.aggregate_id, [evt])
        return {"correlationId": cid, "card": card.snapshot()}
    except (CardError, MoneyError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/cards/{card_id}/issue")
def issue_card(card_id: str, req: IssueReq = Body(default=IssueReq()),
               x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    card = _card_or_404(card_id)
    try:
        issue_date = date.fromisoformat(req.issue_date) if req.issue_date else date.today()
        v = card.version
        evt = card.issue(issue_date=issue_date, validity_years=req.validity_years,
                         pan_length=req.pan_length, correlation_id=cid)
        _cards.append(card.aggregate_id, [evt], v)
        # PCI: the clear PAN is returned exactly once and is NOT persisted anywhere.
        return {"correlationId": cid, "card": card.snapshot(),
                "pan": card._issued_pan, "expiry": card.expiry,
                "notice": "PAN is shown once and is never stored or logged."}
    except (CardError, ValueError) as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/cards/{card_id}/activate")
def activate_card(card_id: str, x_correlation_id: Optional[str] = Header(None)):
    return _card_cmd(card_id, "activate", {}, _cid(x_correlation_id))


@app.post("/api/v1/cards/{card_id}/freeze")
def freeze_card(card_id: str, reason: str = Body("", embed=True),
                x_correlation_id: Optional[str] = Header(None)):
    return _card_cmd(card_id, "freeze", {"reason": reason}, _cid(x_correlation_id))


@app.post("/api/v1/cards/{card_id}/unfreeze")
def unfreeze_card(card_id: str, x_correlation_id: Optional[str] = Header(None)):
    return _card_cmd(card_id, "unfreeze", {}, _cid(x_correlation_id))


@app.post("/api/v1/cards/{card_id}/controls")
def set_controls(card_id: str, controls: Dict[str, Any] = Body(...),
                 x_correlation_id: Optional[str] = Header(None)):
    return _card_cmd(card_id, "set_controls", {"controls": controls}, _cid(x_correlation_id))


@app.post("/api/v1/cards/{card_id}/close")
def close_card(card_id: str, reason: str = Body("", embed=True),
               x_correlation_id: Optional[str] = Header(None)):
    return _card_cmd(card_id, "close", {"reason": reason}, _cid(x_correlation_id))


@app.get("/api/v1/cards/{card_id}")
def get_card(card_id: str):
    return _card_or_404(card_id).snapshot()


@app.get("/api/v1/cards/{card_id}/audit")
def card_audit(card_id: str):
    trail = _cards.audit_trail(card_id)
    if not trail:
        raise HTTPException(status_code=404, detail="card not found")
    return {"cardId": card_id, "events": trail}


# ================================================================= authorizations

@app.post("/api/v1/cards/{card_id}/authorize")
def authorize(card_id: str, req: AuthorizeReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    card = _card_or_404(card_id)
    try:
        amount = _money(req.amount.model_dump())
        available = _money(req.available_balance.model_dump())
        daily = _money(req.daily_spent.model_dump()) if req.daily_spent else Money.zero(card.currency)
        monthly = _money(req.monthly_spent.model_dump()) if req.monthly_spent else Money.zero(card.currency)
        request = AuthorizationRequest(amount=amount, mcc=req.mcc, country=req.country,
                                       channel=req.channel, merchant=req.merchant)
        context = AuthorizationContext(card_status=card.status.value,
                                       available_balance=available, daily_spent=daily,
                                       monthly_spent=monthly, daily_count=req.daily_count)
        auth, evt, decision = Authorization.authorize(
            card_token=card.token, controls=card.spending_controls(), request=request,
            context=context, correlation_id=cid)
        _auths.save_new(auth.aggregate_id, [evt])
        return {"correlationId": cid, "authorization": auth.snapshot(),
                "decision": decision.to_dict()}
    except CardError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/authorizations/{auth_id}/propose-capture")
def propose_capture(auth_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    auth = _auth_or_404(auth_id)
    try:
        v = auth.version
        evt = auth.propose_capture(runbook_id=CAPTURE_RUNBOOK, correlation_id=cid)
        _auths.append(auth.aggregate_id, [evt], v)
        return {"correlationId": cid, "authorization": auth.snapshot(),
                "executionMode": "propose-only",
                "gatedExecution": _gate(CAPTURE_RUNBOOK,
                    "Capture/clearing of an approved authorization is executed by the gated "
                    "runbook-executor with PNR preflight. This service only proposes.")}
    except CardError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/authorizations/{auth_id}/reverse")
def reverse_auth(auth_id: str, reason: str = Body("", embed=True),
                 x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    auth = _auth_or_404(auth_id)
    try:
        v = auth.version
        evt = auth.reverse(reason=reason, correlation_id=cid)
        _auths.append(auth.aggregate_id, [evt], v)
        return {"correlationId": cid, "authorization": auth.snapshot()}
    except CardError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.get("/api/v1/authorizations/{auth_id}")
def get_auth(auth_id: str):
    return _auth_or_404(auth_id).snapshot()


@app.get("/api/v1/authorizations/{auth_id}/audit")
def auth_audit(auth_id: str):
    trail = _auths.audit_trail(auth_id)
    if not trail:
        raise HTTPException(status_code=404, detail="authorization not found")
    return {"authorizationId": auth_id, "events": trail}


# ================================================================= disputes

@app.post("/api/v1/disputes")
def open_dispute(req: DisputeOpenReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    try:
        dsp, evt = Dispute.open(authorization_id=req.authorization_id,
                                amount=_money(req.amount.model_dump()),
                                reason_code=req.reason_code, correlation_id=cid)
        _disputes.save_new(dsp.aggregate_id, [evt])
        return {"correlationId": cid, "dispute": dsp.snapshot()}
    except CardError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/disputes/{dispute_id}/evidence")
def submit_evidence(dispute_id: str, evidence: str = Body(..., embed=True),
                    x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    dsp = _dispute_or_404(dispute_id)
    try:
        v = dsp.version
        evt = dsp.submit_evidence(evidence=evidence, correlation_id=cid)
        _disputes.append(dsp.aggregate_id, [evt], v)
        return {"correlationId": cid, "dispute": dsp.snapshot()}
    except CardError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/disputes/{dispute_id}/resolve")
def resolve_dispute(dispute_id: str, outcome: str = Body(..., embed=True),
                    x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    dsp = _dispute_or_404(dispute_id)
    try:
        v = dsp.version
        evt = dsp.resolve(outcome=outcome, refund_runbook_id=REFUND_RUNBOOK, correlation_id=cid)
        _disputes.append(dsp.aggregate_id, [evt], v)
        body: Dict[str, Any] = {"correlationId": cid, "dispute": dsp.snapshot()}
        if outcome == "cardholder":
            body["executionMode"] = "propose-only"
            body["gatedExecution"] = _gate(REFUND_RUNBOOK,
                "A cardholder-favourable refund is executed by the gated runbook-executor "
                "with PNR preflight. This service only proposes.")
        return body
    except CardError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.get("/api/v1/disputes/{dispute_id}")
def get_dispute(dispute_id: str):
    return _dispute_or_404(dispute_id).snapshot()


@app.get("/api/v1/disputes/{dispute_id}/audit")
def dispute_audit(dispute_id: str):
    trail = _disputes.audit_trail(dispute_id)
    if not trail:
        raise HTTPException(status_code=404, detail="dispute not found")
    return {"disputeId": dispute_id, "events": trail}


# ================================================================= helpers

def _card_cmd(card_id: str, cmd: str, kwargs: Dict[str, Any], cid: str):
    card = _card_or_404(card_id)
    try:
        v = card.version
        evt = getattr(card, cmd)(correlation_id=cid, **kwargs)
        _cards.append(card.aggregate_id, [evt], v)
        return {"correlationId": cid, "card": card.snapshot()}
    except CardError as e:
        raise HTTPException(status_code=409, detail=str(e))


def _card_or_404(card_id: str) -> Card:
    card = _cards.load(card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="card not found")
    return card


def _auth_or_404(auth_id: str) -> Authorization:
    auth = _auths.load(auth_id)
    if auth is None:
        raise HTTPException(status_code=404, detail="authorization not found")
    return auth


def _dispute_or_404(dispute_id: str) -> Dispute:
    dsp = _disputes.load(dispute_id)
    if dsp is None:
        raise HTTPException(status_code=404, detail="dispute not found")
    return dsp
