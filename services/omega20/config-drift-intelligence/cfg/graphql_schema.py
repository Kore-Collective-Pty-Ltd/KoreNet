"""Strawberry GraphQL schema for Config Drift Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import DriftEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class ResourceDriftType:
    kind: str
    name: str
    namespace: str
    managed_by: str
    status: str
    drift_count: int
    changed_keys: List[str]
    missing_keys: List[str]
    extra_keys: List[str]
    immutable_violations: List[str]


@strawberry.type
class ConfigDriftReportType:
    correlation_id: str
    resource_count: int
    all_in_sync: bool
    critical_count: int
    drifted_count: int
    resources: List[ResourceDriftType]


@strawberry.type
class Query:
    @strawberry.field
    async def drift_report(self) -> ConfigDriftReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = DriftEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return ConfigDriftReportType(
            correlation_id=report.correlation_id,
            resource_count=report.resource_count,
            all_in_sync=report.all_in_sync,
            critical_count=report.critical_count,
            drifted_count=report.drifted_count,
            resources=[
                ResourceDriftType(
                    kind=r.kind,
                    name=r.name,
                    namespace=r.namespace,
                    managed_by=r.managed_by,
                    status=r.status.value,
                    drift_count=r.drift_count,
                    changed_keys=r.changed_keys,
                    missing_keys=r.missing_keys,
                    extra_keys=r.extra_keys,
                    immutable_violations=r.immutable_violations,
                )
                for r in report.resources
            ],
        )


schema = strawberry.Schema(query=Query)
