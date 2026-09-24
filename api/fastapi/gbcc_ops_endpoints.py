# -*- coding: utf-8 -*-
"""GBCC Ops Dashboard - /api/gbcc/ops (GBCCOpsDashboard module parity).

Serves health/readiness locally on the FastAPI upstream so statutory drive-through
and bank ACK polling do not depend on ProductionOperationalGuard moduleEndpoint wiring
when the .NET bridge is degraded.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from korenet_infrastructure.services.gbcc_ops_service import (
    aggregate_active_escalations,
    aggregate_pending_bank_acks,
    load_sentinel_posture,
)

VERSION = "7.7.7"
SERVICE = "GBCCOpsDashboard"


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_env(*keys: str) -> Optional[str]:
    for key in keys:
        value = os.environ.get(key, "").strip()
        if value:
            return value
    return None


def _resolve_module_endpoint() -> Optional[str]:
    return _resolve_env(
        "GBCCOPSDASHBOARD_ENDPOINT",
        "GBCC_OPS_DASHBOARD_ENDPOINT",
        "GBCC_ENDPOINT",
        "GlobalBankLedgerSync__GbccEndpoint",
        "GlobalRestrictionRevocation__GbccEndpoint",
    )


def _track(checks: Dict[str, str], key: str, value: Optional[str]) -> None:
    checks[key] = "configured" if value else "missing"


def _build_core_checks() -> Dict[str, str]:
    checks: Dict[str, str] = {
        "environment": os.environ.get("ASPNETCORE_ENVIRONMENT")
        or os.environ.get("ENVIRONMENT")
        or "unknown",
        "productionMode": os.environ.get("PRODUCTION_MODE") or "unset",
    }
    _track(checks, "fabricGrpcUrl", _resolve_env("FABRIC_GRPC_URL"))
    _track(
        checks,
        "koreChainEndpoint",
        _resolve_env("KORECHAIN_ENDPOINT", "KoreChain__Endpoint"),
    )
    _track(
        checks,
        "serviceBus",
        _resolve_env("SERVICEBUS_CONNECTION_STRING", "ConnectionStrings__ServiceBus"),
    )
    _track(
        checks,
        "redis",
        _resolve_env("REDIS_CONNECTION_STRING", "ConnectionStrings__Redis"),
    )
    _track(checks, "moduleEndpoint", _resolve_module_endpoint())
    return checks


def _probe_module_health(base_url: str, timeout: float = 6.0) -> str:
    url = f"{base_url.rstrip('/')}/health"
    try:
        req = Request(url, method="GET", headers={"Accept": "application/json"})
        with urlopen(req, timeout=timeout) as resp:
            return "reachable" if 200 <= resp.status < 300 else f"http_{resp.status}"
    except HTTPError as exc:
        return f"http_{exc.code}"
    except URLError as exc:
        return f"unreachable:{exc.reason}"
    except Exception as exc:
        return f"unreachable:{exc}"


def _health_payload(*, readiness: bool = False) -> Dict[str, Any]:
    checks = _build_core_checks()
    module_endpoint = _resolve_module_endpoint()

    if readiness and module_endpoint:
        checks["moduleEndpoint"] = _probe_module_health(module_endpoint)

    if readiness:
        module_state = checks.get("moduleEndpoint", "")
        healthy = module_endpoint is not None and not module_state.startswith(
            ("http_", "unreachable:", "missing")
        )
    else:
        healthy = module_endpoint is not None

    bank_acks = aggregate_pending_bank_acks()
    checks["bankAckStatus"] = bank_acks.get("status", "unknown")

    return {
        "success": healthy,
        "ready": healthy,
        "healthy": healthy,
        "service": SERVICE,
        "checks": checks,
        "timestamp": _utcnow(),
    }


router = APIRouter(prefix="/api/gbcc/ops", tags=["GBCC Ops Dashboard"])


@router.get("/health")
async def gbcc_ops_health():
    payload = _health_payload(readiness=False)
    status = 200 if payload["healthy"] else 503
    return JSONResponse(status_code=status, content=payload)


@router.get("/readiness")
async def gbcc_ops_readiness():
    payload = _health_payload(readiness=True)
    status = 200 if payload["ready"] else 503
    return JSONResponse(status_code=status, content=payload)


@router.get("/metrics")
async def gbcc_ops_metrics():
    return {
        "service": SERVICE,
        "version": VERSION,
        "uptime": 0,
        "requests": 0,
        "errors": 0,
        "timestamp": _utcnow(),
    }


@router.get("/status")
async def gbcc_ops_status():
    module_endpoint = _resolve_module_endpoint()
    module_probe = (
        _probe_module_health(module_endpoint) if module_endpoint else "missing"
    )
    sentinel = load_sentinel_posture()
    bank_acks = aggregate_pending_bank_acks()
    return {
        "success": module_probe == "reachable",
        "service": SERVICE,
        "gbcc": {
            "status": "OPERATIONAL" if module_probe == "reachable" else "DEGRADED",
            "statusColor": "green" if module_probe == "reachable" else "amber",
            "moduleEndpoint": module_endpoint or "missing",
            "moduleProbe": module_probe,
        },
        "sentinel": sentinel,
        "bankAcks": {
            "status": bank_acks.get("status"),
            "pendingCount": bank_acks.get("pendingCount", 0),
        },
        "timestamp": _utcnow(),
    }


@router.get("/escalations")
async def gbcc_ops_escalations():
    return aggregate_active_escalations()


@router.get("/bank-acks/pending")
async def gbcc_ops_bank_acks_pending():
    return aggregate_pending_bank_acks()
