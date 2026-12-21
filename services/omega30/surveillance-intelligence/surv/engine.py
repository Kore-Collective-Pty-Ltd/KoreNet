"""Market Abuse Surveillance Intelligence engine - read-only surveillance.

SHADOW-MODE. Given an order-flow snapshot (participants + their order events and
trade prints), the engine scores market-abuse patterns per participant, then
PROPOSES (never halts, cancels, or files) escalate / enhanced-watch / STOR /
cross-account-investigation runbooks. Every authoritative report is LICK-signed;
quantities and prices use exact Decimal.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .models import OrderFlowSnapshot, ParticipantStatus, SurvReport
from .patterns import assess_participants
from .runbooks import build_proposals
from .security import LickSigner


class SurvEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: OrderFlowSnapshot, correlation_id: str) -> SurvReport:
        participants = assess_participants(snapshot.participants, self._settings)
        proposals = build_proposals(participants, correlation_id)

        alert = sum(1 for p in participants if p.status == ParticipantStatus.ALERT)
        monitor = sum(1 for p in participants if p.status == ParticipantStatus.MONITOR)
        clear = all(p.status == ParticipantStatus.CLEAR for p in participants)

        report = SurvReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            participantCount=len(snapshot.participants),
            clear=clear,
            alertCount=alert,
            monitorCount=monitor,
            participants=participants,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
