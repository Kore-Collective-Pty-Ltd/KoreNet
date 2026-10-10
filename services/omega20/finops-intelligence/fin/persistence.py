"""Optional PostgreSQL persistence for FinOps reports (append-only audit sink)."""

from __future__ import annotations

import json
from typing import Optional

from .config import Settings
from .models import FinOpsReport

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS fin;
CREATE TABLE IF NOT EXISTS fin.finops_report (
    correlation_id            UUID PRIMARY KEY,
    generated_at              TIMESTAMPTZ NOT NULL,
    reporting_currency        TEXT NOT NULL,
    total_monthly_cost        NUMERIC(20,2) NOT NULL,
    potential_monthly_savings NUMERIC(20,2) NOT NULL,
    rightsizing_count         INTEGER NOT NULL,
    idle_count                INTEGER NOT NULL,
    anomaly_count             INTEGER NOT NULL,
    proposal_count            INTEGER NOT NULL,
    report                    JSONB NOT NULL,
    lick_signature            JSONB
);
CREATE INDEX IF NOT EXISTS ix_fin_report_generated_at
    ON fin.finops_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO fin.finops_report (
    correlation_id, generated_at, reporting_currency, total_monthly_cost,
    potential_monthly_savings, rightsizing_count, idle_count, anomaly_count,
    proposal_count, report, lick_signature
) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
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

    async def save(self, report: FinOpsReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        async with self._pool.acquire() as conn:
            await conn.execute(
                _INSERT,
                report.correlation_id,
                report.generated_at,
                report.reporting_currency,
                report.total_monthly_cost,
                report.potential_monthly_savings,
                len(report.rightsizing),
                len(report.idle_resources),
                len(report.anomalies),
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
