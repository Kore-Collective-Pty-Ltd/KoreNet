"""Data Quality Intelligence engine — the read-only DQ pipeline.

Given a data-quality snapshot (dataset profiles + column profiles), the engine
scores each dataset across freshness, completeness, uniqueness and validity
(schema/consistency) dimensions, then PROPOSES (never executes) refresh /
backfill / dedupe / schema-reconcile runbooks. Every authoritative report is
LICK-signed. Ratios use exact Decimal arithmetic.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .dimensions import analyze_datasets
from .models import DataQualityReport, DataQualitySnapshot
from .runbooks import build_proposals
from .security import LickSigner


class DataQualityEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: DataQualitySnapshot, correlation_id: str
    ) -> DataQualityReport:
        datasets = analyze_datasets(snapshot.datasets, self._settings)
        proposals = build_proposals(datasets, self._settings, correlation_id)
        all_healthy = all(d.healthy for d in datasets)

        report = DataQualityReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            datasetCount=len(snapshot.datasets),
            allHealthy=all_healthy,
            datasets=datasets,
            proposals=proposals,
        )

        payload = report.model_dump(
            mode="json", by_alias=True, exclude={"lickSignature"}
        )
        report.lick_signature = self._signer.sign(payload).to_dict()
        return report
