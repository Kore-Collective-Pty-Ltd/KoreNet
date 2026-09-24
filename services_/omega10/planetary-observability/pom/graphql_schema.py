"""Optional GraphQL schema (Strawberry). Imported lazily by app.py so the core
REST service runs even when strawberry is unavailable.
"""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .config import get_settings
from .engine import PlanetaryEngine
from .models import ObservabilitySnapshot
from .security import LickSigner, new_correlation_id


@strawberry.type
class GlobalHealthType:
    service: str
    weighted_health: float
    worst_region: Optional[str]
    status: str
    region_count: int


@strawberry.type
class SloBurnType:
    service: str
    burn_rate: float
    budget_remaining: float
    breaching: bool


@strawberry.type
class IncidentType:
    service: str
    region_count: int
    severity: str
    mean_health: float


@strawberry.type
class PlanetaryReportType:
    correlation_id: str
    generated_at: str
    overall_health: float
    overall_status: str
    global_health: List[GlobalHealthType]
    slo_burn: List[SloBurnType]
    incidents: List[IncidentType]


@strawberry.type
class Query:
    @strawberry.field
    async def health(self) -> str:
        return "ok"

    @strawberry.field
    async def analyze(self, snapshot_json: str) -> PlanetaryReportType:
        import json

        settings = get_settings()
        engine = PlanetaryEngine(settings, LickSigner(settings))
        snapshot = ObservabilitySnapshot.model_validate(json.loads(snapshot_json))
        report = engine.analyze(snapshot, new_correlation_id())
        return PlanetaryReportType(
            correlation_id=report.correlation_id,
            generated_at=report.generated_at,
            overall_health=report.overall_health,
            overall_status=report.overall_status,
            global_health=[
                GlobalHealthType(
                    service=g.service,
                    weighted_health=g.weighted_health,
                    worst_region=g.worst_region,
                    status=g.status,
                    region_count=g.region_count,
                )
                for g in report.global_health
            ],
            slo_burn=[
                SloBurnType(
                    service=s.service,
                    burn_rate=s.burn_rate,
                    budget_remaining=s.budget_remaining,
                    breaching=s.breaching,
                )
                for s in report.slo_burn
            ],
            incidents=[
                IncidentType(
                    service=i.service,
                    region_count=i.region_count,
                    severity=i.severity,
                    mean_health=i.mean_health,
                )
                for i in report.incidents
            ],
        )


schema = strawberry.Schema(query=Query)
