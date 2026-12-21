"""Economic intelligence: risk engine & ecosystem health for KoreNet (E056 / E059).

  * ``RiskEngine`` + ``CircuitBreaker`` (E056) -- scores risk signals against
    governed thresholds and trips a fail-closed circuit breaker when a CRITICAL
    threshold is breached (feeding the kill-switch / PNR posture). While tripped,
    ``guard()`` raises, halting value-moving operations until an operator resets it.
  * ``EcosystemHealth`` (E059) -- a composite, explainable health index over
    weighted sub-scores (liquidity, participation, reconciliation, agent health),
    each normalised to [0, 100].

Pure standard library, deterministic, exact ``Decimal`` maths, fail-closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "RiskError",
    "RiskThreshold",
    "RiskSignal",
    "CircuitBreaker",
    "RiskEngine",
    "HealthError",
    "EcosystemHealth",
]

_DOMAIN = "INTEL"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# E056 - Risk management & circuit breakers
# ---------------------------------------------------------------------------


class RiskError(Exception):
    """Raised on any risk-engine rule violation or when the breaker is tripped."""


@dataclass(frozen=True)
class RiskThreshold:
    """A governed threshold for a named risk signal."""

    signal: str
    warn_at: Decimal
    critical_at: Decimal

    def __post_init__(self) -> None:
        if self.warn_at > self.critical_at:
            raise RiskError("warn_at must be <= critical_at")


@dataclass(frozen=True)
class RiskSignal:
    """An observed risk value and its classified level."""

    signal: str
    value: Decimal
    level: str  # OK | WARN | CRITICAL
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "signal": self.signal,
            "value": str(self.value),
            "level": self.level,
            "at": self.at.isoformat(),
        }


class CircuitBreaker:
    """A fail-closed breaker: once tripped, guarded operations are blocked."""

    def __init__(self) -> None:
        self._tripped = False
        self._reason = ""

    @property
    def tripped(self) -> bool:
        return self._tripped

    @property
    def reason(self) -> str:
        return self._reason

    def trip(self, reason: str) -> None:
        self._tripped = True
        self._reason = reason or "tripped"

    def reset(self) -> None:
        self._tripped = False
        self._reason = ""

    def guard(self) -> None:
        if self._tripped:
            raise RiskError(f"circuit breaker tripped: {self._reason}")


class RiskEngine:
    """Classifies risk signals and trips the breaker on CRITICAL breaches."""

    def __init__(
        self,
        thresholds: Sequence[RiskThreshold],
        *,
        breaker: Optional[CircuitBreaker] = None,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._thresholds = {t.signal: t for t in thresholds}
        if len(self._thresholds) != len(thresholds):
            raise RiskError("duplicate threshold signal")
        self._breaker = breaker or CircuitBreaker()
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._signals: List[RiskSignal] = []

    @property
    def breaker(self) -> CircuitBreaker:
        return self._breaker

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def observe(self, signal: str, value: Any) -> RiskSignal:
        threshold = self._thresholds.get(signal)
        if threshold is None:
            raise RiskError(f"unknown risk signal: {signal!r}")
        v = Decimal(str(value))
        if v >= threshold.critical_at:
            level = "CRITICAL"
        elif v >= threshold.warn_at:
            level = "WARN"
        else:
            level = "OK"
        rec = RiskSignal(signal, v, level, self._clock().astimezone(timezone.utc))
        self._signals.append(rec)
        self._emit("risk.observed", rec.as_dict())
        if level == "CRITICAL":
            self._breaker.trip(f"{signal}={v} >= {threshold.critical_at}")
            self._emit(
                "risk.breach",
                {
                    "signal": signal,
                    "value": str(v),
                    "threshold": str(threshold.critical_at),
                },
            )
        return rec

    def guard(self) -> None:
        """Fail-closed gate for value-moving operations."""
        self._breaker.guard()

    def signals(self) -> List[Dict[str, Any]]:
        return [s.as_dict() for s in self._signals]


# ---------------------------------------------------------------------------
# E059 - Ecosystem health scoring
# ---------------------------------------------------------------------------


class HealthError(Exception):
    """Raised on any ecosystem-health rule violation. Fail-closed."""


class EcosystemHealth:
    """Composite, explainable ecosystem health index over weighted sub-scores."""

    def __init__(self, weights: Mapping[str, Any]) -> None:
        if not weights:
            raise HealthError("at least one weighted dimension required")
        parsed = {k: Decimal(str(v)) for k, v in weights.items()}
        for k, w in parsed.items():
            if w < 0:
                raise HealthError(f"weight for {k!r} must be non-negative")
        total = sum(parsed.values(), Decimal(0))
        if total <= 0:
            raise HealthError("weights must sum to a positive value")
        self._weights = parsed
        self._total_weight = total

    def score(self, sub_scores: Mapping[str, Any]) -> Dict[str, Any]:
        """Compute the weighted overall health in [0, 100].

        Every weighted dimension must be supplied (fail-closed -- a missing input
        is not silently treated as zero). Each sub-score is clamped to [0, 100].
        """
        missing = set(self._weights) - set(sub_scores)
        if missing:
            raise HealthError(f"missing sub-scores: {sorted(missing)}")

        contributions: Dict[str, str] = {}
        weighted_sum = Decimal(0)
        for dim, weight in self._weights.items():
            raw = Decimal(str(sub_scores[dim]))
            clamped = max(Decimal(0), min(Decimal(100), raw))
            contributions[dim] = str(clamped)
            weighted_sum += clamped * weight

        overall = (weighted_sum / self._total_weight).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if overall >= Decimal("80"):
            status = "HEALTHY"
        elif overall >= Decimal("50"):
            status = "DEGRADED"
        else:
            status = "CRITICAL"
        return {
            "overall": str(overall),
            "status": status,
            "dimensions": contributions,
        }
