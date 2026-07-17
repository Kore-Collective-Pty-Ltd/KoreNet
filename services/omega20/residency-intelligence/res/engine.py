"""Data Residency & Sovereignty Intelligence engine — the read-only pipeline.

Given a residency snapshot (data assets), the engine scores each asset across
the residency/boundary/cross-border/policy dimensions, then PROPOSES (never
executes) migrate/block-cross-border/attach-policy/pin-region runbooks. Every
authoritative report is LICK-signed.
"""

from __future__ import annotations

from datetime import datetime

from .checks import assess_assets
from .config import Settings
from .models import AssetStatus, ResidencyReport, ResidencySnapshot
from .runbooks import build_proposals
from .security import LickSigner


class ResidencyEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: ResidencySnapshot, correlation_id: str
    ) -> ResidencyReport:
        assets = assess_assets(snapshot.assets, self._settings)
        proposals = build_proposals(assets, correlation_id)

        violations = sum(1 for a in assets if a.status == AssetStatus.VIOLATION)
        all_compliant = all(a.status == AssetStatus.COMPLIANT for a in assets)

        report = ResidencyReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            assetCount=len(snapshot.assets),
            allAssetsCompliant=all_compliant,
            violationCount=violations,
            assets=assets,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
