"""QUEST Hyperledger Quantum router — /api/v1/quest-hyperledger/*.

Read endpoints serve the declared spec registry (liquidity map, rails,
insurance, KoreChain integration, compliance policy, smart contracts,
dashboard contract, deployment targets) plus spec-integrity diagnostics.

Mutating surface is deliberately narrow: the multi-asset converter records a
quote request, and settlement-slip generation persists an evidence artifact
behind the PNR preflight gate. No route here moves money or claims a live
upstream — a spec that cannot be loaded fails closed with 503 and a routed
error event, never fabricated content.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from korenet_infrastructure.api._sovereign_gate import emit_error_event, pnr_preflight
from korenet_infrastructure.sovereign.quest_hyperledger_quantum import (
    QuestSpecError,
    get_quest_hyperledger_quantum,
)

logger = logging.getLogger("KoreNet.QuestHyperledgerRouter")

router = APIRouter(
    prefix="/api/v1/quest-hyperledger", tags=["QUEST Hyperledger Quantum"]
)

_SOURCE = "quest_hyperledger_router"


def _module():
    """Fail-closed module resolution: spec errors become routed 503s."""
    try:
        return get_quest_hyperledger_quantum()
    except QuestSpecError as exc:
        correlation_id = str(uuid.uuid4())
        emit_error_event(
            code="quest_hyperledger_spec_unavailable",
            message=str(exc),
            category="infrastructure",
            correlation_id=correlation_id,
            source=_SOURCE,
            severity="HIGH",
        )
        raise HTTPException(
            status_code=503,
            detail={
                "error": "quest_hyperledger_spec_unavailable",
                "message": str(exc),
                "correlationId": correlation_id,
            },
        ) from exc


def _try(fn, *args, **kwargs) -> Any:
    try:
        return fn(*args, **kwargs)
    except QuestSpecError as exc:
        correlation_id = str(uuid.uuid4())
        emit_error_event(
            code="quest_hyperledger_request_rejected",
            message=str(exc),
            category="infrastructure",
            correlation_id=correlation_id,
            source=_SOURCE,
            severity="MEDIUM",
        )
        raise HTTPException(
            status_code=400,
            detail={
                "error": "quest_hyperledger_request_rejected",
                "message": str(exc),
                "correlationId": correlation_id,
            },
        ) from exc


# ─── Read registry ────────────────────────────────────────────────────────────


@router.get("/spec")
def get_spec_summary() -> Dict[str, Any]:
    return _module().summary()


@router.get("/liquidity-map")
def get_liquidity_map() -> Dict[str, Any]:
    return _module().liquidity_map()


@router.get("/rails")
def get_payment_rails() -> Dict[str, Any]:
    return _module().payment_rails()


@router.get("/insurance")
def get_insurance() -> Dict[str, Any]:
    return _module().insurance()


@router.get("/kore-integration")
def get_kore_integration() -> Dict[str, Any]:
    return _module().kore_integration()


@router.get("/compliance")
def get_compliance_policy() -> Dict[str, Any]:
    return _module().compliance_policy()


@router.get("/smart-contracts")
def get_smart_contracts() -> Dict[str, Any]:
    return _module().smart_contracts()


@router.get("/dashboard-features")
def get_dashboard_features() -> Dict[str, Any]:
    return _module().dashboard_spec()


@router.get("/deployment")
def get_deployment_registry() -> Dict[str, Any]:
    return _module().deployment_registry()


@router.get("/diagnostics")
def get_diagnostics() -> Dict[str, Any]:
    return _module().run_diagnostics()


# ─── Multi-asset converter ────────────────────────────────────────────────────


class ConvertRequest(BaseModel):
    from_asset: str = Field(alias="from", min_length=1, max_length=32)
    to: str = Field(min_length=1, max_length=32)
    amount: Decimal
    correlation_id: Optional[str] = None

    model_config = {"populate_by_name": True}


@router.post("/convert")
def post_convert(req: ConvertRequest) -> Dict[str, Any]:
    result = _try(
        _module().convert,
        req.amount,
        req.from_asset,
        req.to,
        correlation_id=req.correlation_id,
    )
    status = result.get("status")
    if status == "REJECTED":
        raise HTTPException(status_code=400, detail=result)
    if status == "RATE_FEED_UNAVAILABLE":
        raise HTTPException(status_code=503, detail=result)
    return result


# ─── Settlement slips (recorded intent — PNR-gated, never money movement) ────


class SettlementSlipRequest(BaseModel):
    originator: str = Field(min_length=1, max_length=256)
    beneficiary: str = Field(min_length=1, max_length=256)
    amount: Decimal
    currency: str = Field(min_length=1, max_length=16)
    rail: str = Field(min_length=1, max_length=64)
    reference: Optional[str] = Field(default=None, max_length=128)
    correlation_id: Optional[str] = None


@router.post("/settlement-slip")
def post_settlement_slip(req: SettlementSlipRequest) -> Dict[str, Any]:
    correlation_id = req.correlation_id or str(uuid.uuid4())
    pnr_preflight(correlation_id=correlation_id, source=_SOURCE)
    return _try(
        _module().generate_settlement_slip,
        originator=req.originator,
        beneficiary=req.beneficiary,
        amount=req.amount,
        currency=req.currency,
        rail=req.rail,
        reference=req.reference,
        correlation_id=correlation_id,
    )


@router.get("/settlement-slip/{slip_id}")
def get_settlement_slip(slip_id: str) -> Dict[str, Any]:
    slip = _module().get_slip(slip_id)
    if slip is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "settlement_slip_not_found", "slipId": slip_id},
        )
    return slip
