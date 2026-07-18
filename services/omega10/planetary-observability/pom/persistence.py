"""Optional append-only persistence for planetary reports (PostgreSQL).

No-op when `KORENET_PG_CONNECTION_STRING` is unset. When enabled, reports are
written append-only to `pom.planetary_report` via parameterised asyncpg calls
(never string-formatted SQL). Persistence failures never break the request path.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from .config import Settings
from .models import PlanetaryReport

_LOG = logging.getLogger("omega10.pom.persistence")

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS pom;
CREATE TABLE IF NOT EXISTS pom.planetary_report (
    id              BIGSERIAL PRIMARY KEY,
    correlation_id  TEXT        NOT NULL,
    generated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    overall_health  DOUBLE PRECISION NOT NULL,
    overall_status  TEXT        NOT NULL,
    region_count    INTEGER     NOT NULL,
    service_count   INTEGER     NOT NULL,
    report          JSONB       NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_pom_planetary_report_correlation
    ON pom.planetary_report (correlation_id);
CREATE INDEX IF NOT EXISTS ix_pom_planetary_report_report_gin
    ON pom.planetary_report USING GIN (report);
"""

_INSERT_REPORT = """
INSERT INTO pom.planetary_report
    (correlation_id, overall_health, overall_status, region_count,
     service_count, report)
VALUES ($1, $2, $3, $4, $5, $6::jsonb);
"""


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


_store: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    global _store
    if _store is None:
        _store = ReportStore(settings)
    return _store
