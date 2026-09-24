"""Append-only PostgreSQL persistence for lineage reports.

The store is optional: when ``KORENET_PG_CONNECTION_STRING`` is unset the
service computes reports in-memory only. When enabled it creates the
``lineage`` schema and ``lineage_report`` table on start and appends each
signed report with an idempotent ``ON CONFLICT DO NOTHING`` insert keyed on the
report correlation id. All SQL is parameterised.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from .config import Settings
from .models import LineageReport

_LOGGER = logging.getLogger("lin.persistence")

try:  # pragma: no cover - import guard exercised only when SDK is absent
    import asyncpg

    _ASYNCPG_AVAILABLE = True
except Exception:  # pragma: no cover
    asyncpg = None  # type: ignore[assignment]
    _ASYNCPG_AVAILABLE = False

_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS lineage;

CREATE TABLE IF NOT EXISTS lineage.lineage_report (
    correlation_id  UUID PRIMARY KEY,
    generated_at    TIMESTAMPTZ NOT NULL,
    asset_count     INTEGER NOT NULL,
    edge_count      INTEGER NOT NULL,
    orphan_count    INTEGER NOT NULL,
    proposal_count  INTEGER NOT NULL,
    report          JSONB NOT NULL,
    lick_signature  JSONB
);

CREATE INDEX IF NOT EXISTS ix_lineage_report_generated_at
    ON lineage.lineage_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO lineage.lineage_report (
    correlation_id, generated_at, asset_count, edge_count,
    orphan_count, proposal_count, report, lick_signature
) VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8::jsonb)
ON CONFLICT (correlation_id) DO NOTHING;
"""


class ReportStore:
    """Async connection-pool backed store for signed lineage reports."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: Any = None

    @property
    def enabled(self) -> bool:
        return self._settings.persistence_enabled and _ASYNCPG_AVAILABLE

    async def start(self) -> None:
        if not self.enabled:
            if self._settings.persistence_enabled and not _ASYNCPG_AVAILABLE:
                _LOGGER.warning("asyncpg unavailable; persistence disabled")
            return
        try:  # pragma: no cover - requires a live database
            self._pool = await asyncpg.create_pool(
                dsn=self._settings.pg_connection_string,
                min_size=self._settings.pg_min_pool,
                max_size=self._settings.pg_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_CREATE_SCHEMA)
        except Exception as exc:  # pragma: no cover
            _LOGGER.error("persistence start failed: %s", exc)
            self._pool = None

    async def stop(self) -> None:
        if self._pool is not None:
            try:  # pragma: no cover - requires a live database
                await self._pool.close()
            except Exception as exc:  # pragma: no cover
                _LOGGER.warning("persistence stop failed: %s", exc)
            self._pool = None

    async def save(self, report: LineageReport) -> bool:
        if self._pool is None:
            return False
        payload = report.model_dump(mode="json", by_alias=True)
        signature = payload.get("lickSignature")
        try:  # pragma: no cover - requires a live database
            async with self._pool.acquire() as conn:
                await conn.execute(
                    _INSERT,
                    report.correlation_id,
                    report.generated_at,
                    report.asset_count,
                    report.edge_count,
                    report.orphan_count,
                    len(report.proposals),
                    json.dumps(payload, default=str),
                    (
                        json.dumps(signature, default=str)
                        if signature is not None
                        else None
                    ),
                )
            return True
        except Exception as exc:  # pragma: no cover
            _LOGGER.error("persistence save failed: %s", exc)
            return False


_STORE: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    """Return the process-wide report store singleton."""

    global _STORE
    if _STORE is None:
        _STORE = ReportStore(settings)
    return _STORE
