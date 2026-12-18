"""Strawberry GraphQL schema for AML Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import AmlEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class TypologyHitType:
    typology: str
    weight: int
    detail: str


@strawberry.type
class SubjectAlertType:
    account: str
    status: str
    score: int
    txn_count: int
    inbound_total: float
    outbound_total: float
    typologies: List[TypologyHitType]


@strawberry.type
class AmlReportType:
    correlation_id: str
    subject_count: int
    clear: bool
    alert_count: int
    monitor_count: int
    subjects: List[SubjectAlertType]


@strawberry.type
class Query:
    @strawberry.field
    async def aml_report(self) -> AmlReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = AmlEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return AmlReportType(
            correlation_id=report.correlation_id,
            subject_count=report.subject_count,
            clear=report.clear,
            alert_count=report.alert_count,
            monitor_count=report.monitor_count,
            subjects=[
                SubjectAlertType(
                    account=s.account,
                    status=s.status.value,
                    score=s.score,
                    txn_count=s.txn_count,
                    inbound_total=float(s.inbound_total),
                    outbound_total=float(s.outbound_total),
                    typologies=[
                        TypologyHitType(
                            typology=t.typology, weight=t.weight, detail=t.detail
                        )
                        for t in s.typologies
                    ],
                )
                for s in report.subjects
            ],
        )


schema = strawberry.Schema(query=Query)
