"""Event-sourced reputation & trust scoring for KoreNet (E008).

Behaviour-earned, multi-dimensional reputation derived from an append-only event
log. Every input is KoreID-anchored and (in production) chain-sourced, so scores
are tamper-evident and explainable (E021). Scoring uses exponential time-decay so
recent behaviour weighs more than distant history, and fraud-flagged events apply
a penalty rather than being silently dropped (NO_SILENT_FAILURES).

Pure standard library, deterministic, fail-closed. Uses ``decimal.Decimal`` so
scores are exact and reproducible.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, getcontext
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "ReputationError",
    "ReputationEvent",
    "ReputationEngine",
    "DIMENSIONS",
]

getcontext().prec = 34

_TYPE = "REP"
_DOMAIN = "TRUST"

# The governed reputation dimensions (E008). Extendable via constructor.
DIMENSIONS = ("payment", "governance", "delivery")

_HALF_LIFE_DAYS = Decimal("90")  # decay half-life
_MAX_SCORE = Decimal("1000")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ReputationError(Exception):
    """Raised on invalid reputation input. Fail-closed."""


@dataclass(frozen=True)
class ReputationEvent:
    """A single scored behaviour observation."""

    id: str
    subject: str
    dimension: str
    weight: Decimal  # positive = good behaviour, negative = bad
    at: datetime
    fraud_flag: bool = False
    note: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "subject": self.subject,
            "dimension": self.dimension,
            "weight": str(self.weight),
            "at": self.at.isoformat(),
            "fraud_flag": self.fraud_flag,
            "note": self.note,
        }


class ReputationEngine:
    """Deterministic, time-decayed, multi-dimensional reputation scorer."""

    def __init__(
        self,
        *,
        dimensions: Sequence[str] = DIMENSIONS,
        half_life_days: Decimal = _HALF_LIFE_DAYS,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if not dimensions:
            raise ReputationError("at least one dimension required")
        if half_life_days <= 0:
            raise ReputationError("half_life_days must be positive")
        self._dimensions = tuple(dimensions)
        self._half_life = Decimal(half_life_days)
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._events: List[ReputationEvent] = []

    @property
    def dimensions(self) -> Sequence[str]:
        return self._dimensions

    def record(
        self,
        subject: str,
        dimension: str,
        weight: Any,
        *,
        fraud_flag: bool = False,
        note: str = "",
        at: Optional[datetime] = None,
    ) -> ReputationEvent:
        koreid.validate(subject)
        if dimension not in self._dimensions:
            raise ReputationError(f"unknown reputation dimension: {dimension!r}")
        try:
            w = Decimal(str(weight))
        except Exception as exc:  # noqa: BLE001
            raise ReputationError(f"invalid weight: {weight!r}") from exc
        when = (at or self._clock()).astimezone(timezone.utc)
        payload = {
            "subject": subject,
            "dimension": dimension,
            "weight": str(w),
            "fraud_flag": fraud_flag,
        }
        kid = koreid.mint(_TYPE, _DOMAIN, payload, when=when)
        ev = ReputationEvent(
            id=kid,
            subject=subject,
            dimension=dimension,
            weight=w,
            at=when,
            fraud_flag=fraud_flag,
            note=note,
        )
        self._events.append(ev)
        if self._sink is not None:
            self._sink("reputation.recorded", ev.as_dict())
        return ev

    def _decay(self, event_at: datetime, now: datetime) -> Decimal:
        age_days = Decimal(str((now - event_at).total_seconds())) / Decimal("86400")
        if age_days <= 0:
            return Decimal(1)
        # 0.5 ** (age / half_life), computed with Decimal ln/exp.
        exponent = -(age_days / self._half_life) * Decimal("0.6931471805599453")
        return exponent.exp()

    def score(self, subject: str, *, at: Optional[datetime] = None) -> Dict[str, Any]:
        """Compute the decayed, fraud-penalised reputation of ``subject``.

        Returns per-dimension scores and an overall score, both clamped to
        [0, 1000], plus the count of contributing events for explainability.
        """
        koreid.validate(subject)
        now = (at or self._clock()).astimezone(timezone.utc)
        per_dim: Dict[str, Decimal] = {d: Decimal(0) for d in self._dimensions}
        counts: Dict[str, int] = {d: 0 for d in self._dimensions}

        for ev in self._events:
            if ev.subject != subject:
                continue
            decay = self._decay(ev.at, now)
            contribution = ev.weight * decay
            if ev.fraud_flag:
                # Fraud-flagged events apply a doubled negative penalty.
                contribution = -abs(contribution) * Decimal(2)
            per_dim[ev.dimension] += contribution
            counts[ev.dimension] += 1

        def _clamp(v: Decimal) -> Decimal:
            v = max(Decimal(0), min(_MAX_SCORE, v))
            return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        dim_scores = {d: _clamp(per_dim[d]) for d in self._dimensions}
        overall_raw = sum(per_dim.values()) / Decimal(len(self._dimensions))
        return {
            "subject": subject,
            "overall": str(_clamp(overall_raw)),
            "dimensions": {d: str(dim_scores[d]) for d in self._dimensions},
            "event_counts": counts,
            "as_of": now.isoformat(),
        }

    def history(self, subject: str) -> List[Dict[str, Any]]:
        koreid.validate(subject)
        return [e.as_dict() for e in self._events if e.subject == subject]
