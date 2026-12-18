"""Strawberry GraphQL schema for Access & Entitlement Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import AccessEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class IdentityRiskType:
    name: str
    type: str
    status: str
    risk_score: float
    unused_ratio: float
    over_privileged: bool
    dormant: bool
    mfa_gap: bool
    privileged: bool


@strawberry.type
class AccessReportType:
    correlation_id: str
    identity_count: int
    all_identities_healthy: bool
    failing_count: int
    identities: List[IdentityRiskType]


@strawberry.type
class Query:
    @strawberry.field
    async def access_report(self) -> AccessReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = AccessEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return AccessReportType(
            correlation_id=report.correlation_id,
            identity_count=report.identity_count,
            all_identities_healthy=report.all_identities_healthy,
            failing_count=report.failing_count,
            identities=[
                IdentityRiskType(
                    name=i.name,
                    type=i.type.value,
                    status=i.status.value,
                    risk_score=float(i.risk_score),
                    unused_ratio=float(i.unused_ratio),
                    over_privileged=i.over_privileged,
                    dormant=i.dormant,
                    mfa_gap=i.mfa_gap,
                    privileged=i.privileged,
                )
                for i in report.identities
            ],
        )


schema = strawberry.Schema(query=Query)
