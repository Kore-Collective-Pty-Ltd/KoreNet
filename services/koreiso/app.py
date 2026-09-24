"""koreiso — ISO 20022 & Payment Rail Modernization control plane (Top-50 #31–#40).

A thin, fail-closed HTTP surface over ``iso20022_rails.Iso20022RailsEngine``
(services/shared). It validates and canonicalises ISO 20022 messages, governs
UETRs, routes across rails, optimizes cost and reports rail availability. It does
NOT transmit messages or move money — every bank-API connector prepares a
canonical request with ``transmit=False`` and live transmission is gated off
(shadow-mode / API_FIRST_BANK_CONNECTIVITY / NO_DIRECT_PAYMENT_EXECUTION_BYPASS).

Every authoritative action emits a mandatory structured event to stdout
(NO_EVENT_NO_ACTION); production wiring forwards these to Azure Service Bus.
All doctrine violations return an explicit error (NO_SILENT_FAILURES).
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any, Dict, List, Mapping, Optional

import iso20022_rails as iso
from fastapi import Body, FastAPI, HTTPException
from iso20022_rails import (
    BankApiCapability,
    Iso20022RailsEngine,
    IsoError,
    RailError,
    RoutingError,
    UetrError,
    UetrService,
    ValidationError,
)
from pydantic import BaseModel, Field

VERSION = "1.0.0"
SERVICE = "koreiso"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)

# ---------------------------------------------------- optional Service Bus fabric
_SB_FQDN = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
_SB_TOPIC = os.getenv("KOREISO_EVENT_TOPIC", "settlement-events").strip()
_sb_sender = None


def _init_bus() -> None:
    global _sb_sender
    if not _SB_FQDN:
        return
    try:
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient

        client = ServiceBusClient(_SB_FQDN, DefaultAzureCredential())
        _sb_sender = client.get_topic_sender(topic_name=_SB_TOPIC)
        _log.info(
            json.dumps(
                {
                    "korenet_event": {
                        "eventType": "koreiso.bus.connected",
                        "topic": _SB_TOPIC,
                    },
                    "service": SERVICE,
                }
            )
        )
    except Exception as exc:  # bus is optional; never block startup
        _log.warning(
            json.dumps(
                {
                    "korenet_event": {
                        "eventType": "koreiso.bus.unavailable",
                        "reason": str(exc),
                    },
                    "service": SERVICE,
                }
            )
        )
        _sb_sender = None


_init_bus()


def _event_sink(subject: str, body: Mapping[str, Any]) -> None:
    event = {"eventType": subject, **dict(body)}
    _log.info(
        json.dumps({"korenet_event": event, "service": SERVICE, "version": VERSION})
    )
    if _sb_sender is not None:
        try:
            from azure.servicebus import ServiceBusMessage

            _sb_sender.send_messages(
                ServiceBusMessage(json.dumps(event), subject=subject)
            )
        except Exception as exc:  # transient bus issues must not fail the action
            _log.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "koreiso.bus.publish_failed",
                            "reason": str(exc),
                        },
                        "service": SERVICE,
                    }
                )
            )


ENGINE = Iso20022RailsEngine(seed=True)

app = FastAPI(
    title="KoreNet ISO 20022 & Rail Modernization",
    version=VERSION,
    description="Canonical ISO 20022 messaging, UETR governance, routing (#31–#40).",
)


# ----------------------------------------------------------------- error mapping
def _err(status: int, code: str, message: str) -> Any:
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status,
        content={"error": code, "message": message, "service": SERVICE},
    )


@app.exception_handler(UetrError)
async def _uetr(_req: Any, exc: UetrError) -> Any:  # noqa: ANN401
    return _err(422, "uetr_error", str(exc))


@app.exception_handler(RoutingError)
async def _routing(_req: Any, exc: RoutingError) -> Any:  # noqa: ANN401
    return _err(409, "routing_error", str(exc))


@app.exception_handler(ValidationError)
async def _validation(_req: Any, exc: ValidationError) -> Any:  # noqa: ANN401
    return _err(422, "validation_error", str(exc))


@app.exception_handler(RailError)
async def _rail(_req: Any, exc: RailError) -> Any:  # noqa: ANN401
    return _err(409, "rail_error", str(exc))


@app.exception_handler(IsoError)
async def _iso(_req: Any, exc: IsoError) -> Any:  # noqa: ANN401
    return _err(422, "iso_error", str(exc))


# ------------------------------------------------------------------- health
@app.get("/healthz")
def healthz() -> Dict[str, Any]:
    return {"status": "LIVE", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {
        "status": "READY",
        "service": SERVICE,
        "version": VERSION,
        "rails": len(ENGINE.rails.all()),
        "bank_apis": len(ENGINE.bank_apis.all()),
        "tracked_uetrs": len(ENGINE.uetr.all()),
        "bus": bool(_sb_sender),
    }


# ------------------------------------------------------------------- models
class MessageRequest(BaseModel):
    message_type: str
    message_id: str
    debtor: Dict[str, Any] = Field(default_factory=dict)
    creditor: Dict[str, Any] = Field(default_factory=dict)
    amount: Optional[str] = None
    currency: Optional[str] = None
    uetr: Optional[str] = None
    end_to_end_id: Optional[str] = None
    requested_execution_date: Optional[str] = None
    charge_bearer: Optional[str] = None
    remittance_info: Optional[str] = None
    purpose: Optional[str] = None
    original_message_id: Optional[str] = None
    status: Optional[str] = None
    reason_code: Optional[str] = None


class AddressRequest(BaseModel):
    address: Dict[str, Any]


class PartyRequest(BaseModel):
    party: Dict[str, Any]


class UetrRegisterRequest(BaseModel):
    uetr: Optional[str] = None
    corridor: Optional[str] = None
    currency: Optional[str] = None
    message_id: Optional[str] = None
    anchor: Optional[str] = None


class UetrTrackRequest(BaseModel):
    status: str
    detail: str = ""


class RouteRequest(BaseModel):
    currency: str
    corridor: str
    amount: str
    urgency: str = "normal"


class InstantRequest(BaseModel):
    currency: str
    corridor: str
    amount: str


class CostRequest(BaseModel):
    currency: str
    corridor: str
    amount: str


class HealthReportRequest(BaseModel):
    status: str
    detail: str = ""


class BankApiRegisterRequest(BaseModel):
    bank_id: str
    bic: str
    base_url: str
    capabilities: List[str]
    iso20022: bool = True


# -------------------------------------------------------------- #31 canonical API
@app.post("/api/v1/messages/validate")
def validate_message(req: MessageRequest) -> Dict[str, Any]:
    raw = {k: v for k, v in req.model_dump().items() if v is not None}
    payment = ENGINE.codec.build(raw)
    _event_sink(
        "iso.message.validated",
        {"message_id": payment.message_id, "type": payment.message_type.value},
    )
    return {
        "canonical": payment.as_dict(),
        "anchor": ENGINE.codec.anchor(payment),
    }


@app.post("/api/v1/messages/serialize")
def serialize_message(req: MessageRequest) -> Dict[str, Any]:
    raw = {k: v for k, v in req.model_dump().items() if v is not None}
    payment = ENGINE.codec.build(raw)
    doc = ENGINE.codec.serialize(payment)
    anchor = ENGINE.codec.anchor(payment)
    _event_sink(
        "iso.message.serialized",
        {
            "message_id": payment.message_id,
            "type": payment.message_type.value,
            "anchor": anchor,
        },
    )
    return {"document": doc, "anchor": anchor, "canonical": payment.as_dict()}


# ---------------------------------------------------------------- #37 address API
@app.post("/api/v1/address/validate")
def validate_address(req: AddressRequest) -> Dict[str, Any]:
    addr = ENGINE.address.validate(req.address)
    return {"valid": True, "address": addr.as_dict()}


# ------------------------------------------------------------ #36 beneficiary API
@app.post("/api/v1/beneficiary/assess")
def assess_beneficiary(req: PartyRequest) -> Dict[str, Any]:
    return ENGINE.beneficiary.assess(req.party).as_dict()


# -------------------------------------------------------------------- #38 UETR API
@app.post("/api/v1/uetr/generate")
def generate_uetr() -> Dict[str, Any]:
    return {"uetr": UetrService.generate()}


@app.post("/api/v1/uetr", status_code=201)
def register_uetr(req: UetrRegisterRequest) -> Dict[str, Any]:
    rec = ENGINE.uetr.register(
        req.uetr,
        corridor=req.corridor,
        currency=req.currency,
        message_id=req.message_id,
        anchor=req.anchor,
    )
    _event_sink("iso.uetr.registered", {"uetr": rec.uetr})
    return rec.as_dict()


@app.post("/api/v1/uetr/{uetr}/track")
def track_uetr(uetr: str, req: UetrTrackRequest) -> Dict[str, Any]:
    rec = ENGINE.uetr.track(uetr, req.status, detail=req.detail)
    _event_sink("iso.uetr.tracked", {"uetr": rec.uetr, "status": rec.current_status})
    return rec.as_dict()


@app.get("/api/v1/uetr/{uetr}")
def get_uetr(uetr: str) -> Dict[str, Any]:
    return ENGINE.uetr.get(uetr).as_dict()


@app.get("/api/v1/uetr")
def search_uetr(
    status: Optional[str] = None,
    corridor: Optional[str] = None,
    currency: Optional[str] = None,
) -> Dict[str, Any]:
    recs = ENGINE.uetr.search(status=status, corridor=corridor, currency=currency)
    return {"count": len(recs), "uetrs": [r.as_dict() for r in recs]}


# ------------------------------------------------------------- #35 rail registry API
@app.get("/api/v1/rails")
def list_rails() -> Dict[str, Any]:
    rails = [r.as_dict() for r in ENGINE.rails.all()]
    return {"count": len(rails), "rails": rails}


@app.get("/api/v1/rails/{rail_id}")
def get_rail(rail_id: str) -> Dict[str, Any]:
    return ENGINE.rails.get(rail_id).as_dict()


# ------------------------------------------------------------------ #33 routing API
@app.post("/api/v1/route")
def route(req: RouteRequest) -> Dict[str, Any]:
    routes = ENGINE.routing.route(
        currency=req.currency,
        corridor=req.corridor,
        amount=req.amount,
        urgency=req.urgency,
    )
    _event_sink(
        "iso.route.computed",
        {
            "currency": req.currency,
            "corridor": req.corridor,
            "selected": routes[0].rail_id,
        },
    )
    return {"count": len(routes), "routes": [r.as_dict() for r in routes]}


# ------------------------------------------------------------ #34 instant API
@app.post("/api/v1/instant/assess")
def assess_instant(req: InstantRequest) -> Dict[str, Any]:
    return ENGINE.instant.assess(
        currency=req.currency, corridor=req.corridor, amount=req.amount
    ).as_dict()


# --------------------------------------------------------------- #39 cost API
@app.post("/api/v1/cost/optimize")
def optimize_cost(req: CostRequest) -> Dict[str, Any]:
    caps = ENGINE.rails.feasible(
        currency=req.currency.upper(),
        corridor=req.corridor,
        amount=iso._money(req.amount),
    )
    if not caps:
        raise HTTPException(
            status_code=409,
            detail=f"no rail supports {req.currency} on {req.corridor}",
        )
    best, quotes = ENGINE.cost.cheapest(caps, req.amount)
    return {"cheapest": best.as_dict(), "quotes": [q.as_dict() for q in quotes]}


# ------------------------------------------------------------ #40 availability API
@app.post("/api/v1/rails/{rail_id}/health")
def report_health(rail_id: str, req: HealthReportRequest) -> Dict[str, Any]:
    h = ENGINE.availability.report(rail_id, req.status, detail=req.detail)
    _event_sink("iso.rail.health", {"rail_id": rail_id, "status": h.status})
    return h.as_dict()


@app.get("/api/v1/rails/{rail_id}/availability")
def rail_availability(rail_id: str) -> Dict[str, Any]:
    available, reason = ENGINE.availability.is_available(rail_id)
    return {
        "rail_id": rail_id,
        "available": available,
        "reason": reason,
        "health": ENGINE.availability.health(rail_id).as_dict(),
    }


# --------------------------------------------------------- #32 bank API connectivity
@app.post("/api/v1/bank-apis", status_code=201)
def register_bank_api(req: BankApiRegisterRequest) -> Dict[str, Any]:
    ep = ENGINE.bank_apis.register(
        bank_id=req.bank_id,
        bic=req.bic,
        base_url=req.base_url,
        capabilities=req.capabilities,
        iso20022=req.iso20022,
    )
    _event_sink("iso.bankapi.registered", {"bank_id": ep.bank_id})
    return ep.as_dict()


@app.get("/api/v1/bank-apis")
def list_bank_apis() -> Dict[str, Any]:
    eps = [e.as_dict() for e in ENGINE.bank_apis.all()]
    return {"count": len(eps), "bank_apis": eps}


@app.post("/api/v1/bank-apis/{bank_id}/prepare-initiation")
def prepare_initiation(bank_id: str, req: MessageRequest) -> Dict[str, Any]:
    raw = {k: v for k, v in req.model_dump().items() if v is not None}
    payment = ENGINE.codec.build(raw)
    conn = ENGINE.bank_apis.connector(bank_id)
    prepared = conn.prepare_initiation(payment)
    _event_sink(
        "iso.bankapi.prepared",
        {"bank_id": bank_id, "message_id": payment.message_id, "transmit": False},
    )
    return prepared
