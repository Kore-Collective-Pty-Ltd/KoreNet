"""API Contract Intelligence engine — the read-only contract-diff pipeline.

Given a contract snapshot (current surface + published baseline + consumers),
the engine classifies each operation change, tracks deprecations, maps consumer
impact, then PROPOSES (never executes) block/version-bump/notify/enforce-sunset
runbooks. Every authoritative report is LICK-signed.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from .config import Settings
from .contract import assess_contract
from .models import ChangeType, ContractReport, ContractSnapshot
from .runbooks import build_proposals
from .security import LickSigner


class ContractEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self,
        snapshot: ContractSnapshot,
        correlation_id: str,
        today: Optional[date] = None,
    ) -> ContractReport:
        changes, deprecations = assess_contract(snapshot, self._settings, today)
        proposals = build_proposals(changes, deprecations, correlation_id)

        breaking_count = sum(1 for c in changes if c.change_type == ChangeType.BREAKING)

        report = ContractReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            operationCount=len(snapshot.endpoints),
            allCompatible=breaking_count == 0,
            breakingCount=breaking_count,
            changes=changes,
            deprecations=deprecations,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
