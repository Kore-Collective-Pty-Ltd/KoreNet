"""Optional PostgreSQL persistence for risk reports (append-only sink)."""

from __future__ import annotations

import json
from typing import Optional

from .config import Settings
from .models import RiskReport

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS setrisk;
CREATE TABLE IF NOT EXISTS setrisk.risk_report (
    correlation_id          UUID PRIMARY KEY,
    generated_at            TIMESTAMPTZ NOT NULL,
    obligation_count        INTEGER NOT NULL,
    all_clear               BOOLEAN NOT NULL,
    herstatt_count          INTEGER NOT NULL,
    cls_gap_count           INTEGER NOT NULL,
    at_risk_count           INTEGER NOT NULL,
    critical_count          INTEGER NOT NULL,
    total_herstatt_exposure NUMERIC NOT NULL,
    proposal_count          INTEGER NOT NULL,
    report                  JSONB NOT NULL,
    lick_signature          JSONB
);
CREATE INDEX IF NOT EXISTS ix_setrisk_report_generated_at
    ON setrisk.risk_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO setrisk.risk_report (
    correlation_id, generated_at, obligation_count, all_clear,
    herstatt_count, cls_gap_count, at_risk_count, critical_count,
    total_herstatt_exposure, proposal_count, report, lick_signature
) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)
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

    async def save(self, report: RiskReport) -> None:
        if self._pool is None:
            return
        from decimal import Decimal

        payload = report.model_dump(mode="json", by_alias=True)
        async with self._pool.acquire() as conn:
            await conn.execute(
                _INSERT,
                report.correlation_id,
                report.generated_at,
                report.obligation_count,
                report.all_clear,
                report.herstatt_count,
                report.cls_gap_count,
                report.at_risk_count,
                report.critical_count,
                Decimal(report.total_herstatt_exposure),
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
