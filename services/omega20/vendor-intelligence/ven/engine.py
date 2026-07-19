"""Licensing & Vendor Spend Intelligence engine — the read-only analysis pipeline.

Given a spend snapshot (licenses), the engine scores each license across the
renewal/utilisation/rightsizing/spend/contract dimensions, then PROPOSES (never
executes) rightsize/contract-reconcile/consolidate/renewal-review runbooks.
Every authoritative report is LICK-signed.
"""

from __future__ import annotations

from datetime import datetime

from .checks import score_licenses
from .config import Settings
from .models import LicenseStatus, SpendSnapshot, VendorSpendReport
from .runbooks import build_proposals
from .security import LickSigner


class SpendEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: SpendSnapshot, correlation_id: str
    ) -> VendorSpendReport:
        licenses = score_licenses(snapshot.licenses, self._settings)
        proposals = build_proposals(licenses, correlation_id)

        failing = sum(1 for a in licenses if a.status == LicenseStatus.FAILING)
        all_healthy = all(a.status == LicenseStatus.HEALTHY for a in licenses)

        report = VendorSpendReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            licenseCount=len(snapshot.licenses),
            allLicensesHealthy=all_healthy,
            failingCount=failing,
            licenses=licenses,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
