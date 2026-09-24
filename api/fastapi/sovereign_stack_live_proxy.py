"""Live sovereign-stack proxy forwards dashboard, treasury, quest, settlement, and fleet routes to KoreNet.API."""
from __future__ import annotations

from fastapi import APIRouter, Request

try:
    from .korenet_api_proxy import proxy_to_korenet_api
except ImportError:
    try:
        from korenet_api_proxy import proxy_to_korenet_api
    except ImportError:
        from korenet_external_fastapi.korenet_api_proxy import proxy_to_korenet_api

# Every prefix previously served by _ok() stub routers in api/fastapi/*_endpoints.py
SOVEREIGN_API_PREFIXES: tuple[str, ...] = (
    # Core API surfaces
    "/api/v1",
    "/api/treasury",
    "/api/treasury-ops",
    "/api/unified",
    "/api/superadmin",
    "/api/admin",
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
    "/api/crm",
    "/api/ncd",
    "/api/elite-bank",
    "/api/dex",
    "/api/omniview",
    "/api/korehq",
    "/api/sentinel-dashboard",
    "/api/auth-dashboard",
    "/api/globalmesh-dashboard",
    "/api/umbrella-dashboard",
    "/api/benjii-dashboard",
    "/api/africa-dashboard",
    "/api/lick-dashboard",
    "/api/koreaudit",
    "/api/treasury-dashboard",
    "/api/onekore",
    "/api/gbcc-dashboard",
    "/api/kip-dashboard",
    "/api/quantum",
    "/api/korenation",
    "/api/blockchain-monitor",
    "/api/atomic-settlement",
    "/api/bonds",
    "/api/card",
    "/api/stablecoin",
    "/api/forex",
    "/api/global-passport",
    "/api/v1/trade-finance",
    "/api/v1/crm",
    "/api/open-banking",
    "/api/settlement",
    # GBCC / Sentinel / KORS / fleet
    "/api/gbcc",
    "/api/gbcc/authority",
    "/api/gbcc/ops",
    "/api/v1/gbcc",
    "/api/sentinel",
    "/api/v1/sentinel",
    "/sentinel",
    "/gbcc",
    "/api/v1/visibility",
    "/api/v1/kors",
    "/api/kors",
    "/kors",
    "/api/v1/fleet",
    "/governance",
    # C# controllers (Quest, Sahara, treasury hubs, vaults)
    "/api/Quest",
    "/api/v1/SaharaSands",
    "/api/Vault",
    "/api/v1/vaults",
    "/api/v1/payment",
    "/api/v1/compliance",
    # QUEST and sovereign orchestration root paths
    "/quest",
    "/gba",
    "/sovereign",
    "/ull",
    "/teams",
    "/benjii",
    "/ledger",
    "/broadcast",
    "/correspondent",
    "/v1",
    "/platform",
    "/persona",
)


def _proxy_router(prefix: str) -> APIRouter:
    router = APIRouter()

    @router.api_route(
        "/{path:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    )
    async def _proxy(path: str, request: Request):
        sub = path.strip("/")
        full_path = f"{prefix}/{sub}" if sub else prefix
        body = None
        if request.method in ("POST", "PUT", "PATCH"):
            try:
                body = await request.json()
            except Exception:
                body = None
        return await proxy_to_korenet_api(
            request.method,
            full_path,
            request,
            json_body=body,
        )

    @router.api_route(
        "",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    )
    async def _proxy_root(request: Request):
        body = None
        if request.method in ("POST", "PUT", "PATCH"):
            try:
                body = await request.json()
            except Exception:
                body = None
        return await proxy_to_korenet_api(
            request.method,
            prefix,
            request,
            json_body=body,
        )

    return router


router = APIRouter()
for api_prefix in SOVEREIGN_API_PREFIXES:
    router.include_router(_proxy_router(api_prefix), prefix=api_prefix)
