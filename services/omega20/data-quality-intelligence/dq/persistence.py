"""Optional PostgreSQL persistence for data-quality reports (append-only audit)."""

from __future__ import annotations

import json
from typing import Optional

from .config import Settings
from .models import DataQualityReport

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS dq;
CREATE TABLE IF NOT EXISTS dq.quality_report (
    correlation_id     UUID PRIMARY KEY,
    generated_at       TIMESTAMPTZ NOT NULL,
    dataset_count      INTEGER NOT NULL,
    all_healthy        BOOLEAN NOT NULL,
    stale_count        INTEGER NOT NULL,
    anomaly_count      INTEGER NOT NULL,
    drift_count        INTEGER NOT NULL,
    proposal_count     INTEGER NOT NULL,
    report             JSONB NOT NULL,
    lick_signature     JSONB
);
CREATE INDEX IF NOT EXISTS ix_dq_report_generated_at
    ON dq.quality_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO dq.quality_report (
    correlation_id, generated_at, dataset_count, all_healthy, stale_count,
    anomaly_count, drift_count, proposal_count, report, lick_signature
) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
ON CONFLICT (correlation_id) DO NOTHING;
"""


class ReportStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool = None

    @property
    def enabled(self) -> bool:
        return self._settings.persistence_enabled

    async def start(self) -> None:
        if not self.enabled:
            return
        import asyncpg

        self._pool = await asyncpg.create_pool(
            dsn=self._settings.pg_connection_string,
            min_size=self._settings.pg_min_pool,
            max_size=self._settings.pg_max_pool,
        )
        async with self._pool.acquire() as conn:
            await conn.execute(_CREATE_SCHEMA)

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def save(self, report: DataQualityReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        stale_count = sum(1 for f in report.freshness if f.stale)
        anomaly_count = sum(
            1 for c in report.column_quality if c.state.value != "HEALTHY"
        )
        async with self._pool.acquire() as conn:
            await conn.execute(
                _INSERT,
                report.correlation_id,
                report.generated_at,
                report.dataset_count,
                report.all_healthy,
                stale_count,
                anomaly_count,
                len(report.schema_drift),
                len(report.proposals),
                json.dumps(payload, default=str),
                (
                    json.dumps(report.lick_signature, default=str)
                    if report.lick_signature
                    else None
                ),
            )


_store: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    global _store
    if _store is None:
        _store = ReportStore(settings)
    return _store
