"""
UETR Search endpoints for engines_router.
Compulsory SearchByUetr wired to EventBus, Graph API, Transaction Store.
"""

from typing import Any, Callable, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from korenet_infrastructure.uetr_search import (
    batch_search_by_uetr,
    get_ledger_sync_status,
    get_rail_sync_status,
    get_uetr_sync_status,
    get_uv_sync_status,
    persist_uetr_uv_bundle,
    search_by_kore_id,
    search_by_uetr,
    search_by_uetr_with_failover,
    search_by_uv,
    validate_topology_sync,
)
from korenet_infrastructure.koreid_search import (
    resolve_koreid_uetr_uv,
    search_kore_id as search_kore_id_discover,
    search_kore_id_prefix,
)

uetr_search_router = APIRouter(prefix="/api/v1/uetr", tags=["UETR Search"])

_require_auth: Optional[Callable[..., Any]] = None


def bind_uetr_auth_dependency(require_auth: Callable[..., Any]) -> None:
    """Called from app.py so sync/admin UETR routes stay authenticated."""
    global _require_auth
    _require_auth = require_auth


def _auth_deps() -> list:
    return [Depends(_require_auth)] if _require_auth is not None else []


@uetr_search_router.get("/search/{uetr}")
async def search_uetr(uetr: str, source: str = Query(default="engines_router")):
    """Search by UETR - compulsory function across all KoreNet services."""
    result = await search_by_uetr(uetr, source)
    return result.to_dict()


@uetr_search_router.get("/search/koreid/{kore_id}")
async def search_kore_id(kore_id: str, source: str = Query(default="engines_router")):
    """Search by KoreID with full cross-service integration."""
    result = await search_by_kore_id(kore_id, source)
    return result.to_dict()


@uetr_search_router.get("/search/failover/{uetr}")
async def search_uetr_failover(uetr: str, source: str = Query(default="engines_router")):
    """Search UETR with PG -> UV -> bank-api -> evidence failover tiers."""
    result = await search_by_uetr_with_failover(uetr, source)
    return result.to_dict()


@uetr_search_router.get("/uv/search/{uetr}")
async def search_uv_for_uetr(uetr: str, source: str = Query(default="engines_router")):
    """Resolve UV ladder state (VISIBLE..SPENDABLE) for a UETR with failover."""
    return await search_by_uv(uetr, source)


@uetr_search_router.get("/koreid/search/{kore_id}")
async def search_koreid_discover(kore_id: str, source: str = Query(default="engines_router")):
    """KoreID searchability with linked UETR + UV resolution."""
    return await resolve_koreid_uetr_uv(kore_id, source=source)


@uetr_search_router.get("/koreid/prefix/{prefix}")
async def search_koreid_by_prefix(prefix: str, limit: int = Query(default=20, ge=1, le=100)):
    """Prefix search for KoreID discoverability."""
    return await search_kore_id_prefix(prefix, limit=limit, source="engines_router")


@uetr_search_router.post("/persist", dependencies=_auth_deps())
async def persist_uetr_uv(
    payload: dict,
    source: str = Query(default="engines_router"),
):
    """Persist UETR + UV + KoreID bundle (PG primary, evidence failover)."""
    return await persist_uetr_uv_bundle(
        uetr=str(payload.get("uetr") or ""),
        kore_id=str(payload.get("koreId") or payload.get("kore_id") or ""),
        service_name=str(payload.get("serviceName") or payload.get("service_name") or "korenet-api"),
        uv_state=str(payload.get("uvState") or payload.get("uv_state") or "SPENDABLE"),
        core_status=str(payload.get("coreStatus") or payload.get("core_status") or "RECORDED"),
        kore_status=str(payload.get("koreStatus") or payload.get("kore_status") or "SYNCED"),
        correlation_id=str(payload.get("correlationId") or payload.get("correlation_id") or ""),
        amount=payload.get("amount"),
        currency=str(payload.get("currency") or "ZAR"),
        beneficiary_name=str(payload.get("beneficiaryName") or payload.get("beneficiary_name") or ""),
        beneficiary_account=str(
            payload.get("beneficiaryAccount") or payload.get("beneficiary_account") or ""
        ),
    )


@uetr_search_router.post("/search/batch", dependencies=_auth_deps())
async def batch_search(uetrs: List[str], source: str = Query(default="engines_router")):
    """Batch UETR search across all integrated services."""
    results = await batch_search_by_uetr(uetrs, source)
    return [r.to_dict() for r in results]


# --- Sync Status Endpoints ---


@uetr_search_router.get("/sync/uetr/{service_name}", dependencies=_auth_deps())
async def uetr_sync_status(service_name: str):
    """Get UETR sync status for a service."""
    status = await get_uetr_sync_status(service_name)
    return status.to_dict()


@uetr_search_router.get("/sync/uv/{service_name}", dependencies=_auth_deps())
async def uv_sync_status(service_name: str):
    """Get UV sync status for a service."""
    return await get_uv_sync_status(service_name)


@uetr_search_router.get("/sync/rail/{service_name}", dependencies=_auth_deps())
async def rail_sync_status(service_name: str):
    """Get rail sync status for a service."""
    return await get_rail_sync_status(service_name)


@uetr_search_router.get("/sync/ledger/{service_name}", dependencies=_auth_deps())
async def ledger_sync_status(service_name: str):
    """Get ledger sync status for a service."""
    return await get_ledger_sync_status(service_name)


# --- Validation Endpoints ---


@uetr_search_router.get("/validate/topology/{service_name}", dependencies=_auth_deps())
async def validate_topology(service_name: str):
    """Validate topology sync across a service."""
    return await validate_topology_sync(service_name)


@uetr_search_router.get("/validate/all", dependencies=_auth_deps())
async def validate_all_services():
    """Validate topology sync across all KoreNet services."""
    services = [
        "KoreOracle",
        "KorePulse",
        "KoreValues",
        "KoreID",
        "KoreRouter",
        "KoreNow",
        "KoreOrchestrator",
        "KorePay",
        "KoreVault",
        "KoreBridge",
        "KoreCard",
        "KoreExchange",
        "KoreSettlement",
        "KoreLedger",
        "KoreMesh",
        "Sentinel",
        "Watchdog",
        "KoreISO",
        "Treasury",
        "KORS",
        "KoreNation",
        "KoreTunnel",
        "KoreGlobal",
        "KoreAudit",
        "KoreQuantum",
        "KoreSafe",
        "GlobalMesh",
        "LICK",
        "PaymentReconciliation",
        "PaymentFinality",
        "RailSync",
        "KorePassport",
        "KoreGuard",
        "Escrow",
        "ULL",
        "KoreSwiftNet",
        "SmartContracts",
        "Stablecoin",
        "OmniView",
        "KoreOrch",
        "FX",
        "OnOffRamp",
        "GSSC",
        "PayBlockX",
        "PayLocksX",
        "Sahara",
        "KorePayX",
        "KoreTradeX",
        "KoreDex",
        "KoreNext",
        "KoreTreasury",
        "KoreOps",
        "KoreChain",
        "GBCC",
        "SatelliteMesh",
        "KoreReconcile",
        "KoreRecognition",
        "KESF",
        "KoreMesh",
        "SatelliteMesh",
    ]
    results = {}
    for svc in services:
        results[svc] = await validate_topology_sync(svc)
    return results


# --- Treasury / Nostro / Vostro / Vault / Ledgers / Queues UETR Search ---

TREASURY_COMPONENTS = [
    "treasury",
    "nostro",
    "vostro",
    "vault",
    "ledger",
    "queue",
    "nostro_account",
    "vostro_account",
    "treasury_account",
    "ledger_account",
    "queue_account",
]


@uetr_search_router.get("/treasury/{component}/search/{uetr}")
async def treasury_component_search(component: str, uetr: str):
    """Search by UETR in Treasury, Nostro, Vostro, Vault, Ledger, or Queue."""
    if component not in TREASURY_COMPONENTS:
        raise HTTPException(status_code=400, detail=f"Unknown component: {component}")
    result = await search_by_uetr(uetr, f"treasury_{component}")
    return result.to_dict()


# --- Topology / Rails / Corridors / Toggles UETR Search ---

TOPOLOGY_COMPONENTS = [
    "topology_manager",
    "rail_dispatcher",
    "corridor_health",
    "toggle_manager",
    "rail_swift",
    "rail_sepa",
    "rail_fedwire",
    "rail_ach",
    "rail_rtgs",
    "corridor_za_eu",
    "corridor_za_us",
    "corridor_za_uk",
    "corridor_za_ae",
    "corridor_global",
]


@uetr_search_router.get("/topology/{component}/search/{uetr}")
async def topology_component_search(component: str, uetr: str):
    """Search by UETR in topology components (rails, corridors, toggles)."""
    if component not in TOPOLOGY_COMPONENTS:
        raise HTTPException(
            status_code=400, detail=f"Unknown topology component: {component}"
        )
    result = await search_by_uetr(uetr, f"topology_{component}")
    return result.to_dict()


# --- Financial Data Provider UETR Search ---

FINANCIAL_PROVIDERS = [
    "moodys",
    "fitch",
    "standard_and_poors",
    "bloomberg",
    "euroclear",
    "clearstream",
    "gpi_tracker",
]


@uetr_search_router.get("/provider/{provider}/search/{uetr}")
async def provider_search(provider: str, uetr: str):
    """Search by UETR via financial data provider."""
    if provider not in FINANCIAL_PROVIDERS:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {provider}")
    result = await search_by_uetr(uetr, f"provider_{provider}")
    return result.to_dict()


# --- Cross-Service Aggregated Search ---


@uetr_search_router.get("/search/aggregated/{uetr}", dependencies=_auth_deps())
async def aggregated_search(uetr: str):
    """Aggregated UETR search across all services, providers, and components."""
    sources = (
        [
            "engines_router",
            "KoreOracle",
            "KorePulse",
            "KoreValues",
            "KoreID",
            "KoreRouter",
            "KoreNow",
            "KoreOrchestrator",
            "KorePay",
            "KoreVault",
        ]
        + [f"treasury_{c}" for c in TREASURY_COMPONENTS]
        + [f"topology_{c}" for c in TOPOLOGY_COMPONENTS]
        + [f"provider_{p}" for p in FINANCIAL_PROVIDERS]
    )
    results = {}
    for source in sources:
        result = await search_by_uetr(uetr, source)
        results[source] = result.to_dict()
    return {"uetr": uetr, "totalSources": len(sources), "results": results}
