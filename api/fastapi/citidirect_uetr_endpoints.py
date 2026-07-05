"""Citidirect UETR registry API - portal masking workaround (fail-gated)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from korenet_infrastructure.banking_rails.citidirect_uetr_registry import (
    citibank_credentials_configured,
    get_anchor,
    lift_citidirect_mask,
    register_observed_uetr,
    resolve_by_transaction,
    resolve_portal_uetr,
)
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistenceRequired

router = APIRouter(prefix="/api/v1/citidirect/uetr", tags=["Citidirect UETR"])


class ObservedUetrRequest(BaseModel):
    canonical_uetr: str = Field(..., alias="canonicalUetr")
    observed_uetr: str = Field(..., alias="observedUetr")
    portal: str = "citidirect.com"


class MaskLiftRequest(BaseModel):
    canonical_uetr: str = Field(..., alias="canonicalUetr")
    lick_signature: str = Field(default="", alias="lickSignature")
    actor: str = ""


@router.get("/health")
async def health() -> Dict[str, Any]:
    from korenet_infrastructure.services.scaffold_redis_cache import redis_configured

    creds = citibank_credentials_configured()
    return {
        "success": True,
        "service": "CitidirectUetrRegistry",
        "state": "LIVE",
        "citibankCredentialsConfigured": creds,
        "portalUetrRequiresCredentials": True,
        "redisMirrorConfigured": redis_configured(),
    }


@router.get("/credentials/status")
async def credentials_status() -> Dict[str, Any]:
    from korenet_infrastructure.services.scaffold_redis_cache import redis_configured

    configured = citibank_credentials_configured()
    return {
        "success": True,
        "citibankCredentialsConfigured": configured,
        "redisMirrorConfigured": redis_configured(),
        "requiredEnv": [
            "CITIBANK_CLIENT_ID",
            "CITIBANK_CLIENT_SECRET",
            "CITIBANK_API_KEY",
        ],
        "optionalEnv": [
            "CITIBANK_MTLS_CLIENT_CERT_PATH",
            "CITIBANK_MTLS_CLIENT_KEY_PATH",
            "CITIBANK_TLS_CA_BUNDLE",
            "CITIBANK_OPERATOR_APPROVAL_SECRET",
        ],
        "portalBehavior": (
            "Citidirect omits/strips UETR until authenticated PACS.008 reaches CitiConnect."
            if not configured
            else "CitiConnect credentials present; UETR should flow on dispatch."
        ),
    }


@router.get("/resolve/transaction/{transaction_id}")
async def resolve_transaction(transaction_id: str) -> Dict[str, Any]:
    try:
        result = resolve_by_transaction(transaction_id)
        return {"success": True, **result}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScaffoldPersistenceRequired as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/resolve/{portal_uetr}")
async def resolve_uetr(portal_uetr: str) -> Dict[str, Any]:
    try:
        result = resolve_portal_uetr(portal_uetr)
        return {"success": True, **result}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScaffoldPersistenceRequired as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/anchor/{canonical_uetr}")
async def anchor_detail(canonical_uetr: str) -> Dict[str, Any]:
    try:
        record = get_anchor(canonical_uetr)
    except ScaffoldPersistenceRequired as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not record:
        raise HTTPException(status_code=404, detail="UETR anchor not found")
    return {"success": True, "record": record}


@router.post("/observed")
async def register_observed(body: ObservedUetrRequest) -> Dict[str, Any]:
    try:
        record = register_observed_uetr(
            canonical=body.canonical_uetr,
            observed_uetr=body.observed_uetr,
            portal=body.portal,
        )
        return {"success": True, "record": record}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ScaffoldPersistenceRequired as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/lift-mask")
async def lift_mask(body: MaskLiftRequest) -> Dict[str, Any]:
    try:
        record = lift_citidirect_mask(
            body.canonical_uetr,
            lick_signature=body.lick_signature,
            actor=body.actor,
        )
        return {"success": True, "record": record, "maskLifted": True}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ScaffoldPersistenceRequired as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
