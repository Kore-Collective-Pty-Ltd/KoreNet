"""Enhancement #17 — BTC UTXO rail hardening.

Deterministic coin selection, spend logging, and RBF (replace-by-fee) /
CPFP (child-pays-for-parent) intent tracking. Amounts are integer satoshis
(never floats), consistent with the KoreNet minor-unit money rule.

Fail-closed:
* frozen or under-confirmed UTXOs are never spendable;
* duplicate UTXO ids in a candidate set are rejected;
* insufficient spendable value raises rather than under-funding;
* change below the dust threshold is folded into the fee (never emits dust);
* an RBF replacement must reference a known live intent, carry a strictly
  higher fee, and conflict (share at least one input) with the intent it
  replaces.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from .errors import SovereignCoreError

DEFAULT_DUST_THRESHOLD_SAT = 546


class UtxoError(SovereignCoreError):
    code = "BTC_UTXO_ERROR"
    category = "settlement"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class Utxo:
    txid: str
    vout: int
    amount_sat: int
    confirmations: int
    frozen: bool = False

    def __post_init__(self) -> None:
        if not self.txid:
            raise UtxoError("txid is required")
        if self.vout < 0:
            raise UtxoError("vout must be non-negative")
        if self.amount_sat <= 0:
            raise UtxoError("amount_sat must be positive")
        if self.confirmations < 0:
            raise UtxoError("confirmations must be non-negative")

    @property
    def outpoint(self) -> str:
        return f"{self.txid}:{self.vout}"


@dataclass(frozen=True)
class CoinSelectionResult:
    selected: Tuple[Utxo, ...]
    target_sat: int
    fee_sat: int
    total_in_sat: int
    change_sat: int

    @property
    def outpoints(self) -> Tuple[str, ...]:
        return tuple(u.outpoint for u in self.selected)


class UtxoSelector:
    def __init__(self, *, min_confirmations: int = 1) -> None:
        if min_confirmations < 0:
            raise UtxoError("min_confirmations must be non-negative")
        self._min_conf = min_confirmations

    def select(
        self,
        utxos: List[Utxo],
        target_sat: int,
        fee_sat: int,
        *,
        dust_threshold_sat: int = DEFAULT_DUST_THRESHOLD_SAT,
    ) -> CoinSelectionResult:
        if target_sat <= 0:
            raise UtxoError("target_sat must be positive")
        if fee_sat < 0:
            raise UtxoError("fee_sat must be non-negative")

        seen = set()
        for u in utxos:
            if u.outpoint in seen:
                raise UtxoError(f"duplicate utxo in candidate set: {u.outpoint}")
            seen.add(u.outpoint)

        spendable = [
            u for u in utxos if not u.frozen and u.confirmations >= self._min_conf
        ]
        # Deterministic order: smallest first, tie-broken by outpoint.
        spendable.sort(key=lambda u: (u.amount_sat, u.txid, u.vout))

        need = target_sat + fee_sat
        selected: List[Utxo] = []
        total = 0
        for u in spendable:
            selected.append(u)
            total += u.amount_sat
            if total >= need:
                break

        if total < need:
            raise UtxoError(
                f"insufficient spendable funds: have {total} sat, need {need} sat"
            )

        change = total - need
        if 0 < change < dust_threshold_sat:
            # Fold dust change into the fee rather than emitting a dust output.
            fee_sat += change
            change = 0

        return CoinSelectionResult(
            selected=tuple(selected),
            target_sat=target_sat,
            fee_sat=fee_sat,
            total_in_sat=total,
            change_sat=change,
        )


@dataclass(frozen=True)
class SpendIntent:
    intent_id: str
    outpoints: Tuple[str, ...]
    fee_sat: int
    rbf: bool = False
    replaces: Optional[str] = None
    created_at: str = field(default_factory=_utcnow)

    def __post_init__(self) -> None:
        if not self.intent_id:
            raise UtxoError("intent_id is required")
        if not self.outpoints:
            raise UtxoError("spend intent must reference at least one outpoint")
        if len(set(self.outpoints)) != len(self.outpoints):
            raise UtxoError("duplicate outpoint in spend intent")
        if self.fee_sat < 0:
            raise UtxoError("fee_sat must be non-negative")
        if self.replaces is not None and not self.rbf:
            raise UtxoError("a replacement intent must be flagged rbf=True")


class SpendTracker:
    """Append-only registry of spend intents with RBF replacement validation."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._intents: Dict[str, SpendIntent] = {}
        self._replaced: Dict[str, str] = {}  # old_id -> new_id

    def register(self, intent: SpendIntent) -> None:
        with self._lock:
            if intent.intent_id in self._intents:
                raise UtxoError(f"intent already registered: {intent.intent_id}")

            if intent.replaces is not None:
                prior = self._intents.get(intent.replaces)
                if prior is None:
                    raise UtxoError(
                        f"replacement targets unknown intent: {intent.replaces}"
                    )
                if intent.replaces in self._replaced:
                    raise UtxoError(f"intent already replaced: {intent.replaces}")
                if intent.fee_sat <= prior.fee_sat:
                    raise UtxoError(
                        "RBF replacement fee must strictly exceed the original fee"
                    )
                if not (set(intent.outpoints) & set(prior.outpoints)):
                    raise UtxoError(
                        "RBF replacement must conflict with (share an input of) "
                        "the intent it replaces"
                    )
                self._replaced[intent.replaces] = intent.intent_id

            self._intents[intent.intent_id] = intent

    def is_replaced(self, intent_id: str) -> bool:
        with self._lock:
            return intent_id in self._replaced

    def live(self, intent_id: str) -> bool:
        with self._lock:
            return intent_id in self._intents and intent_id not in self._replaced

    def get(self, intent_id: str) -> Optional[SpendIntent]:
        with self._lock:
            return self._intents.get(intent_id)
