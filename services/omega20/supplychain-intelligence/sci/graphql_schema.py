"""Strawberry GraphQL schema for Supply-Chain Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import SupplyChainEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class ComponentRiskType:
    name: str
    version: str
    status: str
    risk_score: float
    max_severity: str
    critical_count: int
    high_count: int
    kev: bool
    license_status: str
    attested: bool


@strawberry.type
class SupplyChainReportType:
    correlation_id: str
    component_count: int
    all_components_healthy: bool
    failing_count: int
    components: List[ComponentRiskType]


@strawberry.type
class Query:
    @strawberry.field
    async def supplychain_report(self) -> SupplyChainReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = SupplyChainEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return SupplyChainReportType(
            correlation_id=report.correlation_id,
            component_count=report.component_count,
            all_components_healthy=report.all_components_healthy,
            failing_count=report.failing_count,
            components=[
                ComponentRiskType(
                    name=c.name,
                    version=c.version,
                    status=c.status.value,
                    risk_score=float(c.risk_score),
                    max_severity=c.max_severity.value,
                    critical_count=c.critical_count,
                    high_count=c.high_count,
                    kev=c.kev,
                    license_status=c.license_status.value,
                    attested=c.attested,
                )
                for c in report.components
            ],
        )


schema = strawberry.Schema(query=Query)
