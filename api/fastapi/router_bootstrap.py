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
        gbcc_ops_router = _import_router("gbcc_ops_endpoints")
        app.include_router(gbcc_ops_router)
        logger.info("GBCC Ops local probe endpoints loaded")
    except Exception as exc:
        logger.warning("Could not load GBCC Ops endpoints (degraded): %s", exc)

    try:
        gbcc_live_router = _import_router("gbcc_sentinel_live_proxy")
        app.include_router(gbcc_live_router)
        logger.info("GBCC/Sentinel/institution-mesh live proxy loaded")
    except Exception as exc:
        logger.warning("Could not load GBCC/Sentinel live proxy (degraded): %s", exc)

    try:
        gbcc_sentinel_router = _import_router("gbcc_sentinel_endpoints")
        app.include_router(gbcc_sentinel_router)
        logger.info("GBCC/Sentinel fail-closed stub umbrella loaded")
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

    # ------------------------------------------------------------------
    # Full integration: mount every orphaned *_endpoints router.
    # Deterministic order: the four named priority layers first, then the
    # remaining modules alphabetically. Every module exposes an umbrella
    # `router` APIRouter (multi-router modules wrap their sub-routers in it).
    # A single bad module degrades to a logged warning — it must not crash
    # the gateway; fail-closed modules already gate at request time.
    #
    # Mount order (first match wins):
    #   gbcc_ops_endpoints — local real probes/aggregations for /api/gbcc/ops
    #     (env checks, module probe, sentinel posture, escalation/bank-ack
    #     aggregates). Mounted FIRST so these stay up when the .NET bridge is
    #     degraded — that is their documented purpose.
    #   gbcc_sentinel_live_proxy — catch-all proxy of the whole GBCC/Sentinel/
    #     KORS/mesh surface to the real KoreNet.API upstream (SSRF-allowlisted,
    #     fail-closed on misconfig; errors publish to EventBus + Teams).
    #   gbcc_sentinel_endpoints — legacy canned surface, kept mounted last as
    #     defence-in-depth: every functional route is fail-closed (503) and is
    #     unreachable anyway behind the two real layers above.
    #
    # NOT mounted (duplicate surface — see module notes):
    #   rails_gateway_endpoints — mounted in main.py via
    #     register_rails_gateway(app, verify_token).
    #   trade_finance_endpoints — usance-LC surface is served by the
    #     KoreNet infrastructure API (korenet_infrastructure/api/app.py);
    #     the legacy gateway must not re-expose it (unauthenticated portal).
    # ------------------------------------------------------------------
    _PRIORITY_ENDPOINT_MODULES = [
        "onekore_endpoints",
        "omniview_endpoints",
        "globalpassport_endpoints",
        "godmode_endpoints",
    ]
    _ENDPOINT_MODULES = _PRIORITY_ENDPOINT_MODULES + [
        "admin_endpoints",
        "africa_dashboard_endpoints",
        "atomic_settlement_endpoints",
        "auth_dashboard_endpoints",
        "benjii_dashboard_endpoints",
        "blockchain_monitor_endpoints",
        "bonds_dashboard_endpoints",
        "bpm_endpoints",
        "card_portal_endpoints",
        "command_dashboard_endpoints",
        "compliance_dashboard_endpoints",
        "crm_endpoints",
        "crm_portal_endpoints",
        "dex_dashboard_endpoints",
        "elite_bank_endpoints",
        "escrow_endpoints",
        "exchange_dashboard_endpoints",
        "forex_dashboard_endpoints",
        "gbcc_dashboard_endpoints",
        "globalmesh_dashboard_endpoints",
        "governance_dashboard_endpoints",
        "kip_dashboard_endpoints",
        "kip_endpoints",
        "koreaudit_endpoints",
        "korehq_endpoints",
        "korenation_endpoints",
        "ledger_dashboard_endpoints",
        "lick_dashboard_endpoints",
        "ncd_portal_endpoints",
        "ops_dashboard_endpoints",
        "orchestration_endpoints",
        "pipeline_endpoints",
        "quantum_endpoints",
        "quest_sovereign_endpoints",
        "sentinel_dashboard_endpoints",
        "settlement_endpoints",
        "settlements_dashboard_endpoints",
        "stablecoin_endpoints",
        "superadmin_endpoints",
        "swift_dashboard_endpoints",
        "transaction_endpoints",
        "treasury_dashboard_endpoints",
        "treasury_hub_endpoints",
        "umbrella_dashboard_endpoints",
        "unified_endpoints",
        "vault_dashboard_endpoints",
        "visibility_endpoints",
    ]

    for module_name in _ENDPOINT_MODULES:
        try:
            endpoint_router = _import_router(module_name)
            app.include_router(endpoint_router)
            logger.info("%s endpoints loaded", module_name)
        except Exception as exc:
            logger.warning(
                "Could not load %s (degraded — continuing): %s",
                module_name,
                exc,
            )

    logger.info("Legacy stub routers permanently disabled (production-only mode)")
