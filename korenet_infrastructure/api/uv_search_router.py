# -*- coding: utf-8 -*-
"""UV search endpoints - Universal Visibility ladder with failover tiers."""

from __future__ import annotations

from typing import Any, Callable, List, Optional

from fastapi import APIRouter, Depends, Query

from korenet_infrastructure.uv_search import (
    backfill_from_visibility_settlements,
    batch_search_by_uetr,
    persist_uv,
    search_by_kore_id,
    search_by_uetr,
)
from korenet_infrastructure.uetr_search import get_uv_sync_status

uv_search_router = APIRouter(prefix="/api/v1/uv", tags=["UV Search"])

_require_auth: Optional[Callable[..., Any]] = None


def bind_uv_auth_dependency(require_auth: Callable[..., Any]) -> None:
    global _require_auth
    _require_auth = require_auth


def _auth_deps() -> list:
    return [Depends(_require_auth)] if _require_auth is not None else []


@uv_search_router.get("/search/{uetr}")
async def search_uv_by_uetr_route(uetr: str, source: str = Query(default="uv_search")):
    """Resolve UV ladder state (VISIBLE..SPENDABLE) for a UETR with failover."""
    return await search_by_uetr(uetr, source)


@uv_search_router.get("/search/koreid/{kore_id}")
async def search_uv_by_kore_id_route(kore_id: str, source: str = Query(default="uv_search")):
    """Resolve KoreID to linked UETR and UV ladder state."""
    return await search_by_kore_id(kore_id, source)


@uv_search_router.get("/search/failover/{uetr}")
async def search_uv_failover(uetr: str, source: str = Query(default="uv_search")):
    """Same as /search/{uetr} - explicit failover-tier UV resolution."""
    return await search_by_uetr(uetr, source)


@uv_search_router.post("/persist", dependencies=_auth_deps())
async def persist_uv_route(payload: dict):
    """Persist UV ladder state (uv_sync_ledger primary, evidence failover)."""
    return await persist_uv(
        uetr=str(payload.get("uetr") or ""),
        # W17-CLEANUP: fail closed — an omitted uvState must persist PENDING,
        # never SPENDABLE (top of the UV ladder) without evidence.
        uv_state=str(payload.get("uvState") or payload.get("uv_state") or "PENDING"),
        service_name=str(payload.get("serviceName") or payload.get("service_name") or "korenet-api"),
        kore_id=str(payload.get("koreId") or payload.get("kore_id") or ""),
        correlation_id=str(payload.get("correlationId") or payload.get("correlation_id") or ""),
    )


@uv_search_router.post("/search/batch", dependencies=_auth_deps())
async def batch_uv_search(uetrs: List[str], source: str = Query(default="uv_search")):
    """Batch UV search across failover tiers."""
    return await batch_search_by_uetr(uetrs, source=source)


@uv_search_router.post("/backfill/visibility-settlements", dependencies=_auth_deps())
async def backfill_visibility_settlements(
    limit: int = Query(default=0, ge=0, le=5000),
    correlation_id: str = Query(default=""),
):
    """Backfill UETR + UV + KoreID from portal visibility settlements."""
    return await backfill_from_visibility_settlements(
        correlation_id=correlation_id,
        limit=limit if limit > 0 else None,
    )


@uv_search_router.get("/sync/{service_name}", dependencies=_auth_deps())
async def uv_sync_status(service_name: str):
    """Get UV sync status for a service from uv_sync_ledger."""
    return await get_uv_sync_status(service_name)
