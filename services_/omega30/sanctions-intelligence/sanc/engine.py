"""Sanctions & Watchlist Screening Intelligence engine — read-only screening.

SHADOW-MODE. Given a screening snapshot (parties + a watchlist), the engine scores
deterministic name matches per party, then PROPOSES (never blocks, holds, freezes,
rejects a payment, or files a report) escalate-hit / review-potential /
clear-false-positive / file-SAR-review runbooks. Every authoritative report is
LICK-signed; match scores use exact Decimal.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .models import PartyStatus, SancReport, ScreeningSnapshot
from .runbooks import build_proposals
from .screening import screen_parties
from .security import LickSigner


class SancEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: ScreeningSnapshot, correlation_id: str) -> SancReport:
        parties = screen_parties(snapshot.parties, snapshot.watchlist, self._settings)
        proposals = build_proposals(parties, correlation_id)

        hits = sum(1 for p in parties if p.status == PartyStatus.HIT)
        reviews = sum(1 for p in parties if p.status == PartyStatus.REVIEW)
        clear = all(p.status == PartyStatus.CLEAR for p in parties)

        report = SancReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            partyCount=len(snapshot.parties),
            clear=clear,
            hitCount=hits,
            reviewCount=reviews,
            parties=parties,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
