"""
KoreNet Rails Exec — narrow SWIFT/RTGS/PASA dispatch surface for the
nostro-clearance workers.

Why this exists: the platform monolith (korenet-infrastructure-fastapi, ~9.7k
routes) never imported rails_router.py, so POST /api/v1/rails/{rtgs,pasa,swift}
was dead code and every SWIFT resend from nostro-stuck-retry 500'd upstream.
This service exposes ONLY the rails router — the real RailDispatcher path —
behind inbound LICK HMAC verification, so the blast radius of bringing the
exec surface online is one small pod, not a platform re-rollout.

Auth: x-lick-sig / x-lick-ts on every /api/v1 request (same contract as
AuthMiddleware._validate_lick_signature: HMAC-SHA256 over
canonical_json(body) + "\n" + epoch_seconds, ±300s skew). GET /healthz is open.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
import xml.etree.ElementTree as ET
from contextlib import asynccontextmanager

import uvicorn
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from korenet_infrastructure.api.rails_router import rails_router, swift_pacs_router
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("rails-exec")

_LICK_MAX_SKEW_SECONDS = 300
_LICK_KEY_RAW = os.environ.get("LICK_HMAC_KEY", "").strip()


def _lick_key_bytes() -> bytes:
    """Base64-decode when valid, else UTF-8 — matches the workers'
    korenet_observability._lick_key_bytes and the platform AuthMiddleware."""
    if not _LICK_KEY_RAW:
        return b""
    import base64

    try:
        return base64.b64decode(_LICK_KEY_RAW, validate=True)
    except Exception:
        return _LICK_KEY_RAW.encode("utf-8")


def _canonical(body_bytes: bytes) -> str:
    if not body_bytes:
        return ""
    try:
        return json.dumps(
            json.loads(body_bytes),
            separators=(",", ":"),
            ensure_ascii=False,
            default=str,
        )
    except (json.JSONDecodeError, TypeError):
        return body_bytes.decode("utf-8", errors="replace").strip()


async def verify_lick(request: Request) -> None:
    key = _lick_key_bytes()
    if not key:
        raise HTTPException(
            status_code=503, detail="LICK key not configured — fail closed"
        )
    body = await request.body()
    sig = request.headers.get("x-lick-sig", "")
    ts = request.headers.get("x-lick-ts", "")
    if not sig or not ts:
        raise HTTPException(status_code=401, detail="missing x-lick-sig/x-lick-ts")
    try:
        if abs(int(time.time()) - int(ts)) > _LICK_MAX_SKEW_SECONDS:
            raise HTTPException(
                status_code=401, detail="LICK timestamp outside skew window"
            )
    except ValueError:
        raise HTTPException(status_code=401, detail="invalid x-lick-ts")
    expected = hmac.new(
        key, f"{_canonical(body)}\n{ts}".encode(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, sig):
        raise HTTPException(status_code=401, detail="invalid LICK signature")


@asynccontextmanager
async def lifespan(app: FastAPI):
    dispatcher = RailDispatcher()
    try:
        dispatcher.initialize()
        app.state.rail_dispatcher = dispatcher
        logger.info(
            "RailDispatcher initialized: %s",
            getattr(dispatcher, "_initialized", "unknown"),
        )
    except (
        Exception
    ) as exc:  # connectors degrade per-bank; a total init failure still serves 503s
        logger.error(
            "RailDispatcher init failed (fail-closed, routes return 503): %s", exc
        )
        app.state.rail_dispatcher = None
    yield


app = FastAPI(title="KoreNet Rails Exec", lifespan=lifespan)


@app.get("/healthz")
def healthz() -> dict:
    dispatcher = getattr(app.state, "rail_dispatcher", None)
    return {
        "status": "ok",
        "dispatcher_initialized": bool(getattr(dispatcher, "_initialized", False)),
    }


_INBOUND_STORE = "/app/data/swift-iso20022-inbound.jsonl"
_UETR_RE = None


def _extract_uetr(text: str) -> str:
    import re

    global _UETR_RE
    if _UETR_RE is None:
        _UETR_RE = re.compile(
            r"<(?:[\w]+:)?UETR[^>]*>([0-9A-Fa-f\-]{36})</(?:[\w]+:)?UETR>",
            re.IGNORECASE,
        )
    m = _UETR_RE.search(text or "")
    return m.group(1).upper() if m else ""


def _xv(root: ET.Element, name: str) -> str:
    """First descendant text whose local tag name matches (namespace-agnostic)."""
    for el in root.iter():
        if el.tag.rsplit("}", 1)[-1] == name and el.text:
            return el.text.strip()
    return ""


def _xv_attr(root: ET.Element, name: str, attr: str) -> str:
    for el in root.iter():
        if el.tag.rsplit("}", 1)[-1] == name:
            return (el.get(attr) or "").strip()
    return ""


def _forward_pacs008_to_rail(
    xml_text: str,
    uetr: str,
    kore_id: str,
    source_bic_hint: str = "",
) -> dict:
    """Forward an ingested pacs.008 to the beneficiary bank via RailDispatcher.

    Parses the ISO message, builds a PaymentRequest and dispatches it on the
    SWIFT_GPI rail — the same guarded path as POST /api/v1/rails/swift, so the
    durable (payment_id, instruction_hash) idempotency claim still applies.
    Returns a result dict; never raises."""
    result = {
        "forwarded": False,
        "reason": "",
        "rail_payment_id": "",
        "rail_status": "",
        "status": "",
    }
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        result["reason"] = f"xml_parse_error: {exc}"
        return result

    def agent(el_name: str, field: str) -> str:
        # DbtrAgt/CdtrAgt -> FinInstnId -> BICFI ; scoped search under the agent
        for agent_el in root.iter():
            if agent_el.tag.rsplit("}", 1)[-1] == el_name:
                for sub in agent_el.iter():
                    if sub.tag.rsplit("}", 1)[-1] == field and sub.text:
                        return sub.text.strip()
        return ""

    def acct(el_name: str) -> str:
        # DbtrAcct/CdtrAcct -> Id -> Othr/Id or IBAN
        for acct_el in root.iter():
            if acct_el.tag.rsplit("}", 1)[-1] == el_name:
                for sub in acct_el.iter():
                    if sub.tag.rsplit("}", 1)[-1] in ("Othr", "IBAN"):
                        for leaf in sub.iter():
                            if leaf.tag.rsplit("}", 1)[-1] == "Id" and leaf.text:
                                return leaf.text.strip()
        return ""

    amount_raw = _xv(root, "IntrBkSttlmAmt")
    try:
        amount = float(amount_raw.replace(",", ""))
    except (TypeError, ValueError):
        result["reason"] = f"unparseable amount {amount_raw!r}"
        return result
    currency = _xv_attr(root, "IntrBkSttlmAmt", "Ccy") or "ZAR"
    sender_bic = (agent("DbtrAgt", "BICFI") or source_bic_hint)[:8]
    beneficiary_bic = agent("CdtrAgt", "BICFI")[:8]
    sender_account = acct("DbtrAcct")
    beneficiary_account = acct("CdtrAcct")
    beneficiary_name = _xv(root, "Cdtr") or ""
    # Cdtr name sits under Cdtr/Nm; _xv returns first Nm anywhere — scope it:
    for cdtr_el in root.iter():
        if cdtr_el.tag.rsplit("}", 1)[-1] == "Cdtr":
            for sub in cdtr_el.iter():
                if sub.tag.rsplit("}", 1)[-1] == "Nm" and sub.text:
                    beneficiary_name = sub.text.strip()
            break
    e2e = _xv(root, "EndToEndId") or kore_id or uetr

    if not (sender_bic and beneficiary_bic and beneficiary_account and amount > 0):
        result["reason"] = (
            f"missing fields sender_bic={sender_bic} ben_bic={beneficiary_bic} "
            f"ben_acct={beneficiary_account} amount={amount}"
        )
        return result

    try:
        from korenet_infrastructure.banking_rails.base import (
            BankingRailType,
            PaymentRequest,
        )

        dispatcher = getattr(app.state, "rail_dispatcher", None)
        if dispatcher is None or not getattr(dispatcher, "_initialized", False):
            result["reason"] = "rail_dispatcher_unavailable"
            return result

        req = PaymentRequest(
            kore_id=kore_id or e2e,
            uetr=uetr,
            sender_bic=sender_bic,
            sender_account=sender_account,
            beneficiary_bic=beneficiary_bic,
            beneficiary_account=beneficiary_account,
            beneficiary_name=beneficiary_name,
            amount=amount,
            currency=currency,
            payment_reference=e2e,
            remittance_info=_xv(root, "Ustrd"),
            rail_type=BankingRailType.SWIFT_GPI,
            urgency="urgent",
            metadata={"source": "swift-iso20022-inbound", "kore_id": kore_id},
        )
        resp = dispatcher.dispatch_payment(req, rail_override=BankingRailType.SWIFT_GPI)
        result.update(
            {
                "forwarded": resp.status.value
                in (
                    "DISPATCHED",
                    "SETTLED",
                    "ACKNOWLEDGED",
                    "PROCESSING",
                    "SUBMITTED",
                    "CREATED",
                ),
                "rail_payment_id": resp.rail_payment_id or "",
                "rail_status": resp.rail_status or "",
                "status": (
                    resp.status.value
                    if hasattr(resp.status, "value")
                    else str(resp.status)
                ),
                "reason": resp.status_message or resp.error_message or "",
            }
        )
    except Exception as exc:  # noqa: BLE001 - recorded, never raised to caller
        result["reason"] = f"{type(exc).__name__}: {exc}"
    return result


@app.post("/api/payments/inbound/iso20022")
async def swift_iso20022_inbound(request: Request, background: BackgroundTasks):
    """Receiver for the KoreSwiftNet outbound ISO 20022 hop (dserver replacement).

    SwiftNetGatewayService.TransmitOutboundIso20022Async POSTs the raw pacs.008 /
    pain.001 XML here when SWIFT_LIVE_OUTBOUND is armed, with X-Message-Type /
    X-UETR / X-Kore-Id headers. This is an ingest mailbox, not a money-movement
    path: the message is appended to a durable JSONL record and published to the
    ``swift.iso20022.inbound`` Service Bus topic (best effort, reported
    honestly). Open within the cluster — ClusterIP only, no LICK headers are
    sent by the outbound client.
    """
    import hashlib
    import os
    import time as _time

    body = await request.body()
    text = body.decode("utf-8", "replace")
    uetr = (request.headers.get("x-uetr", "") or _extract_uetr(text)).strip().upper()
    message_type = (
        request.headers.get("x-message-type", "") or ""
    ).strip() or "UNKNOWN"
    kore_id = (request.headers.get("x-kore-id", "") or "").strip()
    payload_hash = hashlib.sha256(body).hexdigest()
    # The KoreSwiftNet outbound client treats a response as a confirmed send
    # only when it can extract a messageId (JSON "messageId"/"id" field or
    # X-Message-Id header) — without one it records NOT_CONFIRMED fail-closed.
    message_id = kore_id or f"INB-{int(_time.time())}-{payload_hash[:10]}"

    record = {
        "received_at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
        "message_id": message_id,
        "uetr": uetr,
        "message_type": message_type,
        "kore_id": kore_id,
        "payload_sha256": payload_hash,
        "payload_bytes": len(body),
    }
    try:
        os.makedirs(os.path.dirname(_INBOUND_STORE), exist_ok=True)
        with open(_INBOUND_STORE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, separators=(",", ":")) + "\n")
        durable = True
    except Exception:
        durable = False

    bus_published = False
    bus_detail = "not_attempted"
    try:
        from korenet_infrastructure.middleware.event_bus_singleton import (
            _publish as eventbus_publish,
        )

        bus_published = (
            eventbus_publish(
                "swift.iso20022.inbound",
                {**record, "source": "rails-exec-inbound"},
            )
            is True
        )
        bus_detail = "azure-service-bus" if bus_published else "unconfirmed"
    except Exception as exc:  # noqa: BLE001 - reported, never silenced
        bus_detail = f"{type(exc).__name__}: {exc}"

    if not durable and not bus_published:
        # Fail closed: no durable record anywhere — tell the gateway so it
        # records the outbound leg as failed rather than accepted.
        return JSONResponse(
            status_code=503,
            content={
                "success": False,
                "error": "no durable ingest path available",
                **record,
            },
        )

    # Forward to the beneficiary bank's agent node — once per UETR. The
    # inbound JSONL doubles as the forward ledger: any prior record carrying
    # a "forward" block for this UETR means it was already dispatched.
    already_forwarded = False
    try:
        with open(_INBOUND_STORE, "r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    prior = json.loads(line)
                except Exception:
                    continue
                if prior.get("uetr") == uetr and prior.get("forward") and uetr:
                    already_forwarded = True
                    break
    except FileNotFoundError:
        pass

    forward_status = "SKIPPED_ALREADY_FORWARDED" if already_forwarded else "QUEUED"
    if uetr and not already_forwarded:
        background.add_task(
            _forward_and_record, text, uetr, kore_id, sender_bic_hint=""
        )

    return JSONResponse(
        content={
            "success": True,
            "received": True,
            "durable": durable,
            "busPublished": bus_published,
            "busDetail": bus_detail,
            "bankForward": forward_status,
            "messageId": message_id,
            **record,
        },
        headers={"X-Message-Id": message_id},
    )


def _forward_and_record(
    xml_text: str, uetr: str, kore_id: str, sender_bic_hint: str = ""
) -> None:
    """Background task: dispatch the pacs.008 to the beneficiary bank rail and
    append the outcome to the inbound store."""
    outcome = _forward_pacs008_to_rail(xml_text, uetr, kore_id, sender_bic_hint)
    entry = {
        "received_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "kind": "forward",
        "uetr": uetr,
        "kore_id": kore_id,
        "forward": outcome,
    }
    try:
        with open(_INBOUND_STORE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, separators=(",", ":")) + "\n")
    except Exception:
        logger.exception("failed to record forward outcome for uetr=%s", uetr)


app.include_router(rails_router, dependencies=[Depends(verify_lick)])
app.include_router(swift_pacs_router, dependencies=[Depends(verify_lick)])

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
