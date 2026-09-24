"""
Treasury, Nostro, Vostro, Vault, Ledger, and Queue UETR Search Services.
All wired to EventBus, Graph API, and Transaction Store.
"""

import logging

from korenet_infrastructure.uetr_search import (
    batch_search_by_uetr,
    search_by_kore_id,
    search_by_uetr,
    validate_topology_sync,
)

logger = logging.getLogger(__name__)


class TreasuryUetrSearch:
    """UETR search for Treasury operations."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "Treasury")
        return result.to_dict()

    async def search_by_kore_id(self, kore_id: str) -> dict:
        result = await search_by_kore_id(kore_id, "Treasury")
        return result.to_dict()

    async def validate_sync(self) -> dict:
        return await validate_topology_sync("Treasury")


class NostroUetrSearch:
    """UETR search for Nostro accounts."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "NostroAccount")
        return result.to_dict()

    async def search_by_kore_id(self, kore_id: str) -> dict:
        result = await search_by_kore_id(kore_id, "NostroAccount")
        return result.to_dict()


class VostroUetrSearch:
    """UETR search for Vostro accounts."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "VostroAccount")
        return result.to_dict()

    async def search_by_kore_id(self, kore_id: str) -> dict:
        result = await search_by_kore_id(kore_id, "VostroAccount")
        return result.to_dict()


class VaultUetrSearch:
    """UETR search for Vault operations."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "Vault")
        return result.to_dict()

    async def search_by_kore_id(self, kore_id: str) -> dict:
        result = await search_by_kore_id(kore_id, "Vault")
        return result.to_dict()

    async def batch_search(self, uetrs: list) -> list:
        results = await batch_search_by_uetr(uetrs, "Vault")
        return [r.to_dict() for r in results]


class LedgerUetrSearch:
    """UETR search for Ledger operations."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "Ledger")
        return result.to_dict()

    async def search_by_kore_id(self, kore_id: str) -> dict:
        result = await search_by_kore_id(kore_id, "Ledger")
        return result.to_dict()


class QueueUetrSearch:
    """UETR search for Queue operations."""

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, "Queue")
        return result.to_dict()

    async def search_by_kore_id(self, kore_id: str) -> dict:
        result = await search_by_kore_id(kore_id, "Queue")
        return result.to_dict()


class CorrespondingAccountUetrSearch:
    """UETR search for corresponding accounts (Nostro/Vostro/Treasury/Ledger/Queue accounts)."""

    async def search_by_uetr(self, uetr: str, account_type: str = "nostro") -> dict:
        result = await search_by_uetr(uetr, f"CorrespondingAccount_{account_type}")
        return result.to_dict()

    async def search_all_accounts(self, uetr: str) -> dict:
        account_types = ["nostro", "vostro", "treasury", "ledger", "queue"]
        results = {}
        for acct in account_types:
            result = await search_by_uetr(uetr, f"CorrespondingAccount_{acct}")
            results[acct] = result.to_dict()
        return results
