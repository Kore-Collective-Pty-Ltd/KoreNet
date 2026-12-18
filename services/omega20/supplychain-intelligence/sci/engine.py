"""Dependency & Supply-Chain Intelligence engine — the read-only risk pipeline.

Given a supply-chain snapshot (components + SBOM baseline), the engine assesses
each component (CVE exposure, license risk, provenance), diffs the SBOM, then
PROPOSES (never executes) patch/upgrade/replace/block runbooks. Every
authoritative report is LICK-signed.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .models import ComponentStatus, SupplyChainReport, SupplyChainSnapshot
from .risk import assess_components, diff_sbom
from .runbooks import build_proposals
from .security import LickSigner


class SupplyChainEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: SupplyChainSnapshot, correlation_id: str
    ) -> SupplyChainReport:
        components = assess_components(snapshot.components, self._settings)
        sbom_diff = diff_sbom(snapshot.components, snapshot.baseline)
        proposals = build_proposals(
            components,
            sbom_diff,
            correlation_id,
            self._settings.require_attestation,
        )

        failing = sum(1 for c in components if c.status == ComponentStatus.FAIL)
        all_healthy = all(c.status == ComponentStatus.OK for c in components)

        report = SupplyChainReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            componentCount=len(snapshot.components),
            allComponentsHealthy=all_healthy,
            failingCount=failing,
            components=components,
            sbomDiff=sbom_diff,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
