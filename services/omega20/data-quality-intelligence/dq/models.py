"""Domain models for Data Quality Intelligence.

Quality scores and ratios use Decimal for exact arithmetic (never float drift).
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
class ColumnStat(_Base):
    """Observed statistics for one column in a dataset."""

    name: str
    type: str = "unknown"
    null_count: int = Field(default=0, alias="nullCount")
    distinct_count: int = Field(default=0, alias="distinctCount")


class ExpectedColumn(_Base):
    """A column the dataset's contract expects."""

    name: str
    type: str = "unknown"
    required: bool = True


class Dataset(_Base):
    """A dataset's freshness, volume, completeness, duplication and schema."""

    name: str
    namespace: str = "default"
    row_count: int = Field(default=0, alias="rowCount")
    expected_row_count: int = Field(default=0, alias="expectedRowCount")
    last_updated_minutes_ago: int = Field(default=0, alias="lastUpdatedMinutesAgo")
    freshness_sla_minutes: int = Field(default=0, alias="freshnessSlaMinutes")
    duplicate_count: int = Field(default=0, alias="duplicateCount")
    columns: List[ColumnStat] = Field(default_factory=list)
    expected_columns: List[ExpectedColumn] = Field(
        default_factory=list, alias="expectedColumns"
    )


class QualitySnapshot(_Base):
    datasets: List[Dataset] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class DimensionStatus(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


class DatasetStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class DimensionResult(_Base):
    dimension: str
    score: Decimal
    status: DimensionStatus
    rationale: str


class SchemaDrift(_Base):
    added: List[str] = Field(default_factory=list)
    removed_required: List[str] = Field(default_factory=list, alias="removedRequired")
    type_changed: List[str] = Field(default_factory=list, alias="typeChanged")

    @property
    def has_drift(self) -> bool:
        return bool(self.added or self.removed_required or self.type_changed)


class DatasetQuality(_Base):
    name: str
    namespace: str
    quality_score: Decimal = Field(alias="qualityScore")
    status: DatasetStatus
    freshness: DimensionResult
    completeness: DimensionResult
    volume: DimensionResult
    dedupe: DimensionResult
    schema_check: DimensionResult = Field(alias="schema")
    schema_drift: SchemaDrift = Field(alias="schemaDrift")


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
    all_datasets_healthy: bool = Field(alias="allDatasetsHealthy")
    failing_count: int = Field(alias="failingCount")
    datasets: List[DatasetQuality] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
