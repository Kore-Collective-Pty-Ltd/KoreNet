"""
KoreNet Orchestration Endpoints
Handles payment orchestration with KoreRouter and KoreOrchestrator
"""

from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone
from uuid import uuid4
import hashlib
import hmac
import os
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Orchestration"])

LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

# Real orchestrator backing: KoreRouter selects rails; the shared
# orchestrations_db in transaction_endpoints is the canonical state store that
# the /orchestrations/{kore_id}/status and /events routes already read.
try:
    from korenet_infrastructure.services.kore_router import KoreRouter
except ImportError:  # pragma: no cover - sparse test trees
    KoreRouter = None

try:
    from . import transaction_endpoints as _tx
except ImportError:  # pragma: no cover - top-level module import style
    try:
        import transaction_endpoints as _tx  # type: ignore
    except ImportError:
        _tx = None

_kore_router = KoreRouter() if KoreRouter is not None else None


class OrchestrationInitiateRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    kore_id: str = Field(..., description="KoreID of the transaction")
    payment_reference: str = Field(..., description="Payment reference")
    amount: float = Field(..., description="Payment amount")
    currency: str = Field(..., description="Currency code")
    workflow_reference: Optional[str] = Field(None, description="Workflow reference ID")
    sender_bic: Optional[str] = Field(None, description="Sender BIC (defaults to KORENET_SENDER_BIC)")
    receiver_bic: Optional[str] = Field(None, description="Receiver/beneficiary BIC")
    beneficiary_country: Optional[str] = Field(None, description="Beneficiary ISO country (defaults to KORENET_BENEFICIARY_COUNTRY or ZA)")
    urgency: str = Field("normal", description="Routing urgency (normal|urgent)")
    uetr: Optional[str] = Field(None, description="Unique end-to-end transaction reference")
    auto_approval: bool = Field(
        True, description="Auto approval for internal operations"
    )
    timestamp: str = Field(..., description="Request timestamp")


class OrchestrationResponse(BaseModel):
    status: str
    orchestration_id: str
    kore_router_status: str
    kore_orchestrator_status: str
    workflow_stage: str
    message: str


def verify_lick_signature(body: str, timestamp: str, signature: str) -> bool:
    """Verify LICK HMAC-SHA256 signature"""
    if not LICK_HMAC_KEY:
        logger.error(
            "LICK_HMAC_KEY not configured - failing signature verification closed"
        )
        return False

    try:
        canonical = f"{body}{timestamp}"
        expected_signature = hmac.new(
            LICK_HMAC_KEY.encode("utf-8"),
            canonical.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(signature, expected_signature)
    except Exception as e:
        logger.error(f"Signature verification failed: {e}")
        return False


@router.post("/orchestrations/{kore_id}/initiate", response_model=OrchestrationResponse)
async def initiate_orchestration(
    kore_id: str,
    request: OrchestrationInitiateRequest,
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
):
    """
    Initiate payment orchestration with KoreRouter and KoreOrchestrator

    This endpoint:
    1. Routes the payment through KoreRouter to determine optimal payment rails
    2. Initiates KoreOrchestrator workflow for payment execution
    3. Sets up monitoring and tracking for the payment
    4. Returns orchestration status and workflow stage
    """

    # LICK is mandatory on this payment-orchestration surface: when signing is
    # configured every call must carry a valid signature; when it is not
    # configured we fail closed rather than run an unsigned initiation.
    if not LICK_HMAC_KEY:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "ORCHESTRATION_LICK_NOT_CONFIGURED",
                "message": "KORE_LICK_HMAC_KEY is not configured; orchestration initiation is fail-closed",
            },
        )
    if not (x_lick_ts and x_lick_sig):
        raise HTTPException(status_code=401, detail="LICK signature headers required")
    try:
        body = request.model_dump_json()
    except AttributeError:  # pydantic v1
        body = request.json()
    if not verify_lick_signature(body, x_lick_ts, x_lick_sig):
        raise HTTPException(status_code=401, detail="Invalid LICK signature")

    if _kore_router is None or _tx is None:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "ORCHESTRATION_BACKEND_UNAVAILABLE",
                "message": "KoreRouter or the orchestration state store is not wired in this process",
            },
        )

    # Real routing decision via KoreRouter.
    sender_bic = request.sender_bic or os.getenv("KORENET_SENDER_BIC", "")
    receiver_bic = request.receiver_bic or ""
    beneficiary_country = (
        request.beneficiary_country
        or os.getenv("KORENET_BENEFICIARY_COUNTRY", "ZA")
    )
    route = _kore_router.select_route(
        kore_id=kore_id,
        uetr=request.uetr or str(uuid4()),
        sender_bic=sender_bic,
        receiver_bic=receiver_bic,
        amount=request.amount,
        currency=request.currency,
        beneficiary_country=beneficiary_country,
        urgency=request.urgency,
    )
    payment_rail = route["rail"]

    now = datetime.now(timezone.utc).isoformat()
    orchestration_id = f"ORCH-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"

    # Record the real orchestration in the canonical store so the canonical
    # /orchestrations/{kore_id}/status and /events routes (and the scaffold
    # delegates below) report actual state.
    orchestration_record = {
        "koreId": kore_id,
        "orchestrationId": orchestration_id,
        "operation": request.operation,
        "paymentReference": request.payment_reference,
        "amount": request.amount,
        "currency": request.currency,
        "workflowReference": request.workflow_reference,
        "status": "IN_PROGRESS",
        "currentStep": "routing_complete",
        "completedSteps": ["lick_verification", "route_selection"],
        "paymentRail": payment_rail,
        "route": route,
        "events": [
            {
                "type": "OrchestrationInitiated",
                "timestamp": now,
                "data": {"koreId": kore_id, "orchestrationId": orchestration_id},
            },
            {
                "type": "RouteSelected",
                "timestamp": now,
                "data": {
                    "koreId": kore_id,
                    "rail": payment_rail,
                    "corridor": route.get("corridor"),
                    "routeId": route.get("route_id"),
                },
            },
        ],
        # Settlement execution is a gated step: it does not run here - the
        # confirmation phrase + PNR preflight + approval quorum apply at the
        # settlement execution surface.
        "settlementExecution": "GATED",
        "createdAt": now,
        "updatedAt": now,
    }
    _tx.orchestrations_db[kore_id] = orchestration_record

    logger.info(
        "Orchestration initiated: %s | KoreID: %s | Amount: %s %s | Rail: %s | corridor=%s",
        orchestration_id, kore_id, request.amount, request.currency,
        payment_rail, route.get("corridor"),
    )

    return OrchestrationResponse(
        status="success",
        orchestration_id=orchestration_id,
        kore_router_status=route.get("status", "ROUTE_CONFIRMED"),
        kore_orchestrator_status="INITIATED",
        workflow_stage="ROUTING_COMPLETE",
        message=(
            f"Payment orchestration recorded via {payment_rail} rail "
            f"(route {route.get('route_id')}). Settlement execution remains gated."
        ),
    )


# NOTE: /orchestrations/{kore_id}/status and /orchestrations/{kore_id}/events are
# canonically owned by transaction_endpoints (stateful orchestrations_db). These
# scaffold delegates read the SAME real store and 404 for unknown ids - no
# canned orchestration state.
@router.get("/orchestrations/{kore_id}/scaffold/status")
async def get_orchestration_status(kore_id: str):
    """Get current orchestration status - delegated to the real orchestration store."""

    if _tx is None:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "ORCHESTRATION_STORE_UNAVAILABLE",
                "message": "Orchestration state store is not wired in this process",
            },
        )

    record = _tx.orchestrations_db.get(kore_id)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"Orchestration for {kore_id} not found",
        )

    route = record.get("route") or {}
    return {
        "kore_id": kore_id,
        "orchestration_status": record.get("status", "RECORDED"),
        "kore_router_status": route.get("status") or (
            "ROUTE_CONFIRMED" if record.get("paymentRail") else "NOT_ROUTED"
        ),
        "kore_orchestrator_status": record.get("status", "RECORDED"),
        "workflow_stage": record.get("currentStep", "recorded"),
        "payment_rail": record.get("paymentRail"),
        "settlement_execution": record.get("settlementExecution"),
        "updated_at": record.get("updatedAt"),
    }


@router.get("/orchestrations/{kore_id}/scaffold/events")
async def get_orchestration_events(kore_id: str):
    """Get orchestration events - real recorded events, 404 for unknown ids."""

    if _tx is None:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "ORCHESTRATION_STORE_UNAVAILABLE",
                "message": "Orchestration state store is not wired in this process",
            },
        )

    record = _tx.orchestrations_db.get(kore_id)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"Orchestration for {kore_id} not found",
        )

    return {
        "kore_id": kore_id,
        "events": record.get("events", []),
    }
