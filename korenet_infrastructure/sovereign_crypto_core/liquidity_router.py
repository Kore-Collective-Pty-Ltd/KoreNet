"""Enhancements #24 (liquidity-aware routing) + #13 (MEV-aware routing).

Selects an execution venue/route for a given ``asset`` + ``amount`` by combining
three signals per venue:

  * **available liquidity** — the venue must cover the *full* amount; partial
    fills are never silently accepted (fail-closed);
  * **fee** — expressed in basis points (bps) of notional;
  * **MEV exposure** — a bps score capturing front-running / sandwich risk on
    that venue (higher = worse).

The router returns the venue with the lowest *effective cost*
(``fee_bps + mev_bps``) among venues that (a) have enough liquidity and (b) sit
at or below the caller's MEV tolerance.

Fail-closed:
  * no venue registered for the asset → raises;
  * no venue has enough liquidity for the amount → raises;
  * every sufficiently-liquid venue exceeds the MEV tolerance → raises.

Pure-stdlib, integer minor units only (no floats for money), deterministic
tie-breaks so the same inputs always resolve to the same venue.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .errors import SovereignCoreError

_BPS_DENOMINATOR = 10_000


class LiquidityRouterError(SovereignCoreError):
    code = "LIQUIDITY_ROUTER_ERROR"
    category = "settlement"


@dataclass(frozen=True)
class RouteVenue:
    venue_id: str
    asset: str
    available_minor: int
    fee_bps: int
    mev_bps: int

    def __post_init__(self) -> None:
        if not self.venue_id or not self.asset:
            raise LiquidityRouterError("venue_id and asset are required")
        if self.available_minor < 0:
            raise LiquidityRouterError("available_minor must be >= 0")
        if self.fee_bps < 0 or self.mev_bps < 0:
            raise LiquidityRouterError("fee_bps and mev_bps must be >= 0")

    @property
    def effective_bps(self) -> int:
        return self.fee_bps + self.mev_bps


@dataclass(frozen=True)
class RouteDecision:
    venue_id: str
    asset: str
    amount_minor: int
    fee_bps: int
    mev_bps: int
    effective_bps: int
    estimated_cost_minor: int

    def to_dict(self) -> dict:
        return {
            "venue_id": self.venue_id,
            "asset": self.asset,
            "amount_minor": self.amount_minor,
            "fee_bps": self.fee_bps,
            "mev_bps": self.mev_bps,
            "effective_bps": self.effective_bps,
            "estimated_cost_minor": self.estimated_cost_minor,
        }


class LiquidityRouter:
    """Liquidity + MEV aware venue selector.

    Venues are keyed by ``(asset, venue_id)`` so the same venue identity can
    exist for multiple assets without collision.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._venues: Dict[str, Dict[str, RouteVenue]] = {}

    def register_venue(self, venue: RouteVenue) -> None:
        with self._lock:
            per_asset = self._venues.setdefault(venue.asset, {})
            if venue.venue_id in per_asset:
                raise LiquidityRouterError(
                    f"duplicate venue {venue.asset}/{venue.venue_id}"
                )
            per_asset[venue.venue_id] = venue

    def update_liquidity(self, asset: str, venue_id: str, available_minor: int) -> None:
        if available_minor < 0:
            raise LiquidityRouterError("available_minor must be >= 0")
        with self._lock:
            per_asset = self._venues.get(asset)
            if not per_asset or venue_id not in per_asset:
                raise LiquidityRouterError(f"no venue {asset}/{venue_id} registered")
            cur = per_asset[venue_id]
            per_asset[venue_id] = RouteVenue(
                venue_id=cur.venue_id,
                asset=cur.asset,
                available_minor=available_minor,
                fee_bps=cur.fee_bps,
                mev_bps=cur.mev_bps,
            )

    def route(
        self,
        asset: str,
        amount_minor: int,
        *,
        max_mev_bps: Optional[int] = None,
    ) -> RouteDecision:
        if amount_minor <= 0:
            raise LiquidityRouterError("amount_minor must be positive")
        if max_mev_bps is not None and max_mev_bps < 0:
            raise LiquidityRouterError("max_mev_bps must be >= 0")
        with self._lock:
            per_asset = self._venues.get(asset)
            if not per_asset:
                raise LiquidityRouterError(f"no venue registered for asset '{asset}'")
            liquid = [
                v for v in per_asset.values() if v.available_minor >= amount_minor
            ]
            if not liquid:
                raise LiquidityRouterError(
                    f"no venue has enough liquidity for {amount_minor} of '{asset}'"
                )
            if max_mev_bps is not None:
                within = [v for v in liquid if v.mev_bps <= max_mev_bps]
                if not within:
                    raise LiquidityRouterError(
                        f"every liquid venue for '{asset}' exceeds MEV tolerance "
                        f"{max_mev_bps} bps"
                    )
                liquid = within
            best = self._best(liquid)
            cost = (amount_minor * best.effective_bps) // _BPS_DENOMINATOR
            return RouteDecision(
                venue_id=best.venue_id,
                asset=best.asset,
                amount_minor=amount_minor,
                fee_bps=best.fee_bps,
                mev_bps=best.mev_bps,
                effective_bps=best.effective_bps,
                estimated_cost_minor=cost,
            )

    @staticmethod
    def _best(venues: List[RouteVenue]) -> RouteVenue:
        # Lowest effective cost wins; deterministic tie-break by venue_id.
        return sorted(venues, key=lambda v: (v.effective_bps, v.venue_id))[0]

    def snapshot(self, asset: str) -> Tuple[RouteVenue, ...]:
        with self._lock:
            per_asset = self._venues.get(asset, {})
            return tuple(sorted(per_asset.values(), key=lambda v: v.venue_id))
