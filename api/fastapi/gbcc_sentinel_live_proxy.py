"""Live GBCC/Sentinel/KORS proxy - forwards to KoreNet.API (no in-memory stubs)."""
from __future__ import annotations

from fastapi import APIRouter, Request

try:
    from .korenet_api_proxy import proxy_to_korenet_api
except ImportError:
    try:
        from korenet_api_proxy import proxy_to_korenet_api
    except ImportError:
        from korenet_external_fastapi.korenet_api_proxy import proxy_to_korenet_api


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

    return router


router = APIRouter()
router.include_router(_proxy_router("/api/gbcc"), prefix="/api/gbcc")
router.include_router(_proxy_router("/api/gbcc/authority"), prefix="/api/gbcc/authority")
router.include_router(_proxy_router("/api/gbcc/ops"), prefix="/api/gbcc/ops")
router.include_router(_proxy_router("/api/v1/gbcc"), prefix="/api/v1/gbcc")
router.include_router(_proxy_router("/api/sentinel"), prefix="/api/sentinel")
router.include_router(_proxy_router("/api/v1/sentinel"), prefix="/api/v1/sentinel")
router.include_router(_proxy_router("/sentinel"), prefix="/sentinel")
router.include_router(_proxy_router("/gbcc"), prefix="/gbcc")
router.include_router(_proxy_router("/api/v1/visibility"), prefix="/api/v1/visibility")
router.include_router(_proxy_router("/api/v1/client-apps"), prefix="/api/v1/client-apps")
router.include_router(_proxy_router("/api/v1/settlements"), prefix="/api/v1/settlements")
router.include_router(_proxy_router("/api/v1/kors"), prefix="/api/v1/kors")
router.include_router(_proxy_router("/api/kors"), prefix="/api/kors")
router.include_router(_proxy_router("/kors"), prefix="/kors")
router.include_router(_proxy_router("/api/v1/fleet"), prefix="/api/v1/fleet")
router.include_router(_proxy_router("/api/v1/institution-mesh"), prefix="/api/v1/institution-mesh")
router.include_router(_proxy_router("/api/v1/infinity-mesh"), prefix="/api/v1/infinity-mesh")
router.include_router(_proxy_router("/api/v1/infinity-vortex"), prefix="/api/v1/infinity-vortex")
router.include_router(_proxy_router("/api/v1/quantum-satellite-mesh"), prefix="/api/v1/quantum-satellite-mesh")
router.include_router(_proxy_router("/api/v1/sovereign-mesh"), prefix="/api/v1/sovereign-mesh")
router.include_router(_proxy_router("/api/GlobalMesh"), prefix="/api/GlobalMesh")
router.include_router(_proxy_router("/api/v1/signalr"), prefix="/api/v1/signalr")
router.include_router(_proxy_router("/api/v1/sovereign-wiring"), prefix="/api/v1/sovereign-wiring")
router.include_router(_proxy_router("/api/v1/sovereign-vaults"), prefix="/api/v1/sovereign-vaults")
router.include_router(_proxy_router("/api/v1/sovereign-topology"), prefix="/api/v1/sovereign-topology")
router.include_router(_proxy_router("/api/v1/sovereign-treasury-rails"), prefix="/api/v1/sovereign-treasury-rails")
router.include_router(_proxy_router("/api/v1/sovereign-ledger"), prefix="/api/v1/sovereign-ledger")
router.include_router(_proxy_router("/grpc"), prefix="/grpc")
router.include_router(_proxy_router("/governance"), prefix="/governance")
