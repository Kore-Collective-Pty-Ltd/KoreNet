"""Domain models for Data Residency & Sovereignty Intelligence.

Risk and conformance scores use Decimal for exact arithmetic (never float
drift). All quantities are read-only inventory facts; this service performs
NO data movement and NO financial execution.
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
class DataStore(_Base):
    """A data store mapped to its hosting region and data classifications."""

    name: str
    dataset: str = "default"
    kind: str = "unknown"
    region: str = ""
    replica_regions: List[str] = Field(default_factory=list, alias="replicaRegions")
    data_classes: List[str] = Field(default_factory=list, alias="dataClasses")


class DataFlow(_Base):
    """A data flow moving a dataset between two hosting regions."""

    name: str
    dataset: str = "default"
    source_region: str = Field(default="", alias="sourceRegion")
    dest_region: str = Field(default="", alias="destRegion")
    source_store: str = Field(default="", alias="sourceStore")
    dest_store: str = Field(default="", alias="destStore")
    data_classes: List[str] = Field(default_factory=list, alias="dataClasses")


class ResidencyPolicy(_Base):
    """Per-dataset residency & sovereignty policy."""

    dataset: str
    allowed_regions: List[str] = Field(default_factory=list, alias="allowedRegions")
    home_jurisdiction: str = Field(default="", alias="homeJurisdiction")
    allowed_replication_regions: List[str] = Field(
        default_factory=list, alias="allowedReplicationRegions"
    )
    allow_cross_border: Optional[bool] = Field(default=None, alias="allowCrossBorder")
    sovereignty_classes: List[str] = Field(
        default_factory=list, alias="sovereigntyClasses"
    )


class ResidencySnapshot(_Base):
    data_stores: List[DataStore] = Field(default_factory=list, alias="dataStores")
    data_flows: List[DataFlow] = Field(default_factory=list, alias="dataFlows")
    policies: List[ResidencyPolicy] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class ConformanceState(str, Enum):
    CONFORMANT = "CONFORMANT"
    DEGRADED = "DEGRADED"
    VIOLATING = "VIOLATING"


class FlowDisposition(str, Enum):
    WITHIN_JURISDICTION = "WITHIN_JURISDICTION"
    CROSS_BORDER_PERMITTED = "CROSS_BORDER_PERMITTED"
    CROSS_BORDER_DISALLOWED = "CROSS_BORDER_DISALLOWED"


class OverallState(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class StoreConformance(_Base):
    name: str
    dataset: str
    region: str
    jurisdiction: str
    region_conformant: bool = Field(alias="regionConformant")
    replication_conformant: bool = Field(alias="replicationConformant")
    risk_score: Decimal = Field(alias="riskScore")
    state: ConformanceState
    rationale: str


class Finding(_Base):
    code: str
    target: str
    dataset: str
    severity: str
    detail: str


class CrossBorderFlow(_Base):
    name: str
    dataset: str
    source_region: str = Field(alias="sourceRegion")
    dest_region: str = Field(alias="destRegion")
    source_jurisdiction: str = Field(alias="sourceJurisdiction")
    dest_jurisdiction: str = Field(alias="destJurisdiction")
    crosses_border: bool = Field(alias="crossesBorder")
    crosses_bloc: bool = Field(alias="crossesBloc")
    involves_regulated: bool = Field(alias="involvesRegulated")
    disposition: FlowDisposition
    risk_score: Decimal = Field(alias="riskScore")
    rationale: str


class SovereigntyViolation(_Base):
    target: str
    dataset: str
    data_class: str = Field(alias="dataClass")
    region: str
    jurisdiction: str
    home_jurisdiction: str = Field(alias="homeJurisdiction")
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
    store_count: int = Field(alias="storeCount")
    flow_count: int = Field(alias="flowCount")
    overall_state: OverallState = Field(alias="overallState")
    conformance_score: Decimal = Field(alias="conformanceScore")
    all_conformant: bool = Field(alias="allConformant")
    stores: List[StoreConformance] = Field(default_factory=list)
    findings: List[Finding] = Field(default_factory=list)
    cross_border_flows: List[CrossBorderFlow] = Field(
        default_factory=list, alias="crossBorderFlows"
    )
    violations: List[SovereigntyViolation] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
