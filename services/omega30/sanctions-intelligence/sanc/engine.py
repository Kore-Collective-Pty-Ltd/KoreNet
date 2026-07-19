"""The screening engine: turns a watchlist batch into a signed report."""

from __future__ import annotations

from datetime import datetime, timezone

from . import sanc as domain
from .config import Settings
from .models import SanctionsReport, SubjectStatus, WatchlistBatch
from .runbooks import build_proposals
from .security import LickSigner


class SanctionsEngine:
    """Deterministic screening pipeline with LICK-signed output."""

    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, batch: WatchlistBatch, correlation_id: str
    ) -> SanctionsReport:
        """Screen every subject, score list freshness and sign the report."""

        screens = domain.screen_subjects(batch, self._settings)
        freshness = domain.list_freshness(batch.entries, self._settings)
        proposals = build_proposals(
            screens, freshness, correlation_id, self._settings
        )

        hit_count = sum(1 for s in screens if s.status is SubjectStatus.HIT)
        review_count = sum(1 for s in screens if s.status is SubjectStatus.REVIEW)
        stale_list_count = sum(1 for f in freshness if f.stale)
        all_clear = hit_count == 0 and review_count == 0 and stale_list_count == 0

        report = SanctionsReport(
            correlation_id=correlation_id,
            generated_at=datetime.now(timezone.utc).isoformat(),
            subject_count=len(screens),
            all_clear=all_clear,
            hit_count=hit_count,
            review_count=review_count,
            stale_list_count=stale_list_count,
            list_source_count=len(freshness),
            subjects=screens,
            list_freshness=freshness,
            proposals=proposals,
            lick_signature=None,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
