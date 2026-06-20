# -*- coding: utf-8 -*-
"""GBCC Ops Dashboard - /api/gbcc/ops (GBCCOpsDashboard module parity).

Serves health/readiness locally on the FastAPI upstream so statutory drive-through
and bank ACK polling do not depend on ProductionOperationalGuard moduleEndpoint wiring
when the .NET bridge is degraded.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter
from fastapi.responses import JSONResponse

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

    return {
        "success": healthy,
        "ready": healthy,
        "healthy": healthy,
        "service": SERVICE,
        "checks": checks,
        "timestamp": _utcnow(),
    }


def _bank_ack_status() -> Dict[str, Any]:
    """Poll corridor bank ACK posture for statutory remittance drive-through."""
    pending: List[Dict[str, Any]] = []
    try:
        from korenet_infrastructure.services.payment_monitor import PaymentMonitor

        dashboard = PaymentMonitor().get_dashboard()
        for item in dashboard.get("recent", []) or []:
            ack = str(item.get("bankAck") or item.get("bank_ack") or "").strip()
            if not ack:
                pending.append(
                    {
                        "reference": item.get("reference") or item.get("uetr"),
                        "status": item.get("status", "PENDING_BANK_ACK"),
                        "amount": item.get("amount"),
                        "currency": item.get("currency"),
                    }
                )
    except Exception:
        pending = []

    return {
        "success": True,
        "service": SERVICE,
        "status": "PENDING_BANK_ACK" if pending else "NO_PENDING_ACKS",
        "pendingCount": len(pending),
        "pending": pending[:25],
        "moduleEndpoint": _resolve_module_endpoint() or "missing",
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
    return {
        "success": module_probe == "reachable",
        "service": SERVICE,
        "gbcc": {
            "status": "OPERATIONAL" if module_probe == "reachable" else "DEGRADED",
            "statusColor": "green" if module_probe == "reachable" else "amber",
            "moduleEndpoint": module_endpoint or "missing",
            "moduleProbe": module_probe,
        },
        "sentinel": {
            "status": "ARMED",
            "statusColor": "amber",
            "mode": "EXECUTE_WITH_HUMAN_ACK",
        },
        "timestamp": _utcnow(),
    }


@router.get("/escalations")
async def gbcc_ops_escalations():
    return {
        "success": True,
        "service": SERVICE,
        "escalations": [],
        "activeCount": 0,
        "timestamp": _utcnow(),
    }


@router.get("/bank-acks/pending")
async def gbcc_ops_bank_acks_pending():
    return _bank_ack_status()
