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
        from korenet_infrastructure.api.autonomous_operator_router import (
            autonomous_operator_router,
        )

        app.include_router(autonomous_operator_router)
        logger.info("Autonomous Operator governed endpoints loaded")
    except Exception as exc:
        logger.error("FAIL-GATE: Autonomous Operator unavailable: %s", exc)
        raise

    try:
        from life_ladder_endpoints import router as life_ladder_router

        app.include_router(life_ladder_router)
        logger.info("LIFE ladder probe endpoints loaded")
    except Exception as exc:
        logger.warning("Could not load LIFE ladder endpoints: %s", exc)

    # Must precede the sovereign live proxy: it registers a catch-all that
    # would otherwise shadow these routes and forward them upstream.
    try:
        bank_root_raci_router = _import_router("bank_root_raci_endpoints")
        app.include_router(bank_root_raci_router)
        logger.info("Bank Root RACI governance endpoints loaded")
    except Exception as exc:
        logger.error("FAIL-GATE: Bank Root RACI endpoints unavailable: %s", exc)
        raise

    try:
        citidirect_router = _import_router("citidirect_uetr_endpoints")
        app.include_router(citidirect_router)
        logger.info("Citidirect UETR endpoints loaded")
    except Exception as exc:
        logger.error("FAIL-GATE: Citidirect UETR endpoints unavailable: %s", exc)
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

    try:
        bank_dashboard_router = _import_router("bank_dashboard_endpoints")
        app.include_router(bank_dashboard_router)
        logger.info("Bank Dashboard endpoints loaded")
    except Exception as exc:
        logger.error("FAIL-GATE: Bank Dashboard endpoints unavailable: %s", exc)
        raise

    logger.info("Legacy stub routers permanently disabled (production-only mode)")
