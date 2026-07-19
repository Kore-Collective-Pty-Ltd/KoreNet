"""Strawberry GraphQL schema exposing the latest signed sanctions report."""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .config import get_settings
from .engine import SanctionsEngine
from .models import SanctionsReport
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient, UpstreamError


@strawberry.type
class MatchType:
    entry_id: str
    list_source: str
    program: str
    match_tier: str
    score: str
    matched_name: str
    on_active_list: bool
    disambiguated: bool
    disambiguation_reason: str


@strawberry.type
class ListFreshnessType:
    list_source: str
    entry_count: int
    oldest_hours: int
    newest_hours: int
    stale: bool


@strawberry.type
class SubjectScreenType:
    subject_id: str
    name: str
    status: str
    top_score: str
    match_count: int
    disambiguated_count: int
    matches: List[MatchType]


@strawberry.type
class SanctionsReportType:
    correlation_id: str
    generated_at: str
    subject_count: int
    all_clear: bool
    hit_count: int
    review_count: int
    stale_list_count: int
    list_source_count: int
    subjects: List[SubjectScreenType]
    list_freshness: List[ListFreshnessType]


def _to_gql(report: SanctionsReport) -> SanctionsReportType:
    return SanctionsReportType(
        correlation_id=report.correlation_id,
        generated_at=report.generated_at,
        subject_count=report.subject_count,
        all_clear=report.all_clear,
        hit_count=report.hit_count,
        review_count=report.review_count,
        stale_list_count=report.stale_list_count,
        list_source_count=report.list_source_count,
        subjects=[
            SubjectScreenType(
                subject_id=s.subject_id,
                name=s.name,
                status=s.status.value,
                top_score=str(s.top_score),
                match_count=s.match_count,
                disambiguated_count=s.disambiguated_count,
                matches=[
                    MatchType(
                        entry_id=m.entry_id,
                        list_source=m.list_source,
                        program=m.program,
                        match_tier=m.match_tier,
                        score=str(m.score),
                        matched_name=m.matched_name,
                        on_active_list=m.on_active_list,
                        disambiguated=m.disambiguated,
                        disambiguation_reason=m.disambiguation_reason,
                    )
                    for m in s.matches
                ],
            )
            for s in report.subjects
        ],
        list_freshness=[
            ListFreshnessType(
                list_source=f.list_source,
                entry_count=f.entry_count,
                oldest_hours=f.oldest_hours,
                newest_hours=f.newest_hours,
                stale=f.stale,
            )
            for f in report.list_freshness
        ],
    )


@strawberry.type
class Query:
    @strawberry.field
    async def sanctions_report(self) -> Optional[SanctionsReportType]:
        """Fetch the upstream batch, screen it and return the signed report."""

        settings = get_settings()
        signer = LickSigner(settings)
        engine = SanctionsEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        try:
            batch = await upstream.batch(correlation_id)
        except UpstreamError:
            return None
        report = engine.analyze(batch, correlation_id)
        return _to_gql(report)


schema = strawberry.Schema(query=Query)
