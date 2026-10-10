"""Optional PostgreSQL persistence for factory reports (audit trail).

Stores each authoritative FactoryReport for later reconciliation and audit.
Persistence is optional: when no connection string is configured the store is a
no-op. Writes are parameterized (no string interpolation). ASF reads delivery
data upstream — this store is purely an append-only audit sink of the reports
ASF itself produced.
"""

from __future__ import annotations

import json
from typing import Optional

from .config import Settings
from .models import FactoryReport

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS asf;
CREATE TABLE IF NOT EXISTS asf.factory_report (
    correlation_id          UUID PRIMARY KEY,
    generated_at            TIMESTAMPTZ NOT NULL,
    overall_delivery_health NUMERIC(6,5) NOT NULL,
    pipeline_count          INTEGER NOT NULL,
    flaky_count             INTEGER NOT NULL,
    pr_risk_count           INTEGER NOT NULL,
    proposal_count          INTEGER NOT NULL,
    dora_overall_band       TEXT,
    report                  JSONB NOT NULL,
    lick_signature          JSONB
);
CREATE INDEX IF NOT EXISTS ix_asf_report_generated_at
    ON asf.factory_report (generated_at DESC);
"""

_INSERT_REPORT = """
INSERT INTO asf.factory_report (
    correlation_id, generated_at, overall_delivery_health,
    pipeline_count, flaky_count, pr_risk_count, proposal_count,
    dora_overall_band, report, lick_signature
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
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
        if not self.enabled or self._pool is not None:
            return
        try:
            import asyncpg

            self._pool = await asyncpg.create_pool(
                dsn=self._settings.pg_connection_string,
                min_size=self._settings.pg_min_pool,
                max_size=self._settings.pg_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_CREATE_SCHEMA)

        except Exception:  # noqa: BLE001 - persistence must not crash startup
            self._pool = None
    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def save(self, report: FactoryReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        dora_band = report.dora.overall_band.value if report.dora else None
        async with self._pool.acquire() as conn:
            await conn.execute(
                _INSERT_REPORT,
                report.correlation_id,
                report.generated_at,
                report.overall_delivery_health,
                len(report.pipelines),
                len(report.flaky_tests),
                len(report.pr_risks),
                len(report.proposals),
                dora_band,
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
