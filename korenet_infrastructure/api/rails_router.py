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
from korenet_infrastructure.banking_rails.rail_dispatcher import (
    SA_BANK_REGISTRY,
    RailDispatcher,
)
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
        (
            os.environ.get("KORE_DB_PROVIDER")
            or os.environ.get("FABRIC_DB_PROVIDER")
            or ""
        )
        .strip()
        .lower()
    )
    sql_server_connstring = (
        "database.windows.net" in pg_like.lower()
        or "authentication=" in pg_like.lower()
    )
    if sql_like and (provider == "sqlserver" or sql_server_connstring):
        from korenet_infrastructure.persistence.rail_evidence_store import (
            RailEvidenceSqlStore,
        )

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
    transport: str = ""
    railTransport: Optional[str] = None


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
    beneficiary_branch = body.beneficiaryBranch or _branch_for_bic(
        body.destinationBankBic
    )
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
        transport=(body.railTransport or body.transport or ""),
        metadata={
            "lickSignature": body.lickSignature,
            "rail_transport": body.railTransport or body.transport or "",
        },
    )


def _rail_result_response(
    response: Any,
    *,
    expected_uetr: str,
    rail_type: str,
    amount: float,
    currency: str,
) -> Dict[str, Any]:
    payment_id = response.rail_payment_id or response.kore_id or ""
    uetr = canonical_uetr(response.uetr)
    if uetr != expected_uetr:
        raise HTTPException(
            status_code=502,
            detail={
                "error": "RAIL_UETR_MISMATCH",
                "expected": expected_uetr,
                "observed": uetr,
            },
        )
    # Bank acknowledgement is reported verbatim from the connector. An empty
    # string means the rail dispatched but returned no ack — downstream
    # bank-ack gates treat that as unsatisfied (fail-closed), which is the
    # honest posture. We never synthesize an ACK-* reference.
    ack = (
        response.confirmation_number
        or response.sarb_reference
        or response.settlement_reference
        or ""
    )
    success = response.status in _SUCCESS_STATUSES
    return {
        "success": success,
        "paymentId": payment_id,
        "PaymentId": payment_id,
        "railType": rail_type,
        "status": (
            response.status.value
            if hasattr(response.status, "value")
            else str(response.status)
        ),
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
            detail={
                "error": "RAIL_DISPATCHER_DISABLED",
                "message": "Rail dispatcher not enabled",
            },
        )
    if (
        not dispatcher._initialized
    ):  # noqa: SLF001 - operational guard for payroll dispatch
        raise HTTPException(
            status_code=503,
            detail={
                "error": "RAIL_DISPATCHER_NOT_INITIALIZED",
                "message": "Call initialize() first",
            },
        )

    # W15-VAULT-RELEASE: every money-moving endpoint in this router
    # (/rtgs, /pasa, /swift) funnels through
    # ``RailDispatcher.dispatch_payment`` which claims a durable
    # (payment_id, instruction_hash) record via
    # ``korenet_infrastructure.payment.idempotency`` /
    # ``payment_idempotency`` PaymentGuard BEFORE transport and finishes
    # acknowledged|rejected|indeterminate AFTER (W10-INFRA-ORCH,
    # rail_dispatcher.py ~line 1015). pacs008/mt199 generate endpoints only
    # render messages and fail closed without a live connector;
    # /iban-transfer proxies to the gated upstream KoreNet.API. No unguarded
    # dispatch exists in this file — guard coverage is downstream by design.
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
                "message": response.status_message
                or response.error_message
                or "Rail dispatch rejected",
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
    refresh: bool = Query(
        False, description="Run live non-financial probes before responding"
    ),
    bic: Optional[str] = Query(None, description="Optional BIC filter"),
    include_round_trip: bool = Query(
        False, description="Enable configured valueless technical round-trip probes"
    ),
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
            detail={
                "error": "RAIL_DISPATCHER_DISABLED",
                "message": "Rail dispatcher not enabled",
            },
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
            detail={
                "error": "RAIL_DISPATCHER_DISABLED",
                "message": "Rail dispatcher not enabled",
            },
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
            detail={
                "error": "RAIL_DISPATCHER_DISABLED",
                "message": "Rail dispatcher not enabled",
            },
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
            detail={
                "error": "RAIL_DISPATCHER_DISABLED",
                "message": "Rail dispatcher not enabled",
            },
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


@rails_router.post("/rtc")
def initiate_rtc_payment(
    body: RtgsPaymentRequest,
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    """Initiate RTC (real-time clearing) payment."""
    request = _payment_request_from_rails_body(
        body,
        rail_type=BankingRailType.RTC,
        urgency="urgent",
    )
    return _dispatch_or_fail(
        dispatcher,
        request,
        rail_override=BankingRailType.RTC,
        rail_label="RTC",
    )


@rails_router.post("/payshap")
def initiate_payshap_payment(
    body: RtgsPaymentRequest,
    dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> Dict[str, Any]:
    """Initiate PayShap instant payment."""
    request = _payment_request_from_rails_body(
        body,
        rail_type=BankingRailType.PAYSHAP,
        urgency="urgent",
    )
    return _dispatch_or_fail(
        dispatcher,
        request,
        rail_override=BankingRailType.PAYSHAP,
        rail_label="PAYSHAP",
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
    """Generate pacs.008 ISO 20022 payload for payroll SWIFT-MX batch step.

    FAIL CLOSED: requires a live, initialized rail dispatcher with a SWIFT
    connector. There is no synthetic fallback — a fabricated ACK-PACS008-*
    reference would satisfy downstream bank-ack gates dishonestly.
    """
    dispatcher = _rail_dispatcher(request)
    try:
        uetr = canonical_uetr(str(body.get("uetr") or body.get("Uetr") or ""))
        amount = float(body.get("amount") or 0)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=422,
            detail={"error": "INVALID_PACS008_REQUEST", "message": str(exc)},
        ) from exc
    kore_id = str(
        body.get("koreId")
        or body.get("messageId")
        or f"PACS-{uuid.uuid4().hex[:12].upper()}"
    )
    currency = str(body.get("currency") or "EUR")

    if not (dispatcher and dispatcher._initialized):  # noqa: SLF001
        raise HTTPException(
            status_code=503,
            detail={
                "error": "SWIFT_CONNECTOR_UNAVAILABLE",
                "message": "pacs.008 generation requires an initialized rail dispatcher "
                "with a SWIFT connector; refusing to fabricate a message",
            },
        )
    swift = dispatcher.get_swift_connector()
    if swift is None:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "SWIFT_CONNECTOR_UNAVAILABLE",
                "message": "Rail dispatcher has no SWIFT connector wired",
            },
        )
    pay_req = PaymentRequest(
        kore_id=kore_id,
        uetr=uetr,
        sender_bic=str(
            body.get("senderBic") or body.get("sourceBankBic") or "FIRNZAJJ"
        ),
        sender_account=str(
            body.get("senderAccount") or body.get("sourceAccountId") or ""
        ),
        sender_name=str(
            body.get("senderName") or body.get("debtorName") or "Kore Collective"
        ),
        beneficiary_bic=str(
            body.get("beneficiaryBic") or body.get("destinationBankBic") or ""
        ),
        beneficiary_account=str(
            body.get("beneficiaryAccount") or body.get("destinationAccountId") or ""
        ),
        beneficiary_name=str(
            body.get("beneficiaryName") or body.get("creditorName") or ""
        ),
        amount=amount,
        currency=currency,
        payment_reference=str(body.get("reference") or kore_id),
        rail_type=BankingRailType.SWIFT_PACS008,
    )
    try:
        message = swift._generate_pacs008(
            pay_req
        )  # noqa: SLF001 - payroll needs canonical generator
    except Exception as exc:  # noqa: BLE001
        logger.exception("pacs008 generation via SWIFT connector failed")
        raise HTTPException(
            status_code=502,
            detail={
                "error": "PACS008_GENERATION_FAILED",
                "message": str(exc),
                "uetr": uetr,
                "koreId": kore_id,
            },
        ) from exc
    return {
        "success": True,
        "uetr": uetr,
        "messageId": message.message_id,
        "pacs008": message.content,
        "contentHash": message.content_hash,
        # bankAck is only ever a real bank-side acknowledgement; generation of
        # the outbound message produces none, so this stays empty.
        "bankAck": "",
    }


@swift_pacs_router.post("/mt199/generate")
def generate_mt199(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    """Generate a real SWIFT MT199 pre-advice (payroll corridor steps).

    Builds a proper FIN MT199 via the wired SWIFT connector — Block 1/2/4 with
    :20: TRN, :21: related reference and :79: narrative — and returns the real
    message reference and content hash. FAIL CLOSED: 503 when no SWIFT
    connector is wired; 502 on generation failure (e.g. unverifiable BICs).
    """
    dispatcher = _rail_dispatcher(request)
    if not (dispatcher and dispatcher._initialized):  # noqa: SLF001
        raise HTTPException(
            status_code=503,
            detail={
                "error": "SWIFT_CONNECTOR_UNAVAILABLE",
                "message": "MT199 generation requires an initialized rail dispatcher "
                "with a SWIFT connector; refusing to fabricate a reference",
            },
        )
    swift = dispatcher.get_swift_connector()
    if swift is None or not hasattr(swift, "generate_mt199_advice"):
        raise HTTPException(
            status_code=503,
            detail={
                "error": "SWIFT_CONNECTOR_UNAVAILABLE",
                "message": "Wired SWIFT connector does not support MT199 generation",
            },
        )
    message_id = str(body.get("messageId") or f"MT199-{uuid.uuid4().hex[:12].upper()}")
    try:
        message = swift.generate_mt199_advice(
            sender_bic=str(body.get("senderBic") or "FIRNZAJJ"),
            receiver_bic=str(body.get("receiverBic") or "SBZAZAJJ"),
            reference=message_id,
            related_reference=str(body.get("relatedReference") or ""),
            narrative=body.get("narrative") or body.get("mt199Text") or "",
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("MT199 generation via SWIFT connector failed")
        raise HTTPException(
            status_code=502,
            detail={
                "error": "MT199_GENERATION_FAILED",
                "message": str(exc),
                "mt199Reference": message_id,
            },
        ) from exc
    return {
        "success": True,
        "mt199Reference": message_id,
        "messageId": message.message_id,
        "mt199": message.content,
        "contentHash": message.content_hash,
        "senderBic": message.sender_bic,
        "receiverBic": message.receiver_bic,
    }


def _iban_transfer_amount(body: Dict[str, Any]) -> float:
    """Coerce the transfer amount, raising a field-named ValueError on garbage."""
    raw = body.get("Amount") or body.get("amount") or 0
    try:
        return float(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Amount must be a number, got {raw!r}") from exc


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
        "BeneficiaryName": body.get("BeneficiaryName")
        or body.get("beneficiaryName")
        or "",
        "Amount": _iban_transfer_amount(body),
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
        "GenerateMt103": bool(
            body.get("GenerateMt103", body.get("generateMt103", True))
        ),
        "GeneratePain001": bool(
            body.get("GeneratePain001", body.get("generatePain001", False))
        ),
        "UrgentPayment": bool(
            body.get("UrgentPayment", body.get("urgentPayment", False))
        ),
        "FlashSettle": bool(body.get("FlashSettle", body.get("flashSettle", False))),
    }


@transfer_router.post("/iban-transfer")
async def iban_transfer_compat(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    """Proxy IBAN_AMD transfers to the upstream KoreNet.API transfer service.

    FAIL CLOSED: an approved execution that cannot reach the upstream bank
    dispatch service fails honestly — the upstream HTTP status and detail are
    surfaced verbatim. There is no local IBAN_AMD rail, so no local
    transactionId/bankAck is ever fabricated for an upstream failure.
    """
    from korenet_infrastructure.api.korenet_upstream_proxy import (
        httpx,
        proxy_to_korenet_api,
    )

    try:
        normalized = _normalize_iban_transfer_body(body)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=422,
            detail={"error": "INVALID_IBAN_TRANSFER_REQUEST", "message": str(exc)},
        ) from exc
    try:
        return await proxy_to_korenet_api(
            "POST",
            "/api/Transfer/iban-transfer",
            request,
            json_body=normalized,
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("iban-transfer upstream dispatch failed")
        status_code = 502
        error = "IBAN_TRANSFER_UPSTREAM_ERROR"
        if httpx is not None and isinstance(exc, httpx.TimeoutException):
            status_code = 503
            error = "IBAN_TRANSFER_UPSTREAM_TIMEOUT"
        elif httpx is not None and isinstance(exc, httpx.TransportError):
            status_code = 502
            error = "IBAN_TRANSFER_UPSTREAM_UNREACHABLE"
        raise HTTPException(
            status_code=status_code,
            detail={"error": error, "message": str(exc)},
        ) from exc
