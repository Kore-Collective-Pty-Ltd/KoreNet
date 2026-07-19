"""Strawberry GraphQL schema for Settlement & Payment Risk Intelligence."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import RiskEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class ObligationRiskType:
    reference: str
    pay_currency: str
    receive_currency: str
    counterparty: str
    method: str
    status: str
    herstatt_exposure: str
    herstatt_risk: bool
    cls_gap: bool
    fail_bucket: str
    risk_factors: List[str]


@strawberry.type
class RiskReportType:
    correlation_id: str
    obligation_count: int
    all_clear: bool
    herstatt_count: int
    cls_gap_count: int
    at_risk_count: int
    critical_count: int
    total_herstatt_exposure: str
    obligations: List[ObligationRiskType]


@strawberry.type
class Query:
    @strawberry.field
    async def risk_report(self) -> RiskReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = RiskEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return RiskReportType(
            correlation_id=report.correlation_id,
            obligation_count=report.obligation_count,
            all_clear=report.all_clear,
            herstatt_count=report.herstatt_count,
            cls_gap_count=report.cls_gap_count,
            at_risk_count=report.at_risk_count,
            critical_count=report.critical_count,
            total_herstatt_exposure=report.total_herstatt_exposure,
            obligations=[
                ObligationRiskType(
                    reference=o.reference,
                    pay_currency=o.pay_currency,
                    receive_currency=o.receive_currency,
                    counterparty=o.counterparty,
                    method=o.method.value,
                    status=o.status.value,
                    herstatt_exposure=o.herstatt_exposure,
                    herstatt_risk=o.herstatt_risk,
                    cls_gap=o.cls_gap,
                    fail_bucket=o.fail_bucket.value,
                    risk_factors=o.risk_factors,
                )
                for o in report.obligations
            ],
        )


schema = strawberry.Schema(query=Query)
