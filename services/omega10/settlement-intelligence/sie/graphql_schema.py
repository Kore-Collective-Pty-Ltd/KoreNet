"""GraphQL schema (Strawberry) exposing the intelligence surface read-only.

Provides queries for a full intelligence report, certainty scores, SLA
forecast, liquidity-at-risk, reconciliation intelligence, exception clusters
and settlement score history. The GraphQL context injects the engine + repo
built at app startup. There are NO mutations — SIE is read-only.
"""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .models import IntelligenceReport
from .security import new_correlation_id


@strawberry.type
class DriverType:
    factor: str
    weight: float
    detail: str


@strawberry.type
class CertaintyScoreType:
    settlement_id: str
    corridor: str
    certainty: float
    band: str
    predicted_outcome: str
    predicted_completion_minutes: Optional[float]
    requires_attention: bool
    drivers: List[DriverType]


@strawberry.type
class OutcomeType:
    window: str
    scored: int
    complete: int
    delayed: int
    failed: int
    mean_certainty: float
    at_risk_value: str
    scores: List[CertaintyScoreType]


@strawberry.type
class SlaForecastType:
    window: str
    horizon_minutes: int
    current_compliance_rate: float
    forecast_compliance_rate: float
    forecast_breaches: int
    breach_probability: float
    trend: str
    at_risk_settlement_ids: List[str]


@strawberry.type
class LiquidityAtRiskType:
    window: str
    total_at_risk: str
    expected_shortfall: str
    confidence_level: float


@strawberry.type
class ReconBreakType:
    break_id: str
    classification: str
    corridor: str
    amount_delta: str
    confidence: float
    root_cause: str
    recommended_runbook: Optional[str]


@strawberry.type
class ExceptionClusterType:
    cluster_id: int
    label: str
    size: int
    dominant_type: str
    dominant_corridor: str
    dominant_rail: str
    mean_age_minutes: float
    root_cause_hypothesis: str
    member_ids: List[str]


@strawberry.type
class RunbookProposalType:
    runbook_id: str
    rationale: str
    expected_outcome: str
    confirmation_phrase: str


@strawberry.type
class IntelligenceReportType:
    window: str
    correlation_id: str
    outcome: Optional[OutcomeType]
    sla_forecast: Optional[SlaForecastType]
    liquidity_at_risk: Optional[LiquidityAtRiskType]
    recon_breaks: List[ReconBreakType]
    exception_clusters: List[ExceptionClusterType]
    recommended_runbooks: List[RunbookProposalType]


def _to_gql(report: IntelligenceReport) -> IntelligenceReportType:
    outcome = None
    if report.outcome:
        outcome = OutcomeType(
            window=report.outcome.window,
            scored=report.outcome.scored,
            complete=report.outcome.complete,
            delayed=report.outcome.delayed,
            failed=report.outcome.failed,
            mean_certainty=report.outcome.mean_certainty,
            at_risk_value=str(report.outcome.at_risk_value),
            scores=[
                CertaintyScoreType(
                    settlement_id=s.settlement_id,
                    corridor=s.corridor,
                    certainty=s.certainty,
                    band=s.band,
                    predicted_outcome=s.predicted_outcome.value,
                    predicted_completion_minutes=s.predicted_completion_minutes,
                    requires_attention=s.requires_attention,
                    drivers=[
                        DriverType(factor=d.factor, weight=d.weight, detail=d.detail)
                        for d in s.drivers
                    ],
                )
                for s in report.outcome.scores
            ],
        )
    sla = None
    if report.sla_forecast:
        f = report.sla_forecast
        sla = SlaForecastType(
            window=f.window,
            horizon_minutes=f.horizon_minutes,
            current_compliance_rate=f.current_compliance_rate,
            forecast_compliance_rate=f.forecast_compliance_rate,
            forecast_breaches=f.forecast_breaches,
            breach_probability=f.breach_probability,
            trend=f.trend,
            at_risk_settlement_ids=f.at_risk_settlement_ids,
        )
    liq = None
    if report.liquidity_at_risk:
        l = report.liquidity_at_risk
        liq = LiquidityAtRiskType(
            window=l.window,
            total_at_risk=str(l.total_at_risk),
            expected_shortfall=str(l.expected_shortfall),
            confidence_level=l.confidence_level,
        )
    recon_breaks: List[ReconBreakType] = []
    if report.reconciliation:
        recon_breaks = [
            ReconBreakType(
                break_id=c.break_id,
                classification=c.classification.value,
                corridor=c.corridor,
                amount_delta=str(c.amount_delta),
                confidence=c.confidence,
                root_cause=c.root_cause,
                recommended_runbook=c.recommended_runbook,
            )
            for c in report.reconciliation.classified
        ]
    clusters: List[ExceptionClusterType] = []
    if report.exceptions:
        clusters = [
            ExceptionClusterType(
                cluster_id=c.cluster_id,
                label=c.label,
                size=c.size,
                dominant_type=c.dominant_type,
                dominant_corridor=c.dominant_corridor,
                dominant_rail=c.dominant_rail,
                mean_age_minutes=c.mean_age_minutes,
                root_cause_hypothesis=c.root_cause_hypothesis,
                member_ids=c.member_ids,
            )
            for c in report.exceptions.clusters
        ]
    runbooks = [
        RunbookProposalType(
            runbook_id=p["runbookId"],
            rationale=p["rationale"],
            expected_outcome=p["expectedOutcome"],
            confirmation_phrase=p["confirmationPhrase"],
        )
        for p in report.recommended_runbooks
    ]
    return IntelligenceReportType(
        window=report.window,
        correlation_id=report.correlation_id,
        outcome=outcome,
        sla_forecast=sla,
        liquidity_at_risk=liq,
        recon_breaks=recon_breaks,
        exception_clusters=clusters,
        recommended_runbooks=runbooks,
    )


@strawberry.type
class Query:
    @strawberry.field(description="Full settlement intelligence report for a window.")
    async def intelligence_report(
        self, info: strawberry.Info, window: str
    ) -> IntelligenceReportType:
        engine = info.context["engine"]
        corr = new_correlation_id()
        report = await engine.analyze_window(window, corr, persist=False)
        return _to_gql(report)

    @strawberry.field(description="Certainty scores for a window's pending queue.")
    async def certainty_scores(
        self, info: strawberry.Info, window: str
    ) -> List[CertaintyScoreType]:
        engine = info.context["engine"]
        corr = new_correlation_id()
        report = await engine.analyze_window(window, corr, persist=False)
        gql = _to_gql(report)
        return gql.outcome.scores if gql.outcome else []

    @strawberry.field(description="Historical certainty scores for one settlement.")
    async def settlement_history(
        self, info: strawberry.Info, settlement_id: str, limit: int = 50
    ) -> List[strawberry.scalars.JSON]:
        repo = info.context["repository"]
        return await repo.settlement_history(settlement_id, limit)


schema = strawberry.Schema(query=Query)
