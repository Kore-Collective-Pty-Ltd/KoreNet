"""Append-only PostgreSQL persistence for DR readiness reports.

Reports are written to ``drreadiness.readiness_report`` via an asyncpg pool using
parameterized SQL only. Writes are idempotent per correlation id (ON CONFLICT DO
NOTHING). Persistence is optional: when no connection string is configured the store is
a no-op so the service still runs.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from .config import Settings
from .models import ReadinessReport

logger = logging.getLogger("dr.persistence")

try:  # pragma: no cover - import guard exercised only when asyncpg is absent
    import asyncpg

    _ASYNCPG_AVAILABLE = True
except ImportError:  # pragma: no cover
    asyncpg = None  # type: ignore[assignment]
    _ASYNCPG_AVAILABLE = False

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS drreadiness;
CREATE TABLE IF NOT EXISTS drreadiness.readiness_report (
    correlation_id      UUID PRIMARY KEY,
    generated_at        TIMESTAMPTZ NOT NULL,
    resource_count      INTEGER NOT NULL,
    all_resources_ready BOOLEAN NOT NULL,
    failing_count       INTEGER NOT NULL,
    proposal_count      INTEGER NOT NULL,
    report              JSONB NOT NULL,
    lick_signature      JSONB
);
CREATE INDEX IF NOT EXISTS ix_readiness_report_generated_at
    ON drreadiness.readiness_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO drreadiness.readiness_report (
    correlation_id, generated_at, resource_count, all_resources_ready,
    failing_count, proposal_count, report, lick_signature
) VALUES ($1, $2::timestamptz, $3, $4, $5, $6, $7::jsonb, $8::jsonb)
ON CONFLICT (correlation_id) DO NOTHING;
"""


class ReportStore:
    """An asyncpg-backed append-only store for readiness reports."""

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
            logger.info("DR readiness report store initialised.")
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

    async def save(self, report: ReadinessReport) -> bool:
        if self._pool is None:
            return False
        payload = report.model_dump(mode="json", by_alias=True)
        try:
            async with self._pool.acquire() as connection:
                await connection.execute(
                    _INSERT,
                    report.correlation_id,
                    report.generated_at,
                    report.resource_count,
                    report.all_resources_ready,
                    report.failing_count,
                    len(report.proposals),
                    json.dumps(payload, default=str),
                    json.dumps(payload.get("lickSignature"), default=str),
                )
            return True
        except Exception as exc:  # noqa: BLE001 - never crash the caller on a write
            logger.warning("Failed to persist readiness report: %s", exc)
            return False


_STORE: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    """Return the process-wide report store singleton."""

    global _STORE
    if _STORE is None:
        _STORE = ReportStore(settings)
    return _STORE
