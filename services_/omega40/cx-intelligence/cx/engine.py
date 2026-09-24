"""Customer Journey / CX Intelligence engine: scores a journey snapshot into a
LICK-signed report with PROPOSE-ONLY runbooks. Read-only; posts nothing."""

from __future__ import annotations

from typing import List

from .config import Settings
from .cx import dropoff_views, friction_views, score_funnels
from .models import (
    FrictionView,
    Funnel,
    FunnelScore,
    FunnelView,
    JourneyReport,
    JourneySnapshot,
    JourneyStatus,
)
from .runbooks import build_proposals
from .security import LickSigner


class CxEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def score(self, snapshot: JourneySnapshot) -> List[FunnelScore]:
        return score_funnels(snapshot.funnels, self._settings)

    def analyze(self, snapshot: JourneySnapshot, correlation_id: str) -> JourneyReport:
        scored = self.score(snapshot)
        proposals = build_proposals(scored, self._settings, correlation_id)

        degraded = sum(1 for s in scored if s.status == JourneyStatus.DEGRADED)
        failing = sum(1 for s in scored if s.status == JourneyStatus.FAILING)
        breaches = sum(
            (1 if s.activation_breach else 0)
            + (1 if s.dropoff_breach else 0)
            + (1 if s.friction_breach else 0)
            + (1 if s.ttv_breach else 0)
            for s in scored
        )
        all_healthy = all(s.status == JourneyStatus.HEALTHY for s in scored)

        report = JourneyReport(
            correlationId=correlation_id,
            funnelCount=len(scored),
            allHealthy=all_healthy,
            degradedCount=degraded,
            failingCount=failing,
            breachCount=breaches,
            funnels=scored,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report

    def dropoff(self, snapshot: JourneySnapshot) -> List[FunnelView]:
        return dropoff_views(self._funnels(snapshot), self._settings)

    def friction(self, snapshot: JourneySnapshot) -> List[FrictionView]:
        return friction_views(self._funnels(snapshot), self._settings)

    @staticmethod
    def _funnels(snapshot: JourneySnapshot) -> List[Funnel]:
        return snapshot.funnels
