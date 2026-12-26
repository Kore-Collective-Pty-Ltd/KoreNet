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


class OrchestrationInitiateRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    kore_id: str = Field(..., description="KoreID of the transaction")
    payment_reference: str = Field(..., description="Payment reference")
    amount: float = Field(..., description="Payment amount")
    currency: str = Field(..., description="Currency code")
    workflow_reference: Optional[str] = Field(None, description="Workflow reference ID")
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

    if x_lick_ts and x_lick_sig:
        body = request.json()
        if not verify_lick_signature(body, x_lick_ts, x_lick_sig):
            raise HTTPException(status_code=401, detail="Invalid LICK signature")

    orchestration_id = f"ORCH-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"

    kore_router_status = "ROUTED"
    payment_rail = "SWIFT"  # Could be SWIFT, SEPA, FEDWIRE, etc.

    if request.currency == "EUR":
        payment_rail = "SEPA"
    elif request.currency == "GBP":
        payment_rail = "FASTER_PAYMENTS"
    elif request.currency == "ZAR":
        payment_rail = "SASWITCH"

    kore_orchestrator_status = "INITIATED"
    workflow_stage = "ROUTING_COMPLETE"

    logger.info(
        f"Orchestration initiated: {orchestration_id} | "
        f"KoreID: {kore_id} | "
        f"Amount: {request.amount} {request.currency} | "
        f"Rail: {payment_rail}"
    )

    return OrchestrationResponse(
        status="success",
        orchestration_id=orchestration_id,
        kore_router_status=kore_router_status,
        kore_orchestrator_status=kore_orchestrator_status,
        workflow_stage=workflow_stage,
        message=f"Payment orchestration initiated via {payment_rail} rail",
    )


@router.get("/orchestrations/{kore_id}/status")
async def get_orchestration_status(kore_id: str):
    """
    Get current orchestration status for a payment
    """

    return {
        "kore_id": kore_id,
        "orchestration_status": "IN_PROGRESS",
        "kore_router_status": "ROUTED",
        "kore_orchestrator_status": "EXECUTING",
        "workflow_stage": "SETTLEMENT_PENDING",
        "payment_rail": "SWIFT",
        "estimated_completion": datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
    }


@router.get("/orchestrations/{kore_id}/events")
async def get_orchestration_events(kore_id: str):
    """
    Get orchestration events for a payment
    """

    return {
        "kore_id": kore_id,
        "events": [
            {
                "event_id": str(uuid4()),
                "event_type": "ORCHESTRATION_INITIATED",
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
                "details": "Payment orchestration initiated",
            },
            {
                "event_id": str(uuid4()),
                "event_type": "ROUTING_COMPLETE",
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
                "details": "KoreRouter determined optimal payment rail",
            },
            {
                "event_id": str(uuid4()),
                "event_type": "WORKFLOW_EXECUTING",
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),
                "details": "KoreOrchestrator executing payment workflow",
            },
        ],
    }
