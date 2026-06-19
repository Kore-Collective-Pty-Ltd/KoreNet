"""
GBCC & Sentinel endpoints - live proxy to KoreNet.API (production implementation).

Stub in-memory responses removed. All traffic forwards to the deployed
KoreNet.API GBCC/Sentinel/KORS controllers.
"""
from __future__ import annotations

from gbcc_sentinel_live_proxy import router

__all__ = ["router"]
