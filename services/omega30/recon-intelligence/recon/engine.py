"""Settlement Reconciliation Intelligence engine — read-only reconciliation.

SHADOW-MODE. Given a reconciliation snapshot (nostro/vostro accounts with
our-book vs bank-statement entries), the engine matches entries, classifies
breaks and unmatched items, ages them, then PROPOSES (never posts) investigate/
chase/escalate/write-off-review runbooks. Every report is LICK-signed; amounts
use exact Decimal.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .models import AccountStatus, ReconReport, ReconSnapshot
from .recon import reconcile_accounts
from .runbooks import build_proposals
from .security import LickSigner


class ReconEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: ReconSnapshot, correlation_id: str) -> ReconReport:
        accounts = reconcile_accounts(snapshot.accounts, self._settings)
        proposals = build_proposals(accounts, correlation_id)

        break_count = sum(len(a.breaks) for a in accounts)
        unmatched_count = sum(len(a.unmatched) for a in accounts)
        critical = sum(1 for a in accounts if a.status == AccountStatus.CRITICAL)
        all_reconciled = all(a.status == AccountStatus.RECONCILED for a in accounts)

        report = ReconReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            accountCount=len(snapshot.accounts),
            allReconciled=all_reconciled,
            breakCount=break_count,
            unmatchedCount=unmatched_count,
            criticalCount=critical,
            accounts=accounts,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
