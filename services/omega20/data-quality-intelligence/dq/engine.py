"""Data Quality Intelligence engine — the read-only quality pipeline.

Given a data-quality snapshot (dataset profiles + column profiles), the engine
computes freshness, completeness, column quality (null/dup anomalies), and
schema drift, then PROPOSES (never executes) alert/quarantine runbooks. Every
authoritative report is LICK-signed. Ratios use exact Decimal arithmetic.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .freshness import analyze_freshness
from .models import ColumnQualityState, DataQualityReport, DataQualitySnapshot
from .quality import analyze_columns, analyze_completeness, analyze_schema_drift
from .runbooks import build_proposals
from .security import LickSigner


class DataQualityEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: DataQualitySnapshot, correlation_id: str
    ) -> DataQualityReport:
        freshness = analyze_freshness(snapshot.datasets, self._settings)
        completeness = analyze_completeness(snapshot.datasets, self._settings)
        columns = analyze_columns(snapshot.datasets, self._settings)
        drift = analyze_schema_drift(snapshot.datasets)

        proposals = build_proposals(
            freshness, completeness, columns, drift, correlation_id
        )

        all_healthy = (
            all(not f.stale for f in freshness)
            and all(not c.incomplete for c in completeness)
            and all(col.state == ColumnQualityState.HEALTHY for col in columns)
            and len(drift) == 0
        )

        report = DataQualityReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            datasetCount=len(snapshot.datasets),
            allHealthy=all_healthy,
            freshness=freshness,
            completeness=completeness,
            columnQuality=columns,
            schemaDrift=drift,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
