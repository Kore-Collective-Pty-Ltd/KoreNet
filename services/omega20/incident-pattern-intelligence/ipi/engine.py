"""The Incident Pattern Intelligence analysis engine.

Pipeline: cluster the incident history, detect prevention-relevant patterns, build
propose-only runbook recommendations, aggregate a report and LICK-sign it. The engine
performs no financial execution and mutates no external state.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from .clustering import build_clusters
from .config import Settings
from .models import ClusterStatus, IncidentHistory, PatternReport
from .patterns import detect_patterns
from .runbooks import build_proposals
from .security import LickSigner, new_correlation_id


class IpiEngine:
    """Deterministic incident-pattern analyzer."""

    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, history: IncidentHistory, correlation_id: str | None = None
    ) -> PatternReport:
        cid = correlation_id or new_correlation_id()
        incidents = list(history.incidents)

        clusters = build_clusters(incidents, self._settings)
        patterns = detect_patterns(clusters, incidents, self._settings)
        proposals = build_proposals(patterns, self._settings, cid)

        chronic_count = sum(
            1
            for cluster in clusters
            if cluster.occurrence_count >= self._settings.chronic_threshold
        )
        failing_count = sum(
            1 for cluster in clusters if cluster.status is ClusterStatus.FAILING
        )
        all_healthy = bool(clusters) and all(
            cluster.status is ClusterStatus.HEALTHY for cluster in clusters
        )

        report = PatternReport(
            correlation_id=cid,
            generated_at=datetime.now(timezone.utc).isoformat(),
            incident_count=len(incidents),
            cluster_count=len(clusters),
            chronic_count=chronic_count,
            failing_count=failing_count,
            all_clusters_healthy=all_healthy,
            clusters=clusters,
            patterns=patterns,
            proposals=proposals,
            lick_signature=None,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report

    def clusters(self, history: IncidentHistory) -> List:
        return build_clusters(list(history.incidents), self._settings)
