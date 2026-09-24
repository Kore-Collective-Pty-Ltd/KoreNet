"""Domain models for Platform FinOps Intelligence. Money is Decimal, never float."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class ResourceUsage(_Base):
    resource_id: str = Field(alias="resourceId")
    resource_type: str = Field(default="", alias="resourceType")
    region: str = ""
    sku: str = ""
    monthly_cost: Decimal = Field(default=Decimal("0"), alias="monthlyCost")
    cpu_util_p95: float = Field(default=0.0, alias="cpuUtilP95")  # 0..1
    mem_util_p95: float = Field(default=0.0, alias="memUtilP95")  # 0..1
    idle_hours: float = Field(default=0.0, alias="idleHours")  # hours in month
    hours_in_month: float = Field(default=730.0, alias="hoursInMonth")


class CostRecord(_Base):
    service: str
    day: date = Field(default_factory=date.today)
    amount: Decimal = Decimal("0")
    currency: str = "USD"


class Budget(_Base):
    scope: str
    monthly_limit: Decimal = Field(alias="monthlyLimit")
    spent: Decimal = Decimal("0")
    day_of_month: int = Field(default=1, alias="dayOfMonth")
    days_in_month: int = Field(default=30, alias="daysInMonth")


class Commitment(_Base):
    scope: str = "subscription"
    covered_spend: Decimal = Field(default=Decimal("0"), alias="coveredSpend")
    on_demand_spend: Decimal = Field(default=Decimal("0"), alias="onDemandSpend")


class FinOpsSnapshot(_Base):
    resources: List[ResourceUsage] = Field(default_factory=list)
    costs: List[CostRecord] = Field(default_factory=list)
    budgets: List[Budget] = Field(default_factory=list)
    commitments: List[Commitment] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class RightsizeAction(str, Enum):
    KEEP = "KEEP"
    DOWNSIZE = "DOWNSIZE"
    DEALLOCATE = "DEALLOCATE"


class RightsizingRec(_Base):
    resource_id: str = Field(alias="resourceId")
    current_sku: str = Field(alias="currentSku")
    action: RightsizeAction
    est_monthly_saving: Decimal = Field(alias="estMonthlySaving")
    confidence: float
    rationale: str


class IdleResource(_Base):
    resource_id: str = Field(alias="resourceId")
    idle_fraction: float = Field(alias="idleFraction")
    est_monthly_waste: Decimal = Field(alias="estMonthlyWaste")


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class CostAnomaly(_Base):
    service: str
    day: date
    expected: Decimal
    actual: Decimal
    deviation_ratio: float = Field(alias="deviationRatio")
    severity: Severity


class BudgetStatus(_Base):
    scope: str
    spent: Decimal
    limit: Decimal
    forecast_end_of_month: Decimal = Field(alias="forecastEndOfMonth")
    utilization: float
    breach_forecast: bool = Field(alias="breachForecast")


class CommitmentGap(_Base):
    scope: str
    coverage: float
    on_demand_spend: Decimal = Field(alias="onDemandSpend")
    recommended_commitment: Decimal = Field(alias="recommendedCommitment")


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class FinOpsReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    reporting_currency: str = Field(alias="reportingCurrency")
    total_monthly_cost: Decimal = Field(alias="totalMonthlyCost")
    potential_monthly_savings: Decimal = Field(alias="potentialMonthlySavings")
    rightsizing: List[RightsizingRec] = Field(default_factory=list)
    idle_resources: List[IdleResource] = Field(
        default_factory=list, alias="idleResources"
    )
    anomalies: List[CostAnomaly] = Field(default_factory=list)
    budgets: List[BudgetStatus] = Field(default_factory=list)
    commitment_gaps: List[CommitmentGap] = Field(
        default_factory=list, alias="commitmentGaps"
    )
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
