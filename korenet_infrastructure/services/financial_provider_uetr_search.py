"""
Financial Data Provider UETR Search Services.
Moody's, Fitch, S&P, Bloomberg, Euroclear, Clearstream, GPI Tracker.
All wired to EventBus, Graph API, and Transaction Store.
"""

import logging

from korenet_infrastructure.uetr_search import (
    batch_search_by_uetr,
    search_by_kore_id,
    search_by_uetr,
)

logger = logging.getLogger(__name__)


class MoodysUetrSearch:
    """Moody's credit ratings UETR search integration."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "Moodys")
        return result.to_dict()


class FitchUetrSearch:
    """Fitch credit ratings UETR search integration."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "Fitch")
        return result.to_dict()


class StandardAndPoorsUetrSearch:
    """S&P Global UETR search integration."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "StandardAndPoors")
        return result.to_dict()


class BloombergUetrSearch:
    """Bloomberg financial data UETR search integration."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "Bloomberg")
        return result.to_dict()


class EuroclearUetrSearch:
    """Euroclear securities settlement UETR search integration."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "Euroclear")
        return result.to_dict()


class ClearstreamUetrSearch:
    """Clearstream securities services UETR search integration."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "Clearstream")
        return result.to_dict()


class GPITrackerUetrSearch:
    """SWIFT GPI Tracker UETR search integration."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "GPITracker")
        return result.to_dict()

    async def track_payment(self, uetr: str) -> dict:
        """Track payment status via GPI Tracker."""
        result = await search_by_uetr(uetr, "GPITracker")
        return {
            "uetr": uetr,
            "tracked": result.success,
            "gpiStatus": result.core_status,
            "result": result.to_dict(),
        }
