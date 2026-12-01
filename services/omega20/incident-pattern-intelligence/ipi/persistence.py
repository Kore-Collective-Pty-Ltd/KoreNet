"""Append-only SQL Server persistence for incident-pattern reports.

Reports are written to ``incidentpattern.pattern_report`` via an omega_sql pool using
parameterized SQL only. Writes are idempotent per correlation id (ON CONFLICT DO
NOTHING). Persistence is optional: when no connection string is configured the store is
a no-op so the service still runs.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from .config import Settings
from .models import PatternReport

logger = logging.getLogger("ipi.persistence")

try:  # pragma: no cover - import guard exercised only when omega_sql is absent
    from . import omega_sql as sql_driver

    _SQL_DRIVER_AVAILABLE = True
except ImportError:  # pragma: no cover
    sql_driver = None  # type: ignore[assignment]
    _SQL_DRIVER_AVAILABLE = False

_CREATE_SCHEMA = "SELECT TOP (0) * FROM dbo.[incidentpattern_pattern_report];"

_INSERT = "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;\nIF NOT EXISTS (SELECT 1 FROM dbo.incidentpattern_pattern_report WITH (UPDLOCK, HOLDLOCK) WHERE [correlation_id] = @p1)\nINSERT INTO dbo.incidentpattern_pattern_report (correlation_id, generated_at, incident_count, cluster_count, chronic_count, failing_count, all_clusters_healthy, proposal_count, report, lick_signature) VALUES (@p1, CAST(@p2 AS DATETIMEOFFSET(7)), @p3, @p4, @p5, @p6, @p7, @p8, CAST(@p9 AS NVARCHAR(MAX)), CAST(@p10 AS NVARCHAR(MAX)))"


class ReportStore:
    """An omega_sql-backed append-only store for incident-pattern reports."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: Any = None

    @property
    def enabled(self) -> bool:
        return _SQL_DRIVER_AVAILABLE and self._settings.persistence_enabled

    async def start(self) -> None:
        if not self.enabled or self._pool is not None:
            return
        try:
            self._pool = await sql_driver.create_pool(
                dsn=self._settings.sql_connection_string,
                min_size=self._settings.sql_min_pool,
                max_size=self._settings.sql_max_pool,
            )
            async with self._pool.acquire() as connection:
                await connection.execute(_CREATE_SCHEMA)
            logger.info("Incident-pattern report store initialised.")
        except Exception as exc:  # noqa: BLE001 - persistence must not crash startup
            if self._pool is not None:
                await self._pool.close()
            logger.warning("Failed to initialise report store: %s", exc)
            self._pool = None
            raise

    async def stop(self) -> None:
        if self._pool is not None:
            try:
                await self._pool.close()
            except Exception as exc:  # noqa: BLE001
                logger.debug("Error closing report store pool: %s", exc)
                raise
            finally:
                self._pool = None

    async def save(self, report: PatternReport) -> bool:
        if self._pool is None:
            return False
        payload = report.model_dump(mode="json", by_alias=True)
        try:
            async with self._pool.acquire() as connection:
                await connection.execute(
                    _INSERT,
                    report.correlation_id,
                    report.generated_at,
                    report.incident_count,
                    report.cluster_count,
                    report.chronic_count,
                    report.failing_count,
                    report.all_clusters_healthy,
                    len(report.proposals),
                    json.dumps(payload, default=str),
                    json.dumps(payload.get("lickSignature"), default=str),
                )
            return True
        except Exception as exc:  # noqa: BLE001 - never crash the caller on a write
            logger.warning("Failed to persist pattern report: %s", exc)
            return False
            raise


_STORE: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    """Return the process-wide report store singleton."""

    global _STORE
    if _STORE is None:
        _STORE = ReportStore(settings)
    return _STORE
