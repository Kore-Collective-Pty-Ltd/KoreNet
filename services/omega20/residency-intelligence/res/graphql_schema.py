"""GraphQL schema for Data Residency & Sovereignty Intelligence (read-only)."""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .config import get_settings
from .engine import ResidencyEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class DimensionResultType:
    dimension: str
    score: float
    status: str
    rationale: str


@strawberry.type
class AssetResidencyType:
    name: str
    namespace: str
    classification: str
    sovereignty_score: float
    status: str
    region_of_record: str
    out_of_boundary_regions: List[str]
    cross_border_regions: List[str]
    region_of_record_violation: bool
    requires_residency: bool
    policy_present: bool
    policy_gap: bool
    region_unpinned: bool
    residency: DimensionResultType
    boundary: DimensionResultType
    cross_border: DimensionResultType
    policy: DimensionResultType
    rationale: str


@strawberry.type
class RunbookProposalType:
    runbook_id: str
    target: str
    rationale: str
    expected_outcome: str
    confirmation_phrase: str
    execution_tool: str
    correlation_id: str


@strawberry.type
class ResidencyReportType:
    correlation_id: str
    asset_count: int
    all_assets_compliant: bool
    violation_count: int
    assets: List[AssetResidencyType]
    proposals: List[RunbookProposalType]


def _dim(d) -> DimensionResultType:
    return DimensionResultType(
        dimension=d.dimension,
        score=float(d.score),
        status=d.status.value,
        rationale=d.rationale,
    )


@strawberry.type
class Query:
    @strawberry.field
    async def residency_report(
        self, correlation_id: Optional[str] = None
    ) -> ResidencyReportType:
        settings = get_settings()
        cid = correlation_id or new_correlation_id()
        upstream = UpstreamClient(settings)
        engine = ResidencyEngine(settings, LickSigner(settings))
        snapshot = await upstream.snapshot(cid)
        report = engine.analyze(snapshot, cid)
        return ResidencyReportType(
            correlation_id=report.correlation_id,
            asset_count=report.asset_count,
            all_assets_compliant=report.all_assets_compliant,
            violation_count=report.violation_count,
            assets=[
                AssetResidencyType(
                    name=a.name,
                    namespace=a.namespace,
                    classification=a.classification,
                    sovereignty_score=float(a.sovereignty_score),
                    status=a.status.value,
                    region_of_record=a.region_of_record,
                    out_of_boundary_regions=a.out_of_boundary_regions,
                    cross_border_regions=a.cross_border_regions,
                    region_of_record_violation=a.region_of_record_violation,
                    requires_residency=a.requires_residency,
                    policy_present=a.policy_present,
                    policy_gap=a.policy_gap,
                    region_unpinned=a.region_unpinned,
                    residency=_dim(a.residency),
                    boundary=_dim(a.boundary),
                    cross_border=_dim(a.cross_border),
                    policy=_dim(a.policy),
                    rationale=a.rationale,
                )
                for a in report.assets
            ],
            proposals=[
                RunbookProposalType(
                    runbook_id=p.runbook_id,
                    target=p.target,
                    rationale=p.rationale,
                    expected_outcome=p.expected_outcome,
                    confirmation_phrase=p.confirmation_phrase,
                    execution_tool=p.execution_tool,
                    correlation_id=p.correlation_id,
                )
                for p in report.proposals
            ],
        )


schema = strawberry.Schema(query=Query)
