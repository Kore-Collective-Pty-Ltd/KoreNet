"""Strawberry GraphQL schema for Market Abuse Surveillance Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import SurvEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class PatternHitType:
    pattern: str
    weight: int
    detail: str


@strawberry.type
class ParticipantAlertType:
    account: str
    status: str
    score: int
    order_count: int
    cancel_count: int
    trade_count: int
    patterns: List[PatternHitType]


@strawberry.type
class SurvReportType:
    correlation_id: str
    participant_count: int
    clear: bool
    alert_count: int
    monitor_count: int
    participants: List[ParticipantAlertType]


@strawberry.type
class Query:
    @strawberry.field
    async def surveillance_report(self) -> SurvReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = SurvEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return SurvReportType(
            correlation_id=report.correlation_id,
            participant_count=report.participant_count,
            clear=report.clear,
            alert_count=report.alert_count,
            monitor_count=report.monitor_count,
            participants=[
                ParticipantAlertType(
                    account=p.account,
                    status=p.status.value,
                    score=p.score,
                    order_count=p.order_count,
                    cancel_count=p.cancel_count,
                    trade_count=p.trade_count,
                    patterns=[
                        PatternHitType(
                            pattern=h.pattern, weight=h.weight, detail=h.detail
                        )
                        for h in p.patterns
                    ],
                )
                for p in report.participants
            ],
        )


schema = strawberry.Schema(query=Query)
