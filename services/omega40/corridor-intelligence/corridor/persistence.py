"""Optional append-only PostgreSQL audit sink for corridor reports.

Enabled only when KORENET_PG_CONNECTION_STRING is set. The service never mutates
or deletes rows: writes are INSERT ... ON CONFLICT (correlation_id) DO NOTHING.
"""

from __future__ import annotations

import json
import logging
import sys
from typing import Any, Optional

from .config import Settings
from .models import CorridorReport

logger = logging.getLogger("omega40-corridor-intelligence.persistence")
if not logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS corridor;
CREATE TABLE IF NOT EXISTS corridor.corridor_report (
    correlation_id   UUID PRIMARY KEY,
    generated_at     TIMESTAMPTZ NOT NULL,
    corridor_count   INTEGER NOT NULL,
    all_healthy      BOOLEAN NOT NULL,
    degraded_count   INTEGER NOT NULL,
    failing_count    INTEGER NOT NULL,
    breach_count     INTEGER NOT NULL,
    proposal_count   INTEGER NOT NULL,
    report           JSONB NOT NULL,
    lick_signature   JSONB
);
CREATE INDEX IF NOT EXISTS ix_corridor_report_generated_at
    ON corridor.corridor_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO corridor.corridor_report (
    correlation_id, generated_at, corridor_count, all_healthy,
    degraded_count, failing_count, breach_count, proposal_count,
    report, lick_signature
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
ON CONFLICT (correlation_id) DO NOTHING;
"""


class ReportStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: Any = None

    @property
    def enabled(self) -> bool:
        return self._settings.persistence_enabled

    async def start(self) -> None:
        if not self.enabled:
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
            logger.info(json.dumps({"eventType": "corridor.pg.connected"}))
        except Exception as exc:  # noqa: BLE001 - persistence is optional
            self._pool = None
            logger.info(
                json.dumps({"eventType": "corridor.pg.unavailable", "reason": str(exc)})
            )

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def save(self, report: CorridorReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        try:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    _INSERT,
                    report.correlation_id,
                    report.generated_at,
                    report.corridor_count,
                    report.all_healthy,
                    report.degraded_count,
                    report.failing_count,
                    report.breach_count,
                    len(report.proposals),
                    json.dumps(payload),
                    (
                        json.dumps(report.lick_signature)
                        if report.lick_signature
                        else None
                    ),
                )
        except Exception as exc:  # noqa: BLE001 - never crash on audit write
            logger.info(
                json.dumps(
                    {
                        "eventType": "corridor.pg.write_failed",
                        "correlationId": report.correlation_id,
                        "reason": str(exc),
                    }
                )
            )


_store: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    global _store
    if _store is None:
        _store = ReportStore(settings)
    return _store
