"""
KoreNet Ledger Fabric
Multi-layer ledger system for recording all financial entries.
"""

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.LedgerFabric")


class LedgerFabric:
    """
    Ledger Fabric - multi-layer ledger for KoreNet transactions.

    Maintains five ledger layers:
    1. Rail ledger (payment rail entries)
    2. Core ledger (KoreNet core entries)
    3. GL ledger (general ledger)
    4. Nostro ledger (correspondent bank entries)
    5. Vault mirror ledger (vault synchronisation)
    """

    LAYERS = ["rail", "core-ledger", "GL", "nostro", "vault-mirror"]

    def __init__(self) -> None:
        self._entries: Dict[str, List[Dict[str, Any]]] = {
            layer: [] for layer in self.LAYERS
        }
        self._sequence = 0
        logger.info("LedgerFabric initialized with layers: %s", self.LAYERS)

    def post_debit(
        self,
        kore_id: str,
        uetr: str,
        amount: float,
        currency: str,
        account: str,
        layer: str = "core-ledger",
        ledger_name: str = "sender_gl",
    ) -> Dict[str, Any]:
        """Post a debit entry to the specified ledger layer."""
        return self._post_entry(
            kore_id, uetr, "DEBIT", amount, currency, account, layer, ledger_name
        )

    def post_credit(
        self,
        kore_id: str,
        uetr: str,
        amount: float,
        currency: str,
        account: str,
        layer: str = "core-ledger",
        ledger_name: str = "receiver_gl",
    ) -> Dict[str, Any]:
        """Post a credit entry to the specified ledger layer."""
        return self._post_entry(
            kore_id, uetr, "CREDIT", amount, currency, account, layer, ledger_name
        )

    def _post_entry(
        self,
        kore_id: str,
        uetr: str,
        entry_type: str,
        amount: float,
        currency: str,
        account: str,
        layer: str,
        ledger_name: str,
    ) -> Dict[str, Any]:
        """Post a ledger entry."""
        if layer not in self.LAYERS:
            raise ValueError(f"Unknown ledger layer: {layer}. Valid: {self.LAYERS}")

        self._sequence += 1
        record_id = f"LED-{uuid.uuid4()}"
        now = datetime.now(timezone.utc).isoformat()

        entry = {
            "record_id": record_id,
            "kore_id": kore_id,
            "uetr": uetr,
            "entry_type": entry_type,
            "amount": amount,
            "currency": currency,
            "account": account,
            "layer": layer,
            "ledger_name": ledger_name,
            "posted_at": now,
            "sequence": self._sequence,
            "status": "POSTED",
            "entry_hash": hashlib.sha256(
                json.dumps(
                    {
                        "record_id": record_id,
                        "kore_id": kore_id,
                        "uetr": uetr,
                        "entry_type": entry_type,
                        "amount": amount,
                        "sequence": self._sequence,
                    },
                    sort_keys=True,
                ).encode()
            ).hexdigest(),
        }

        self._entries[layer].append(entry)
        logger.info(
            "Ledger %s posted: %s %s %.2f %s on %s",
            layer, entry_type, currency, amount, account, kore_id,
        )
        return entry

    def get_entries_by_kore_id(self, kore_id: str) -> List[Dict[str, Any]]:
        """Get all ledger entries for a Kore ID across all layers."""
        results = []
        for layer_entries in self._entries.values():
            for entry in layer_entries:
                if entry["kore_id"] == kore_id:
                    results.append(entry)
        return results

    def get_entries_by_uetr(self, uetr: str) -> List[Dict[str, Any]]:
        """Get all ledger entries for a UETR across all layers."""
        results = []
        for layer_entries in self._entries.values():
            for entry in layer_entries:
                if entry["uetr"] == uetr:
                    results.append(entry)
        return results

    def get_layer_entries(self, layer: str) -> List[Dict[str, Any]]:
        """Get all entries for a specific layer."""
        return list(self._entries.get(layer, []))

    @property
    def total_entries(self) -> int:
        return sum(len(entries) for entries in self._entries.values())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "service": "LedgerFabric",
            "layers": {
                layer: len(entries) for layer, entries in self._entries.items()
            },
            "total_entries": self.total_entries,
            "sequence": self._sequence,
        }
