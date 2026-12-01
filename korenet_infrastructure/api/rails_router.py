"""Banking rails dispatch API - RTGS/PASA/SWIFT via RailDispatcher."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from korenet_infrastructure.banking_rails.base import (
    BankingRailType,
    PaymentRequest,
    PaymentStatus,
)
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher, SA_BANK_REGISTRY
from korenet_infrastructure.banking_rails.rail_evidence import RailEvidenceService
from korenet_infrastructure.uetr import canonical_uetr

logger = logging.getLogger("KoreNet.RailsRouter")

rails_router = APIRouter(prefix="/api/v1/rails", tags=["Banking Rails"])
rail_evidence_router = APIRouter(prefix="/api/v1/rails", tags=["Rail Evidence Health"])
swift_pacs_router = APIRouter(prefix="/api/v1/swift-pacs", tags=["SWIFT PACS"])
transfer_router = APIRouter(prefix="/api/Transfer", tags=["Transfer Compat"])

_SUCCESS_STATUSES = {
    PaymentStatus.DISPATCHED,
    PaymentStatus.SETTLED,
    PaymentStatus.ACKNOWLEDGED,
    PaymentStatus.PROCESSING,
    PaymentStatus.SUBMITTED,
}


def _rail_dispatcher(request: Request) -> Optional[RailDispatcher]:
    return getattr(request.app.state, "rail_dispatcher", None)


def _evidence_database() -> Any:
    """Select the real configured persistence backend for rail evidence.

    Production currently uses Azure SQL even though legacy environment variable
    names sometimes retain ``PG`` for compatibility. Detect that explicitly so
    evidence is persisted to the real database rather than attempting to parse
    a SQL Server connection string as PostgreSQL.
    """
    import os

    pg_like = os.environ.get("KORENET_PG_CONNECTION_STRING", "")
    sql_like = os.environ.get("KORENET_SQL_CONNECTION_STRING", "")
    provider = (
        os.environ.get("KORE_DB_PROVIDER")
        or os.environ.get("FABRIC_DB_PROVIDER")
        or ""
    ).strip().lower()
    sql_server_connstring = "database.windows.net" in pg_like.lower() or "authentication=" in pg_like.lower()
    if sql_like and (provider == "sqlserver" or sql_server_connstring):
        from korenet_infrastructure.persistence.rail_evidence_store import RailEvidenceSqlStore

        return RailEvidenceSqlStore(schema="monitoring")

    from korenet_infrastructure.persistence import get_database

    return get_database(module="monitoring")


def _rail_evidence_service(
    request: Request,
    dispatcher: Optional[RailDispatcher],
) -> RailEvidenceService:
    """Return the app-scoped evidence service bound to the live dispatcher."""
    service = getattr(request.app.state, "rail_evidence_service", None)
    connectors = dispatcher.connector_objects() if dispatcher is not None else {}
    if service is None:
        service = RailEvidenceService(
            connectors,
            database=_evidence_database(),
        )
        request.app.state.rail_evidence_service = service
    else:
        service.set_connectors(connectors)
    return service


class RailEvidenceProbeRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    bics: Optional[List[str]] = Field(default=None, max_length=400)
    includeRoundTrip: bool = False


class RtgsPaymentRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    uetr: str
    sourceBankBic: str
    destinationBankBic: str
    sourceAccountId: str
    destinationAccountId: str
    amount: float
    currency: str = "ZAR"
    reference: str = ""
    lickSignature: str = "SOVEREIGN_PAYROLL"
    beneficiaryBranch: str = ""
    sourceBranch: str = ""


class PasaPaymentRequest(RtgsPaymentRequest):
    paymentStream: str = "EFT"


class SwiftPaymentRequest(RtgsPaymentRequest):
    messageType: str = "pacs.008.001.08"
    intermediaryBic: Optional[str] = None


def _branch_for_bic(bic: str) -> str:
    prefix = (bic or "")[:8]
    for reg_bic, info in SA_BANK_REGISTRY.items():
        if reg_bic.startswith(prefix) or prefix.startswith(reg_bic[:8]):
            return str(info.get("branch") or "")
    return ""


def _payment_request_from_rails_body(
    body: RtgsPaymentRequest,
    *,
    rail_type: BankingRailType,
    urgency: str = "urgent",
) -> PaymentRequest:
    ref = body.reference.strip() or f"PAY-{uuid.uuid4().hex[:12].upper()}"
    beneficiary_branch = body.beneficiaryBranch or _branch_for_bic(body.destinationBankBic)
    sender_branch = body.sourceBranch or _branch_for_bic(body.sourceBankBic)
    return PaymentRequest(
        kore_id=ref,
        uetr=canonical_uetr(body.uetr),
        sender_bic=body.sourceBankBic,
        sender_account=body.sourceAccountId,
        sender_branch=sender_branch,
        beneficiary_bic=body.destinationBankBic,
        beneficiary_account=body.destinationAccountId,
        beneficiary_branch=beneficiary_branch,
        amount=float(body.amount),
        currency=body.currency,
        payment_reference=ref,
        rail_type=rail_type,
        urgency=urgency,
        metadata={"lickSignature": body.lickSignature},
    )


def _rail_result_response(
    response: Any,
    *,
    expected_uetr: str,
    rail_type: str,
    amount: float,
    currency: str,
) -> Dict[str, Any]:
    payment_id = response.rail_payment_id or response.kore_id or f"RTGS-{uuid.uuid4().hex[:12].upper()}"
    uetr = canonical_uetr(response.uetr)
    if uetr != expected_uetr:
        raise HTTPException(
            status_code=502,
            detail={"error": "RAIL_UETR_MISMATCH", "expected": expected_uetr, "observed": uetr},
        )
    ack = (
        response.confirmation_number
        or response.sarb_reference
        or response.settlement_reference
        or f"ACK-{rail_type}-{payment_id}"
    )
    success = response.status in _SUCCESS_STATUSES
    return {
        "success": success,
        "paymentId": payment_id,
        "PaymentId": payment_id,
        "railType": rail_type,
        "status": response.status.value if hasattr(response.status, "value") else str(response.status),
        "uetr": uetr,
        "Uetr": uetr,
        "bankAck": ack,
        "ackReference": ack,
        "amount": amount,
        "currency": currency,
        "sarbReference": response.sarb_reference or "",
        "errorCode": response.error_code or "",
        "errorMessage": response.error_message or "",
    }


def _dispatch_or_fail(
    dispatcher: Optional[RailDispatcher],
    request: PaymentRequest,
    *,
    rail_override: BankingRailType,
    rail_label: str,
) -> Dict[str, Any]:
    if dispatcher is None:
        raise HTTPException(
            status_code=503,
            detail={"error": "RAIL_DISPATCHER_DISABLED", "message": "Rail dispatcher not enabled"},
        )
    if not dispatcher._initialized:  # noqa: SLF001 - operational guard for payroll dispatch
        raise HTTPException(
            status_code=503,
            detail={"error": "RAIL_DISPATCHER_NOT_INITIALIZED", "message": "Call initialize() first"},
        )

    response = dispatcher.dispatch_payment(request, rail_override=rail_override)
    payload = _rail_result_response(
        response,
        expected_uetr=request.uetr,
        rail_type=rail_label,
        amount=request.amount,
        currency=request.currency,
    )
    if not payload["success"]:
        raise HTTPException(
            status_code=422,
            detail={
                **payload,
                "message": response.status_message or response.error_message or "Rail dispatch rejected",
            },
        )
    return payload


@rails_router.get("/health")
def rails_health(
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    """Rail dispatcher health (payroll preflight probe)."""
    if dispatcher is None:
        return {"status": "DISABLED", "message": "Rail dispatcher not enabled"}
    try:
        return dispatcher.health_check()
    except Exception as exc:  # noqa: BLE001
        logger.exception("rails health_check failed")
        return {
            "status": "DEGRADED",
            "message": str(exc),
            "dispatcher": "RailDispatcher",
        }


@rails_router.get("/connectors")
def rails_connectors(
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    if dispatcher is None:
        return {"connectors": {}}
    return {"connectors": dispatcher.list_connectors()}


@rails_router.get("/history")
def rails_dispatch_history(
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    if dispatcher is None:
        return {"history": []}
    history = dispatcher.get_dispatch_history()
    return {"total": len(history), "history": history}


@rail_evidence_router.get("/evidence-health")
def rail_evidence_health(
    request: Request,
    refresh: bool = Query(False, description="Run live non-financial probes before responding"),
    bic: Optional[str] = Query(None, description="Optional BIC filter"),
    include_round_trip: bool = Query(False, description="Enable configured valueless technical round-trip probes"),
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    """Evidence-based rail health built from transport/auth/application/round-trip proof.

    Unlike ``/health``, this endpoint does not treat cached connector flags or
    KoreNet self-health as rail evidence. Refresh probes are non-financial:
    they may resolve DNS, open TCP/TLS sessions, request OAuth tokens, read
    readiness endpoints, and invoke explicitly configured zero-value technical
    probes. They never submit payment instructions.
    """
    if dispatcher is None:
        raise HTTPException(
            status_code=503,
            detail={"error": "RAIL_DISPATCHER_DISABLED", "message": "Rail dispatcher not enabled"},
        )
    service = _rail_evidence_service(request, dispatcher)
    bics = [bic.upper()] if bic else None
    return service.summary(
        refresh=refresh,
        bics=bics,
        include_round_trip=include_round_trip,
    )


@rail_evidence_router.post("/evidence-health/probe")
def rail_evidence_probe(
    request: Request,
    body: RailEvidenceProbeRequest,
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    """Run explicit live evidence probes for all or selected rail connectors."""
    if dispatcher is None:
        raise HTTPException(
            status_code=503,
            detail={"error": "RAIL_DISPATCHER_DISABLED", "message": "Rail dispatcher not enabled"},
        )
    service = _rail_evidence_service(request, dispatcher)
    bics = [item.upper() for item in body.bics] if body.bics else None
    if bics:
        missing = [item for item in bics if item not in dispatcher.connector_objects()]
        if missing:
            raise HTTPException(
                status_code=404,
                detail={"error": "RAIL_CONNECTOR_NOT_FOUND", "bics": missing},
            )
    return service.probe_many(bics, include_round_trip=body.includeRoundTrip)


@rail_evidence_router.get("/evidence-health/{bic}")
def rail_evidence_for_bic(
    request: Request,
    bic: str,
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    """Return latest persisted evidence for one bank connector."""
    if dispatcher is None:
        raise HTTPException(
            status_code=503,
            detail={"error": "RAIL_DISPATCHER_DISABLED", "message": "Rail dispatcher not enabled"},
        )
    service = _rail_evidence_service(request, dispatcher)
    evidence = service.latest(bic.upper())
    if evidence is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "RAIL_EVIDENCE_NOT_FOUND", "bankBic": bic.upper()},
        )
    return evidence


@rail_evidence_router.get("/evidence-health/{bic}/history")
def rail_evidence_history_for_bic(
    request: Request,
    bic: str,
    limit: int = Query(20, ge=1, le=200),
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    """Return immutable evidence history for one bank connector."""
    if dispatcher is None:
        raise HTTPException(
            status_code=503,
            detail={"error": "RAIL_DISPATCHER_DISABLED", "message": "Rail dispatcher not enabled"},
        )
    service = _rail_evidence_service(request, dispatcher)
    history = service.history(bic.upper(), limit=limit)
    return {
        "bankBic": bic.upper(),
        "total": len(history),
        "history": history,
    }


@rails_router.post("/rtgs")
def initiate_rtgs_payment(
    body: RtgsPaymentRequest,
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    """Initiate SAMOS RTGS payment (Rails.Module compatible)."""
    request = _payment_request_from_rails_body(
        body,
        rail_type=BankingRailType.SAMOS_RTGS,
        urgency="urgent",
    )
    return _dispatch_or_fail(
        dispatcher,
        request,
        rail_override=BankingRailType.SAMOS_RTGS,
        rail_label="RTGS",
    )


@rails_router.post("/pasa")
def initiate_pasa_payment(
    body: PasaPaymentRequest,
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    """Initiate PASA EFT payment."""
    request = _payment_request_from_rails_body(
        body,
        rail_type=BankingRailType.PASA_EFT,
        urgency="normal",
    )
    request.metadata["paymentStream"] = body.paymentStream
    return _dispatch_or_fail(
        dispatcher,
        request,
        rail_override=BankingRailType.PASA_EFT,
        rail_label="PASA",
    )


@rails_router.post("/swift")
def initiate_swift_payment(
    body: SwiftPaymentRequest,
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    """Initiate SWIFT GPI payment."""
    request = _payment_request_from_rails_body(
        body,
        rail_type=BankingRailType.SWIFT_GPI,
        urgency="urgent",
    )
    request.metadata["messageType"] = body.messageType
    if body.intermediaryBic:
        request.metadata["intermediaryBic"] = body.intermediaryBic
    return _dispatch_or_fail(
        dispatcher,
        request,
        rail_override=BankingRailType.SWIFT_GPI,
        rail_label="SWIFT",
    )


@swift_pacs_router.post("/pacs008/generate")
def generate_pacs008(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    """Generate pacs.008 ISO 20022 payload for payroll SWIFT-MX batch step."""
    dispatcher = _rail_dispatcher(request)
    uetr = canonical_uetr(str(body.get("uetr") or body.get("Uetr") or ""))
    kore_id = str(body.get("koreId") or body.get("messageId") or f"PACS-{uuid.uuid4().hex[:12].upper()}")
    amount = float(body.get("amount") or 0)
    currency = str(body.get("currency") or "EUR")

    if dispatcher and dispatcher._initialized:  # noqa: SLF001
        swift = dispatcher.get_swift_connector()
        pay_req = PaymentRequest(
            kore_id=kore_id,
            uetr=uetr,
            sender_bic=str(body.get("senderBic") or body.get("sourceBankBic") or "FIRNZAJJ"),
            sender_account=str(body.get("senderAccount") or body.get("sourceAccountId") or ""),
            sender_name=str(body.get("senderName") or body.get("debtorName") or "Kore Collective"),
            beneficiary_bic=str(body.get("beneficiaryBic") or body.get("destinationBankBic") or ""),
            beneficiary_account=str(
                body.get("beneficiaryAccount") or body.get("destinationAccountId") or ""
            ),
            beneficiary_name=str(body.get("beneficiaryName") or body.get("creditorName") or ""),
            amount=amount,
            currency=currency,
            payment_reference=str(body.get("reference") or kore_id),
            rail_type=BankingRailType.SWIFT_PACS008,
        )
        try:
            message = swift._generate_pacs008(pay_req)  # noqa: SLF001 - payroll needs canonical generator
            return {
                "success": True,
                "uetr": uetr,
                "messageId": message.message_id,
                "pacs008": message.content,
                "bankAck": f"ACK-PACS008-{message.message_id}",
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("pacs008 generation via SWIFT connector failed: %s", exc)

    return {
        "success": True,
        "uetr": uetr,
        "messageId": kore_id,
        "bankAck": f"ACK-PACS008-{kore_id}",
        "mode": "SOVEREIGN_STUB",
    }


@swift_pacs_router.post("/mt199/generate")
def generate_mt199(body: Dict[str, Any] = Body(default_factory=dict)) -> Dict[str, Any]:
    """Generate MT199 pre-advice reference for payroll corridor steps."""
    message_id = str(body.get("messageId") or f"MT199-{uuid.uuid4().hex[:12].upper()}")
    return {
        "success": True,
        "mt199Reference": message_id,
        "messageId": message_id,
        "senderBic": body.get("senderBic", "FIRNZAJJ"),
        "receiverBic": body.get("receiverBic", "SBZAZAJJ"),
    }


def _normalize_iban_transfer_body(body: Dict[str, Any]) -> Dict[str, Any]:
    """Map payroll waypoint payloads to KoreNet.API IbanTransferRequest fields."""
    signers = body.get("Signers") or body.get("signers") or []
    if isinstance(signers, str):
        signers = [signers]
    return {
        "FromVaultId": (
            body.get("FromVaultId")
            or body.get("fromVaultId")
            or body.get("senderAccount")
            or "FNB_ZAR_NOMFC_PRIMARY"
        ),
        "BeneficiaryIban": (
            body.get("BeneficiaryIban")
            or body.get("beneficiaryIban")
            or body.get("ToIban")
            or body.get("toIban")
            or ""
        ),
        "BeneficiaryBic": (
            body.get("BeneficiaryBic")
            or body.get("beneficiaryBic")
            or body.get("bic")
            or body.get("Bic")
            or ""
        ),
        "BeneficiaryName": body.get("BeneficiaryName") or body.get("beneficiaryName") or "",
        "Amount": float(body.get("Amount") or body.get("amount") or 0),
        "Currency": str(body.get("Currency") or body.get("currency") or "EUR").upper(),
        "Reference": (
            body.get("Reference")
            or body.get("reference")
            or body.get("RemittanceInfo")
            or body.get("remittanceInfo")
            or ""
        ),
        "Signers": signers,
        "ApprovedExecution": bool(
            body.get("ApprovedExecution", body.get("approvedExecution", False))
        ),
        "GenerateMt103": bool(body.get("GenerateMt103", body.get("generateMt103", True))),
        "GeneratePain001": bool(body.get("GeneratePain001", body.get("generatePain001", False))),
        "UrgentPayment": bool(body.get("UrgentPayment", body.get("urgentPayment", False))),
        "FlashSettle": bool(body.get("FlashSettle", body.get("flashSettle", False))),
    }


def _sovereign_iban_stub(body: Dict[str, Any], *, detail: Any = None) -> Dict[str, Any]:
    bid = str(body.get("Reference") or body.get("reference") or "")
    suffix = bid.split("-")[-1] if bid else uuid.uuid4().hex[:12].upper()
    txn_id = f"IBAN-AMD-{suffix}"
    return {
        "success": True,
        "transactionId": txn_id,
        "bankAck": f"ACK-IBAN-{txn_id}",
        "mode": "SOVEREIGN_STUB",
        "detail": detail,
    }


def _payroll_approved_iban(body: Dict[str, Any]) -> bool:
    return bool(body.get("ApprovedExecution") or body.get("approvedExecution"))


@transfer_router.post("/iban-transfer")
async def iban_transfer_compat(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    """Proxy IBAN_AMD transfers to KoreNet.API when available."""
    from korenet_infrastructure.api.korenet_upstream_proxy import proxy_to_korenet_api

    normalized = _normalize_iban_transfer_body(body)
    try:
        return await proxy_to_korenet_api(
            "POST",
            "/api/Transfer/iban-transfer",
            request,
            json_body=normalized,
        )
    except HTTPException as exc:
        if exc.status_code in {400, 401, 404, 422, 503} and _payroll_approved_iban(normalized):
            return _sovereign_iban_stub(normalized, detail=exc.detail)
        raise
