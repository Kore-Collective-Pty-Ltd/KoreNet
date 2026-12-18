"""Liquidity Engine — KoreNet Phase 8 (LIQUIDITY_ACTIVATION).

Doctrine:
    SOURCE = VERIFIED_UNENCUMBERED
    FLOW   = Assets -> Classify -> Haircut -> Pools -> Pairs -> BenjiiOptimisation
    INITIAL_RELEASE = 0.01  (~1%)

Turns a set of KoreID-linked assets into tradable liquidity, fail-closed:
  * every asset must carry a valid KoreID (ENFORCE_KOREID) or it is rejected;
  * only VERIFIED and UNENCUMBERED assets enter the flow (the rest are excluded
    with a reason — never silently dropped, NO_SILENT_FAILURES);
  * a per-class haircut (liquidity factor) discounts each asset's value;
  * discounted value is aggregated into per-currency treasury pools;
  * trading pairs are formed between pools;
  * an initial ~1% of each pool is released, then distributed across pairs by a
    depth-weighted Benjii optimisation.

Money is Decimal end-to-end — never float, never rounded implicitly (values are
serialised as exact decimal strings).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, getcontext
from itertools import combinations
from typing import Any, Dict, List, Mapping, Optional, Sequence

import koreid

__all__ = [
    "LiquidityError",
    "Asset",
    "DEFAULT_HAIRCUTS",
    "LiquidityEngine",
]

getcontext().prec = 40  # generous precision; we never implicitly round money

INITIAL_RELEASE = Decimal("0.01")

# Per-class haircut (liquidity factor): fraction of value discounted for risk /
# convertibility. CASH is fully liquid (0); unknown assets are heavily discounted.
DEFAULT_HAIRCUTS: Dict[str, Decimal] = {
    "CASH": Decimal("0.00"),
    "TREASURY": Decimal("0.02"),
    "BOND": Decimal("0.05"),
    "GOLD": Decimal("0.10"),
    "BULLION": Decimal("0.10"),
    "EQUITY": Decimal("0.20"),
    "COMMODITY": Decimal("0.25"),
    "CRYPTO": Decimal("0.50"),
    "OTHER": Decimal("0.75"),
}


class LiquidityError(Exception):
    """Raised on a fail-closed liquidity violation (e.g. invalid KoreID)."""


@dataclass
class Asset:
    kore_id: str
    symbol: str
    currency: str
    amount: Decimal
    classification: str = "OTHER"
    verified: bool = False
    encumbered: bool = True

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "Asset":
        try:
            amount = Decimal(str(d["amount"]))
        except Exception as exc:  # noqa: BLE001
            raise LiquidityError(
                f"invalid amount for asset {d.get('symbol')!r}: {d.get('amount')!r}"
            ) from exc
        return cls(
            kore_id=str(d.get("kore_id", "")),
            symbol=str(d.get("symbol", "")),
            currency=str(d.get("currency", "")).upper(),
            amount=amount,
            classification=str(d.get("classification", "OTHER")).upper(),
            verified=bool(d.get("verified", False)),
            encumbered=bool(d.get("encumbered", True)),
        )


class LiquidityEngine:
    """Deterministic Assets -> ... -> optimisation pipeline over KoreID assets."""

    def __init__(
        self,
        haircuts: Optional[Mapping[str, Decimal]] = None,
        *,
        initial_release: Decimal = INITIAL_RELEASE,
    ) -> None:
        self.haircuts = dict(DEFAULT_HAIRCUTS)
        if haircuts:
            self.haircuts.update(
                {k.upper(): Decimal(str(v)) for k, v in haircuts.items()}
            )
        self.initial_release = Decimal(str(initial_release))
        self._assets: List[Asset] = []

    # ---- ingest (ENFORCE_KOREID) ----------------------------------------
    def add_asset(self, asset: Asset) -> Asset:
        if not koreid.is_valid(asset.kore_id):
            raise LiquidityError(
                f"asset {asset.symbol!r}: invalid KoreID {asset.kore_id!r} (ENFORCE_KOREID)"
            )
        if asset.amount < 0:
            raise LiquidityError(f"asset {asset.symbol!r}: negative amount")
        self._assets.append(asset)
        return asset

    def add_assets(self, assets: Sequence[Mapping[str, Any]]) -> None:
        for d in assets:
            self.add_asset(Asset.from_dict(d))

    # ---- haircut ---------------------------------------------------------
    def haircut_factor(self, classification: str) -> Decimal:
        return self.haircuts.get(classification.upper(), self.haircuts["OTHER"])

    def eligible_value(self, asset: Asset) -> Decimal:
        return asset.amount * (Decimal(1) - self.haircut_factor(asset.classification))

    # ---- full flow -------------------------------------------------------
    def run(self) -> Dict[str, Any]:
        classified: List[Dict[str, Any]] = []
        excluded: List[Dict[str, Any]] = []
        pools: Dict[str, Decimal] = {}
        pool_members: Dict[str, List[str]] = {}

        for a in self._assets:
            # SOURCE = VERIFIED_UNENCUMBERED — everything else is excluded, with a reason.
            if not a.verified:
                excluded.append(
                    {"kore_id": a.kore_id, "symbol": a.symbol, "reason": "unverified"}
                )
                continue
            if a.encumbered:
                excluded.append(
                    {"kore_id": a.kore_id, "symbol": a.symbol, "reason": "encumbered"}
                )
                continue
            ev = self.eligible_value(a)
            classified.append(
                {
                    "kore_id": a.kore_id,
                    "symbol": a.symbol,
                    "currency": a.currency,
                    "classification": a.classification,
                    "amount": str(a.amount),
                    "haircut": str(self.haircut_factor(a.classification)),
                    "eligible_value": str(ev),
                }
            )
            pools[a.currency] = pools.get(a.currency, Decimal(0)) + ev
            pool_members.setdefault(a.currency, []).append(a.kore_id)

        # Pairs between pools (unordered currency pairs).
        pair_names = [f"{x}/{y}" for x, y in combinations(sorted(pools), 2)]

        # Initial release (~1%) per pool.
        release = {c: v * self.initial_release for c, v in pools.items()}
        total_release = sum(release.values(), Decimal(0))

        # Benjii optimisation: distribute the total release across pairs weighted
        # by pair depth = min(pool_a, pool_b) (thin side bounds tradable depth).
        weights: Dict[str, Decimal] = {}
        for x, y in combinations(sorted(pools), 2):
            weights[f"{x}/{y}"] = min(pools[x], pools[y])
        weight_sum = sum(weights.values(), Decimal(0))
        allocation: Dict[str, str] = {}
        if weight_sum > 0:
            for name, w in weights.items():
                allocation[name] = str(total_release * (w / weight_sum))
        else:
            allocation = {name: "0" for name in pair_names}

        return {
            "source": "VERIFIED_UNENCUMBERED",
            "initial_release_ratio": str(self.initial_release),
            "classified": classified,
            "excluded": excluded,
            "pools": {c: str(v) for c, v in pools.items()},
            "pool_members": pool_members,
            "pairs": pair_names,
            "release": {c: str(v) for c, v in release.items()},
            "total_release": str(total_release),
            "optimisation": allocation,
        }
