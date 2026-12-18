"""Strawberry GraphQL schema for Release Train Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import ReleaseEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class DimensionType:
    dimension: str
    score: float
    status: str
    rationale: str


@strawberry.type
class ServiceReadinessType:
    name: str
    team: str
    candidate_version: str
    readiness_score: float
    status: str
    dimensions: List[DimensionType]


@strawberry.type
class ChangeCollisionType:
    interface: str
    services: List[str]
    severity: str


@strawberry.type
class ReleaseTrainReportType:
    correlation_id: str
    train: str
    service_count: int
    all_services_ready: bool
    blocked_count: int
    collision_count: int
    services: List[ServiceReadinessType]
    collisions: List[ChangeCollisionType]


@strawberry.type
class Query:
    @strawberry.field
    async def release_report(self) -> ReleaseTrainReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = ReleaseEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        train = await upstream.train(correlation_id)
        report = engine.analyze(train, correlation_id)
        return ReleaseTrainReportType(
            correlation_id=report.correlation_id,
            train=report.train,
            service_count=report.service_count,
            all_services_ready=report.all_services_ready,
            blocked_count=report.blocked_count,
            collision_count=report.collision_count,
            services=[
                ServiceReadinessType(
                    name=s.name,
                    team=s.team,
                    candidate_version=s.candidate_version,
                    readiness_score=float(s.readiness_score),
                    status=s.status.value,
                    dimensions=[
                        DimensionType(
                            dimension=r.dimension,
                            score=float(r.score),
                            status=r.status.value,
                            rationale=r.rationale,
                        )
                        for r in [
                            s.tests,
                            s.dependencies,
                            s.freeze,
                            s.blockers,
                            s.approvals,
                        ]
                    ],
                )
                for s in report.services
            ],
            collisions=[
                ChangeCollisionType(
                    interface=c.interface,
                    services=c.services,
                    severity=c.severity,
                )
                for c in report.collisions
            ],
        )


schema = strawberry.Schema(query=Query)
