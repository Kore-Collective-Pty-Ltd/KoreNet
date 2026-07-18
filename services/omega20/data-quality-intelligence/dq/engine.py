"""Data Quality Intelligence engine — the read-only quality pipeline.

Given a quality snapshot (dataset profiles), the engine computes per-dataset
quality (freshness, completeness, null/dup anomalies, schema drift) then
PROPOSES (never executes) remediation runbooks. Every authoritative report is
LICK-signed. Ratios use exact Decimal arithmetic.
"""

from __future__ import annotations

from datetime import datetime

from .checks import analyze_datasets
from .config import Settings
from .models import QualityReport, QualitySnapshot, QualityState
from .runbooks import build_proposals
from .security import LickSigner


class QualityEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: QualitySnapshot, correlation_id: str) -> QualityReport:
        datasets = analyze_datasets(snapshot.datasets, self._settings)
        proposals = build_proposals(datasets, self._settings, correlation_id)

        findings = [f for d in datasets for f in d.findings]
        failing = [d for d in datasets if d.state == QualityState.FAILING]
        all_healthy = all(d.state == QualityState.HEALTHY for d in datasets)

        report = QualityReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            datasetCount=len(snapshot.datasets),
            allDatasetsHealthy=all_healthy,
            failingCount=len(failing),
            datasets=datasets,
            findings=findings,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
