"""Register FastAPI routers: live sovereign proxy and unified external routers only."""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def register_routers(app) -> None:
    """Mount live sovereign proxies. Legacy stub routers are not loaded."""
    try:
        from sovereign_stack_live_proxy import router as sovereign_live_router

        app.include_router(sovereign_live_router)
        logger.info("Sovereign stack live proxy (KoreNet.API upstream) loaded")
    except Exception as exc:
        logger.error("FAIL-GATE: sovereign stack live proxy unavailable: %s", exc)
        raise

    try:
        from gbcc_sentinel_endpoints import router as gbcc_sentinel_router

        app.include_router(gbcc_sentinel_router)
        logger.info("GBCC/Sentinel/institution-mesh live proxy loaded")
    except Exception as exc:
        logger.error("FAIL-GATE: GBCC/Sentinel live proxy unavailable: %s", exc)
        raise

    try:
        from control_plane_endpoints import router as control_plane_router

        app.include_router(control_plane_router)
        logger.info("Sovereign Control Plane Orchestrator loaded")
    except Exception as exc:
        logger.error("FAIL-GATE: Control Plane Orchestrator unavailable: %s", exc)
        raise

    logger.info("Legacy stub routers permanently disabled (production-only mode)")
