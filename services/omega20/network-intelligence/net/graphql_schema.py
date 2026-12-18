"""Strawberry GraphQL schema for Network Path Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import NetworkEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class PathStatusType:
    source: str
    dest: str
    port: int
    status: str
    blocked_required: bool
    unexpected_allow: bool
    egress_exposed: bool
    latency_breach: bool


@strawberry.type
class NetworkReportType:
    correlation_id: str
    path_count: int
    all_paths_healthy: bool
    failing_count: int
    nsg_drift: List[str]
    route_drift: List[str]
    paths: List[PathStatusType]


@strawberry.type
class Query:
    @strawberry.field
    async def network_report(self) -> NetworkReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = NetworkEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return NetworkReportType(
            correlation_id=report.correlation_id,
            path_count=report.path_count,
            all_paths_healthy=report.all_paths_healthy,
            failing_count=report.failing_count,
            nsg_drift=report.nsg_drift,
            route_drift=report.route_drift,
            paths=[
                PathStatusType(
                    source=p.source,
                    dest=p.dest,
                    port=p.port,
                    status=p.status.value,
                    blocked_required=p.blocked_required,
                    unexpected_allow=p.unexpected_allow,
                    egress_exposed=p.egress_exposed,
                    latency_breach=p.latency_breach,
                )
                for p in report.paths
            ],
        )


schema = strawberry.Schema(query=Query)
