"""
Topology, Rails, Corridors, and Toggles UETR Search Services.
All wired to EventBus, Graph API, and Transaction Store.
"""

import logging
from typing import Optional

from korenet_infrastructure.uetr_search import (
    UetrSearchResult,
    get_ledger_sync_status,
    get_rail_sync_status,
    get_uetr_sync_status,
    get_uv_sync_status,
    search_by_uetr,
    validate_topology_sync,
)

logger = logging.getLogger(__name__)


class TopologyManagerUetrSearch:
    """UETR search for topology manager - wired to EventBus + Graph API + Transaction Store."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "TopologyManager")
        return result.to_dict()

    async def validate_topology(self) -> dict:
        return await validate_topology_sync("TopologyManager")


class RailDispatcherUetrSearch:
    """UETR search for rail dispatcher - wired to EventBus + Graph API + Transaction Store."""

    RAILS = ["SWIFT", "SEPA", "FEDWIRE", "ACH", "RTGS", "TARGET2", "CHAPS", "BACS"]

    async def search_by_uetr(self, uetr: str, rail: Optional[str] = None) -> dict:
        source = f"RailDispatcher_{rail}" if rail else "RailDispatcher"
        result = await search_by_uetr(uetr, source)
        return result.to_dict()

    async def get_rail_sync(self) -> dict:
        return await get_rail_sync_status("RailDispatcher")

    async def search_all_rails(self, uetr: str) -> dict:
        results = {}
        for rail in self.RAILS:
            result = await search_by_uetr(uetr, f"RailDispatcher_{rail}")
            results[rail] = result.to_dict()
        return results


class CorridorHealthUetrSearch:
    """UETR search for corridor health - wired to EventBus + Graph API + Transaction Store."""

    CORRIDORS = [
        "ZA-EU",
        "ZA-US",
        "ZA-UK",
        "ZA-AE",
        "ZA-NG",
        "ZA-KE",
        "EU-US",
        "EU-UK",
        "US-UK",
        "GLOBAL",
    ]

    async def search_by_uetr(self, uetr: str, corridor: Optional[str] = None) -> dict:
        source = f"CorridorHealth_{corridor}" if corridor else "CorridorHealth"
        result = await search_by_uetr(uetr, source)
        return result.to_dict()

    async def validate_corridor_health(self) -> dict:
        return await validate_topology_sync("CorridorHealth")


class ToggleManagerUetrSearch:
    """UETR search for toggle manager - wired to EventBus + Graph API + Transaction Store."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "ToggleManager")
        return result.to_dict()


# UETR Sync service
class UetrSyncService:
    """UETR synchronization service - ensures UETR status is synced across all services."""

    async def sync_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "UetrSyncService")
        return {"uetr": uetr, "synced": result.success, "result": result.to_dict()}

    async def get_sync_status(self, service_name: str) -> dict:
        status = await get_uetr_sync_status(service_name)
        return status.to_dict()


# UV Sync service
class UvSyncService:
    """Universal Visibility synchronization service."""

    async def sync_uv(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "UvSyncService")
        return {"uetr": uetr, "uvSynced": result.success, "result": result.to_dict()}

    async def get_sync_status(self, service_name: str) -> dict:
        return await get_uv_sync_status(service_name)


# Rail Sync service
class RailSyncService:
    """Banking rail synchronization service."""

    async def sync_rail(self, uetr: str, rail: str) -> dict:
        result = await search_by_uetr(uetr, f"RailSync_{rail}")
        return {
            "uetr": uetr,
            "rail": rail,
            "synced": result.success,
            "result": result.to_dict(),
        }

    async def get_sync_status(self, service_name: str) -> dict:
        return await get_rail_sync_status(service_name)
