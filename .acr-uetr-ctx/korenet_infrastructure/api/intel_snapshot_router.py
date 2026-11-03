"""
Domain-snapshot endpoints for the KoreNet metrics API (korenet-api).

The omega*-intelligence services' upstream clients GET
``/api/v1/<domain>/snapshot`` (plus a small set of inventory / history /
signals collections) from ``api.korenet.cloud``. Those routes were never
implemented on this FastAPI surface, so every ``*_getReport`` MCP tool
surfaced ``UPSTREAM_HTTP_ERROR`` (404).

This router restores the contract as a publish/read registry: producers PUT
a domain payload to the same path consumers GET it from. Payloads are stored
verbatim in the ``domain_snapshots`` table (korenet_persistence) — each
downstream service validates the body against its own Pydantic snapshot
model, so this surface never reshapes domain data. GET is fail-closed: an
unpublished domain returns 404 rather than a fabricated empty report. All
routes require bearer auth (``bearer_auth_dependency`` is applied at include
time in ``app.py``); PUT additionally records the authenticated publisher in
``updated_by``.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from korenet_infrastructure.middleware.auth_middleware import bearer_auth_dependency

logger = logging.getLogger(__name__)

intel_snapshot_router = APIRouter(prefix="/api/v1", tags=["Intelligence Snapshots"])

# Flat ``GET /api/v1/<domain>/snapshot`` collections consumed by the
# omega*-intelligence upstream clients (see services/**/upstream.py).
_SNAPSHOT_DOMAINS = (
    "access",
    "aml",
    "apicontract",
    "capacity",
    "carbon",
    "churn",
    "configdrift",
    "corridor",
    "counterparty",
    "cx",
    "dataquality",
    "delivery",
    "finops",
    "fraud",
    "kyc",
    "liquidity",
    "network",
    "recon",
    "releasetrain",
    "residency",
    "resilience",
    "sanc",
    "secrets",
    "settlement",
    "slo",
    "supplychain",
    "surveillance",
    "treasuryefficiency",
    "vendor",
)

# Nested snapshot paths (store key keeps the full prefix).
_NESTED_SNAPSHOT_PATHS = (
    "fleet/cognition",
    "fleet/observability",
    "korenet/compliance",
    "platform/health",
)

# Non-snapshot collections (store key = path prefix).
_COLLECTION_PATHS = (
    "dr-readiness/inventory",
    "incident-pattern/history",
    "lineage/inventory",
    "obs-coverage/inventory",
    "fleet/signals/recent",
)

# Every registered collection key; used by the index endpoint and to bound
# which domains a producer may publish to.
_ALL_COLLECTIONS = frozenset(
    [*_SNAPSHOT_DOMAINS, *_NESTED_SNAPSHOT_PATHS]
    + [p.rsplit("/", 1)[0] for p in _COLLECTION_PATHS]
)


def _snapshot_db():
    from korenet_infrastructure.persistence import get_database

    return get_database(module="persistence")


def _correlation_id(request: Request) -> str:
    return (
        request.headers.get("x-correlation-id")
        or request.headers.get("X-Correlation-Id")
        or str(uuid.uuid4())
    )


def _serve(domain: str, request: Request) -> Dict[str, Any]:
    correlation_id = _correlation_id(request)
    try:
        record = _snapshot_db().get_domain_snapshot(domain)
    except Exception as exc:
        logger.error(
            "domain snapshot read failed: domain=%s correlation=%s err=%s",
            domain,
            correlation_id,
            exc,
        )
        raise HTTPException(
            status_code=503,
            detail={
                "code": "SNAPSHOT_STORE_UNAVAILABLE",
                "domain": domain,
                "correlationId": correlation_id,
            },
        )
    if record is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "SNAPSHOT_NOT_PUBLISHED",
                "domain": domain,
                "correlationId": correlation_id,
            },
        )
    payload = record.get("payload")
    if not isinstance(payload, dict):
        logger.error(
            "domain snapshot malformed: domain=%s correlation=%s",
            domain,
            correlation_id,
        )
        raise HTTPException(
            status_code=503,
            detail={
                "code": "SNAPSHOT_MALFORMED",
                "domain": domain,
                "correlationId": correlation_id,
            },
        )
    captured_at = record.get("captured_at") or payload.get("capturedAt")
    return {**payload, "capturedAt": captured_at, "correlationId": correlation_id}


async def _publish(
    domain: str,
    request: Request,
    auth: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    correlation_id = _correlation_id(request)
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "SNAPSHOT_BODY_INVALID",
                "domain": domain,
                "correlationId": correlation_id,
            },
        )
    if not isinstance(body, dict) or not body:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "SNAPSHOT_BODY_INVALID",
                "domain": domain,
                "correlationId": correlation_id,
            },
        )
    updated_by = str((auth or {}).get("user_id", ""))
    try:
        _snapshot_db().save_domain_snapshot(domain, body, updated_by=updated_by)
    except Exception as exc:
        logger.error(
            "domain snapshot publish failed: domain=%s correlation=%s err=%s",
            domain,
            correlation_id,
            exc,
        )
        raise HTTPException(
            status_code=503,
            detail={
                "code": "SNAPSHOT_STORE_UNAVAILABLE",
                "domain": domain,
                "correlationId": correlation_id,
            },
        )
    return {
        "domain": domain,
        "published": True,
        "updatedBy": updated_by,
        "correlationId": correlation_id,
    }


def _register(path: str) -> None:
    """Register GET (read) + PUT (publish) for one collection path.

    ``path`` is a multi-segment route like ``"sanc/snapshot"`` or
    ``"dr-readiness/inventory"``; the store key is the path minus its final
    segment (``sanc``, ``dr-readiness``).
    """
    key = path.rsplit("/", 1)[0]

    async def _get(request: Request) -> Dict[str, Any]:
        return _serve(key, request)

    async def _put(
        request: Request,
        auth: Optional[Dict[str, Any]] = Depends(bearer_auth_dependency),
    ) -> Dict[str, Any]:
        return await _publish(key, request, auth)

    safe = key.replace("/", "_")
    intel_snapshot_router.add_api_route(
        f"/{path}", _get, methods=["GET"], name=f"intel_snapshot_get_{safe}"
    )
    intel_snapshot_router.add_api_route(
        f"/{path}", _put, methods=["PUT"], name=f"intel_snapshot_put_{safe}"
    )


for _d in _SNAPSHOT_DOMAINS:
    _register(f"{_d}/snapshot")
for _p in _NESTED_SNAPSHOT_PATHS:
    _register(f"{_p}/snapshot")
for _c in _COLLECTION_PATHS:
    _register(_c)


@intel_snapshot_router.get("/intel/snapshots")
async def list_snapshots(request: Request) -> Dict[str, Any]:
    """Index of published domain snapshots (read-only)."""
    correlation_id = _correlation_id(request)
    try:
        published = _snapshot_db().list_domain_snapshots()
    except Exception as exc:
        logger.error(
            "domain snapshot index failed: correlation=%s err=%s",
            correlation_id,
            exc,
        )
        raise HTTPException(
            status_code=503,
            detail={
                "code": "SNAPSHOT_STORE_UNAVAILABLE",
                "correlationId": correlation_id,
            },
        )
    return {
        "correlationId": correlation_id,
        "registered": sorted(_ALL_COLLECTIONS),
        "published": published,
    }
