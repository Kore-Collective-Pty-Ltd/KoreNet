"""Optional append-only persistence for incident reports (PostgreSQL).

No-op when ``KORENET_PG_CONNECTION_STRING`` is unset. When enabled, reports are
written append-only to ``aic.incident_report`` via parameterised asyncpg calls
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

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS aic;
CREATE TABLE IF NOT EXISTS aic.incident_report (
    id                   BIGSERIAL PRIMARY KEY,
    correlation_id       TEXT          NOT NULL,
    generated_at         TIMESTAMPTZ   NOT NULL DEFAULT now(),
    open_count           INTEGER       NOT NULL,
    sev1_count           INTEGER       NOT NULL,
    total_value_at_risk  NUMERIC(38,2) NOT NULL DEFAULT 0,
    report               JSONB         NOT NULL,
    created_at           TIMESTAMPTZ   NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_aic_incident_report_correlation
    ON aic.incident_report (correlation_id);
CREATE INDEX IF NOT EXISTS ix_aic_incident_report_report_gin
    ON aic.incident_report USING GIN (report jsonb_path_ops);
"""

_INSERT_REPORT = """
INSERT INTO aic.incident_report
    (correlation_id, open_count, sev1_count, total_value_at_risk, report)
VALUES ($1, $2, $3, $4, $5::jsonb);
"""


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
            import asyncpg

            self._pool = await asyncpg.create_pool(
                dsn=self._settings.pg_connection_string,
                min_size=self._settings.pg_min_pool,
                max_size=self._settings.pg_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_CREATE_SCHEMA)
        except Exception as exc:  # pragma: no cover - infra dependent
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

    async def stop(self) -> None:
        if self._pool is not None:
            try:
                await self._pool.close()
            except Exception:  # pragma: no cover - best effort
                pass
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
