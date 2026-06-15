"""Proxy legacy dashboard API prefixes to live KoreNet.API (fail-closed upstream)."""
from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Request

from korenet_infrastructure.api.korenet_upstream_proxy import proxy_to_korenet_api

DASHBOARD_PREFIXES: tuple[str, ...] = (
    "/api/ops-dashboard",
    "/api/vault-dashboard",
    "/api/swift-dashboard",
    "/api/settlements-dashboard",
    "/api/ledger-dashboard",
    "/api/compliance-dashboard",
    "/api/governance-dashboard",
    "/api/command-dashboard",
    "/api/exchange-dashboard",
    "/api/bank-dashboard",
    "/api/dex",
    "/api/sentinel-dashboard",
    "/api/auth-dashboard",
    "/api/globalmesh-dashboard",
    "/api/umbrella-dashboard",
    "/api/benjii-dashboard",
    "/api/africa-dashboard",
    "/api/lick-dashboard",
    "/api/treasury-dashboard",
    "/api/gbcc-dashboard",
    "/api/kip-dashboard",
    "/api/forex",
    "/api/bonds",
    "/api/blockchain-monitor",
    "/api/atomic-settlement",
)


def _proxy_router(prefix: str) -> APIRouter:
    router = APIRouter()

    @router.api_route(
        "/{path:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    )
    async def _proxy(path: str, request: Request) -> Any:
        sub = path.strip("/")
        full_path = f"{prefix}/{sub}" if sub else prefix
        body = None
        if request.method in ("POST", "PUT", "PATCH"):
            try:
                body = await request.json()
            except Exception:
                body = None
        return await proxy_to_korenet_api(request.method, full_path, request, json_body=body)

    @router.api_route(
        "",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    )
    async def _proxy_root(request: Request) -> Any:
        body = None
        if request.method in ("POST", "PUT", "PATCH"):
            try:
                body = await request.json()
            except Exception:
                body = None
        return await proxy_to_korenet_api(request.method, prefix, request, json_body=body)

    return router


dashboard_upstream_router = APIRouter()
for dashboard_prefix in DASHBOARD_PREFIXES:
    dashboard_upstream_router.include_router(
        _proxy_router(dashboard_prefix),
        prefix=dashboard_prefix,
    )


def dashboard_upstream_enabled() -> bool:
    return os.getenv("KORENET_ENABLE_DASHBOARD_UPSTREAM_PROXY", "1").lower() in {
        "1",
        "true",
        "yes",
    }
