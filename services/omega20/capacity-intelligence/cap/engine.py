"""Capacity & Scaling Intelligence engine — the read-only capacity pipeline.

Given a capacity snapshot (workloads + node pools), the engine computes workload
headroom, HPA recommendations, node-pool saturation status + forecasts, then
PROPOSES (never executes) scale/tune/rightsize runbooks. Every authoritative
report is LICK-signed. Ratios use exact Decimal arithmetic.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .headroom import analyze_headroom, recommend_hpa
from .models import CapacityReport, CapacitySnapshot, ScaleAction
from .nodepools import analyze_node_pools
from .runbooks import build_proposals
from .security import LickSigner


class CapacityEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: CapacitySnapshot, correlation_id: str
    ) -> CapacityReport:
        headroom = analyze_headroom(snapshot.workloads, self._settings)
        hpa_recs = recommend_hpa(snapshot.workloads, self._settings)
        node_pools, forecasts = analyze_node_pools(snapshot.node_pools, self._settings)

        proposals = build_proposals(
            headroom, hpa_recs, node_pools, forecasts, self._settings, correlation_id
        )

        all_healthy = all(
            ns.scale_action != ScaleAction.SCALE_UP for ns in node_pools
        ) and all(not f.saturation_within_horizon for f in forecasts)

        report = CapacityReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            workloadCount=len(snapshot.workloads),
            nodePoolCount=len(snapshot.node_pools),
            allPoolsHealthy=all_healthy,
            headroom=headroom,
            hpaRecommendations=hpa_recs,
            nodePools=node_pools,
            forecasts=forecasts,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
