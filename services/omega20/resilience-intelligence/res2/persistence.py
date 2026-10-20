"""Optional append-only SQL Server audit sink for signed reports.

When ``KORENET_SQL_CONNECTION_STRING`` is set, each signed report is persisted to
``resilience.res2_report`` (append-only; no UPDATE/DELETE). When unset, the store
is a no-op so the service runs statelessly.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from .config import Settings
from .models import ResilienceReport

_LOG = logging.getLogger("omega20.res2.persistence")

_SCHEMA_DDL = "SELECT TOP (0) * FROM dbo.[resilience_res2_report];"

_INSERT = "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;\nIF NOT EXISTS (SELECT 1 FROM dbo.resilience_res2_report WITH (UPDLOCK, HOLDLOCK) WHERE [report_id] = @p1)\nINSERT INTO dbo.resilience_res2_report (report_id, correlation_id, generated_at, node_count, healthy_count, drill_stale_count, high_blast_radius_count, spof_count, worst_severity, lick_key_id, report_json) VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7, @p8, @p9, @p10, CAST(@p11 AS NVARCHAR(MAX)))"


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
        try:
            from . import omega_sql as sql_driver

            self._pool = await sql_driver.create_pool(
                dsn=self._settings.sql_connection_string,
                min_size=self._settings.sql_min_pool,
                max_size=self._settings.sql_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_SCHEMA_DDL)
            _LOG.info(json.dumps({"korenet_event": {"eventType": "res2.pg.ready"}}))
        except Exception as exc:
            if self._pool is not None:
                await self._pool.close()
            _LOG.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "res2.pg.unavailable",
                            "reason": str(exc),
                        }
                    }
                )
            )
            self._pool = None
            raise

    async def persist(self, report: ResilienceReport) -> bool:
        if self._pool is None:
            return False
        try:
            key_id = (report.lick_signature or {}).get("keyId")
            async with self._pool.acquire() as conn:
                await conn.execute(
                    _INSERT,
                    report.report_id,
                    report.correlation_id,
                    report.generated_at,
                    report.node_count,
                    report.healthy_count,
                    report.drill_stale_count,
                    report.high_blast_radius_count,
                    report.spof_count,
                    report.worst_severity.value,
                    key_id,
                    report.model_dump_json(),
                )
            return True
        except Exception as exc:
            _LOG.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "res2.pg.persist_failed",
                            "reason": str(exc),
                        }
                    }
                )
            )
            return False
            raise

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None


_store: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    global _store
    if _store is None:
        _store = ReportStore(settings)
    return _store
