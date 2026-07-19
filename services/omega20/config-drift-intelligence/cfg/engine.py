"""Config Drift Intelligence engine — the read-only drift-detection pipeline.

Given a drift snapshot (resources with desired + actual config), the engine
classifies each resource IN_SYNC / DRIFTED / CRITICAL, then PROPOSES (never
executes) revert/reconcile/adopt/prune runbooks. Every authoritative report is
LICK-signed.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .drift import assess_resources
from .models import ConfigDriftReport, DriftSnapshot, DriftStatus
from .runbooks import build_proposals
from .security import LickSigner


class DriftEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: DriftSnapshot, correlation_id: str
    ) -> ConfigDriftReport:
        resources = assess_resources(snapshot.resources, self._settings)
        proposals = build_proposals(
            resources, correlation_id, self._settings.treat_extra_as_drift
        )

        critical = sum(1 for r in resources if r.status == DriftStatus.CRITICAL)
        drifted = sum(1 for r in resources if r.status == DriftStatus.DRIFTED)
        all_in_sync = all(r.status == DriftStatus.IN_SYNC for r in resources)

        report = ConfigDriftReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            resourceCount=len(snapshot.resources),
            allInSync=all_in_sync,
            criticalCount=critical,
            driftedCount=drifted,
            resources=resources,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
