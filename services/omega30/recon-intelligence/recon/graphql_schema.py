"""Strawberry GraphQL schema for Settlement Reconciliation Intelligence."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import ReconEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class BreakType:
    reference: str
    kind: str
    our_value: str
    their_value: str
    delta: str
    material: bool


@strawberry.type
class UnmatchedItemType:
    reference: str
    side: str
    amount: float
    age_days: int
    stale: bool
    critical: bool


@strawberry.type
class AccountReconType:
    account: str
    currency: str
    kind: str
    status: str
    matched_count: int
    oldest_unmatched_days: int
    breaks: List[BreakType]
    unmatched: List[UnmatchedItemType]


@strawberry.type
class ReconReportType:
    correlation_id: str
    account_count: int
    all_reconciled: bool
    break_count: int
    unmatched_count: int
    critical_count: int
    accounts: List[AccountReconType]


@strawberry.type
class Query:
    @strawberry.field
    async def recon_report(self) -> ReconReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = ReconEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return ReconReportType(
            correlation_id=report.correlation_id,
            account_count=report.account_count,
            all_reconciled=report.all_reconciled,
            break_count=report.break_count,
            unmatched_count=report.unmatched_count,
            critical_count=report.critical_count,
            accounts=[
                AccountReconType(
                    account=a.account,
                    currency=a.currency,
                    kind=a.kind,
                    status=a.status.value,
                    matched_count=a.matched_count,
                    oldest_unmatched_days=a.oldest_unmatched_days,
                    breaks=[
                        BreakType(
                            reference=b.reference,
                            kind=b.kind,
                            our_value=b.our_value,
                            their_value=b.their_value,
                            delta=b.delta,
                            material=b.material,
                        )
                        for b in a.breaks
                    ],
                    unmatched=[
                        UnmatchedItemType(
                            reference=u.reference,
                            side=u.side,
                            amount=float(u.amount),
                            age_days=u.age_days,
                            stale=u.stale,
                            critical=u.critical,
                        )
                        for u in a.unmatched
                    ],
                )
                for a in report.accounts
            ],
        )


schema = strawberry.Schema(query=Query)
