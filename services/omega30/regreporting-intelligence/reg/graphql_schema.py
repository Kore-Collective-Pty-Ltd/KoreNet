"""Strawberry GraphQL schema for Regulatory Reporting Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import RegEngine
from .security import LickSigner, new_correlation_id
from .submissions import SubmissionsClient


@strawberry.type
class FindingHitType:
    finding: str
    weight: int
    detail: str


@strawberry.type
class ObligationAlertType:
    obligation: str
    status: str
    score: int
    filing_count: int
    fields_expected: int
    fields_present: int
    completeness_ratio: float
    late_ratio: float
    reported_value_total: float
    findings: List[FindingHitType]


@strawberry.type
class RegReportType:
    correlation_id: str
    obligation_count: int
    clear: bool
    alert_count: int
    monitor_count: int
    obligations: List[ObligationAlertType]


@strawberry.type
class Query:
    @strawberry.field
    async def reg_report(self) -> RegReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = RegEngine(settings, signer)
        upstream = SubmissionsClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return RegReportType(
            correlation_id=report.correlation_id,
            obligation_count=report.obligation_count,
            clear=report.clear,
            alert_count=report.alert_count,
            monitor_count=report.monitor_count,
            obligations=[
                ObligationAlertType(
                    obligation=o.obligation,
                    status=o.status.value,
                    score=o.score,
                    filing_count=o.filing_count,
                    fields_expected=o.fields_expected,
                    fields_present=o.fields_present,
                    completeness_ratio=float(o.completeness_ratio),
                    late_ratio=float(o.late_ratio),
                    reported_value_total=float(o.reported_value_total),
                    findings=[
                        FindingHitType(
                            finding=f.finding, weight=f.weight, detail=f.detail
                        )
                        for f in o.findings
                    ],
                )
                for o in report.obligations
            ],
        )


schema = strawberry.Schema(query=Query)
