"""The coverage analysis engine — orchestrates scoring, gap detection, proposals.

The engine is pure with respect to I/O: it takes an inventory, produces a fully
populated :class:`CoverageReport`, and LICK-signs it. Persistence and event emission
are handled by the caller.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .config import Settings
from .coverage import compute_coverage
from .gaps import detect_gaps
from .models import CoverageReport, CoverageStatus, ObservabilityInventory
from .runbooks import build_proposals
from .security import LickSigner


class ObsEngine:
    """Computes and signs observability coverage reports."""

    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, inventory: ObservabilityInventory, correlation_id: str
    ) -> CoverageReport:
        entities = inventory.entities
        coverage = compute_coverage(entities, self._settings)
        gaps = detect_gaps(entities, self._settings)
        proposals = build_proposals(gaps, self._settings, correlation_id)

        failing_count = sum(
            1 for item in coverage if item.status == CoverageStatus.FAILING
        )
        all_covered = bool(coverage) and all(
            item.status == CoverageStatus.HEALTHY for item in coverage
        )

        report = CoverageReport(
            correlation_id=correlation_id,
            generated_at=datetime.now(timezone.utc).isoformat(),
            entity_count=len(coverage),
            all_entities_covered=all_covered,
            failing_count=failing_count,
            entities=coverage,
            gaps=gaps,
            proposals=proposals,
            lick_signature=None,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
