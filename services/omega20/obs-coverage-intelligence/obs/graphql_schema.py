"""Strawberry GraphQL schema exposing read-only coverage analysis.

The GraphQL layer mirrors the REST ``/entities`` capability: given an inventory it
returns per-entity coverage and detected gaps. It is mounted lazily by the app so a
missing strawberry dependency never blocks service startup.
"""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .config import get_settings
from .coverage import compute_coverage
from .gaps import detect_gaps
from .models import ObservabilityEntity, ObservabilityInventory


@strawberry.input
class EntityInput:
    entity_name: str
    entity_type: str = "service"
    tier: str = "standard"
    has_traces: bool = False
    has_metrics: bool = False
    has_logs: bool = False
    has_health_probe: bool = False
    has_dashboard: bool = False
    has_alert_rule: bool = False
    slo_linked: bool = False


@strawberry.type
class CoverageType:
    entity_name: str
    entity_type: str
    tier: str
    coverage_score: str
    pillars_present: int
    status: str
    slo_linked: bool


@strawberry.type
class GapTypeGql:
    entity_name: str
    gap_type: str
    pillar: Optional[str]
    severity: str
    detail: str


@strawberry.type
class Query:
    @strawberry.field
    async def coverage(self, entities: List[EntityInput]) -> List[CoverageType]:
        settings = get_settings()
        models = [
            ObservabilityEntity(
                entity_name=item.entity_name,
                entity_type=item.entity_type,
                tier=item.tier,
                has_traces=item.has_traces,
                has_metrics=item.has_metrics,
                has_logs=item.has_logs,
                has_health_probe=item.has_health_probe,
                has_dashboard=item.has_dashboard,
                has_alert_rule=item.has_alert_rule,
                slo_linked=item.slo_linked,
            )
            for item in entities
        ]
        results = compute_coverage(models, settings)
        return [
            CoverageType(
                entity_name=r.entity_name,
                entity_type=r.entity_type,
                tier=r.tier,
                coverage_score=str(r.coverage_score),
                pillars_present=r.pillars.pillars_present,
                status=r.status.value,
                slo_linked=r.slo_linked,
            )
            for r in results
        ]

    @strawberry.field
    async def gaps(self, entities: List[EntityInput]) -> List[GapTypeGql]:
        settings = get_settings()
        models = [
            ObservabilityEntity(
                entity_name=item.entity_name,
                entity_type=item.entity_type,
                tier=item.tier,
                has_traces=item.has_traces,
                has_metrics=item.has_metrics,
                has_logs=item.has_logs,
                has_health_probe=item.has_health_probe,
                has_dashboard=item.has_dashboard,
                has_alert_rule=item.has_alert_rule,
                slo_linked=item.slo_linked,
            )
            for item in entities
        ]
        _ = ObservabilityInventory(entities=models)
        detected = detect_gaps(models, settings)
        return [
            GapTypeGql(
                entity_name=g.entity_name,
                gap_type=g.gap_type.value,
                pillar=g.pillar,
                severity=g.severity.value,
                detail=g.detail,
            )
            for g in detected
        ]


schema = strawberry.Schema(query=Query)
