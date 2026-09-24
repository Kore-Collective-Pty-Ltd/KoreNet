"""Vault ecosystem API - Royal Dragon, corporate, crypto + KoreChain integration."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, Security
from fastapi.security import HTTPBearer
from pydantic import BaseModel, Field

from korenet_infrastructure.services.vault_ecosystem_orchestrator import (
    cross_integrate,
    deploy_manifest,
    ecosystem_health,
    monitor,
    orchestrate,
    seal_vault_operation,
    validate_ecosystem,
    vault_inventory,
)

vault_ecosystem_router = APIRouter(
    prefix="/api/v1/vault-ecosystem",
    tags=["Vault Ecosystem"],
)

_seal_bearer = HTTPBearer(auto_error=False)


async def _require_seal_auth(
    request: Request,
    credentials=Security(_seal_bearer),
):
    """Authenticate the seal route against the app's configured middleware.

    The prefix is public so the read/report routes stay reachable; sealing is
    resolved here instead because it starts a treasury release workflow.
    """
    auth_mw = getattr(request.app.state, "auth_middleware", None)
    if auth_mw is None:
        raise HTTPException(status_code=503, detail="authentication unavailable")
    return await auth_mw.require_auth(request, credentials)


class OrchestrateRequest(BaseModel):
    phases: Optional[List[str]] = None
    vaultIds: Optional[List[str]] = Field(default=None, alias="vault_ids")
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")


class CrossIntegrateRequest(BaseModel):
    targets: Optional[List[str]] = None
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")


class ValidateRequest(BaseModel):
    vaultId: Optional[str] = Field(default=None, alias="vault_id")
    failClosed: bool = Field(default=True, alias="fail_closed")
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")


class SealRequest(BaseModel):
    vaultId: str = Field(alias="vault_id")
    paymentId: str = Field(alias="payment_id")
    uetr: str
    documentType: str = Field(default="VAULT_OPERATION", alias="document_type")


@vault_ecosystem_router.get("/health")
async def vault_ecosystem_health(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return ecosystem_health(correlation_id=correlation_id)


@vault_ecosystem_router.get("/inventory")
async def vault_ecosystem_inventory() -> Dict[str, Any]:
    inv = vault_inventory()
    return {"success": True, **inv, "families": list(inv.keys())}


@vault_ecosystem_router.post("/validate")
async def vault_ecosystem_validate(body: ValidateRequest = Body(default_factory=ValidateRequest)) -> Dict[str, Any]:
    return validate_ecosystem(
        correlation_id=body.correlationId,
        vault_id=body.vaultId,
        fail_closed=body.failClosed,
    )


@vault_ecosystem_router.post("/cross-integrate")
async def vault_ecosystem_cross_integrate(
    body: CrossIntegrateRequest = Body(default_factory=CrossIntegrateRequest),
) -> Dict[str, Any]:
    return cross_integrate(correlation_id=body.correlationId, targets=body.targets)


@vault_ecosystem_router.post("/orchestrate")
async def vault_ecosystem_orchestrate(
    body: OrchestrateRequest = Body(default_factory=OrchestrateRequest),
) -> Dict[str, Any]:
    return orchestrate(
        correlation_id=body.correlationId,
        phases=body.phases,
        vault_ids=body.vaultIds,
    )


@vault_ecosystem_router.get("/monitor")
async def vault_ecosystem_monitor(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return monitor(correlation_id=correlation_id)


@vault_ecosystem_router.get("/deploy-manifest")
async def vault_ecosystem_deploy_manifest(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return deploy_manifest(correlation_id=correlation_id)


# Unlike the read/report routes above, sealing starts a treasury release
# workflow, so it is authenticated even though the prefix is public.
@vault_ecosystem_router.post("/seal", dependencies=[Depends(_require_seal_auth)])
async def vault_ecosystem_seal(body: SealRequest) -> Dict[str, Any]:
    return seal_vault_operation(
        vault_id=body.vaultId,
        payment_id=body.paymentId,
        uetr=body.uetr,
        document_type=body.documentType,
    )
