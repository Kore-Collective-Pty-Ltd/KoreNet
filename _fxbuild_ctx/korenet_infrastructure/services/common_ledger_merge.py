"""
KoreNet Common Ledger Merge
Cross-ledger reconciliation and merge across all five ledger layers.
Computes drift score via variance thresholds.
"""

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List

logger = logging.getLogger("KoreNet.CommonLedgerMerge")


class CommonLedgerMerge:
    """
    Common Ledger Merge - reconciles entries across ledger layers.

    Creates a CanonicalLedgerView snapshot by merging all five layers
    and computing a DriftScore.
    """

    def __init__(self) -> None:
        self._merge_results: List[Dict[str, Any]] = []
        logger.info("CommonLedgerMerge initialized")

    def merge_ledgers(
        self,
        kore_id: str,
        uetr: str,
        ledger_entries: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Merge ledger entries from all layers for a single transaction.

        Computes drift score based on variance across layers.
        """
        now = datetime.now(timezone.utc).isoformat()

        # Group entries by layer
        layers: Dict[str, List[Dict[str, Any]]] = {}
        for entry in ledger_entries:
            layer = entry.get("layer", "unknown")
            layers.setdefault(layer, []).append(entry)

        # Compute totals per layer
        layer_totals: Dict[str, Dict[str, float]] = {}
        for layer, entries in layers.items():
            debits = sum(e["amount"] for e in entries if e["entry_type"] == "DEBIT")
            credits = sum(e["amount"] for e in entries if e["entry_type"] == "CREDIT")
            layer_totals[layer] = {"debits": debits, "credits": credits, "net": credits - debits}

        # Compute drift score (variance of net across layers)
        nets = [t["net"] for t in layer_totals.values()]
        if len(nets) > 1:
            mean_net = sum(nets) / len(nets)
            variance = sum((n - mean_net) ** 2 for n in nets) / len(nets)
            drift_score = variance ** 0.5
        elif len(nets) == 1:
            drift_score = 0.0
        else:
            drift_score = -1.0  # no data

        # Create canonical view hash
        canonical_payload = json.dumps(
            {"kore_id": kore_id, "uetr": uetr, "layer_totals": layer_totals, "timestamp": now},
            sort_keys=True,
        )
        canonical_hash = hashlib.sha256(canonical_payload.encode()).hexdigest()

        merge_status = "MERGED" if 0 <= drift_score <= 0.01 else "DRIFT_DETECTED" if drift_score > 0.01 else "NO_DATA"

        result = {
            "kore_id": kore_id,
            "uetr": uetr,
            "layers_merged": list(layers.keys()),
            "layer_totals": layer_totals,
            "drift_score": round(drift_score, 6),
            "canonical_hash": canonical_hash,
            "status": merge_status,
            "entry_count": len(ledger_entries),
            "timestamp": now,
        }

        self._merge_results.append(result)
        logger.info(
            "Ledger merge for %s: status=%s drift=%.6f layers=%d",
            kore_id, merge_status, drift_score, len(layers),
        )
        return result

    def to_dict(self) -> Dict[str, Any]:
        return {
            "service": "CommonLedgerMerge",
            "total_merges": len(self._merge_results),
            "drift_detected": sum(
                1 for r in self._merge_results if r["status"] == "DRIFT_DETECTED"
            ),
        }
