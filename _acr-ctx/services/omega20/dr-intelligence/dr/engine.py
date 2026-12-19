"""The DR readiness analysis engine.

Composes readiness scoring, gap detection and propose-only runbook recommendations
into a single authoritative, LICK-signed :class:`ReadinessReport`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from .config import Settings
from .gaps import detect_gaps
from .models import DrInventory, ReadinessReport, ReadinessStatus
from .readiness import compute_readiness
from .runbooks import build_proposals
from .security import LickSigner


class DrEngine:
    """Analyzes a DR inventory into a signed readiness report."""

    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self,
        inventory: DrInventory,
        correlation_id: str,
        now: Optional[datetime] = None,
    ) -> ReadinessReport:
        reference = now or datetime.now(timezone.utc)

        readiness = compute_readiness(inventory.resources, self._settings, reference)
        gaps = detect_gaps(readiness, self._settings)
        proposals = build_proposals(gaps, self._settings, correlation_id)

        failing_count = sum(
            1 for item in readiness if item.status == ReadinessStatus.FAILING
        )
        all_ready = bool(readiness) and all(
            item.status == ReadinessStatus.HEALTHY for item in readiness
        )

        report = ReadinessReport(
            correlation_id=correlation_id,
            generated_at=reference.isoformat(),
            resource_count=len(readiness),
            all_resources_ready=all_ready,
            failing_count=failing_count,
            resources=readiness,
            gaps=gaps,
            proposals=proposals,
            lick_signature=None,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
