"""Optional append-only persistence for planetary reports (SQL Server).

No-op when `KORENET_SQL_CONNECTION_STRING` is unset. When enabled, reports are
written append-only to `pom.planetary_report` via parameterised omega_sql calls
(never string-formatted SQL). Persistence failures never break the request path.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from .config import Settings
from .models import PlanetaryReport

_LOG = logging.getLogger("omega10.pom.persistence")

_CREATE_SCHEMA = "SELECT TOP (0) * FROM dbo.[pom_planetary_report];"

_INSERT_REPORT = "INSERT INTO dbo.pom_planetary_report (correlation_id, overall_health, overall_status, region_count, service_count, report) VALUES (@p1, @p2, @p3, @p4, @p5, CAST(@p6 AS NVARCHAR(MAX)))"


class ReportStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: Any = None

    @property
    def enabled(self) -> bool:
        return self._settings.persistence_enabled

    async def start(self) -> None:
        if not self.enabled or self._pool is not None:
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
        except Exception as exc:  # pragma: no cover - infra dependent
            if self._pool is not None:
                await self._pool.close()
            self._pool = None
            _LOG.error(
                json.dumps(
                    {
                        "level": "ERROR",
                        "event": "persistence_init_failed",
                        "error": str(exc),
                    }
                )
            )
            raise

    async def stop(self) -> None:
        if self._pool is not None:
            try:
                await self._pool.close()
            except Exception:  # pragma: no cover - best effort
                pass
                raise
            self._pool = None

    async def save(self, report: PlanetaryReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        try:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    _INSERT_REPORT,
                    report.correlation_id,
                    float(report.overall_health),
                    report.overall_status,
                    int(report.region_count),
                    int(report.service_count),
                    json.dumps(payload, default=str),
                )
        except Exception as exc:  # pragma: no cover - infra dependent
            _LOG.error(
                json.dumps(
                    {
                        "level": "ERROR",
                        "event": "persistence_save_failed",
                        "correlationId": report.correlation_id,
                        "error": str(exc),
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
