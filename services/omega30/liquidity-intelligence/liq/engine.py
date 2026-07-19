"""Liquidity Risk Intelligence engine — read-only surveillance.

SHADOW-MODE. Given a liquidity snapshot (currency buckets + their intraday flow
windows), the engine scores LCR/NSFR proxy shortfalls and buffer-breach
forecasts per bucket, then PROPOSES (never executes) prefunding /
buffer-review / intraday-smoothing / funding-gap runbooks. Every authoritative
report is LICK-signed; monetary values use exact Decimal.
"""

from __future__ import annotations

from datetime import datetime

from .buffer import assess_buckets
from .config import Settings
from .models import BucketStatus, LiqReport, LiquiditySnapshot
from .runbooks import build_proposals
from .security import LickSigner


class LiqEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: LiquiditySnapshot, correlation_id: str) -> LiqReport:
        buckets = assess_buckets(snapshot.buckets, self._settings)
        proposals = build_proposals(buckets, correlation_id)

        alert = sum(1 for b in buckets if b.status == BucketStatus.ALERT)
        monitor = sum(1 for b in buckets if b.status == BucketStatus.MONITOR)
        clear = all(b.status == BucketStatus.CLEAR for b in buckets)

        report = LiqReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            bucketCount=len(snapshot.buckets),
            clear=clear,
            alertCount=alert,
            monitorCount=monitor,
            buckets=buckets,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
