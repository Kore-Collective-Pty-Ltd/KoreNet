"""
KoreNet Universal Identity System (Kore ID)
Centralized identity generation for all KoreNet entities.

Format: KID-TYPE-UUID
Example: KID-TXN-7c8eab42-5a1f-4c02-a3ab-d3b2a8a54d77

All KoreID usage across the system MUST be generated through this
single module to ensure consistent formatting.
"""

import uuid
import logging
from enum import Enum
from datetime import datetime, timezone
from typing import Dict, Optional

logger = logging.getLogger("KoreNet.KoreId")


class KoreIdType(str, Enum):
    """Entity types that receive a Kore ID."""

    TXN = "TXN"       # Transactions
    BNK = "BNK"       # Banks
    INS = "INS"       # Institutions
    USR = "USR"       # Users
    DOC = "DOC"       # Documents
    ESC = "ESC"       # Escrow
    LED = "LED"       # Ledger entries
    SLP = "SLP"       # Bank slips
    PPK = "PPK"       # PayPacks
    COR = "COR"       # Corridors
    RTE = "RTE"       # Routes
    MON = "MON"       # Monitoring events
    RPR = "RPR"       # Repair records
    CMP = "CMP"       # Compliance records


class KoreIdGenerator:
    """
    Centralized Kore ID generator.

    Every entity in KoreNet receives a unique Kore ID through this
    single point of generation.  The format is strictly enforced:
        KID-<TYPE>-<UUID v4>
    """

    def __init__(self) -> None:
        self._registry: Dict[str, Dict] = {}
        self._counter = 0
        logger.info("KoreIdGenerator initialized")

    def generate(
        self,
        entity_type: KoreIdType,
        metadata: Optional[Dict] = None,
    ) -> str:
        """
        Generate a new Kore ID for the given entity type.

        Returns a string like ``KID-TXN-7c8eab42-5a1f-4c02-a3ab-d3b2a8a54d77``.
        """
        kid = f"KID-{entity_type.value}-{uuid.uuid4()}"
        self._counter += 1
        self._registry[kid] = {
            "type": entity_type.value,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {},
            "sequence": self._counter,
        }
        logger.info("Generated Kore ID: %s", kid)
        return kid

    def validate(self, kid: str) -> bool:
        """
        Validate a Kore ID format.

        Returns ``True`` if the ID matches KID-<TYPE>-<UUID> pattern.
        """
        parts = kid.split("-", 2)
        if len(parts) < 3 or parts[0] != "KID":
            return False
        try:
            KoreIdType(parts[1])
        except ValueError:
            return False
        # The remainder should be a valid UUID
        remainder = kid[len(parts[0]) + len(parts[1]) + 2:]
        try:
            uuid.UUID(remainder)
        except ValueError:
            return False
        return True

    def lookup(self, kid: str) -> Optional[Dict]:
        """Look up metadata for a previously generated Kore ID."""
        return self._registry.get(kid)

    @property
    def total_generated(self) -> int:
        return self._counter

    def to_dict(self) -> Dict:
        return {
            "total_generated": self._counter,
            "types_generated": {
                t.value: sum(
                    1 for v in self._registry.values() if v["type"] == t.value
                )
                for t in KoreIdType
            },
        }
