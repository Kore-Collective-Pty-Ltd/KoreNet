"""Predictive gap detection (Phase 4).

Deterministic early-warning: before a workflow instance's hard deadline turns a
missing mandated event into a GAP, flag instances that are *on track to breach*.
No LLM, no floating-point control logic — the risk level is a pure function of
integer elapsed-time ratios (basis points of the deadline) and the count of
still-missing mandated events.

    OK          — complete, or comfortably inside the safe window.
    AT_RISK     — past the warn fraction of the deadline with events still missing.
    LIKELY_GAP  — past the critical fraction; a GAP is imminent absent new events.

This complements the engine's terminal PENDING/GAP verdicts by surfacing the
*trajectory* while there is still time to intervene.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Optional, Sequence, Tuple

from .models import ExpectationRule, ObservedEvent

FORECAST_EVENT = "korenet.compliance.gap.forecast.v1"

# Warn at 60% of the deadline elapsed, critical at 85%. Integer basis points keep
# the classification exact and reproducible (10000 bps == 100%).
DEFAULT_WARN_BPS = 6000
DEFAULT_CRITICAL_BPS = 8500


class RiskLevel(str, enum.Enum):
    OK = "OK"
    AT_RISK = "AT_RISK"
    LIKELY_GAP = "LIKELY_GAP"


@dataclass(frozen=True)
class GapForecast:
    """Immutable, auditable early-warning for one workflow instance."""

    workflow_type: str
    correlation_id: str
    risk: RiskLevel
    elapsed_seconds: int
    deadline_seconds: int
    seconds_to_deadline: int
    elapsed_bps: int
    missing: Tuple[str, ...]
    detail: str
    at: str

    def to_dict(self) -> Dict[str, object]:
        return {
            "workflowType": self.workflow_type,
            "correlationId": self.correlation_id,
            "risk": self.risk.value,
            "elapsedSeconds": self.elapsed_seconds,
            "deadlineSeconds": self.deadline_seconds,
            "secondsToDeadline": self.seconds_to_deadline,
            "elapsedBps": self.elapsed_bps,
            "missing": list(self.missing),
            "detail": self.detail,
            "at": self.at,
        }


class GapForecaster:
    """Assesses breach trajectory for an open workflow instance."""

    def __init__(
        self,
        warn_bps: int = DEFAULT_WARN_BPS,
        critical_bps: int = DEFAULT_CRITICAL_BPS,
    ) -> None:
        warn = max(0, min(10000, int(warn_bps)))
        crit = max(0, min(10000, int(critical_bps)))
        # Critical must not be below warn — clamp to keep the ordering sane.
        self._warn_bps = warn
        self._critical_bps = max(warn, crit)

    @property
    def warn_bps(self) -> int:
        return self._warn_bps

    @property
    def critical_bps(self) -> int:
        return self._critical_bps

    def assess(
        self,
        rule: ExpectationRule,
        events: Sequence[ObservedEvent],
        now: Optional[datetime] = None,
    ) -> GapForecast:
        now = now or datetime.now(timezone.utc)

        first_seen: Dict[str, datetime] = {}
        correlation_id = ""
        for ev in events:
            correlation_id = correlation_id or ev.correlation_id
            prev = first_seen.get(ev.event_type)
            if prev is None or ev.occurred_at < prev:
                first_seen[ev.event_type] = ev.occurred_at

        required = set(rule.required)
        missing = tuple(sorted(required - set(first_seen.keys())))
        window_start = min(first_seen.values()) if first_seen else now
        elapsed = int((now - window_start).total_seconds())
        elapsed = max(0, elapsed)
        deadline = rule.deadline_seconds
        seconds_to_deadline = deadline - elapsed
        elapsed_bps = (elapsed * 10000) // deadline if deadline > 0 else 10000

        if not missing:
            risk = RiskLevel.OK
            detail = "all mandated events present; not at risk"
        elif elapsed_bps >= self._critical_bps:
            risk = RiskLevel.LIKELY_GAP
            detail = (
                f"{elapsed_bps / 100:.0f}% of deadline elapsed with "
                f"{list(missing)} still missing; GAP imminent"
            )
        elif elapsed_bps >= self._warn_bps:
            risk = RiskLevel.AT_RISK
            detail = (
                f"{elapsed_bps / 100:.0f}% of deadline elapsed with "
                f"{list(missing)} still missing"
            )
        else:
            risk = RiskLevel.OK
            detail = (
                f"inside safe window ({elapsed_bps / 100:.0f}% of deadline); "
                f"awaiting {list(missing)}"
            )

        return GapForecast(
            workflow_type=rule.workflow_type,
            correlation_id=correlation_id,
            risk=risk,
            elapsed_seconds=elapsed,
            deadline_seconds=deadline,
            seconds_to_deadline=seconds_to_deadline,
            elapsed_bps=elapsed_bps,
            missing=missing,
            detail=detail,
            at=now.isoformat(),
        )


def build_forecast_envelope(forecast: GapForecast) -> Dict[str, object]:
    """Deterministic event envelope for an at-risk / likely-gap forecast."""
    severity = "HIGH" if forecast.risk is RiskLevel.LIKELY_GAP else "MEDIUM"
    return {
        "eventType": FORECAST_EVENT,
        "severity": severity,
        "source": "event-compliance-monitor",
        "topic": "korenet-compliance-errors",
        "correlationId": forecast.correlation_id,
        "timestampUtc": forecast.at,
        "forecast": forecast.to_dict(),
    }
