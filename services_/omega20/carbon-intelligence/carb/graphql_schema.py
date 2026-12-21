"""Strawberry GraphQL schema for Carbon Intelligence (lazy-imported by app.py)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import CarbonEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class FootprintType:
    name: str
    namespace: str
    region: str
    energy_kwh: float
    kg_co2e: float
    severity: str


@strawberry.type
class RecommendationType:
    name: str
    current_region: str
    target_region: str
    saving_kg_co2e: float


@strawberry.type
class CarbonReportType:
    correlation_id: str
    workload_count: int
    total_kg_co2e: float
    total_energy_kwh: float
    potential_saving_kg_co2e: float
    footprints: List[FootprintType]
    recommendations: List[RecommendationType]


@strawberry.type
class Query:
    @strawberry.field
    async def carbon_report(self) -> CarbonReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = CarbonEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return CarbonReportType(
            correlation_id=report.correlation_id,
            workload_count=report.workload_count,
            total_kg_co2e=float(report.total_kg_co2e),
            total_energy_kwh=float(report.total_energy_kwh),
            potential_saving_kg_co2e=float(report.potential_saving_kg_co2e),
            footprints=[
                FootprintType(
                    name=f.name,
                    namespace=f.namespace,
                    region=f.region,
                    energy_kwh=float(f.energy_kwh),
                    kg_co2e=float(f.kg_co2e),
                    severity=f.severity.value,
                )
                for f in report.footprints
            ],
            recommendations=[
                RecommendationType(
                    name=r.name,
                    current_region=r.current_region,
                    target_region=r.target_region,
                    saving_kg_co2e=float(r.saving_kg_co2e),
                )
                for r in report.recommendations
            ],
        )


schema = strawberry.Schema(query=Query)
