"""Auto-hold recommendation on money-movement workflows (Phase 4).

SHADOW-MODE ONLY. When a control GAP lands on a money-movement workflow (or a
LIKELY_GAP forecast does), the monitor *recommends* a hold: it emits a proposal
carrying the gated runbook id and the exact confirmation phrase a human / gated
actor must supply to act on it. It NEVER holds, blocks, reverses, freezes, or
executes anything itself.

This is the doctrine-critical module: KoreNet forbids this service from any
financial or state execution. The recommendation is an auditable *signal*; the
actual hold (if any) is performed only by the runbook-executor after the
confirmation-phrase + PNR-preflight gate. Fail-closed: a control gap on money
movement always produces a recommendation (never silently ignored).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, FrozenSet, Optional

from .models import ControlCheck, Verdict
from .predictive import GapForecast, RiskLevel

HOLD_EVENT = "korenet.compliance.hold.recommended.v1"
HOLD_RUNBOOK = "RB-COMPLIANCE-PAYMENT-HOLD-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {HOLD_RUNBOOK}"

# Workflows that move money. A control gap on any of these is the trigger for a
# hold recommendation; non-money workflows still fan out a GAP but do not solicit
# a hold.
MONEY_WORKFLOWS: FrozenSet[str] = frozenset(
    {"payment", "settlement", "cross_border", "vault_withdrawal"}
)


@dataclass(frozen=True)
class HoldRecommendation:
    """Immutable, auditable hold *proposal* — never an execution."""

    workflow_type: str
    correlation_id: str
    trigger: str  # "GAP" | "LIKELY_GAP"
    reason: str
    runbook_id: str
    confirmation_phrase: str
    missing: tuple
    at: str

    def to_dict(self) -> Dict[str, object]:
        return {
            "workflowType": self.workflow_type,
            "correlationId": self.correlation_id,
            "trigger": self.trigger,
            "reason": self.reason,
            "runbookId": self.runbook_id,
            "confirmationPhrase": self.confirmation_phrase,
            "missing": list(self.missing),
            "executionMode": "recommendation-only/shadow",
            "at": self.at,
        }


class HoldRecommender:
    """Turns money-workflow control gaps into gated hold recommendations."""

    def __init__(self, money_workflows: Optional[FrozenSet[str]] = None) -> None:
        self._money = (
            money_workflows if money_workflows is not None else MONEY_WORKFLOWS
        )

    @property
    def money_workflows(self) -> FrozenSet[str]:
        return frozenset(self._money)

    def is_money_workflow(self, workflow_type: str) -> bool:
        return workflow_type in self._money

    def recommend(
        self, check: ControlCheck, now: Optional[datetime] = None
    ) -> Optional[HoldRecommendation]:
        """Recommend a hold for a confirmed GAP on a money workflow."""
        if check.verdict is not Verdict.GAP:
            return None
        if check.workflow_type not in self._money:
            return None
        now = now or datetime.now(timezone.utc)
        return HoldRecommendation(
            workflow_type=check.workflow_type,
            correlation_id=check.correlation_id,
            trigger="GAP",
            reason=(
                f"control GAP on money workflow {check.workflow_type!r}: "
                f"{check.detail}"
            ),
            runbook_id=HOLD_RUNBOOK,
            confirmation_phrase=CONFIRMATION_PHRASE,
            missing=check.missing,
            at=now.isoformat(),
        )

    def recommend_from_forecast(
        self, forecast: GapForecast, now: Optional[datetime] = None
    ) -> Optional[HoldRecommendation]:
        """Pre-emptive hold recommendation for a LIKELY_GAP money forecast."""
        if forecast.risk is not RiskLevel.LIKELY_GAP:
            return None
        if forecast.workflow_type not in self._money:
            return None
        now = now or datetime.now(timezone.utc)
        return HoldRecommendation(
            workflow_type=forecast.workflow_type,
            correlation_id=forecast.correlation_id,
            trigger="LIKELY_GAP",
            reason=(
                f"predicted GAP on money workflow {forecast.workflow_type!r}: "
                f"{forecast.detail}"
            ),
            runbook_id=HOLD_RUNBOOK,
            confirmation_phrase=CONFIRMATION_PHRASE,
            missing=forecast.missing,
            at=now.isoformat(),
        )


def build_hold_envelope(rec: HoldRecommendation) -> Dict[str, object]:
    """Deterministic event envelope for a hold recommendation."""
    return {
        "eventType": HOLD_EVENT,
        "severity": "CRITICAL",
        "source": "event-compliance-monitor",
        "topic": "korenet-compliance-errors",
        "correlationId": rec.correlation_id,
        "timestampUtc": rec.at,
        "hold": rec.to_dict(),
    }
