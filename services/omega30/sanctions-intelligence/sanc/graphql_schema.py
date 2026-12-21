"""Strawberry GraphQL schema for Sanctions Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import SancEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class WatchlistMatchType:
    entry_id: str
    list_name: str
    source: str
    match_score: float
    match_class: str
    matched_name: str
    detail: str


@strawberry.type
class PartyAlertType:
    party: str
    status: str
    score: float
    match_count: int
    matches: List[WatchlistMatchType]


@strawberry.type
class SancReportType:
    correlation_id: str
    party_count: int
    clear: bool
    hit_count: int
    review_count: int
    parties: List[PartyAlertType]


@strawberry.type
class Query:
    @strawberry.field
    async def sanc_report(self) -> SancReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = SancEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return SancReportType(
            correlation_id=report.correlation_id,
            party_count=report.party_count,
            clear=report.clear,
            hit_count=report.hit_count,
            review_count=report.review_count,
            parties=[
                PartyAlertType(
                    party=p.party,
                    status=p.status.value,
                    score=float(p.score),
                    match_count=p.match_count,
                    matches=[
                        WatchlistMatchType(
                            entry_id=m.entry_id,
                            list_name=m.list_name,
                            source=m.source.value,
                            match_score=float(m.match_score),
                            match_class=m.match_class.value,
                            matched_name=m.matched_name,
                            detail=m.detail,
                        )
                        for m in p.matches
                    ],
                )
                for p in report.parties
            ],
        )


schema = strawberry.Schema(query=Query)
