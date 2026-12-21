"""Treasury Efficiency Intelligence engine — the read-only efficiency pipeline.

SHADOW-MODE. Given a treasury snapshot (accounts + corridors), the engine
detects idle liquidity and corridor-cost inefficiency, then PROPOSES (never
executes) rebalance/redeploy/reroute/renegotiate runbooks. Moves no money.
Every authoritative report is LICK-signed and uses exact Decimal arithmetic.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Dict

from .config import Settings
from .efficiency import assess_accounts, assess_corridors
from .models import (
    AccountStatus,
    CorridorStatus,
    TreasuryEfficiencyReport,
    TreasurySnapshot,
)
from .runbooks import build_proposals
from .security import LickSigner


class EfficiencyEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: TreasurySnapshot, correlation_id: str
    ) -> TreasuryEfficiencyReport:
        accounts = assess_accounts(snapshot.accounts, self._settings)
        corridors = assess_corridors(snapshot.corridors, self._settings)
        proposals = build_proposals(accounts, corridors, self._settings, correlation_id)

        idle = sum(1 for a in accounts if a.status == AccountStatus.IDLE)
        underyielding = sum(
            1 for a in accounts if a.status == AccountStatus.UNDERYIELDING
        )
        inefficient = sum(
            1 for c in corridors if c.status == CorridorStatus.INEFFICIENT
        )
        all_efficient = (idle + underyielding + inefficient) == 0

        idle_by_currency: Dict[str, Decimal] = {}
        for a in accounts:
            if a.status in (AccountStatus.IDLE, AccountStatus.UNDERYIELDING):
                idle_by_currency[a.currency] = (
                    idle_by_currency.get(a.currency, Decimal("0")) + a.idle_amount
                )

        report = TreasuryEfficiencyReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            accountCount=len(snapshot.accounts),
            corridorCount=len(snapshot.corridors),
            allEfficient=all_efficient,
            idleAccountCount=idle,
            underyieldingCount=underyielding,
            inefficientCorridorCount=inefficient,
            idleByCurrency=idle_by_currency,
            accounts=accounts,
            corridors=corridors,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
