"""Optional PostgreSQL persistence for collective reports (audit trail).

Stores each authoritative CollectiveReport for later reconciliation and audit.
Persistence is optional: when no connection string is configured the store is a
no-op. Writes are parameterized (no string interpolation). CCI reads fleet
cognition upstream — this store is purely an append-only audit sink of the
reports CCI itself produced.
"""

from __future__ import annotations

import json
from typing import Optional

from .config import Settings
from .models import CollectiveReport

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS cci;
CREATE TABLE IF NOT EXISTS cci.collective_report (
    correlation_id     UUID PRIMARY KEY,
    generated_at       TIMESTAMPTZ NOT NULL,
    overall_confidence NUMERIC(6,5) NOT NULL,
    consensus_count    INTEGER NOT NULL,
    cluster_count      INTEGER NOT NULL,
    route_count        INTEGER NOT NULL,
    proposal_count     INTEGER NOT NULL,
    report             JSONB NOT NULL,
    lick_signature     JSONB
);
CREATE INDEX IF NOT EXISTS ix_cci_report_generated_at
    ON cci.collective_report (generated_at DESC);
"""

_INSERT_REPORT = """
INSERT INTO cci.collective_report (
    correlation_id, generated_at, overall_confidence,
    consensus_count, cluster_count, route_count, proposal_count,
    report, lick_signature
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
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

    async def save(self, report: CollectiveReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        async with self._pool.acquire() as conn:
            await conn.execute(
                _INSERT_REPORT,
                report.correlation_id,
                report.generated_at,
                report.overall_confidence,
                len(report.consensus),
                len(report.clusters),
                len(report.routes),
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
