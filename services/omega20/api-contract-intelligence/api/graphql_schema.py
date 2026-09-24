"""Strawberry GraphQL schema for API Contract Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import ContractEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class OperationChangeType:
    operation_id: str
    method: str
    path: str
    change_type: str
    status: str
    impacted_consumers: List[str]
    rationale: str


@strawberry.type
class ContractReportType:
    correlation_id: str
    operation_count: int
    all_compatible: bool
    breaking_count: int
    changes: List[OperationChangeType]


@strawberry.type
class Query:
    @strawberry.field
    async def contract_report(self) -> ContractReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = ContractEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return ContractReportType(
            correlation_id=report.correlation_id,
            operation_count=report.operation_count,
            all_compatible=report.all_compatible,
            breaking_count=report.breaking_count,
            changes=[
                OperationChangeType(
                    operation_id=c.operation_id,
                    method=c.method,
                    path=c.path,
                    change_type=c.change_type.value,
                    status=c.status.value,
                    impacted_consumers=c.impacted_consumers,
                    rationale=c.rationale,
                )
                for c in report.changes
            ],
        )


schema = strawberry.Schema(query=Query)
