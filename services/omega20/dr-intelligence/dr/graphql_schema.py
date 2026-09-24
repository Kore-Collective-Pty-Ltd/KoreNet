"""Optional GraphQL read surface for DR readiness.

Exposes read-only ``readiness`` and ``gaps`` queries over an inline inventory. Mounted
lazily by the app so a missing Strawberry install never blocks the REST service.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

import strawberry

from .config import get_settings
from .gaps import detect_gaps
from .models import DrInventory, ProtectedResource
from .readiness import compute_readiness


@strawberry.input
class ResourceInput:
    resource_name: str
    last_backup_at: datetime
    backup_frequency_hours: int
    rpo_target_minutes: int
    rto_target_minutes: int
    tier: str = "tier3"
    last_restore_drill_at: Optional[datetime] = None
    replica_region: Optional[str] = None
    retention_days: int = 0
    retention_required_days: int = 0


@strawberry.type
class DimensionScoresType:
    backup_freshness: str
    rpo_compliance: str
    rto_readiness: str
    drill_recency: str
    retention_compliance: str


@strawberry.type
class ResourceReadinessType:
    resource_name: str
    tier: str
    readiness_score: str
    status: str
    dimensions: DimensionScoresType


@strawberry.type
class ReadinessGapType:
    resource_name: str
    gap_type: str
    severity: str
    detail: str


def _to_resource(item: ResourceInput) -> ProtectedResource:
    return ProtectedResource(
        resourceName=item.resource_name,
        tier=item.tier,
        lastBackupAt=item.last_backup_at,
        backupFrequencyHours=item.backup_frequency_hours,
        rpoTargetMinutes=item.rpo_target_minutes,
        rtoTargetMinutes=item.rto_target_minutes,
        lastRestoreDrillAt=item.last_restore_drill_at,
        replicaRegion=item.replica_region,
        retentionDays=item.retention_days,
        retentionRequiredDays=item.retention_required_days,
    )


@strawberry.type
class Query:
    @strawberry.field
    def readiness(self, resources: List[ResourceInput]) -> List[ResourceReadinessType]:
        settings = get_settings()
        now = datetime.now(timezone.utc)
        records = compute_readiness(
            [_to_resource(item) for item in resources], settings, now
        )
        return [
            ResourceReadinessType(
                resource_name=record.resource_name,
                tier=record.tier,
                readiness_score=str(record.readiness_score),
                status=record.status.value,
                dimensions=DimensionScoresType(
                    backup_freshness=str(record.dimensions.backup_freshness),
                    rpo_compliance=str(record.dimensions.rpo_compliance),
                    rto_readiness=str(record.dimensions.rto_readiness),
                    drill_recency=str(record.dimensions.drill_recency),
                    retention_compliance=str(record.dimensions.retention_compliance),
                ),
            )
            for record in records
        ]

    @strawberry.field
    def gaps(self, resources: List[ResourceInput]) -> List[ReadinessGapType]:
        settings = get_settings()
        now = datetime.now(timezone.utc)
        records = compute_readiness(
            [_to_resource(item) for item in resources], settings, now
        )
        return [
            ReadinessGapType(
                resource_name=gap.resource_name,
                gap_type=gap.gap_type.value,
                severity=gap.severity.value,
                detail=gap.detail,
            )
            for gap in detect_gaps(records, settings)
        ]


schema = strawberry.Schema(query=Query)
