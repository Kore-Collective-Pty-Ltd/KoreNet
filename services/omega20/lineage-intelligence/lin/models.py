"""Pydantic models for the Data Lineage Intelligence service.

Inputs describe a data-lineage inventory (assets + directed edges). Outputs are
per-asset lineage records (degrees, transitive downstream impact, health score
and status), detected lineage gaps, propose-only runbook proposals and the
LICK-signed aggregate report.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    """Base model: accept camelCase aliases and ignore unknown fields."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class LineageStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class GapType(str, Enum):
    ORPHAN_SOURCE = "orphan_source"
    ORPHAN_SINK = "orphan_sink"
    BROKEN_LINEAGE = "broken_lineage"
    UNDOCUMENTED = "undocumented"
    STALE_PROPAGATION = "stale_propagation"
    SINGLE_POINT_DEPENDENCY = "single_point_dependency"


# --------------------------------------------------------------------------- #
# Inputs
# --------------------------------------------------------------------------- #
class DataAsset(_Base):
    """A single data asset (table, view, dataset, report, stream, ...)."""

    asset_id: str = Field(alias="assetId")
    name: str = Field(default="", alias="name")
    asset_type: str = Field(default="dataset", alias="assetType")
    owner: Optional[str] = Field(default=None, alias="owner")
    documented: bool = Field(default=False, alias="documented")
    description: Optional[str] = Field(default=None, alias="description")
    last_updated_at: Optional[datetime] = Field(default=None, alias="lastUpdatedAt")


class LineageEdge(_Base):
    """A directed lineage edge from an upstream producer to a downstream
    consumer."""

    upstream: str = Field(alias="upstream")
    downstream: str = Field(alias="downstream")
    job: Optional[str] = Field(default=None, alias="job")


class LineageInventory(_Base):
    """A lineage inventory snapshot: the assets and the edges between them."""

    source: Optional[str] = Field(default=None, alias="source")
    captured_at: Optional[str] = Field(default=None, alias="capturedAt")
    assets: List[DataAsset] = Field(default_factory=list, alias="assets")
    edges: List[LineageEdge] = Field(default_factory=list, alias="edges")


class ImpactRequest(_Base):
    """Impact-analysis request: an inventory plus an optional asset filter."""

    inventory: LineageInventory = Field(alias="inventory")
    asset_ids: List[str] = Field(default_factory=list, alias="assetIds")


# --------------------------------------------------------------------------- #
# Outputs
# --------------------------------------------------------------------------- #
class DimensionScores(_Base):
    documentation: Decimal = Field(alias="documentation")
    connectivity: Decimal = Field(alias="connectivity")
    provenance: Decimal = Field(alias="provenance")
    freshness: Decimal = Field(alias="freshness")
    resilience: Decimal = Field(alias="resilience")


class AssetLineage(_Base):
    asset_id: str = Field(alias="assetId")
    name: str = Field(alias="name")
    asset_type: str = Field(alias="assetType")
    owner: Optional[str] = Field(default=None, alias="owner")
    documented: bool = Field(alias="documented")
    in_degree: int = Field(alias="inDegree")
    out_degree: int = Field(alias="outDegree")
    downstream_impact: int = Field(alias="downstreamImpact")
    upstream_depth: int = Field(alias="upstreamDepth")
    is_source: bool = Field(alias="isSource")
    is_sink: bool = Field(alias="isSink")
    is_orphan: bool = Field(alias="isOrphan")
    is_single_point: bool = Field(alias="isSinglePoint")
    stale: bool = Field(alias="stale")
    lineage_score: Decimal = Field(alias="lineageScore")
    status: LineageStatus = Field(alias="status")
    dimensions: DimensionScores = Field(alias="dimensions")
    last_updated_at: Optional[datetime] = Field(default=None, alias="lastUpdatedAt")


class LineageGap(_Base):
    asset_id: str = Field(alias="assetId")
    gap_type: GapType = Field(alias="gapType")
    severity: Severity = Field(alias="severity")
    detail: str = Field(alias="detail")


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str = Field(alias="target")
    rationale: str = Field(alias="rationale")
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class LineageReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(alias="generatedAt")
    asset_count: int = Field(alias="assetCount")
    edge_count: int = Field(alias="edgeCount")
    orphan_count: int = Field(alias="orphanCount")
    all_assets_ready: bool = Field(alias="allAssetsReady")
    failing_count: int = Field(alias="failingCount")
    assets: List[AssetLineage] = Field(alias="assets")
    gaps: List[LineageGap] = Field(alias="gaps")
    proposals: List[RunbookProposal] = Field(alias="proposals")
    lick_signature: Optional[Dict[str, Any]] = Field(
        default=None, alias="lickSignature"
    )
