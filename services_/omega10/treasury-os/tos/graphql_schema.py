"""GraphQL schema (Strawberry) exposing the treasury surface read-only.

Queries the full treasury report for a caller-supplied snapshot is a control
operation on REST; GraphQL exposes the latest persisted report + positions.
No mutations — TOS never moves money.
"""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .security import new_correlation_id


@strawberry.type
class CurrencyPositionType:
    currency: str
    gross_balance: str
    available: str
    net_position: str
    net_position_base: str
    available_base: str


@strawberry.type
class LiquidityCoverageType:
    base_currency: str
    available_hqla_base: str
    stressed_outflow_base: str
    lcr: float
    floor: float
    compliant: bool


@strawberry.type
class FundingGapType:
    currency: str
    horizon_hours: int
    gap: str
    gap_base: str
    shortfall: bool


@strawberry.type
class FundingProposalType:
    runbook_id: str
    currency: str
    amount: str
    rationale: str
    confirmation_phrase: str


@strawberry.type
class TreasuryReportType:
    correlation_id: str
    base_currency: str
    total_available_base: str
    positions: List[CurrencyPositionType]
    liquidity_coverage: Optional[LiquidityCoverageType]
    funding_gaps: List[FundingGapType]
    proposals: List[FundingProposalType]


@strawberry.type
class Query:
    @strawberry.field(description="Most recent persisted treasury report.")
    async def latest_report(
        self, info: strawberry.Info
    ) -> Optional[TreasuryReportType]:
        repo = info.context["repository"]
        reports = await repo.recent_reports(1)
        if not reports:
            return None
        r = reports[0]["report"] if "report" in reports[0] else reports[0]
        cov = r.get("liquidityCoverage")
        return TreasuryReportType(
            correlation_id=r.get("correlationId", ""),
            base_currency=r.get("baseCurrency", ""),
            total_available_base=str(r.get("totalAvailableBase", "0")),
            positions=[
                CurrencyPositionType(
                    currency=p["currency"],
                    gross_balance=str(p["grossBalance"]),
                    available=str(p["available"]),
                    net_position=str(p["netPosition"]),
                    net_position_base=str(p["netPositionBase"]),
                    available_base=str(p["availableBase"]),
                )
                for p in r.get("positions", [])
            ],
            liquidity_coverage=(
                LiquidityCoverageType(
                    base_currency=cov["baseCurrency"],
                    available_hqla_base=str(cov["availableHqlaBase"]),
                    stressed_outflow_base=str(cov["stressedOutflowBase"]),
                    lcr=cov["lcr"],
                    floor=cov["floor"],
                    compliant=cov["compliant"],
                )
                if cov
                else None
            ),
            funding_gaps=[
                FundingGapType(
                    currency=g["currency"],
                    horizon_hours=g["horizonHours"],
                    gap=str(g["gap"]),
                    gap_base=str(g["gapBase"]),
                    shortfall=g["shortfall"],
                )
                for g in r.get("fundingGaps", [])
            ],
            proposals=[
                FundingProposalType(
                    runbook_id=p["runbookId"],
                    currency=p["currency"],
                    amount=str(p["amount"]),
                    rationale=p["rationale"],
                    confirmation_phrase=p["confirmationPhrase"],
                )
                for p in r.get("proposals", [])
            ],
        )


schema = strawberry.Schema(query=Query)
