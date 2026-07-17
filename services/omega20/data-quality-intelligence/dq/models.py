"""Domain models for Data Quality Intelligence.

Scores and fractions use Decimal for exact arithmetic (never float drift).
Freshness age is in hours; fractions are 0..1.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class ColumnProfile(_Base):
    """Observed profile of a single column."""

    name: str
    row_count: int = Field(default=0, alias="rowCount")
    null_count: int = Field(default=0, alias="nullCount")
    distinct_count: int = Field(default=0, alias="distinctCount")
    duplicate_count: int = Field(default=0, alias="duplicateCount")
    dtype: str = ""
    # Optional baselines for drift detection.
    expected_dtype: Optional[str] = Field(default=None, alias="expectedDtype")
    baseline_null_fraction: Optional[float] = Field(
        default=None, alias="baselineNullFraction"
    )


class DatasetProfile(_Base):
    """A dataset's freshness + per-column profiles."""

    name: str
    source: str = "unknown"
    row_count: int = Field(default=0, alias="rowCount")
    age_hours: float = Field(default=0.0, alias="ageHours")
    freshness_sla_hours: float = Field(default=24.0, alias="freshnessSlaHours")
    columns: List[ColumnProfile] = Field(default_factory=list)


class DataQualitySnapshot(_Base):
    datasets: List[DatasetProfile] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class FreshnessState(str, Enum):
    FRESH = "FRESH"
    STALE = "STALE"


class ColumnIssue(str, Enum):
    OK = "OK"
    INCOMPLETE = "INCOMPLETE"
    DUPLICATE = "DUPLICATE"
    NULL_SPIKE = "NULL_SPIKE"
    SCHEMA_DRIFT = "SCHEMA_DRIFT"


class ColumnFinding(_Base):
    column: str
    issue: ColumnIssue
    null_fraction: Decimal = Field(alias="nullFraction")
    duplicate_fraction: Decimal = Field(alias="duplicateFraction")
    rationale: str


class DatasetReport(_Base):
    dataset: str
    source: str
    freshness_state: FreshnessState = Field(alias="freshnessState")
    age_hours: Decimal = Field(alias="ageHours")
    sla_hours: Decimal = Field(alias="slaHours")
    completeness_score: Decimal = Field(alias="completenessScore")
    uniqueness_score: Decimal = Field(alias="uniquenessScore")
    validity_score: Decimal = Field(alias="validityScore")
    overall_score: Decimal = Field(alias="overallScore")
    healthy: bool
    findings: List[ColumnFinding] = Field(default_factory=list)


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    correlation_id: str = Field(alias="correlationId")


class DataQualityReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(alias="generatedAt")
    dataset_count: int = Field(alias="datasetCount")
    all_healthy: bool = Field(alias="allHealthy")
    datasets: List[DatasetReport] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[dict] = Field(default=None, alias="lickSignature")
