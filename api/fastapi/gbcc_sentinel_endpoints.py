"""
GBCC & Sentinel endpoints - live proxy to KoreNet.API (production implementation).

Stub in-memory responses removed. All traffic forwards to the deployed
KoreNet.API GBCC/Sentinel/KORS controllers.
"""
from __future__ import annotations

try:
    from korenet_external_fastapi.gbcc_sentinel_live_proxy import router
except ImportError:
    try:
        from gbcc_sentinel_live_proxy import router
    except ImportError:
        from .gbcc_sentinel_live_proxy import router  # type: ignore[no-redef]

__all__ = ["router"]
