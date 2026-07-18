"""Domain models for Data Quality Intelligence.

Ratios (completeness, null, duplicate) use Decimal for exact arithmetic (never
float drift). Freshness is measured in minutes between the dataset's
`lastUpdated` and the analysis time, compared to the dataset's freshness SLA.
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
    """Per-column observed profile."""

    name: str
    null_count: int = Field(default=0, alias="nullCount")
    # Declared/expected data type (e.g. "string", "int", "timestamp").
    data_type: Optional[str] = Field(default=None, alias="dataType")


class DatasetProfile(_Base):
    """A dataset's observed profile: row/null/duplicate counts, freshness, schema."""

    name: str
    domain: str = "default"
    row_count: int = Field(default=0, alias="rowCount")
    duplicate_count: int = Field(default=0, alias="duplicateCount")
    last_updated: Optional[datetime] = Field(default=None, alias="lastUpdated")
    freshness_sla_minutes: Optional[int] = Field(
        default=None, alias="freshnessSlaMinutes"
    )
    columns: List[ColumnProfile] = Field(default_factory=list)
    # Expected schema: column name -> data type. Drift is measured against it.
    expected_schema: Dict[str, str] = Field(
        default_factory=dict, alias="expectedSchema"
    )


class QualitySnapshot(_Base):
    datasets: List[DatasetProfile] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class FreshnessState(str, Enum):
    FRESH = "FRESH"
    AT_RISK = "AT_RISK"
    STALE = "STALE"
    UNKNOWN = "UNKNOWN"


class QualityState(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class FindingKind(str, Enum):
    FRESHNESS = "FRESHNESS"
    COMPLETENESS = "COMPLETENESS"
    NULL_ANOMALY = "NULL_ANOMALY"
    DUPLICATE_ANOMALY = "DUPLICATE_ANOMALY"
    SCHEMA_DRIFT = "SCHEMA_DRIFT"


class SchemaDrift(_Base):
    added_columns: List[str] = Field(default_factory=list, alias="addedColumns")
    removed_columns: List[str] = Field(default_factory=list, alias="removedColumns")
    type_changed: Dict[str, str] = Field(default_factory=dict, alias="typeChanged")

    @property
    def has_drift(self) -> bool:
        return bool(self.added_columns or self.removed_columns or self.type_changed)


class QualityFinding(_Base):
    dataset: str
    domain: str
    kind: FindingKind
    severity: str  # LOW | MEDIUM | HIGH
    rationale: str


class DatasetQuality(_Base):
    dataset: str
    domain: str
    row_count: int = Field(alias="rowCount")
    freshness_state: FreshnessState = Field(alias="freshnessState")
    age_minutes: Optional[Decimal] = Field(default=None, alias="ageMinutes")
    freshness_sla_minutes: int = Field(alias="freshnessSlaMinutes")
    completeness: Decimal
    null_ratio: Decimal = Field(alias="nullRatio")
    duplicate_ratio: Decimal = Field(alias="duplicateRatio")
    schema_drift: SchemaDrift = Field(alias="schemaDrift")
    state: QualityState
    findings: List[QualityFinding] = Field(default_factory=list)


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class QualityReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    dataset_count: int = Field(alias="datasetCount")
    all_datasets_healthy: bool = Field(alias="allDatasetsHealthy")
    failing_count: int = Field(alias="failingCount")
    datasets: List[DatasetQuality] = Field(default_factory=list)
    findings: List[QualityFinding] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
