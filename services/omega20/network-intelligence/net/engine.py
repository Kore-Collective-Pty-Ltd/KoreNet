"""Network Path Intelligence engine — the read-only network pipeline.

Given a network snapshot (paths + NSG rules + routes), the engine assesses
reachability, egress exposure and latency per path, detects NSG/route drift,
then PROPOSES (never executes) open/block/tighten/fix runbooks. Every
authoritative report is LICK-signed.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .models import NetworkReport, NetworkSnapshot, PathStatusLevel
from .paths import assess_paths, detect_drift
from .runbooks import build_proposals
from .security import LickSigner


class NetworkEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: NetworkSnapshot, correlation_id: str) -> NetworkReport:
        paths = assess_paths(snapshot.paths, self._settings)
        nsg_drift, route_drift = detect_drift(snapshot.nsg_rules, snapshot.routes)
        proposals = build_proposals(paths, nsg_drift, route_drift, correlation_id)

        failing = sum(1 for p in paths if p.status == PathStatusLevel.FAIL)
        all_healthy = (
            all(p.status == PathStatusLevel.OK for p in paths)
            and not nsg_drift
            and not route_drift
        )

        report = NetworkReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            pathCount=len(snapshot.paths),
            allPathsHealthy=all_healthy,
            failingCount=failing,
            paths=paths,
            nsgDrift=nsg_drift,
            routeDrift=route_drift,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
