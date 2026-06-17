"""Register FastAPI routers: live sovereign proxy by default, legacy stubs opt-in."""
from __future__ import annotations

import importlib
import logging
import os

logger = logging.getLogger(__name__)

LEGACY_STUB_MODULES: tuple[str, ...] = (
    "escrow_endpoints",
    "transaction_endpoints",
    "visibility_endpoints",
    "orchestration_endpoints",
    "settlement_endpoints",
    "kip_endpoints",
    "pipeline_endpoints",
    "trade_finance_endpoints",
    "quest_sovereign_endpoints",
    "ops_dashboard_endpoints",
    "treasury_hub_endpoints",
    "admin_endpoints",
    "superadmin_endpoints",
    "unified_endpoints",
    "settlements_dashboard_endpoints",
    "vault_dashboard_endpoints",
    "swift_dashboard_endpoints",
    "ledger_dashboard_endpoints",
    "compliance_dashboard_endpoints",
    "governance_dashboard_endpoints",
    "command_dashboard_endpoints",
    "exchange_dashboard_endpoints",
    "bank_dashboard_endpoints",
    "crm_portal_endpoints",
    "ncd_portal_endpoints",
    "elite_bank_endpoints",
    "dex_dashboard_endpoints",
    "omniview_endpoints",
    "korehq_endpoints",
    "sentinel_dashboard_endpoints",
    "auth_dashboard_endpoints",
    "globalmesh_dashboard_endpoints",
    "umbrella_dashboard_endpoints",
    "benjii_dashboard_endpoints",
    "africa_dashboard_endpoints",
    "lick_dashboard_endpoints",
    "koreaudit_endpoints",
    "treasury_dashboard_endpoints",
    "onekore_endpoints",
    "gbcc_dashboard_endpoints",
    "kip_dashboard_endpoints",
    "quantum_endpoints",
    "korenation_endpoints",
    "blockchain_monitor_endpoints",
    "atomic_settlement_endpoints",
    "bonds_dashboard_endpoints",
    "card_portal_endpoints",
    "stablecoin_endpoints",
    "forex_dashboard_endpoints",
    "globalpassport_endpoints",
)


def register_routers(app) -> None:
    """Mount live sovereign proxies; legacy _ok() stubs only when explicitly enabled."""
    try:
        from sovereign_stack_live_proxy import router as sovereign_live_router

        app.include_router(sovereign_live_router)
        logger.info("Sovereign stack live proxy (KoreNet.API upstream) loaded")
    except Exception as exc:
        logger.warning("Could not load sovereign stack live proxy: %s", exc)

    try:
        from control_plane_endpoints import router as control_plane_router

        app.include_router(control_plane_router)
        logger.info("Sovereign Control Plane Orchestrator loaded")
    except Exception as exc:
        logger.warning("Could not load Control Plane Orchestrator: %s", exc)

    try:
        from gbcc_sentinel_live_proxy import router as gbcc_sentinel_live_router

        app.include_router(gbcc_sentinel_live_router)
        logger.info("GBCC/Sentinel/institution-mesh live proxy loaded")
    except Exception as exc:
        logger.warning("Could not load GBCC/Sentinel live proxy: %s", exc)

    enable_stubs = os.getenv("KORENET_ENABLE_STUB_ENDPOINTS", "").lower() in (
        "1",
        "true",
        "yes",
    )
    if enable_stubs:
        logger.warning(
            "Loading legacy _ok() stub routers (KORENET_ENABLE_STUB_ENDPOINTS=true)"
        )
        for module_name in LEGACY_STUB_MODULES:
            try:
                module = importlib.import_module(module_name)
                app.include_router(module.router)
                logger.info("Legacy stub loaded: %s", module_name)
            except Exception as exc:
                logger.warning("Could not load %s: %s", module_name, exc)
    else:
        logger.info(
            "Legacy stub routers disabled; sovereign routes proxy to KoreNet.API"
        )
