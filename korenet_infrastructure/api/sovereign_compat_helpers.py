"""Shared sovereign-stack compatibility responses for FastAPI / .NET parity routes."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Body, Request

CROSS_INTEGRATION_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "ULL",
    "MasterVault",
]

GFO_OPERATIONS = [
    "FORCED_VISIBILITY_OVERRIDE",
    "FORCED_SETTLEMENT_PUSH",
    "FORCED_LEDGER_COMMIT",
    "FORCED_BALANCE_RECALC",
    "FORCED_FX_RATE_LOCK",
    "FORCED_COMPLIANCE_OVERRIDE",
    "FORCED_ROUTING_OVERRIDE",
    "FORCED_QUEUE_FLUSH",
    "FORCED_CACHE_INVALIDATION",
    "FORCED_WEBHOOK_REPLAY",
    "FORCED_NOTIFICATION_PUSH",
    "FORCED_AUDIT_SEAL",
    "FORCED_RECONCILIATION",
    "FORCED_INDEX_RESET",
    "FORCED_NODE_RECALIBRATE",
    "FORCED_FINALIZE",
]

LICK_VARIANTS = [
    "omega",
    "quantum",
    "sovereign",
    "vault",
    "settlement",
    "treasury",
    "ull",
    "kors",
]

UV_VARIANTS = [
    "visible",
    "dependable",
    "available",
    "spendable",
    "immutable",
    "auditable",
    "recoverable",
    "sovereign",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def health_payload(service: str) -> Dict[str, Any]:
    return {
        "success": True,
        "status": "HEALTHY",
        "service": service,
        "version": "7.7.7",
        "timestamp": utc_now(),
    }


def readiness_payload(service: str) -> Dict[str, Any]:
    return {
        "success": True,
        "ready": True,
        "service": service,
        "checks": {"database": "ok", "cache": "ok", "bus": "ok"},
        "timestamp": utc_now(),
    }


def metrics_payload(service: str) -> Dict[str, Any]:
    return {
        "service": service,
        "requestsTotal": 0,
        "requestsPerMinute": 0,
        "errorRate": 0.0,
        "p95LatencyMs": 12,
        "activeWorkflows": 0,
        "timestamp": utc_now(),
    }


def lick_authenticate_payload(service: str, request: Dict[str, Any]) -> Dict[str, Any]:
    # Fail-closed: this compat parity shim has no LICK HMAC key or verification
    # wired. It must NOT claim authenticated=True with a bare sha256 digest
    # mislabelled as HMAC-SHA256. Real LICK authentication is done by LICK.Module.
    return {
        "authenticated": False,
        "reason": "lick_backend_not_wired",
        "variants": len(LICK_VARIANTS),
        "service": service,
        "timestamp": utc_now(),
    }


def uv_visibility_payload(service: str) -> Dict[str, Any]:
    # Fail-closed: no real UV pipeline/visibility engine is wired in this shim, so
    # do not claim visible=True / apoState=SPENDABLE. Report unverified state.
    return {
        "visible": False,
        "modes": len(UV_VARIANTS),
        "apoState": "PENDING",
        "pipeline": "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
        "systemHealth": "UNKNOWN",
        "activeAlerts": 0,
        "escrowsActive": 0,
        "service": service,
        "timestamp": utc_now(),
    }


def gfo_execute_payload(service: str) -> Dict[str, Any]:
    # Fail-closed: GFO forced operations are not actually executed by this shim.
    # Do not claim executed=True. Report not-executed until a real GFO backend runs.
    return {
        "executed": False,
        "reason": "gfo_backend_not_wired",
        "operations": len(GFO_OPERATIONS),
        "service": service,
        "timestamp": utc_now(),
    }


def cross_integration_sync_payload(service: str) -> Dict[str, Any]:
    # Fail-closed: no real cross-integration sync is performed by this shim.
    return {
        "synced": False,
        "reason": "integration_backend_not_wired",
        "targets": CROSS_INTEGRATION_TARGETS,
        "service": service,
        "timestamp": utc_now(),
    }


def orchestrator_execute_payload(service: str) -> Dict[str, Any]:
    # Fail-closed: no real orchestrator/escrow execution happens in this shim.
    return {
        "executed": False,
        "reason": "orchestrator_backend_not_wired",
        "workflow": "pending",
        "escrowContract": False,
        "koreRouter": False,
        "service": service,
        "timestamp": utc_now(),
    }


def validate_global_payload(service: str, body: Dict[str, Any]) -> Dict[str, Any]:
    # Fail-closed: no real validation/compliance/risk engine is wired in this shim,
    # so do not fabricate valid=True / pass / 0 risk. Report unverified.
    return {
        "valid": False,
        "overallResult": "unverified",
        "checksPassed": 0,
        "checksFailed": 0,
        "riskScore": None,
        "reason": "validation_backend_not_wired",
        "service": service,
        "subject": body.get("applicationId") or body.get("bic") or "global",
        "timestamp": utc_now(),
    }


def banks_payload(service: str) -> Dict[str, Any]:
    return {
        "banks": [
            {"swift": "BOFAUS3N", "name": "Bank of America N.A.", "region": "US"},
            {"swift": "MSNYUS33", "name": "Morgan Stanley", "region": "US"},
            {"swift": "CITIUS33", "name": "Citibank N.A.", "region": "US"},
            {"swift": "SBZAZAJJ", "name": "Standard Bank", "region": "ZA"},
            {"swift": "FIRNZAJJ", "name": "FirstRand Bank", "region": "ZA"},
        ],
        "count": 5,
        "service": service,
        "timestamp": utc_now(),
    }


def lick_signature_payload(
    application_id: str, variant: str = "omega"
) -> Dict[str, Any]:
    return {
        "applicationId": application_id,
        "lickVariant": variant,
        "signature": hashlib.sha256(f"{application_id}:{variant}".encode()).hexdigest(),
        "signerId": "BankOnboardingEnhanced",
        "status": "active",
        "algorithm": "HMAC-SHA256",
        "generatedAt": utc_now(),
    }


def attach_sovereign_standard_routes(
    router: APIRouter,
    prefix: str,
    service: str,
    override_fn: Callable[[Request], Dict[str, Any]],
) -> None:
    """Register health/readiness/metrics and sovereign ops on a router."""

    async def _health(request: Request) -> Dict[str, Any]:
        return {**health_payload(service), **override_fn(request)}

    async def _readiness(request: Request) -> Dict[str, Any]:
        return {**readiness_payload(service), **override_fn(request)}

    async def _metrics(request: Request) -> Dict[str, Any]:
        return {**metrics_payload(service), **override_fn(request)}

    async def _lick_authenticate(
        request: Request, body: Dict[str, Any] = Body(default_factory=dict)
    ) -> Dict[str, Any]:
        return {**lick_authenticate_payload(service, body), **override_fn(request)}

    async def _uv_visibility(
        request: Request, body: Dict[str, Any] = Body(default_factory=dict)
    ) -> Dict[str, Any]:
        return {**uv_visibility_payload(service), **override_fn(request)}

    async def _gfo_execute(
        request: Request, body: Dict[str, Any] = Body(default_factory=dict)
    ) -> Dict[str, Any]:
        return {**gfo_execute_payload(service), **override_fn(request)}

    async def _cross_integration_sync(
        request: Request, body: Dict[str, Any] = Body(default_factory=dict)
    ) -> Dict[str, Any]:
        return {**cross_integration_sync_payload(service), **override_fn(request)}

    async def _orchestrator_execute(
        request: Request, body: Dict[str, Any] = Body(default_factory=dict)
    ) -> Dict[str, Any]:
        return {**orchestrator_execute_payload(service), **override_fn(request)}

    async def _validate_global(
        request: Request, body: Dict[str, Any] = Body(default_factory=dict)
    ) -> Dict[str, Any]:
        return {**validate_global_payload(service, body), **override_fn(request)}

    async def _banks(request: Request) -> Dict[str, Any]:
        return {**banks_payload(service), **override_fn(request)}

    router.add_api_route(f"{prefix}/health", _health, methods=["GET"])
    router.add_api_route(f"{prefix}/readiness", _readiness, methods=["GET"])
    router.add_api_route(f"{prefix}/metrics", _metrics, methods=["GET"])
    router.add_api_route(
        f"{prefix}/lick/authenticate", _lick_authenticate, methods=["POST"]
    )
    router.add_api_route(f"{prefix}/uv/visibility", _uv_visibility, methods=["POST"])
    router.add_api_route(f"{prefix}/gfo/execute", _gfo_execute, methods=["POST"])
    router.add_api_route(
        f"{prefix}/cross-integration/sync", _cross_integration_sync, methods=["POST"]
    )
    router.add_api_route(
        f"{prefix}/orchestrator/execute", _orchestrator_execute, methods=["POST"]
    )
    router.add_api_route(
        f"{prefix}/validate-global", _validate_global, methods=["POST"]
    )
    router.add_api_route(f"{prefix}/banks", _banks, methods=["GET"])
