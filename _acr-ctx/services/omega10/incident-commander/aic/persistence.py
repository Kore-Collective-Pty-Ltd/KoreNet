"""Optional append-only persistence for incident reports (SQL Server).

No-op when ``KORENET_SQL_CONNECTION_STRING`` is unset. When enabled, reports are
written append-only to ``aic.incident_report`` via parameterised omega_sql calls
(never string-formatted SQL). An in-memory ring buffer of recent reports is
always maintained so ``GET /api/v1/aic/incidents`` works without Postgres.
Persistence failures never break the request path.
"""

from __future__ import annotations

import json
import logging
from collections import deque
from typing import Any, Deque, Dict, List, Optional

from .config import Settings
from .models import IncidentReport

_LOG = logging.getLogger("omega10.aic.persistence")

_CREATE_SCHEMA = "SELECT TOP (0) * FROM dbo.[aic_incident_report];"

_INSERT_REPORT = "INSERT INTO dbo.aic_incident_report (correlation_id, open_count, sev1_count, total_value_at_risk, report) VALUES (@p1, @p2, @p3, @p4, CAST(@p5 AS NVARCHAR(MAX)))"


class ReportStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: Any = None
        self._recent: Deque[Dict[str, Any]] = deque(maxlen=200)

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

    async def save(self, report: IncidentReport) -> None:
        payload = report.model_dump(mode="json", by_alias=True)
        # The in-memory buffer is always maintained (newest first via recent()).
        self._recent.append(payload)
        if self._pool is None:
            return
        try:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    _INSERT_REPORT,
                    report.correlation_id,
                    int(report.open_count),
                    int(report.sev1_count),
                    report.total_value_at_risk,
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

    def recent_reports(self, limit: int = 50) -> List[Dict[str, Any]]:
        limit = max(1, min(limit, self._recent.maxlen or 200))
        return list(reversed(self._recent))[:limit]

    def recent_incidents(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Flatten incidents from recent reports, newest report first."""
        incidents: List[Dict[str, Any]] = []
        for report in self.recent_reports(len(self._recent) or 1):
            for incident in report.get("incidents", []):
                incidents.append(incident)
                if len(incidents) >= limit:
                    return incidents
        return incidents


_store: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    global _store
    if _store is None:
        _store = ReportStore(settings)
    return _store
