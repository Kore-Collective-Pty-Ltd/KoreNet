"""Optional PostgreSQL persistence for residency reports (append-only audit sink)."""

from __future__ import annotations

import json
from typing import Optional

from .config import Settings
from .models import ResidencyReport

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS residency;
CREATE TABLE IF NOT EXISTS residency.residency_report (
    correlation_id        UUID PRIMARY KEY,
    generated_at          TIMESTAMPTZ NOT NULL,
    asset_count           INTEGER NOT NULL,
    all_assets_compliant  BOOLEAN NOT NULL,
    violation_count       INTEGER NOT NULL,
    proposal_count        INTEGER NOT NULL,
    report                JSONB NOT NULL,
    lick_signature        JSONB
);
CREATE INDEX IF NOT EXISTS ix_residency_report_generated_at
    ON residency.residency_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO residency.residency_report (
    correlation_id, generated_at, asset_count, all_assets_compliant,
    violation_count, proposal_count, report, lick_signature
) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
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

    async def save(self, report: ResidencyReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        async with self._pool.acquire() as conn:
            await conn.execute(
                _INSERT,
                report.correlation_id,
                report.generated_at,
                report.asset_count,
                report.all_assets_compliant,
                report.violation_count,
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
