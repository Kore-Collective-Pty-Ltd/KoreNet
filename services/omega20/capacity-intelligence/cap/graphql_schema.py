"""Strawberry GraphQL schema for Capacity Intelligence (lazy-imported by app.py)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import CapacityEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class WorkloadHeadroomType:
    name: str
    namespace: str
    cpu_utilization: float
    mem_utilization: float
    state: str


@strawberry.type
class NodePoolStatusType:
    pool: str
    node_count: int
    cpu_saturation: float
    mem_saturation: float
    scale_action: str
    recommended_node_count: int


@strawberry.type
class CapacityReportType:
    correlation_id: str
    workload_count: int
    node_pool_count: int
    all_pools_healthy: bool
    headroom: List[WorkloadHeadroomType]
    node_pools: List[NodePoolStatusType]


@strawberry.type
class Query:
    @strawberry.field
    async def capacity_report(self) -> CapacityReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = CapacityEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return CapacityReportType(
            correlation_id=report.correlation_id,
            workload_count=report.workload_count,
            node_pool_count=report.node_pool_count,
            all_pools_healthy=report.all_pools_healthy,
            headroom=[
                WorkloadHeadroomType(
                    name=h.name,
                    namespace=h.namespace,
                    cpu_utilization=float(h.cpu_utilization),
                    mem_utilization=float(h.mem_utilization),
                    state=h.state.value,
                )
                for h in report.headroom
            ],
            node_pools=[
                NodePoolStatusType(
                    pool=n.pool,
                    node_count=n.node_count,
                    cpu_saturation=float(n.cpu_saturation),
                    mem_saturation=float(n.mem_saturation),
                    scale_action=n.scale_action.value,
                    recommended_node_count=n.recommended_node_count,
                )
                for n in report.node_pools
            ],
        )


schema = strawberry.Schema(query=Query)
