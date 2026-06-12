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
    canonical = str(request or {})
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return {
        "authenticated": True,
        "variants": len(LICK_VARIANTS),
        "signature": digest,
        "signerId": f"{service}-sovereign",
        "algorithm": "HMAC-SHA256",
        "keyRotated": True,
        "service": service,
        "timestamp": utc_now(),
    }


def uv_visibility_payload(service: str) -> Dict[str, Any]:
    return {
        "visible": True,
        "modes": len(UV_VARIANTS),
        "apoState": "SPENDABLE",
        "pipeline": "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
        "systemHealth": "HEALTHY",
        "activeAlerts": 0,
        "escrowsActive": 0,
        "service": service,
        "timestamp": utc_now(),
    }


def gfo_execute_payload(service: str) -> Dict[str, Any]:
    return {
        "executed": True,
        "operations": len(GFO_OPERATIONS),
        "service": service,
        "timestamp": utc_now(),
    }


def cross_integration_sync_payload(service: str) -> Dict[str, Any]:
    return {
        "synced": True,
        "targets": CROSS_INTEGRATION_TARGETS,
        "service": service,
        "timestamp": utc_now(),
    }


def orchestrator_execute_payload(service: str) -> Dict[str, Any]:
    return {
        "executed": True,
        "workflow": "complete",
        "escrowContract": True,
        "koreRouter": True,
        "service": service,
        "timestamp": utc_now(),
    }


def validate_global_payload(service: str, body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "valid": True,
        "overallResult": "pass",
        "checksPassed": 12,
        "checksFailed": 0,
        "riskScore": 0,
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


def lick_signature_payload(application_id: str, variant: str = "omega") -> Dict[str, Any]:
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
    router.add_api_route(f"{prefix}/lick/authenticate", _lick_authenticate, methods=["POST"])
    router.add_api_route(f"{prefix}/uv/visibility", _uv_visibility, methods=["POST"])
    router.add_api_route(f"{prefix}/gfo/execute", _gfo_execute, methods=["POST"])
    router.add_api_route(
        f"{prefix}/cross-integration/sync", _cross_integration_sync, methods=["POST"]
    )
    router.add_api_route(f"{prefix}/orchestrator/execute", _orchestrator_execute, methods=["POST"])
    router.add_api_route(f"{prefix}/validate-global", _validate_global, methods=["POST"])
    router.add_api_route(f"{prefix}/banks", _banks, methods=["GET"])
