"""Corridor Performance Intelligence engine: scores a snapshot into a
LICK-signed report with PROPOSE-ONLY runbooks. Read-only; posts nothing."""

from __future__ import annotations

from typing import List

from .config import Settings
from .corridor import (
    latency_view,
    route_recommendations,
    score_corridors,
)
from .models import (
    CorridorLatency,
    CorridorReport,
    CorridorScore,
    CorridorSnapshot,
    CorridorStatus,
    RouteRecommendation,
)
from .runbooks import build_proposals
from .security import LickSigner


class CorridorEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def score(self, snapshot: CorridorSnapshot) -> List[CorridorScore]:
        return score_corridors(snapshot.corridors, self._settings)

    def analyze(
        self, snapshot: CorridorSnapshot, correlation_id: str
    ) -> CorridorReport:
        scored = self.score(snapshot)
        proposals = build_proposals(scored, self._settings, correlation_id)

        degraded = sum(1 for s in scored if s.status == CorridorStatus.DEGRADED)
        failing = sum(1 for s in scored if s.status == CorridorStatus.FAILING)
        idle = sum(1 for s in scored if s.status == CorridorStatus.IDLE)
        breaches = sum(
            (1 if s.latency_breach else 0)
            + (1 if s.cost_breach else 0)
            + (1 if s.spread_breach else 0)
            for s in scored
        )
        all_healthy = all(s.status == CorridorStatus.HEALTHY for s in scored)

        report = CorridorReport(
            correlationId=correlation_id,
            corridorCount=len(scored),
            allHealthy=all_healthy,
            degradedCount=degraded,
            failingCount=failing,
            idleCount=idle,
            breachCount=breaches,
            corridors=scored,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report

    def latency(self, snapshot: CorridorSnapshot) -> List[CorridorLatency]:
        return latency_view(self.score(snapshot))

    def routing(self, snapshot: CorridorSnapshot) -> List[RouteRecommendation]:
        return route_recommendations(self.score(snapshot))
