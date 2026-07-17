"""Domain models for SLO / Error-Budget Intelligence.

Ratios and error-budget quantities use Decimal for exact arithmetic (never
float drift). Event counts are integers.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class BurnObservation(_Base):
    """A short measurement window used for multi-window burn-rate alerting."""

    window: str = Field(default="1h")  # human label e.g. "5m", "1h", "6h"
    hours: float = 1.0
    total_events: int = Field(default=0, alias="totalEvents")
    bad_events: int = Field(default=0, alias="badEvents")


class SloSpec(_Base):
    """An SLO definition plus its observed events over the compliance window."""

    slo_name: str = Field(alias="sloName")
    sli: str = Field(default="availability")  # availability | latency | quality | ...
    service: str = ""
    objective: Decimal = Field(default=Decimal("0.999"))  # success target 0..1
    window_days: int = Field(default=30, alias="windowDays")
    # Aggregate observations so far in the current compliance window.
    total_events: int = Field(default=0, alias="totalEvents")
    bad_events: int = Field(default=0, alias="badEvents")
    elapsed_hours: float = Field(default=0.0, alias="elapsedHours")
    # Optional short windows for burn-rate alerting.
    burn_windows: List[BurnObservation] = Field(
        default_factory=list, alias="burnWindows"
    )


class SloSnapshot(_Base):
    slos: List[SloSpec] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ErrorBudgetStatus(_Base):
    slo_name: str = Field(alias="sloName")
    sli: str
    objective: Decimal
    window_days: int = Field(alias="windowDays")
    total_events: int = Field(alias="totalEvents")
    bad_events: int = Field(alias="badEvents")
    allowed_bad: Decimal = Field(alias="allowedBad")
    observed_success_ratio: Decimal = Field(alias="observedSuccessRatio")
    budget_consumed_fraction: Decimal = Field(alias="budgetConsumedFraction")
    budget_remaining_fraction: Decimal = Field(alias="budgetRemainingFraction")
    compliant: bool
    exhausted: bool


class BurnRate(_Base):
    slo_name: str = Field(alias="sloName")
    window: str
    observed_error_rate: Decimal = Field(alias="observedErrorRate")
    allowed_error_rate: Decimal = Field(alias="allowedErrorRate")
    burn_rate: Decimal = Field(alias="burnRate")
    severity: Severity
    threshold_exceeded: bool = Field(alias="thresholdExceeded")


class BudgetForecast(_Base):
    slo_name: str = Field(alias="sloName")
    current_burn_rate: Decimal = Field(alias="currentBurnRate")
    budget_consumed_fraction: Decimal = Field(alias="budgetConsumedFraction")
    hours_to_exhaustion: Optional[Decimal] = Field(
        default=None, alias="hoursToExhaustion"
    )
    exhaustion_within_window: bool = Field(alias="exhaustionWithinWindow")
    projected_end_consumption: Decimal = Field(alias="projectedEndConsumption")


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class SloReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    slo_count: int = Field(alias="sloCount")
    overall_compliant: bool = Field(alias="overallCompliant")
    error_budgets: List[ErrorBudgetStatus] = Field(
        default_factory=list, alias="errorBudgets"
    )
    burn_rates: List[BurnRate] = Field(default_factory=list, alias="burnRates")
    forecasts: List[BudgetForecast] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
