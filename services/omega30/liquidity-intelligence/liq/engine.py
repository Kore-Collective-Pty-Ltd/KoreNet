"""Liquidity Risk Intelligence engine — read-only liquidity analysis.

SHADOW-MODE. Given a liquidity snapshot (per-entity/currency positions), the
engine derives LCR/NSFR proxies, intraday headroom, and funding gaps, classifies
each position HEALTHY/WATCH/BREACH, then PROPOSES (never executes) raise-HQLA /
restructure-funding / intraday-buffer / funding-gap runbooks. Every report is
LICK-signed; amounts and ratios use exact Decimal.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from .config import Settings
from .liquidity import analyze_positions
from .models import LiquidityReport, LiquiditySnapshot, PositionFinding, PositionStatus
from .runbooks import build_proposals
from .security import LickSigner


def _worst(findings: List[PositionFinding], attr: str) -> str:
    """Smallest numeric ratio across findings (ignoring 'n/a'); 'n/a' if none."""
    worst: Optional[Decimal] = None
    for f in findings:
        raw = getattr(f, attr)
        if raw == "n/a":
            continue
        value = Decimal(raw)
        if worst is None or value < worst:
            worst = value
    return "n/a" if worst is None else str(worst)


class LiquidityEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: LiquiditySnapshot, correlation_id: str
    ) -> LiquidityReport:
        findings = analyze_positions(snapshot.positions, self._settings)
        proposals = build_proposals(findings, correlation_id)

        breach_count = sum(1 for f in findings if f.status == PositionStatus.BREACH)
        watch_count = sum(1 for f in findings if f.status == PositionStatus.WATCH)
        all_healthy = all(f.status == PositionStatus.HEALTHY for f in findings)

        report = LiquidityReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            positionCount=len(snapshot.positions),
            allHealthy=all_healthy,
            breachCount=breach_count,
            watchCount=watch_count,
            worstLcr=_worst(findings, "lcr"),
            worstNsfr=_worst(findings, "nsfr"),
            findings=findings,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
