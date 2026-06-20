"""Register FastAPI routers: local implementations first, then live sovereign proxies."""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def _import_router(module_name: str, attr: str = "router"):
    try:
        module = __import__(module_name, fromlist=[attr])
        return getattr(module, attr)
    except ImportError:
        module = __import__(
            f"korenet_external_fastapi.{module_name}",
            fromlist=[attr],
        )
        return getattr(module, attr)


def register_routers(app) -> None:
    """Mount local routers before sovereign catch-all proxies."""
    try:
        citidirect_router = _import_router("citidirect_uetr_endpoints")
        app.include_router(citidirect_router)
        logger.info("Citidirect UETR registry loaded at /api/v1/citidirect/uetr")
    except Exception as exc:
        logger.error("FAIL-GATE: Citidirect UETR registry unavailable: %s", exc)
        raise

    try:
        sovereign_live_router = _import_router("sovereign_stack_live_proxy")
        app.include_router(sovereign_live_router)
        logger.info("Sovereign stack live proxy (KoreNet.API upstream) loaded")
    except Exception as exc:
        logger.error("FAIL-GATE: sovereign stack live proxy unavailable: %s", exc)
        raise

    try:
        gbcc_sentinel_router = _import_router("gbcc_sentinel_endpoints")
        app.include_router(gbcc_sentinel_router)
        logger.info("GBCC/Sentinel/institution-mesh live proxy loaded")
    except Exception as exc:
        logger.error("FAIL-GATE: GBCC/Sentinel live proxy unavailable: %s", exc)
        raise

    try:
        control_plane_router = _import_router("control_plane_endpoints")
        app.include_router(control_plane_router)
        logger.info("Sovereign Control Plane Orchestrator loaded")
    except Exception as exc:
        logger.error("FAIL-GATE: Control Plane Orchestrator unavailable: %s", exc)
        raise

    logger.info("Legacy stub routers permanently disabled (production-only mode)")
