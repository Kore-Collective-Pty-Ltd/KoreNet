"""Data Quality Intelligence engine — the read-only quality pipeline.

Given a quality snapshot (datasets), the engine scores each dataset across the
freshness/completeness/volume/dedupe/schema dimensions, then PROPOSES (never
executes) quarantine/backfill/schema-reconcile/dedupe runbooks. Every
authoritative report is LICK-signed.
"""

from __future__ import annotations

from datetime import datetime

from .checks import score_datasets
from .config import Settings
from .models import DataQualityReport, DatasetStatus, QualitySnapshot
from .runbooks import build_proposals
from .security import LickSigner


class QualityEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: QualitySnapshot, correlation_id: str
    ) -> DataQualityReport:
        datasets = score_datasets(snapshot.datasets, self._settings)
        proposals = build_proposals(datasets, correlation_id)

        failing = sum(1 for d in datasets if d.status == DatasetStatus.FAILING)
        all_healthy = all(d.status == DatasetStatus.HEALTHY for d in datasets)

        report = DataQualityReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            datasetCount=len(snapshot.datasets),
            allDatasetsHealthy=all_healthy,
            failingCount=failing,
            datasets=datasets,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
