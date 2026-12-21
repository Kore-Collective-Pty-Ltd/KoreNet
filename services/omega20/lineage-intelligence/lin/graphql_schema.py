"""Read-only GraphQL surface for lineage intelligence.

Exposes a single ``lineage`` query that accepts an inventory and returns the
scored assets and detected gaps. The GraphQL layer is strictly read-only and
propose-only: it never persists, emits events or executes runbooks. When the
Strawberry dependency is unavailable the module still imports; ``build_schema``
returns ``None`` and the HTTP app skips mounting ``/graphql``.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from .config import get_settings
from .engine import LineageEngine
from .models import DataAsset as _DataAsset
from .models import LineageEdge as _LineageEdge
from .models import LineageInventory as _LineageInventory
from .security import LickSigner, new_correlation_id

try:  # pragma: no cover - import guard exercised only when Strawberry is absent
    import strawberry

    _STRAWBERRY_AVAILABLE = True
except Exception:  # pragma: no cover
    strawberry = None  # type: ignore[assignment]
    _STRAWBERRY_AVAILABLE = False


def build_schema():
    """Build and return the Strawberry schema, or ``None`` if unavailable."""

    if not _STRAWBERRY_AVAILABLE:  # pragma: no cover - depends on runtime deps
        return None

    @strawberry.input
    class AssetInput:
        asset_id: str
        name: str = ""
        asset_type: str = "dataset"
        owner: Optional[str] = None
        documented: bool = False
        description: Optional[str] = None
        last_updated_at: Optional[datetime] = None

    @strawberry.input
    class EdgeInput:
        upstream: str
        downstream: str
        job: Optional[str] = None

    @strawberry.input
    class InventoryInput:
        assets: List[AssetInput]
        edges: List[EdgeInput]
        source: Optional[str] = None

    @strawberry.type
    class DimensionScoresType:
        documentation: float
        connectivity: float
        provenance: float
        freshness: float
        resilience: float

    @strawberry.type
    class AssetLineageType:
        asset_id: str
        name: str
        asset_type: str
        documented: bool
        in_degree: int
        out_degree: int
        downstream_impact: int
        upstream_depth: int
        is_source: bool
        is_sink: bool
        is_orphan: bool
        is_single_point: bool
        stale: bool
        lineage_score: float
        status: str
        dimensions: DimensionScoresType

    @strawberry.type
    class GapType_:
        asset_id: str
        gap_type: str
        severity: str
        detail: str

    @strawberry.type
    class ProposalType:
        runbook_id: str
        target: str
        rationale: str
        expected_outcome: str
        confirmation_phrase: str
        execution_tool: str

    @strawberry.type
    class LineageReportType:
        correlation_id: str
        asset_count: int
        edge_count: int
        orphan_count: int
        all_assets_ready: bool
        failing_count: int
        assets: List[AssetLineageType]
        gaps: List[GapType_]
        proposals: List[ProposalType]

    def _to_inventory(inv: "InventoryInput") -> _LineageInventory:
        assets = [
            _DataAsset(
                asset_id=a.asset_id,
                name=a.name,
                asset_type=a.asset_type,
                owner=a.owner,
                documented=a.documented,
                description=a.description,
                last_updated_at=a.last_updated_at,
            )
            for a in inv.assets
        ]
        edges = [
            _LineageEdge(upstream=e.upstream, downstream=e.downstream, job=e.job)
            for e in inv.edges
        ]
        return _LineageInventory(source=inv.source, assets=assets, edges=edges)

    @strawberry.type
    class Query:
        @strawberry.field
        def lineage(self, inventory: InventoryInput) -> LineageReportType:
            settings = get_settings()
            engine = LineageEngine(settings, LickSigner(settings))
            report = engine.analyze(_to_inventory(inventory), new_correlation_id())
            assets = [
                AssetLineageType(
                    asset_id=a.asset_id,
                    name=a.name,
                    asset_type=a.asset_type,
                    documented=a.documented,
                    in_degree=a.in_degree,
                    out_degree=a.out_degree,
                    downstream_impact=a.downstream_impact,
                    upstream_depth=a.upstream_depth,
                    is_source=a.is_source,
                    is_sink=a.is_sink,
                    is_orphan=a.is_orphan,
                    is_single_point=a.is_single_point,
                    stale=a.stale,
                    lineage_score=float(a.lineage_score),
                    status=a.status.value,
                    dimensions=DimensionScoresType(
                        documentation=float(a.dimensions.documentation),
                        connectivity=float(a.dimensions.connectivity),
                        provenance=float(a.dimensions.provenance),
                        freshness=float(a.dimensions.freshness),
                        resilience=float(a.dimensions.resilience),
                    ),
                )
                for a in report.assets
            ]
            gaps = [
                GapType_(
                    asset_id=g.asset_id,
                    gap_type=g.gap_type.value,
                    severity=g.severity.value,
                    detail=g.detail,
                )
                for g in report.gaps
            ]
            proposals = [
                ProposalType(
                    runbook_id=p.runbook_id,
                    target=p.target,
                    rationale=p.rationale,
                    expected_outcome=p.expected_outcome,
                    confirmation_phrase=p.confirmation_phrase,
                    execution_tool=p.execution_tool,
                )
                for p in report.proposals
            ]
            return LineageReportType(
                correlation_id=report.correlation_id,
                asset_count=report.asset_count,
                edge_count=report.edge_count,
                orphan_count=report.orphan_count,
                all_assets_ready=report.all_assets_ready,
                failing_count=report.failing_count,
                assets=assets,
                gaps=gaps,
                proposals=proposals,
            )

    return strawberry.Schema(query=Query)
