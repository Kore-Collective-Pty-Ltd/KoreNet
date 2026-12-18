"""Optional GraphQL surface (Strawberry). Read-only: exposes the corridor report
for a supplied snapshot. Amounts are serialized as Float / string per field."""

from __future__ import annotations

from typing import List, Optional

import strawberry
from strawberry.scalars import JSON

from .config import get_settings
from .engine import CorridorEngine
from .models import CorridorSnapshot
from .security import LickSigner, new_correlation_id


@strawberry.type
class RunbookProposalType:
    runbook_id: str
    target: str
    rationale: str
    expected_outcome: str
    confirmation_phrase: str
    execution_tool: str
    correlation_id: str


@strawberry.type
class CorridorScoreType:
    corridor_id: str
    source: str
    destination: str
    currency_pair: str
    rail: str
    route_key: str
    status: str
    total: int
    successes: int
    failures: int
    success_rate: float
    p50_ms: int
    p95_ms: int
    p99_ms: int
    target_p95_ms: int
    latency_breach: bool
    latency_headroom_ms: int
    tail_ratio: float
    cost_ratio: float
    cost_breach: bool
    fx_spread_bps: float
    spread_breach: bool
    score: float
    rationale: str


@strawberry.type
class CorridorReportType:
    correlation_id: str
    generated_at: str
    corridor_count: int
    all_healthy: bool
    degraded_count: int
    failing_count: int
    breach_count: int
    corridors: List[CorridorScoreType]
    proposals: List[RunbookProposalType]


def _build_report(snapshot_json: Optional[JSON]) -> CorridorReportType:
    settings = get_settings()
    engine = CorridorEngine(settings, LickSigner(settings))
    payload = snapshot_json or {}
    snapshot = CorridorSnapshot.model_validate(payload)
    report = engine.analyze(snapshot, new_correlation_id())
    return CorridorReportType(
        correlation_id=report.correlation_id,
        generated_at=report.generated_at.isoformat(),
        corridor_count=report.corridor_count,
        all_healthy=report.all_healthy,
        degraded_count=report.degraded_count,
        failing_count=report.failing_count,
        breach_count=report.breach_count,
        corridors=[
            CorridorScoreType(
                corridor_id=c.corridor_id,
                source=c.source,
                destination=c.destination,
                currency_pair=c.currency_pair,
                rail=c.rail,
                route_key=c.route_key,
                status=c.status.value,
                total=c.total,
                successes=c.successes,
                failures=c.failures,
                success_rate=float(c.success_rate),
                p50_ms=c.p50_ms,
                p95_ms=c.p95_ms,
                p99_ms=c.p99_ms,
                target_p95_ms=c.target_p95_ms,
                latency_breach=c.latency_breach,
                latency_headroom_ms=c.latency_headroom_ms,
                tail_ratio=float(c.tail_ratio),
                cost_ratio=float(c.cost_ratio),
                cost_breach=c.cost_breach,
                fx_spread_bps=float(c.fx_spread_bps),
                spread_breach=c.spread_breach,
                score=float(c.score),
                rationale=c.rationale,
            )
            for c in report.corridors
        ],
        proposals=[
            RunbookProposalType(
                runbook_id=p.runbook_id,
                target=p.target,
                rationale=p.rationale,
                expected_outcome=p.expected_outcome,
                confirmation_phrase=p.confirmation_phrase,
                execution_tool=p.execution_tool,
                correlation_id=p.correlation_id,
            )
            for p in report.proposals
        ],
    )


@strawberry.type
class Query:
    @strawberry.field
    def corridor_report(self, snapshot: Optional[JSON] = None) -> CorridorReportType:
        return _build_report(snapshot)


schema = strawberry.Schema(query=Query)
