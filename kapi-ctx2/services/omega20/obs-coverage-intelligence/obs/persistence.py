"""Append-only SQL Server persistence for coverage reports.

Reports are written to ``obscoverage.coverage_report`` (an append-only ledger keyed by
correlation id). Persistence is optional: if no connection string is provisioned the
store is disabled and reports are simply not persisted (the API still functions). All
SQL is parameterized; inserts use ``ON CONFLICT DO NOTHING`` for idempotency.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from .config import Settings
from .models import CoverageReport

_LOG = logging.getLogger("omega20.obs.persistence")

try:  # pragma: no cover - import guard
    from . import omega_sql as sql_driver

    _SQL_DRIVER_AVAILABLE = True
except ImportError:  # pragma: no cover
    sql_driver = None  # type: ignore[assignment]
    _SQL_DRIVER_AVAILABLE = False

_CREATE_SCHEMA = "SELECT TOP (0) * FROM dbo.[obscoverage_coverage_report];"

_INSERT = "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;\nIF NOT EXISTS (SELECT 1 FROM dbo.obscoverage_coverage_report WITH (UPDLOCK, HOLDLOCK) WHERE [correlation_id] = @p1)\nINSERT INTO dbo.obscoverage_coverage_report (correlation_id, generated_at, entity_count, all_entities_covered, failing_count, proposal_count, report, lick_signature) VALUES (@p1, CAST(@p2 AS DATETIMEOFFSET(7)), @p3, @p4, @p5, @p6, CAST(@p7 AS NVARCHAR(MAX)), CAST(@p8 AS NVARCHAR(MAX)))"


class ReportStore:
    """Manages the omega_sql pool and persists coverage reports."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: Optional[Any] = None

    @property
    def enabled(self) -> bool:
        return self._settings.persistence_enabled and _SQL_DRIVER_AVAILABLE

    async def start(self) -> None:
        if not self._settings.persistence_enabled:
            _LOG.info(json.dumps({"event": "omega20.obs.persistence.disabled"}))
            return
        if not _SQL_DRIVER_AVAILABLE:
            _LOG.warning(
                json.dumps(
                    {
                        "event": "omega20.obs.persistence.unavailable",
                        "reason": "omega_sql not installed",
                    }
                )
            )
            return
        try:
            self._pool = await sql_driver.create_pool(
                dsn=self._settings.sql_connection_string,
                min_size=self._settings.sql_min_pool,
                max_size=self._settings.sql_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_CREATE_SCHEMA)
        except Exception as exc:  # noqa: BLE001 - persistence must not crash startup
            if self._pool is not None:
                await self._pool.close()
            self._pool = None
            _LOG.warning(
                json.dumps(
                    {
                        "event": "omega20.obs.persistence.unavailable",
                        "reason": str(exc),
                    }
                )
            )
            return
            raise
        _LOG.info(json.dumps({"event": "omega20.obs.persistence.ready"}))

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def save(self, report: CoverageReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        async with self._pool.acquire() as conn:
            await conn.execute(
                _INSERT,
                report.correlation_id,
                report.generated_at,
                report.entity_count,
                report.all_entities_covered,
                report.failing_count,
                len(report.proposals),
                json.dumps(payload, default=str),
                (
                    json.dumps(report.lick_signature, default=str)
                    if report.lick_signature is not None
                    else None
                ),
            )


_STORE: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    """Return the process-wide report store singleton."""

    global _STORE
    if _STORE is None:
        _STORE = ReportStore(settings)
    return _STORE
