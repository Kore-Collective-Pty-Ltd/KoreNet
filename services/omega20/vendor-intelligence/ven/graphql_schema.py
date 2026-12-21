"""Strawberry GraphQL schema for Vendor Spend Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import SpendEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class DimensionType:
    dimension: str
    score: float
    status: str
    rationale: str


@strawberry.type
class LicenseAssessmentType:
    vendor: str
    name: str
    currency: str
    license_score: float
    status: str
    dimensions: List[DimensionType]


@strawberry.type
class VendorSpendReportType:
    correlation_id: str
    license_count: int
    all_licenses_healthy: bool
    failing_count: int
    licenses: List[LicenseAssessmentType]


@strawberry.type
class Query:
    @strawberry.field
    async def vendor_spend_report(self) -> VendorSpendReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = SpendEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return VendorSpendReportType(
            correlation_id=report.correlation_id,
            license_count=report.license_count,
            all_licenses_healthy=report.all_licenses_healthy,
            failing_count=report.failing_count,
            licenses=[
                LicenseAssessmentType(
                    vendor=a.vendor,
                    name=a.name,
                    currency=a.currency,
                    license_score=float(a.license_score),
                    status=a.status.value,
                    dimensions=[
                        DimensionType(
                            dimension=r.dimension,
                            score=float(r.score),
                            status=r.status.value,
                            rationale=r.rationale,
                        )
                        for r in [
                            a.renewal,
                            a.utilisation,
                            a.rightsizing,
                            a.spend,
                            a.contract,
                        ]
                    ],
                )
                for a in report.licenses
            ],
        )


schema = strawberry.Schema(query=Query)
