"""Engine orchestration — produces a signed, persisted TreasuryReport.

Flow:
  treasury snapshot -> FX converter -> per-currency positions
  -> liquidity coverage -> funding-gap forecast -> concentration risk
  -> propose-only funding runbooks -> LICK signature -> persist -> emit.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from .analytics import TreasuryAnalyzer
from .config import Settings
from .events import EventPublisher
from .fx import FxConverter
from .models import TreasuryReport, TreasurySnapshot
from .persistence import Repository
from .runbooks import FundingProposer
from .security import LickSigner, SecurityError
from .upstream import UpstreamClient

_Z = Decimal("0")


class TreasuryEngine:
    def __init__(
        self,
        settings: Settings,
        events: EventPublisher,
        upstream: UpstreamClient,
        repository: Repository,
        signer: LickSigner,
    ) -> None:
        self._settings = settings
        self._events = events
        self._upstream = upstream
        self._repo = repository
        self._signer = signer
        self._analyzer = TreasuryAnalyzer(settings)
        self._proposer = FundingProposer()

    async def analyze_now(
        self, correlation_id: str, persist: bool = True
    ) -> TreasuryReport:
        snap = await self._upstream.snapshot(correlation_id)
        return await self.analyze_snapshot(snap, correlation_id, persist=persist)

    async def analyze_snapshot(
        self, snap: TreasurySnapshot, correlation_id: str, persist: bool = True
    ) -> TreasuryReport:
        base = (snap.base_currency or self._settings.base_currency).upper()
        fx = FxConverter(snap.fx_rates, base)

        positions = self._analyzer.positions(snap, fx)
        coverage = self._analyzer.liquidity_coverage(snap, fx)
        gaps = self._analyzer.funding_gaps(snap, fx)
        concentration = self._analyzer.concentration(snap, fx)
        proposals = self._proposer.propose(
            correlation_id, base, gaps, coverage, concentration, fx
        )

        total_available_base = sum((p.available_base for p in positions), _Z)

        report = TreasuryReport(
            correlationId=correlation_id,
            baseCurrency=base,
            totalAvailableBase=total_available_base,
            positions=positions,
            liquidityCoverage=coverage,
            fundingGaps=gaps,
            concentration=concentration,
            proposals=proposals,
        )

        signable = report.model_dump(
            by_alias=True, exclude={"lick_signature", "generated_at"}
        )
        try:
            report.lick_signature = self._signer.sign(signable).to_dict()
        except SecurityError:
            if self._settings.lick_key or self._settings.lick_allow_dev_key:
                raise
            report.lick_signature = {
                "algorithm": "HMAC-SHA256",
                "signature": "",
                "keyId": "unprovisioned",
                "warning": "LICK key not provisioned; output is UNSIGNED",
            }

        severity = "LOW"
        if not coverage.compliant:
            severity = "HIGH"
        elif any(g.shortfall for g in gaps):
            severity = "MEDIUM"

        self._events.emit(
            "tos.treasury.report.generated",
            correlation_id,
            {
                "baseCurrency": base,
                "totalAvailableBase": str(total_available_base),
                "lcr": coverage.lcr,
                "lcrCompliant": coverage.compliant,
                "shortfalls": sum(1 for g in gaps if g.shortfall),
                "flaggedConcentrations": sum(1 for c in concentration if c.flagged),
                "proposals": [p.runbook_id for p in proposals],
                "signed": bool(self._signer.enabled),
            },
            severity=severity,
        )

        if persist:
            await self._repo.save_report(report)
        return report
