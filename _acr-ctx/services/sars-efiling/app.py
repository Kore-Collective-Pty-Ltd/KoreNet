"""SARS eFiling connector — HTTP surface (FastAPI).

Manages the EMP201 declaration lifecycle and drives submissions over the real
SARS channels (Secure Web: HTTPS Direct Data Flow when enrolled; e@syFile
package or sealed evidence otherwise).

DOCTRINE — submission is gated, fail-closed: confirmation phrase + PNR
preflight + an enrolled channel. No channel fabricates a SARS acknowledgement;
``ackReference`` is populated only from a real channel response. Every state
change is an audited domain event (EventStore + Service Bus + canonical log).
"""

from __future__ import annotations

import json
import os
import urllib.request
import uuid
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Optional

import sys
sys.path.insert(0, os.path.dirname(__file__))

from channels import (  # noqa: E402
    ChannelNotConfigured,
    ChannelRejected,
    ManualChannel,
    resolve_channel,
)
from domain import (  # noqa: E402
    EfilingDeclaration,
    EfilingDomainError,
    DeclarationState,
)
from emp201 import Emp201Contact, Emp201Declaration, Emp201Error  # noqa: E402
from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from money import Money, MoneyError  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from store import EventPublisher, EventStore, Repository, emit_error  # noqa: E402

VERSION = "1.0.0"
SERVICE = "sars-efiling"
SUBMIT_RUNBOOK = "RB-EFILING-EMP201-SUBMIT-001"
SUBMIT_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {SUBMIT_RUNBOOK}"

app = FastAPI(title="KoreNet SARS eFiling Connector", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_declarations = Repository(_store, _publisher, EfilingDeclaration.rehydrate)


def _cid(x: Optional[str]) -> str:
    return x or str(uuid.uuid4())


def _money(amount: str, currency: str = "ZAR") -> Money:
    try:
        return Money(Decimal(str(amount)), currency)
    except (InvalidOperation, MoneyError) as exc:
        raise HTTPException(400, f"invalid amount {amount!r}: {exc}")


def _gate(cid: str, note: str) -> None:
    emit_error("compliance", "GATE", note, correlation_id=cid, severity="INFO")


@app.middleware("http")
async def correlation_mw(request: Request, call_next):
    cid = request.headers.get("x-correlation-id") or str(uuid.uuid4())
    request.state.correlation_id = cid
    resp = await call_next(request)
    resp.headers["x-correlation-id"] = cid
    return resp


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {"ok": True, "declarations": len(_store.all_ids())}


# ---------------------------------------------------------------- requests


class ContactIn(BaseModel):
    firstName: str
    surname: str
    position: str
    phone: str


class DeclarationIn(BaseModel):
    payeRef: str
    uifRef: str
    sdlRef: str
    period: str            # YYYYMM
    paye: str
    sdl: str
    uif: str
    etiUtilised: str = "0"
    etiClaimed: bool = False
    penaltyInterest: str = "0"
    prn: Optional[str] = None
    contact: ContactIn


DEFAULT_CHANNEL = os.getenv("SARS_EFILING_CHANNEL", "MANUAL")


class ChannelIn(BaseModel):
    channel: str = DEFAULT_CHANNEL  # MANUAL | EASYFILE | HTTPS_DATAFLOW


class SubmitIn(BaseModel):
    channel: str = DEFAULT_CHANNEL
    confirmationPhrase: str = ""


class AckIn(BaseModel):
    ackReference: str


class RejectIn(BaseModel):
    reason: str


# ---------------------------------------------------------------- helpers


def _build_declaration(body: DeclarationIn) -> Emp201Declaration:
    d = Emp201Declaration(
        paye_ref=body.payeRef,
        uif_ref=body.uifRef,
        sdl_ref=body.sdlRef,
        period=body.period,
        paye=_money(body.paye),
        sdl=_money(body.sdl),
        uif=_money(body.uif),
        eti_utilised=_money(body.etiUtilised),
        penalty_interest=_money(body.penaltyInterest),
        eti_claimed=body.etiClaimed,
        prn=body.prn,
        contact=Emp201Contact(
            first_name=body.contact.firstName,
            surname=body.contact.surname,
            position=body.contact.position,
            phone=body.contact.phone,
        ),
    )
    try:
        d.validate()
    except Emp201Error as exc:
        raise HTTPException(422, str(exc))
    return d


def _get(aggregate_id: str) -> EfilingDeclaration:
    d = _declarations.load(aggregate_id)
    if d is None:
        raise HTTPException(404, "declaration not found")
    return d


def _view(d: EfilingDeclaration) -> Dict[str, Any]:
    return {
        "id": d.id,
        "state": d.state.value,
        "channel": d.channel,
        "artefactPath": d.artefact_path,
        "ackReference": d.ack_reference,
        "rejectReason": d.reject_reason,
        "version": d.version,
        "payload": d.payload,
    }


def _pnr_preflight(cid: str) -> Dict[str, Any]:
    """PNR go-live gate — fail-closed."""
    base = os.getenv("PNR_PREFLIGHT_URL", "").rstrip("/")
    if not base:
        return {"allowed": False, "reason": "PNR_PREFLIGHT_URL not configured"}
    token = (os.getenv("PNR_PREFLIGHT_TOKEN") or os.getenv("PNR_BEARER_TOKEN")
             or os.getenv("SENTINEL_BEARER") or "")
    req = urllib.request.Request(
        base + "/api/v1/pnr/go-live/status",
        headers={"Authorization": f"Bearer {token}"} if token else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            status = json.loads(resp.read().decode())
    except Exception as exc:
        return {"allowed": False, "reason": f"pnr unreachable: {exc}"}
    state = status.get("state")
    if state in (1, "Armed") and not status.get("killSwitchArmed"):
        return {"allowed": True, "state": state, "armedBy": status.get("armedBy")}
    return {"allowed": False, "reason": f"pnr state={state} killSwitch={status.get('killSwitchArmed')}"}


# ---------------------------------------------------------------- endpoints


@app.post("/api/v1/declarations", status_code=201)
def create_declaration(body: DeclarationIn, request: Request) -> Dict[str, Any]:
    """Create + validate an EMP201 declaration (DRAFT -> VALIDATED)."""
    cid = request.state.correlation_id
    decl = _build_declaration(body)
    agg, events = EfilingDeclaration.create(cid, decl.to_canonical_dict())
    _declarations.save_new(agg.id, events)
    _declarations.append(agg.id, agg.validate(cid), expected_version=1)
    loaded = _get(agg.id)
    return {"id": loaded.id, "state": loaded.state.value, "declaration": decl.to_canonical_dict()}


@app.get("/api/v1/declarations/{aggregate_id}")
def get_declaration(aggregate_id: str) -> Dict[str, Any]:
    return _view(_get(aggregate_id))


@app.get("/api/v1/declarations/{aggregate_id}/audit")
def audit_declaration(aggregate_id: str):
    return _declarations.audit_trail(aggregate_id)


@app.post("/api/v1/declarations/{aggregate_id}/package")
def package_declaration(aggregate_id: str, body: ChannelIn, request: Request) -> Dict[str, Any]:
    """Produce the channel artefact (VALIDATED -> PACKAGED). Idempotent."""
    cid = request.state.correlation_id
    agg = _get(aggregate_id)
    channel = resolve_channel(body.channel)
    decl = Emp201Declaration(
        paye_ref=agg.payload["payeRef"], uif_ref=agg.payload["uifRef"],
        sdl_ref=agg.payload["sdlRef"], period=agg.payload["period"],
        paye=_money(agg.payload["paye"]), sdl=_money(agg.payload["sdl"]),
        uif=_money(agg.payload["uif"]), eti_utilised=_money(agg.payload["etiUtilised"]),
        penalty_interest=_money(agg.payload["penaltyInterest"]),
        eti_claimed=bool(agg.payload.get("etiClaimed")), prn=agg.payload.get("prn"),
        contact=Emp201Contact(
            first_name=agg.payload["contact"]["firstName"],
            surname=agg.payload["contact"]["surname"],
            position=agg.payload["contact"]["position"],
            phone=agg.payload["contact"]["phone"],
        ),
    )
    try:
        result = channel.submit(decl, correlation_id=cid)
    except ChannelNotConfigured as exc:
        raise HTTPException(503, str(exc))
    _declarations.append(agg.id, agg.packaged(cid, result.channel, result.artefact_path),
                         expected_version=agg.version)
    return {"id": agg.id, "state": "PACKAGED", "channel": result.channel,
            "artefactPath": result.artefact_path, "detail": result.detail}


@app.post("/api/v1/declarations/{aggregate_id}/submit")
def submit_declaration(aggregate_id: str, body: SubmitIn, request: Request) -> Dict[str, Any]:
    """Gated submission (PACKAGED -> SUBMITTED). Fail-closed.

    Requires: exact confirmation phrase, PNR armed + kill-switch clear, an
    enrolled submission channel. MANUAL/EVIDENCE channels package evidence but
    cannot reach SUBMITTED — no fabricated acknowledgements.
    """
    cid = request.state.correlation_id
    agg = _get(aggregate_id)

    if body.confirmationPhrase.strip() != SUBMIT_CONFIRMATION:
        _gate(cid, f"submit blocked: bad confirmation for {aggregate_id}")
        raise HTTPException(403, f"required phrase: {SUBMIT_CONFIRMATION}")

    pnr = _pnr_preflight(cid)
    if not pnr.get("allowed"):
        _gate(cid, f"submit blocked by PNR for {aggregate_id}: {pnr.get('reason')}")
        return JSONResponse(status_code=423, content={"ok": False, "status": "BLOCKED_PNR", "pnr": pnr})

    channel = resolve_channel(body.channel)
    if isinstance(channel, ManualChannel):
        return JSONResponse(status_code=422, content={
            "ok": False, "status": "BLOCKED_NO_CHANNEL",
            "reason": "no enrolled SARS channel — package() produces evidence/e@syFile artefacts; "
                      "submit requires EASYFILE (human rail) or HTTPS_DATAFLOW (enrolled channel)",
        })

    decl = Emp201Declaration(
        paye_ref=agg.payload["payeRef"], uif_ref=agg.payload["uifRef"],
        sdl_ref=agg.payload["sdlRef"], period=agg.payload["period"],
        paye=_money(agg.payload["paye"]), sdl=_money(agg.payload["sdl"]),
        uif=_money(agg.payload["uif"]), eti_utilised=_money(agg.payload["etiUtilised"]),
        penalty_interest=_money(agg.payload["penaltyInterest"]),
        eti_claimed=bool(agg.payload.get("etiClaimed")), prn=agg.payload.get("prn"),
        contact=Emp201Contact(
            first_name=agg.payload["contact"]["firstName"],
            surname=agg.payload["contact"]["surname"],
            position=agg.payload["contact"]["position"],
            phone=agg.payload["contact"]["phone"],
        ),
    )
    try:
        result = channel.submit(decl, correlation_id=cid)
    except ChannelNotConfigured as exc:
        return JSONResponse(status_code=503, content={"ok": False, "status": "BLOCKED_CHANNEL", "reason": str(exc)})
    except ChannelRejected as exc:
        _declarations.append(agg.id, agg.rejected(cid, str(exc)), expected_version=agg.version)
        return JSONResponse(status_code=502, content={"ok": False, "status": "REJECTED", "reason": str(exc)})

    if result.status != "SUBMITTED":
        # EASYFILE produces a package — it is the human rail, not a submission.
        _declarations.append(agg.id, agg.packaged(cid, result.channel, result.artefact_path),
                             expected_version=agg.version)
        return {"ok": True, "status": result.status, "channel": result.channel,
                "artefactPath": result.artefact_path, "detail": result.detail}

    _declarations.append(agg.id, agg.submitted(cid, result.channel, result.ack_reference),
                         expected_version=agg.version)
    return {"ok": True, "status": "SUBMITTED", "channel": result.channel,
            "ackReference": result.ack_reference, "artefactPath": result.artefact_path,
            "pnrPreflight": pnr}


@app.post("/api/v1/declarations/{aggregate_id}/acknowledge")
def acknowledge_declaration(aggregate_id: str, body: AckIn, request: Request) -> Dict[str, Any]:
    """Record the SARS acknowledgement/PRN for a submitted declaration."""
    cid = request.state.correlation_id
    agg = _get(aggregate_id)
    _declarations.append(agg.id, agg.acknowledged(cid, body.ackReference), expected_version=agg.version)
    return {"id": agg.id, "state": "ACKNOWLEDGED", "ackReference": body.ackReference}


@app.post("/api/v1/declarations/{aggregate_id}/reject")
def reject_declaration(aggregate_id: str, body: RejectIn, request: Request) -> Dict[str, Any]:
    """Record a channel/SARS rejection for a submitted declaration."""
    cid = request.state.correlation_id
    agg = _get(aggregate_id)
    _declarations.append(agg.id, agg.rejected(cid, body.reason), expected_version=agg.version)
    return {"id": agg.id, "state": "REJECTED", "reason": body.reason}
