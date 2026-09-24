"""Domain models for Licensing & Vendor Spend Intelligence.

Spend amounts and utilisation ratios use Decimal for exact arithmetic (never
float drift). Every authoritative report is LICK-signed downstream.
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
class Entitlement(_Base):
    """An entitlement (feature/tier) actually granted by a license."""

    name: str
    tier: str = "unknown"
    locked: bool = False


class ExpectedEntitlement(_Base):
    """An entitlement the vendor contract is expected to grant."""

    name: str
    tier: str = "unknown"
    required: bool = True


class License(_Base):
    """A SaaS/vendor license: seats, unit cost, renewal, and entitlements."""

    vendor: str
    name: str
    currency: str = "USD"
    seats_purchased: int = Field(default=0, alias="seatsPurchased")
    seats_active: int = Field(default=0, alias="seatsActive")
    seats_needed: int = Field(default=0, alias="seatsNeeded")
    unit_cost: Decimal = Field(default=Decimal("0"), alias="unitCost")
    billing_period: str = Field(default="monthly", alias="billingPeriod")
    renewal_in_days: int = Field(default=0, alias="renewalInDays")
    renewal_review_window_days: int = Field(default=0, alias="renewalReviewWindowDays")
    auto_renew: bool = Field(default=False, alias="autoRenew")
    committed: bool = False
    entitlements: List[Entitlement] = Field(default_factory=list)
    expected_entitlements: List[ExpectedEntitlement] = Field(
        default_factory=list, alias="expectedEntitlements"
    )


class SpendSnapshot(_Base):
    licenses: List[License] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class DimensionStatus(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


class LicenseStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class DimensionResult(_Base):
    dimension: str
    score: Decimal
    status: DimensionStatus
    rationale: str


class ContractRisk(_Base):
    missing_required: List[str] = Field(default_factory=list, alias="missingRequired")
    tier_changed: List[str] = Field(default_factory=list, alias="tierChanged")
    added: List[str] = Field(default_factory=list)
    locked_waste: List[str] = Field(default_factory=list, alias="lockedWaste")

    @property
    def has_risk(self) -> bool:
        return bool(
            self.missing_required
            or self.tier_changed
            or self.added
            or self.locked_waste
        )


class LicenseAssessment(_Base):
    vendor: str
    name: str
    currency: str
    license_score: Decimal = Field(alias="licenseScore")
    status: LicenseStatus
    renewal: DimensionResult
    utilisation: DimensionResult
    rightsizing: DimensionResult
    spend: DimensionResult
    contract: DimensionResult
    contract_risk: ContractRisk = Field(alias="contractRisk")


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class VendorSpendReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    license_count: int = Field(alias="licenseCount")
    all_licenses_healthy: bool = Field(alias="allLicensesHealthy")
    failing_count: int = Field(alias="failingCount")
    licenses: List[LicenseAssessment] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
