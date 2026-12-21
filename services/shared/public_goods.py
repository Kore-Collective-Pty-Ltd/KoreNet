"""Civilizational layer: public goods & prosperity dividend for KoreNet.

Covers Genesis Block 07 enhancements E063 / E064:

  * ``QuadraticFund`` (E063) -- quadratic funding for the commons. Contributions
    are pooled per project; the matching allocation is proportional to the SQUARE
    of the sum of square-roots of individual contributions, which rewards breadth
    of support (many small backers) over concentration (a single whale). The match
    pool is split across projects and never exceeds the pool (exact-sum invariant).
  * ``ProsperityDividend`` (E064) -- distributes a surplus dividend to eligible
    participants. Only realised surplus can be distributed (sustainability gate);
    the split is equal-share with a deterministic remainder rule so it sums exactly.

Pure standard library, deterministic, exact ``Decimal`` money, fail-closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal, getcontext
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "PublicGoodsError",
    "QuadraticFund",
    "ProsperityDividend",
]

getcontext().prec = 34

_DOMAIN = "COMMONS"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PublicGoodsError(Exception):
    """Raised on any public-goods rule violation. Fail-closed."""


def _dsqrt(value: Decimal) -> Decimal:
    """Exact-enough Decimal square root (Decimal.sqrt at the configured precision)."""
    if value < 0:
        raise PublicGoodsError("cannot sqrt a negative value")
    return value.sqrt()


class QuadraticFund:
    """Quadratic funding allocator for the commons (E063)."""

    def __init__(
        self,
        *,
        quantum: Decimal = Decimal("0.01"),
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if quantum <= 0:
            raise PublicGoodsError("quantum must be positive")
        self._quantum = quantum
        self._clock = clock or _utcnow
        self._sink = event_sink
        # project -> {contributor: total_amount}
        self._contribs: Dict[str, Dict[str, Decimal]] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def contribute(self, project: str, backer: str, amount: Any) -> None:
        if not project:
            raise PublicGoodsError("project is required")
        koreid.validate(backer)
        value = Decimal(str(amount))
        if value <= 0:
            raise PublicGoodsError("contribution must be positive")
        proj = self._contribs.setdefault(project, {})
        proj[backer] = proj.get(backer, Decimal(0)) + value
        self._emit(
            "commons.contributed",
            {"project": project, "backer": backer, "amount": str(value)},
        )

    def _weight(self, project: str) -> Decimal:
        """Quadratic-funding weight = (sum of sqrt(contribution))**2."""
        contribs = self._contribs.get(project, {})
        s = sum((_dsqrt(v) for v in contribs.values()), Decimal(0))
        return s * s

    def allocate(self, match_pool: Any) -> Dict[str, Any]:
        """Split ``match_pool`` across projects proportional to quadratic weight.

        Floor-quantised shares with the rounding remainder assigned to the
        highest-weight project (deterministic tie-break by project id), so the
        allocation sums to the pool exactly.
        """
        pool = Decimal(str(match_pool))
        if pool <= 0:
            raise PublicGoodsError("match pool must be positive")
        if not self._contribs:
            raise PublicGoodsError("no contributions to match")
        pool = pool.quantize(self._quantum, rounding=ROUND_DOWN)

        weights = {p: self._weight(p) for p in self._contribs}
        total_weight = sum(weights.values(), Decimal(0))
        if total_weight <= 0:
            raise PublicGoodsError("total quadratic weight must be positive")

        shares: Dict[str, Decimal] = {}
        allocated = Decimal(0)
        for project, w in weights.items():
            share = (pool * (w / total_weight)).quantize(
                self._quantum, rounding=ROUND_DOWN
            )
            shares[project] = share
            allocated += share

        remainder = pool - allocated
        if remainder > 0:
            top = sorted(weights.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            shares[top] += remainder

        if sum(shares.values(), Decimal(0)) != pool:
            raise PublicGoodsError("allocation integrity failure")

        kid = koreid.mint(
            "QFUND",
            _DOMAIN,
            {"pool": str(pool), "shares": {k: str(v) for k, v in shares.items()}},
        )
        result = {
            "id": kid,
            "pool": str(pool),
            "shares": {k: str(v) for k, v in shares.items()},
        }
        self._emit("commons.matched", result)
        return result


class ProsperityDividend:
    """Distributes realised surplus as an equal-share prosperity dividend (E064)."""

    def __init__(
        self,
        *,
        quantum: Decimal = Decimal("0.01"),
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if quantum <= 0:
            raise PublicGoodsError("quantum must be positive")
        self._quantum = quantum
        self._clock = clock or _utcnow
        self._sink = event_sink

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def distribute(
        self,
        period: str,
        surplus: Any,
        recipients: Sequence[str],
    ) -> Dict[str, Any]:
        """Split realised ``surplus`` equally across ``recipients``.

        Sustainability gate: only a positive realised surplus may be distributed.
        Equal floor shares with the remainder to the lexicographically-first
        recipient so the payout sums exactly to the surplus.
        """
        if not period:
            raise PublicGoodsError("period is required")
        value = Decimal(str(surplus))
        if value <= 0:
            raise PublicGoodsError(
                "only a positive realised surplus can be distributed"
            )
        if not recipients:
            raise PublicGoodsError("at least one recipient required")
        for r in recipients:
            koreid.validate(r)
        if len(set(recipients)) != len(recipients):
            raise PublicGoodsError("duplicate recipient")

        value = value.quantize(self._quantum, rounding=ROUND_DOWN)
        n = Decimal(len(recipients))
        base = (value / n).quantize(self._quantum, rounding=ROUND_DOWN)
        shares: Dict[str, Decimal] = {r: base for r in recipients}
        allocated = base * len(recipients)
        remainder = value - allocated
        if remainder > 0:
            first = sorted(recipients)[0]
            shares[first] += remainder

        if sum(shares.values(), Decimal(0)) != value:
            raise PublicGoodsError("dividend integrity failure")

        kid = koreid.mint(
            "DIVID",
            _DOMAIN,
            {
                "period": period,
                "surplus": str(value),
                "shares": {k: str(v) for k, v in shares.items()},
            },
        )
        result = {
            "id": kid,
            "period": period,
            "surplus": str(value),
            "shares": {k: str(v) for k, v in shares.items()},
        }
        self._emit("dividend.distributed", result)
        return result
