"""Domain models for Data Residency & Sovereignty Intelligence.

Sovereignty scores use Decimal for exact arithmetic (never float drift).
Every authoritative report is LICK-signed downstream.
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
class DataAsset(_Base):
    """A data asset and its residency posture."""

    name: str
    namespace: str = "default"
    classification: str = "PUBLIC"
    region_of_record: str = Field(default="", alias="regionOfRecord")
    actual_regions: List[str] = Field(default_factory=list, alias="actualRegions")
    allowed_regions: List[str] = Field(default_factory=list, alias="allowedRegions")
    cross_border_flows: List[str] = Field(
        default_factory=list, alias="crossBorderFlows"
    )
    residency_policy: Optional[str] = Field(default=None, alias="residencyPolicy")


class ResidencySnapshot(_Base):
    assets: List[DataAsset] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class DimensionStatus(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


class AssetStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    WARN = "WARN"
    VIOLATION = "VIOLATION"


class DimensionResult(_Base):
    dimension: str
    score: Decimal
    status: DimensionStatus
    rationale: str


class AssetResidency(_Base):
    name: str
    namespace: str = "default"
    classification: str
    sovereignty_score: Decimal = Field(alias="sovereigntyScore")
    status: AssetStatus
    region_of_record: str = Field(alias="regionOfRecord")
    out_of_boundary_regions: List[str] = Field(
        default_factory=list, alias="outOfBoundaryRegions"
    )
    cross_border_regions: List[str] = Field(
        default_factory=list, alias="crossBorderRegions"
    )
    region_of_record_violation: bool = Field(alias="regionOfRecordViolation")
    requires_residency: bool = Field(alias="requiresResidency")
    policy_present: bool = Field(alias="policyPresent")
    policy_gap: bool = Field(alias="policyGap")
    region_unpinned: bool = Field(alias="regionUnpinned")
    residency: DimensionResult
    boundary: DimensionResult
    cross_border: DimensionResult = Field(alias="crossBorder")
    policy: DimensionResult
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class ResidencyReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    asset_count: int = Field(alias="assetCount")
    all_assets_compliant: bool = Field(alias="allAssetsCompliant")
    violation_count: int = Field(alias="violationCount")
    assets: List[AssetResidency] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
