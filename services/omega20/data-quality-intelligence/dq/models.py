"""Domain models for Data Quality Intelligence.

Ratios use Decimal for exact arithmetic (never float drift). Counts are ints.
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
class ColumnProfile(_Base):
    name: str
    dtype: str = ""
    total_count: int = Field(default=0, alias="totalCount")
    null_count: int = Field(default=0, alias="nullCount")
    distinct_count: int = Field(default=0, alias="distinctCount")
    expected_dtype: Optional[str] = Field(default=None, alias="expectedDtype")
    is_key: bool = Field(default=False, alias="isKey")


class DatasetProfile(_Base):
    dataset: str
    source: str = ""
    row_count: int = Field(default=0, alias="rowCount")
    expected_row_count: Optional[int] = Field(default=None, alias="expectedRowCount")
    last_updated: Optional[datetime] = Field(default=None, alias="lastUpdated")
    as_of: Optional[datetime] = Field(default=None, alias="asOf")
    expected_interval_minutes: int = Field(
        default=1440, alias="expectedIntervalMinutes"
    )
    columns: List[ColumnProfile] = Field(default_factory=list)


class DataQualitySnapshot(_Base):
    datasets: List[DatasetProfile] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class FreshnessStatus(_Base):
    dataset: str
    age_minutes: Decimal = Field(alias="ageMinutes")
    expected_interval_minutes: int = Field(alias="expectedIntervalMinutes")
    staleness_ratio: Decimal = Field(alias="stalenessRatio")
    stale: bool
    severity: Severity


class CompletenessStatus(_Base):
    dataset: str
    row_count: int = Field(alias="rowCount")
    expected_row_count: Optional[int] = Field(alias="expectedRowCount")
    completeness_ratio: Decimal = Field(alias="completenessRatio")
    incomplete: bool


class ColumnQualityState(str, Enum):
    HEALTHY = "HEALTHY"
    NULL_ANOMALY = "NULL_ANOMALY"
    DUP_ANOMALY = "DUP_ANOMALY"


class ColumnQuality(_Base):
    dataset: str
    column: str
    null_ratio: Decimal = Field(alias="nullRatio")
    distinct_ratio: Decimal = Field(alias="distinctRatio")
    dup_ratio: Decimal = Field(alias="dupRatio")
    state: ColumnQualityState
    severity: Severity
    rationale: str


class SchemaDriftType(str, Enum):
    TYPE_CHANGED = "TYPE_CHANGED"


class SchemaDrift(_Base):
    dataset: str
    column: str
    expected_dtype: str = Field(alias="expectedDtype")
    actual_dtype: str = Field(alias="actualDtype")
    drift_type: SchemaDriftType = Field(alias="driftType")
    severity: Severity


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class DataQualityReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    dataset_count: int = Field(alias="datasetCount")
    all_healthy: bool = Field(alias="allHealthy")
    freshness: List[FreshnessStatus] = Field(default_factory=list)
    completeness: List[CompletenessStatus] = Field(default_factory=list)
    column_quality: List[ColumnQuality] = Field(
        default_factory=list, alias="columnQuality"
    )
    schema_drift: List[SchemaDrift] = Field(default_factory=list, alias="schemaDrift")
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
