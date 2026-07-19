"""Strawberry GraphQL schema for Fraud Pattern Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import FraudEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class SignalHitType:
    signal: str
    weight: int
    detail: str


@strawberry.type
class SubjectFraudType:
    account: str
    status: str
    score: int
    event_count: int
    signals: List[SignalHitType]


@strawberry.type
class FraudReportType:
    correlation_id: str
    subject_count: int
    clear: bool
    block_review_count: int
    review_count: int
    subjects: List[SubjectFraudType]


@strawberry.type
class Query:
    @strawberry.field
    async def fraud_report(self) -> FraudReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = FraudEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return FraudReportType(
            correlation_id=report.correlation_id,
            subject_count=report.subject_count,
            clear=report.clear,
            block_review_count=report.block_review_count,
            review_count=report.review_count,
            subjects=[
                SubjectFraudType(
                    account=s.account,
                    status=s.status.value,
                    score=s.score,
                    event_count=s.event_count,
                    signals=[
                        SignalHitType(signal=h.signal, weight=h.weight, detail=h.detail)
                        for h in s.signals
                    ],
                )
                for s in report.subjects
            ],
        )


schema = strawberry.Schema(query=Query)
