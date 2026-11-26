"""Quantum v13 Router — KoreNet bank-integration settlement simulator service.

Wraps the v13 settlement-engine simulation (engine.py, ported from
KoreNet.QuantumV13/spec/korenet-master-file-v13.json) behind the fleet HTTP
surface: health contract, correlationId propagation, structured JSON logs,
LICK-signed responses, Service Bus event emission.

SIMULATION ONLY. This service moves no money, holds no real balances, and
connects to no payment rails. Every response carries simulation=true.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, Optional

from engine import (
    BankRegistry,
    ComplianceEngine,
    Instruction,
    KoreVault,
    QuantumRouter,
    TxState,
)
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from security import FleetSecurity, install_fleet_security

SERVICE = "quantum-v13-router"
VERSION = "13.0.0"
PROTOCOL = "KoreNet Quantum Routing v3 (simulated)"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)

# ─── Event bus (best-effort; stdout is the durable record) ───────
_SB_FQDN = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
_EVENT_TOPIC = os.getenv("QUANTUM_V13_EVENT_TOPIC", "quantum-v13-events").strip()
_ERROR_TOPIC = os.getenv(
    "QUANTUM_V13_ERROR_TOPIC", "korenet-infrastructure-errors"
).strip()
_sb_client = None


def _init_bus() -> None:
    global _sb_client
    if not _SB_FQDN:
        return
    try:
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient

        _sb_client = ServiceBusClient(_SB_FQDN, DefaultAzureCredential())
        _log.info(
            json.dumps({"source": SERVICE, "event": "bus.connected", "fqdn": _SB_FQDN})
        )
    except Exception as exc:  # fail-open to stdout sink, never silent
        _log.warning(
            json.dumps(
                {"source": SERVICE, "event": "bus.unavailable", "error": str(exc)}
            )
        )


def _emit(
    correlation_id: str,
    event_type: str,
    payload: Dict[str, Any],
    topic: Optional[str] = None,
    severity: str = "LOW",
) -> None:
    record = {
        "timestamp": __import__("datetime")
        .datetime.now(__import__("datetime").timezone.utc)
        .isoformat(),
        "source": SERVICE,
        "correlationId": correlation_id,
        "severity": severity,
        "event": event_type,
        "simulation": True,
        **payload,
    }
    _log.info(json.dumps(record, default=str))
    if not _sb_client:
        return
    try:
        sender = _sb_client.get_topic_sender(topic or _EVENT_TOPIC)
        sender.send_messages(
            __import__(
                "azure.servicebus", fromlist=["ServiceBusMessage"]
            ).ServiceBusMessage(
                json.dumps(record, default=str),
                content_type="application/json",
                correlation_id=correlation_id,
                application_properties={
                    "severity": severity,
                    "source": SERVICE,
                    "simulation": "true",
                },
            )
        )
    except Exception as exc:
        _log.warning(
            json.dumps(
                {
                    "source": SERVICE,
                    "correlationId": correlation_id,
                    "event": "bus.publish_failed",
                    "error": str(exc),
                }
            )
        )


# ─── Engine wiring ────────────────────────────────────────────────
_SPEC_PATH = Path(__file__).resolve().parent / "registry-spec.json"
_registry = BankRegistry.load(_SPEC_PATH)

_deny: set[str] = {
    s.strip() for s in os.getenv("QUANTUM_V13_DENYLIST", "").split(",") if s.strip()
}
_compliance = ComplianceEngine(deny_list=_deny)
_router = QuantumRouter(_registry, _compliance, KoreVault())

app = FastAPI(title="Quantum v13 Router", version=VERSION, description=__doc__)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.middleware("http")
async def correlation_id(request: Request, call_next):
    cid = request.headers.get("x-correlation-id") or uuid.uuid4().hex
    request.state.correlation_id = cid
    response = await call_next(request)
    response.headers["x-correlation-id"] = cid
    return response


# Settlement routes fail closed by default: JWT required when key material present.
_fleet = install_fleet_security(
    app, FleetSecurity(SERVICE, "QUANTUMV13", enforce_default=True)
)


# ─── Models ───────────────────────────────────────────────────────
class SettleRequest(BaseModel):
    sender: str = Field(..., description="Sender SWIFT/BIC")
    receiver: str = Field(..., description="Receiver SWIFT/BIC")
    amount: str = Field(..., description="Settlement amount (decimal string)")
    currency: str = Field(default="USD")
    collateral: str = Field(..., description="Collateral amount (decimal string)")
    collateralAsset: str = Field(default="USDC")
    intermediaries: list[str] = Field(default_factory=list)
    beneficiaryAccount: Optional[str] = Field(
        default=None, description="Destination beneficiary account/name"
    )
    paymentReference: Optional[str] = Field(
        default=None,
        description="Existing payment reference — settles under a "
        "reference-anchored idempotent tx id (KORE-REF-*)",
    )


def _result_payload(result, correlation_id: str) -> Dict[str, Any]:
    return {
        "simulation": True,
        "movesRealFunds": False,
        # 'state' is the simulated engine state — it is NOT settlement evidence.
        "settlementEvidence": "NONE_SIMULATED",
        "correlationId": correlation_id,
        "txId": result.tx_id,
        "state": result.state.value,
        "path": result.path,
        "beneficiaryAccount": result.beneficiary_account,
        "paymentReference": result.payment_reference,
        "fee": str(result.fee),
        "latencyMs": result.latency_ms,
        "compliance": {
            "screenedParties": list(result.compliance.screened_parties),
            "sanctionedParty": result.compliance.sanctioned_party,
            "travelRuleRequired": result.compliance.travel_rule_required,
            "collateralFilingRequired": result.compliance.collateral_filing_required,
        },
        "failureReason": result.failure_reason,
        "events": result.events,
    }


def _run_settle(
    instruction: Instruction,
    correlation_id: str,
    router: Optional[QuantumRouter] = None,
) -> Any:
    r = router or _router
    result = r.settle(instruction)
    for ev in result.events:
        _emit(
            correlation_id,
            f"quantum.v13.{ev['step'].lower()}",
            {"txId": result.tx_id, "detail": ev},
        )
    _emit(
        correlation_id,
        "quantum.v13.settlement.result",
        {
            "txId": result.tx_id,
            "state": result.state.value,
            "failureReason": result.failure_reason,
        },
        severity="LOW" if result.state == TxState.SETTLED else "MEDIUM",
    )
    return result


# ─── Health (fleet contract) ──────────────────────────────────────
@app.get("/health")
@app.get("/health/ready")
@app.get("/health/live")
async def health():
    return {
        "status": "healthy",
        "service": SERVICE,
        "version": VERSION,
        "protocol": PROTOCOL,
        "simulation": True,
    }


@app.get("/")
async def root():
    return {
        "service": SERVICE,
        "version": VERSION,
        "protocol": PROTOCOL,
        "simulation": True,
        "capabilities": [
            "bank-registry-read",
            "settlement-quote",
            "settlement-simulate",
            "transaction-lookup",
        ],
    }


# ─── Registry ─────────────────────────────────────────────────────
def _bank_payload(b) -> Dict[str, Any]:
    return {
        "name": b.name,
        "swift": b.swift,
        "region": b.region,
        "country": b.country,
        "koreVaultId": b.kore_vault_id,
        "rails": [{"type": r.type, "code": r.code} for r in b.rails],
        "integrationDate": b.integration_date,
    }


@app.get("/api/v13/banks")
async def list_banks():
    return {
        "simulation": True,
        "count": len(_registry),
        "banks": [_bank_payload(b) for b in _registry._by_swift.values()],
    }


@app.get("/api/v13/banks/{swift}")
async def get_bank(swift: str):
    try:
        return {"simulation": True, **_bank_payload(_registry.by_swift(swift.upper()))}
    except Exception:
        raise HTTPException(404, f"no bank registered for SWIFT {swift}")


# ─── Settlement ───────────────────────────────────────────────────
def _parse_decimal(raw: str, field_name: str) -> Decimal:
    try:
        value = Decimal(raw)
    except (InvalidOperation, ValueError):
        raise HTTPException(422, f"{field_name} must be a decimal string")
    if value <= 0:
        raise HTTPException(422, f"{field_name} must be positive")
    return value


@app.get("/api/v13/quote")
async def quote(
    request: Request,
    sender: str = Query(...),
    receiver: str = Query(...),
    amount: str = Query(...),
    collateral: str = Query(...),
    beneficiary_account: Optional[str] = Query(default=None),
    payment_reference: Optional[str] = Query(default=None),
):
    """Read-only dry-run: runs the full pipeline on a throwaway router and
    records nothing. Safe for the MCP GET-only surface."""
    shadow = QuantumRouter(_registry, _compliance, KoreVault())
    result = _run_settle(
        Instruction(
            sender_swift=sender.upper(),
            receiver_swift=receiver.upper(),
            amount=_parse_decimal(amount, "amount"),
            currency="USD",
            collateral_amount=_parse_decimal(collateral, "collateral"),
            beneficiary_account=beneficiary_account,
            payment_reference=payment_reference,
        ),
        request.state.correlation_id,
        router=shadow,
    )
    return _result_payload(result, request.state.correlation_id)


@app.post("/api/v13/settle")
async def settle(req: SettleRequest, request: Request, response: Response):
    """Record a simulated settlement. Idempotent on the instruction payload."""
    cid = request.state.correlation_id
    result = _run_settle(
        Instruction(
            sender_swift=req.sender.upper(),
            receiver_swift=req.receiver.upper(),
            amount=_parse_decimal(req.amount, "amount"),
            currency=req.currency.upper(),
            collateral_amount=_parse_decimal(req.collateral, "collateral"),
            collateral_asset=req.collateralAsset,
            intermediaries=tuple(s.upper() for s in req.intermediaries),
            beneficiary_account=req.beneficiaryAccount,
            payment_reference=req.paymentReference,
        ),
        cid,
    )
    payload = _result_payload(result, cid)
    for k, v in _fleet.sign_payload(payload).items():
        response.headers[k] = v
    if result.state != TxState.SETTLED:
        _emit(
            cid,
            "quantum.v13.settlement.failed",
            {"txId": result.tx_id, "reason": result.failure_reason},
            topic=_ERROR_TOPIC,
            severity="HIGH",
        )
    return payload


@app.get("/api/v13/transactions")
async def list_transactions():
    return {
        "simulation": True,
        "count": len(_router.list_results()),
        "transactions": [
            {"txId": r.tx_id, "state": r.state.value, "path": r.path}
            for r in _router.list_results()
        ],
    }


@app.get("/api/v13/transactions/{tx_id}")
async def get_transaction(tx_id: str):
    result = _router.get_result(tx_id.upper())
    if not result:
        raise HTTPException(404, f"no transaction {tx_id}")
    return _result_payload(result, correlation_id="lookup")


_init_bus()
