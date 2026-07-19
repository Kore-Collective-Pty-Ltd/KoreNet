"""Optional PostgreSQL persistence for liquidity reports (append-only sink)."""

from __future__ import annotations

import json
from typing import Optional

from .config import Settings
from .models import LiquidityReport

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS liquidity;
CREATE TABLE IF NOT EXISTS liquidity.liquidity_report (
    correlation_id   UUID PRIMARY KEY,
    generated_at     TIMESTAMPTZ NOT NULL,
    position_count   INTEGER NOT NULL,
    all_healthy      BOOLEAN NOT NULL,
    breach_count     INTEGER NOT NULL,
    watch_count      INTEGER NOT NULL,
    worst_lcr        TEXT NOT NULL,
    worst_nsfr       TEXT NOT NULL,
    proposal_count   INTEGER NOT NULL,
    report           JSONB NOT NULL,
    lick_signature   JSONB
);
CREATE INDEX IF NOT EXISTS ix_liquidity_report_generated_at
    ON liquidity.liquidity_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO liquidity.liquidity_report (
    correlation_id, generated_at, position_count, all_healthy,
    breach_count, watch_count, worst_lcr, worst_nsfr, proposal_count,
    report, lick_signature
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

    async def save(self, report: LiquidityReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        async with self._pool.acquire() as conn:
            await conn.execute(
                _INSERT,
                report.correlation_id,
                report.generated_at,
                report.position_count,
                report.all_healthy,
                report.breach_count,
                report.watch_count,
                report.worst_lcr,
                report.worst_nsfr,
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
