"""Append-only PostgreSQL persistence for coverage reports.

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
    import asyncpg

    _ASYNCPG_AVAILABLE = True
except ImportError:  # pragma: no cover
    asyncpg = None  # type: ignore[assignment]
    _ASYNCPG_AVAILABLE = False

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS obscoverage;

CREATE TABLE IF NOT EXISTS obscoverage.coverage_report (
    correlation_id        UUID PRIMARY KEY,
    generated_at          TIMESTAMPTZ NOT NULL,
    entity_count          INT NOT NULL,
    all_entities_covered  BOOLEAN NOT NULL,
    failing_count         INT NOT NULL,
    proposal_count        INT NOT NULL,
    report                JSONB NOT NULL,
    lick_signature        JSONB
);

CREATE INDEX IF NOT EXISTS ix_obscoverage_report_generated_at
    ON obscoverage.coverage_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO obscoverage.coverage_report (
    correlation_id, generated_at, entity_count, all_entities_covered,
    failing_count, proposal_count, report, lick_signature
)
VALUES ($1, $2::timestamptz, $3, $4, $5, $6, $7::jsonb, $8::jsonb)
ON CONFLICT (correlation_id) DO NOTHING;
"""


class ReportStore:
    """Manages the asyncpg pool and persists coverage reports."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: Optional[Any] = None

    @property
    def enabled(self) -> bool:
        return self._settings.persistence_enabled and _ASYNCPG_AVAILABLE

    async def start(self) -> None:
        if not self._settings.persistence_enabled:
            _LOG.info(json.dumps({"event": "omega20.obs.persistence.disabled"}))
            return
        if not _ASYNCPG_AVAILABLE:
            _LOG.warning(
                json.dumps(
                    {
                        "event": "omega20.obs.persistence.unavailable",
                        "reason": "asyncpg not installed",
                    }
                )
            )
            return
        try:
            self._pool = await asyncpg.create_pool(
                dsn=self._settings.pg_connection_string,
                min_size=self._settings.pg_min_pool,
                max_size=self._settings.pg_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_CREATE_SCHEMA)
        except Exception as exc:  # noqa: BLE001 - persistence must not crash startup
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
