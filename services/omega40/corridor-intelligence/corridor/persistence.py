"""Optional append-only SQL Server audit sink for corridor reports.

Enabled only when KORENET_SQL_CONNECTION_STRING is set. The service never mutates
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

_CREATE_SCHEMA = "SELECT TOP (0) * FROM dbo.[corridor_corridor_report];"

_INSERT = "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;\nIF NOT EXISTS (SELECT 1 FROM dbo.corridor_corridor_report WITH (UPDLOCK, HOLDLOCK) WHERE [correlation_id] = @p1)\nINSERT INTO dbo.corridor_corridor_report (correlation_id, generated_at, corridor_count, all_healthy, degraded_count, failing_count, breach_count, proposal_count, report, lick_signature) VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7, @p8, @p9, @p10)"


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
            from . import omega_sql as sql_driver

            self._pool = await sql_driver.create_pool(
                dsn=self._settings.sql_connection_string,
                min_size=self._settings.sql_min_pool,
                max_size=self._settings.sql_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_CREATE_SCHEMA)
            logger.info(json.dumps({"eventType": "corridor.pg.connected"}))
        except Exception as exc:  # noqa: BLE001 - persistence is optional
            if self._pool is not None:
                await self._pool.close()
            self._pool = None
            logger.info(
                json.dumps({"eventType": "corridor.pg.unavailable", "reason": str(exc)})
            )
            raise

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
            raise


_store: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    global _store
    if _store is None:
        _store = ReportStore(settings)
    return _store
