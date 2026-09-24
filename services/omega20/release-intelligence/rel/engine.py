"""Release Train Intelligence analysis engine.

Orchestrates scoring, collision detection and propose-only runbook generation,
then LICK-signs the authoritative report (NO_SIGNATURE_NO_TRUST).
"""

from __future__ import annotations

from typing import Optional

from .checks import detect_collisions, score_services
from .config import Settings
from .models import ReleaseTrain, ReleaseTrainReport, ServiceStatus
from .runbooks import build_proposals
from .security import LickSigner, new_correlation_id


class ReleaseEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, train: ReleaseTrain, correlation_id: Optional[str] = None
    ) -> ReleaseTrainReport:
        cid = correlation_id or new_correlation_id()

        services = score_services(train.services, self._settings)
        collisions = detect_collisions(train.services, self._settings)
        proposals = build_proposals(train.name, services, collisions, cid)

        blocked = sum(1 for r in services if r.status == ServiceStatus.BLOCKED)
        all_ready = bool(services) and all(
            r.status == ServiceStatus.READY for r in services
        )

        report = ReleaseTrainReport(
            correlationId=cid,
            train=train.name,
            scheduledAt=train.scheduled_at,
            serviceCount=len(services),
            allServicesReady=all_ready,
            blockedCount=blocked,
            collisionCount=len(collisions),
            services=services,
            collisions=collisions,
            proposals=proposals,
        )

        payload = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(payload).to_dict()
        return report
