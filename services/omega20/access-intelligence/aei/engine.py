"""Access & Entitlement Intelligence engine — the read-only access pipeline.

Given an access snapshot (identities), the engine assesses each identity for
over-privilege, dormancy, RBAC drift and MFA gaps, then PROPOSES (never
executes) revoke/disable/enforce-MFA/rightsize runbooks. Every authoritative
report is LICK-signed.
"""

from __future__ import annotations

from datetime import datetime

from .access import assess_identities
from .config import Settings
from .models import AccessReport, AccessSnapshot, IdentityStatus
from .runbooks import build_proposals
from .security import LickSigner


class AccessEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: AccessSnapshot, correlation_id: str) -> AccessReport:
        identities = assess_identities(snapshot.identities, self._settings)
        proposals = build_proposals(identities, correlation_id)

        failing = sum(1 for i in identities if i.status == IdentityStatus.FAIL)
        all_healthy = all(i.status == IdentityStatus.OK for i in identities)

        report = AccessReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            identityCount=len(snapshot.identities),
            allIdentitiesHealthy=all_healthy,
            failingCount=failing,
            identities=identities,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
