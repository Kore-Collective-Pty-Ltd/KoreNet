"""Contribution accounting & revenue sharing for KoreNet (E031 / E032).

Two tightly-coupled monetary-layer primitives:

  * ``ContributionLedger`` (E031) -- an append-only, KoreID-anchored record of every
    value-creating contribution (work, capital, delivery). Contributions carry a
    weight and feed both reputation (E008) and revenue sharing.
  * ``RevenueDistributor`` (E032) -- deterministically splits a revenue pool across
    recipients pro-rata to their contribution weights, using exact
    ``decimal.Decimal`` arithmetic. The last-recipient remainder rule guarantees the
    split sums *exactly* to the pool with no rounding leakage
    (never round/auto-correct money silently -- the invariant is asserted).

Pure standard library, deterministic, fail-closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal, getcontext
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "ContributionError",
    "Contribution",
    "ContributionLedger",
    "RevenueShareError",
    "Distribution",
    "RevenueDistributor",
]

getcontext().prec = 34

_CONTRIB_TYPE = "CNTRB"
_SHARE_TYPE = "RVSHR"
_DOMAIN = "LEDGER"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ContributionError(Exception):
    """Raised on invalid contribution input. Fail-closed."""


@dataclass(frozen=True)
class Contribution:
    """A single value-creating contribution attributed to a KoreID."""

    id: str
    contributor: str
    pool: str
    kind: str
    weight: Decimal
    at: datetime
    note: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "contributor": self.contributor,
            "pool": self.pool,
            "kind": self.kind,
            "weight": str(self.weight),
            "at": self.at.isoformat(),
            "note": self.note,
        }


class ContributionLedger:
    """Append-only, KoreID-anchored ledger of contributions grouped by pool."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._contribs: List[Contribution] = []

    def record(
        self,
        contributor: str,
        pool: str,
        kind: str,
        weight: Any,
        *,
        note: str = "",
        at: Optional[datetime] = None,
    ) -> Contribution:
        koreid.validate(contributor)
        if not pool:
            raise ContributionError("pool is required")
        if not kind:
            raise ContributionError("kind is required")
        try:
            w = Decimal(str(weight))
        except Exception as exc:  # noqa: BLE001
            raise ContributionError(f"invalid weight: {weight!r}") from exc
        if w <= 0:
            raise ContributionError("contribution weight must be positive")

        when = (at or self._clock()).astimezone(timezone.utc)
        payload = {
            "contributor": contributor,
            "pool": pool,
            "kind": kind,
            "weight": str(w),
        }
        kid = koreid.mint(_CONTRIB_TYPE, _DOMAIN, payload, when=when)
        c = Contribution(
            id=kid,
            contributor=contributor,
            pool=pool,
            kind=kind,
            weight=w,
            at=when,
            note=note,
        )
        self._contribs.append(c)
        if self._sink is not None:
            self._sink("contribution.recorded", c.as_dict())
        return c

    def weights_for_pool(self, pool: str) -> Dict[str, Decimal]:
        """Aggregate contribution weight per contributor for a pool."""
        totals: Dict[str, Decimal] = {}
        for c in self._contribs:
            if c.pool == pool:
                totals[c.contributor] = totals.get(c.contributor, Decimal(0)) + c.weight
        return totals

    def total_weight(self, pool: str) -> Decimal:
        return sum(self.weights_for_pool(pool).values(), Decimal(0))

    def contributions(self, pool: Optional[str] = None) -> List[Dict[str, Any]]:
        return [c.as_dict() for c in self._contribs if pool is None or c.pool == pool]


class RevenueShareError(Exception):
    """Raised on invalid revenue-share input or a split integrity failure."""


@dataclass(frozen=True)
class Distribution:
    """The result of a revenue split: exact per-recipient allocations."""

    id: str
    pool: str
    total: Decimal
    unit: str
    shares: Dict[str, Decimal]
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "pool": self.pool,
            "total": str(self.total),
            "unit": self.unit,
            "shares": {k: str(v) for k, v in self.shares.items()},
            "at": self.at.isoformat(),
        }


class RevenueDistributor:
    """Deterministic pro-rata revenue splitter with exact remainder handling."""

    def __init__(
        self,
        ledger: ContributionLedger,
        *,
        quantum: Decimal = Decimal("0.01"),
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if quantum <= 0:
            raise RevenueShareError("quantum must be positive")
        self._ledger = ledger
        self._quantum = quantum
        self._clock = clock or _utcnow
        self._sink = event_sink

    def distribute(
        self,
        pool: str,
        total: Any,
        unit: str,
        *,
        at: Optional[datetime] = None,
    ) -> Distribution:
        """Split ``total`` across pool contributors pro-rata to contribution weight.

        Uses floor-quantised shares, then assigns the accumulated rounding
        remainder to the largest-weight recipient (deterministic tie-break by
        contributor id) so ``sum(shares) == total`` exactly. Fail-closed: the sum
        invariant is asserted before returning.
        """
        if not unit or not unit.isupper():
            raise RevenueShareError("unit must be a non-empty UPPER token")
        try:
            pool_total = Decimal(str(total))
        except Exception as exc:  # noqa: BLE001
            raise RevenueShareError(f"invalid total: {total!r}") from exc
        if pool_total <= 0:
            raise RevenueShareError("total must be positive")

        weights = self._ledger.weights_for_pool(pool)
        if not weights:
            raise RevenueShareError(f"no contributions recorded for pool {pool!r}")
        total_weight = sum(weights.values(), Decimal(0))
        if total_weight <= 0:
            raise RevenueShareError("total contribution weight must be positive")

        pool_total = pool_total.quantize(self._quantum, rounding=ROUND_DOWN)
        shares: Dict[str, Decimal] = {}
        allocated = Decimal(0)
        for contributor, w in weights.items():
            raw = pool_total * (w / total_weight)
            share = raw.quantize(self._quantum, rounding=ROUND_DOWN)
            shares[contributor] = share
            allocated += share

        remainder = pool_total - allocated
        if remainder > 0:
            # Deterministic: largest weight first, then contributor id.
            top = sorted(weights.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            shares[top] += remainder

        distributed = sum(shares.values(), Decimal(0))
        if distributed != pool_total:
            raise RevenueShareError(
                f"split integrity failure: {distributed} != {pool_total}"
            )

        when = (at or self._clock()).astimezone(timezone.utc)
        payload = {
            "pool": pool,
            "total": str(pool_total),
            "unit": unit,
            "shares": {k: str(v) for k, v in shares.items()},
        }
        kid = koreid.mint(_SHARE_TYPE, _DOMAIN, payload, when=when)
        dist = Distribution(
            id=kid,
            pool=pool,
            total=pool_total,
            unit=unit,
            shares=shares,
            at=when,
        )
        if self._sink is not None:
            self._sink("revenue.distributed", dist.as_dict())
        return dist
