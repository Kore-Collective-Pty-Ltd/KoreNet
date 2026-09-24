"""
KoreMesh and Satellite Mesh UETR Search Services.
Global infinity mesh with hub node integration.
All wired to EventBus, Graph API, and Transaction Store.
"""

import logging

from korenet_infrastructure.uetr_search import (
    search_by_kore_id,
    search_by_uetr,
    validate_topology_sync,
)

logger = logging.getLogger(__name__)


class KoreMeshUetrSearch:
    """KoreMesh UETR search - global infinity mesh integration."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "KoreMesh")
        return result.to_dict()

    async def search_across_mesh(self, uetr: str) -> dict:
        """Search across all mesh nodes."""
        nodes = ["primary", "secondary", "investec_hub", "vaele_bridge"]
        results = {}
        for node in nodes:
            result = await search_by_uetr(uetr, f"KoreMesh_{node}")
            results[node] = result.to_dict()
        return results

    async def validate_mesh_sync(self) -> dict:
        return await validate_topology_sync("KoreMesh")


class SatelliteMeshUetrSearch:
    """Satellite Mesh UETR search - satellite feed integration."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "SatelliteMesh")
        return result.to_dict()

    async def validate_satellite_sync(self) -> dict:
        return await validate_topology_sync("SatelliteMesh")
