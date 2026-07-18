"""Strawberry GraphQL schema for Residency Intelligence (lazy-imported by app.py)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import ResidencyEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class StoreConformanceType:
    name: str
    dataset: str
    region: str
    jurisdiction: str
    region_conformant: bool
    replication_conformant: bool
    risk_score: float
    state: str


@strawberry.type
class CrossBorderFlowType:
    name: str
    dataset: str
    source_jurisdiction: str
    dest_jurisdiction: str
    crosses_border: bool
    involves_regulated: bool
    disposition: str
    risk_score: float


@strawberry.type
class ResidencyReportType:
    correlation_id: str
    store_count: int
    flow_count: int
    overall_state: str
    conformance_score: float
    all_conformant: bool
    stores: List[StoreConformanceType]
    cross_border_flows: List[CrossBorderFlowType]


@strawberry.type
class Query:
    @strawberry.field
    async def residency_report(self) -> ResidencyReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = ResidencyEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return ResidencyReportType(
            correlation_id=report.correlation_id,
            store_count=report.store_count,
            flow_count=report.flow_count,
            overall_state=report.overall_state.value,
            conformance_score=float(report.conformance_score),
            all_conformant=report.all_conformant,
            stores=[
                StoreConformanceType(
                    name=s.name,
                    dataset=s.dataset,
                    region=s.region,
                    jurisdiction=s.jurisdiction,
                    region_conformant=s.region_conformant,
                    replication_conformant=s.replication_conformant,
                    risk_score=float(s.risk_score),
                    state=s.state.value,
                )
                for s in report.stores
            ],
            cross_border_flows=[
                CrossBorderFlowType(
                    name=f.name,
                    dataset=f.dataset,
                    source_jurisdiction=f.source_jurisdiction,
                    dest_jurisdiction=f.dest_jurisdiction,
                    crosses_border=f.crosses_border,
                    involves_regulated=f.involves_regulated,
                    disposition=f.disposition.value,
                    risk_score=float(f.risk_score),
                )
                for f in report.cross_border_flows
            ],
        )


schema = strawberry.Schema(query=Query)
