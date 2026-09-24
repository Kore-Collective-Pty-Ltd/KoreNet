"""Append-only PostgreSQL persistence for incident-pattern reports.

Reports are written to ``incidentpattern.pattern_report`` via an asyncpg pool using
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

try:  # pragma: no cover - import guard exercised only when asyncpg is absent
    import asyncpg

    _ASYNCPG_AVAILABLE = True
except ImportError:  # pragma: no cover
    asyncpg = None  # type: ignore[assignment]
    _ASYNCPG_AVAILABLE = False

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS incidentpattern;
CREATE TABLE IF NOT EXISTS incidentpattern.pattern_report (
    correlation_id       UUID PRIMARY KEY,
    generated_at         TIMESTAMPTZ NOT NULL,
    incident_count       INTEGER NOT NULL,
    cluster_count        INTEGER NOT NULL,
    chronic_count        INTEGER NOT NULL,
    failing_count        INTEGER NOT NULL,
    all_clusters_healthy BOOLEAN NOT NULL,
    proposal_count       INTEGER NOT NULL,
    report               JSONB NOT NULL,
    lick_signature       JSONB
);
CREATE INDEX IF NOT EXISTS ix_pattern_report_generated_at
    ON incidentpattern.pattern_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO incidentpattern.pattern_report (
    correlation_id, generated_at, incident_count, cluster_count,
    chronic_count, failing_count, all_clusters_healthy, proposal_count,
    report, lick_signature
) VALUES ($1, $2::timestamptz, $3, $4, $5, $6, $7, $8, $9::jsonb, $10::jsonb)
ON CONFLICT (correlation_id) DO NOTHING;
"""


class ReportStore:
    """An asyncpg-backed append-only store for incident-pattern reports."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: Any = None

    @property
    def enabled(self) -> bool:
        return _ASYNCPG_AVAILABLE and self._settings.persistence_enabled

    async def start(self) -> None:
        if not self.enabled or self._pool is not None:
            return
        try:
            self._pool = await asyncpg.create_pool(
                dsn=self._settings.pg_connection_string,
                min_size=self._settings.pg_min_pool,
                max_size=self._settings.pg_max_pool,
            )
            async with self._pool.acquire() as connection:
                await connection.execute(_CREATE_SCHEMA)
            logger.info("Incident-pattern report store initialised.")
        except Exception as exc:  # noqa: BLE001 - persistence must not crash startup
            logger.warning("Failed to initialise report store: %s", exc)
            self._pool = None

    async def stop(self) -> None:
        if self._pool is not None:
            try:
                await self._pool.close()
            except Exception as exc:  # noqa: BLE001
                logger.debug("Error closing report store pool: %s", exc)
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


_STORE: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    """Return the process-wide report store singleton."""

    global _STORE
    if _STORE is None:
        _STORE = ReportStore(settings)
    return _STORE
