"""Optional PostgreSQL persistence for efficiency reports (append-only sink)."""

from __future__ import annotations

import json
from typing import Optional

from .config import Settings
from .models import TreasuryEfficiencyReport

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS treasuryefficiency;
CREATE TABLE IF NOT EXISTS treasuryefficiency.efficiency_report (
    correlation_id             UUID PRIMARY KEY,
    generated_at               TIMESTAMPTZ NOT NULL,
    account_count              INTEGER NOT NULL,
    corridor_count             INTEGER NOT NULL,
    all_efficient              BOOLEAN NOT NULL,
    idle_account_count         INTEGER NOT NULL,
    underyielding_count        INTEGER NOT NULL,
    inefficient_corridor_count INTEGER NOT NULL,
    proposal_count             INTEGER NOT NULL,
    report                     JSONB NOT NULL,
    lick_signature             JSONB
);
CREATE INDEX IF NOT EXISTS ix_treasuryefficiency_report_generated_at
    ON treasuryefficiency.efficiency_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO treasuryefficiency.efficiency_report (
    correlation_id, generated_at, account_count, corridor_count, all_efficient,
    idle_account_count, underyielding_count, inefficient_corridor_count,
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

    async def save(self, report: TreasuryEfficiencyReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        async with self._pool.acquire() as conn:
            await conn.execute(
                _INSERT,
                report.correlation_id,
                report.generated_at,
                report.account_count,
                report.corridor_count,
                report.all_efficient,
                report.idle_account_count,
                report.underyielding_count,
                report.inefficient_corridor_count,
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
