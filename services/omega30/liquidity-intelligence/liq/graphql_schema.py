"""Strawberry GraphQL schema for read-only liquidity-risk analysis."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

import strawberry

from .config import get_settings
from .engine import LiquidityEngine
from .models import LiquidityPosition, LiquiditySnapshot
from .security import LickSigner, new_correlation_id


@strawberry.input
class LiquidityPositionInput:
    entity: str
    currency: str = "ZAR"
    hqla: str = "0"
    net_outflows_30d: str = "0"
    available_stable_funding: str = "0"
    required_stable_funding: str = "0"
    intraday_buffer: str = "0"
    intraday_projected_peak: str = "0"


@strawberry.type
class SignalHitType:
    signal: str
    detail: str


@strawberry.type
class PositionAssessmentType:
    entity: str
    currency: str
    status: str
    severity: str
    lcr: Optional[str]
    nsfr: Optional[str]
    intraday_utilisation: Optional[str]
    funding_gap: str
    signals: List[SignalHitType]
    reasons: List[str]


@strawberry.type
class RunbookProposalType:
    runbook_id: str
    target: str
    rationale: str
    confirmation_phrase: str


@strawberry.type
class LiquidityReportType:
    correlation_id: str
    generated_at: datetime
    position_count: int
    clear: bool
    breach_count: int
    at_risk_count: int
    worst_severity: str
    positions: List[PositionAssessmentType]
    proposals: List[RunbookProposalType]
    lick_key_id: Optional[str]


def _build(positions: List[LiquidityPositionInput]) -> LiquidityReportType:
    settings = get_settings()
    signer = LickSigner(settings)
    engine = LiquidityEngine(settings, signer)
    snapshot = LiquiditySnapshot(
        capturedAt=datetime.now(timezone.utc),
        positions=[
            LiquidityPosition(
                entity=p.entity,
                currency=p.currency,
                hqla=Decimal(p.hqla),
                netOutflows30d=Decimal(p.net_outflows_30d),
                availableStableFunding=Decimal(p.available_stable_funding),
                requiredStableFunding=Decimal(p.required_stable_funding),
                intradayBuffer=Decimal(p.intraday_buffer),
                intradayProjectedPeak=Decimal(p.intraday_projected_peak),
            )
            for p in positions
        ],
    )
    report = engine.build_report(snapshot, new_correlation_id())
    return LiquidityReportType(
        correlation_id=report.correlation_id,
        generated_at=report.generated_at,
        position_count=report.position_count,
        clear=report.clear,
        breach_count=report.breach_count,
        at_risk_count=report.at_risk_count,
        worst_severity=report.worst_severity.value,
        positions=[
            PositionAssessmentType(
                entity=a.entity,
                currency=a.currency,
                status=a.status.value,
                severity=a.severity.value,
                lcr=str(a.lcr) if a.lcr is not None else None,
                nsfr=str(a.nsfr) if a.nsfr is not None else None,
                intraday_utilisation=(
                    str(a.intraday_utilisation)
                    if a.intraday_utilisation is not None
                    else None
                ),
                funding_gap=str(a.funding_gap),
                signals=[
                    SignalHitType(signal=s.signal, detail=s.detail) for s in a.signals
                ],
                reasons=a.reasons,
            )
            for a in report.positions
        ],
        proposals=[
            RunbookProposalType(
                runbook_id=p.runbook_id,
                target=p.target,
                rationale=p.rationale,
                confirmation_phrase=p.confirmation_phrase,
            )
            for p in report.proposals
        ],
        lick_key_id=(report.lick_signature or {}).get("keyId"),
    )


@strawberry.type
class Query:
    @strawberry.field(description="Analyze a set of liquidity positions.")
    def analyze(self, positions: List[LiquidityPositionInput]) -> LiquidityReportType:
        return _build(positions)


schema = strawberry.Schema(query=Query)
