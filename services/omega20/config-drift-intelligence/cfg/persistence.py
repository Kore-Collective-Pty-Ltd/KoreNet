"""Optional append-only PostgreSQL audit sink for signed reports.

When ``KORENET_PG_CONNECTION_STRING`` is set, each signed report is persisted to
``config_drift.cfg_report`` (append-only; no UPDATE/DELETE). When unset, the
store is a no-op so the service runs statelessly.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from .config import Settings
from .models import DriftReport

_LOG = logging.getLogger("omega20.cfg.persistence")

_SCHEMA_DDL = """
CREATE SCHEMA IF NOT EXISTS config_drift;
CREATE TABLE IF NOT EXISTS config_drift.cfg_report (
    report_id             TEXT PRIMARY KEY,
    correlation_id        TEXT NOT NULL,
    generated_at          TIMESTAMPTZ NOT NULL,
    resource_count        INTEGER NOT NULL,
    healthy_count         INTEGER NOT NULL,
    reconcile_stale_count INTEGER NOT NULL,
    drifted_count         INTEGER NOT NULL,
    unmanaged_count       INTEGER NOT NULL,
    worst_severity        TEXT NOT NULL,
    lick_key_id           TEXT,
    report_json           JSONB NOT NULL,
    persisted_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_cfg_report_generated_at
    ON config_drift.cfg_report (generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_cfg_report_worst_severity
    ON config_drift.cfg_report (worst_severity);
"""

_INSERT = """
INSERT INTO config_drift.cfg_report (
    report_id, correlation_id, generated_at, resource_count, healthy_count,
    reconcile_stale_count, drifted_count, unmanaged_count, worst_severity,
    lick_key_id, report_json
) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11::jsonb)
ON CONFLICT (report_id) DO NOTHING;
"""


class ReportStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool = None

    @property
    def enabled(self) -> bool:
        return self._settings.persistence_enabled

    async def start(self) -> None:
        if not self.enabled:
            return
        try:
            import asyncpg

            self._pool = await asyncpg.create_pool(
                dsn=self._settings.pg_connection_string,
                min_size=self._settings.pg_min_pool,
                max_size=self._settings.pg_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_SCHEMA_DDL)
            _LOG.info(json.dumps({"korenet_event": {"eventType": "cfg.pg.ready"}}))
        except Exception as exc:
            _LOG.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "cfg.pg.unavailable",
                            "reason": str(exc),
                        }
                    }
                )
            )
            self._pool = None

    async def persist(self, report: DriftReport) -> bool:
        if self._pool is None:
            return False
        try:
            key_id = (report.lick_signature or {}).get("keyId")
            async with self._pool.acquire() as conn:
                await conn.execute(
                    _INSERT,
                    report.report_id,
                    report.correlation_id,
                    report.generated_at,
                    report.resource_count,
                    report.healthy_count,
                    report.reconcile_stale_count,
                    report.drifted_count,
                    report.unmanaged_count,
                    report.worst_severity.value,
                    key_id,
                    report.model_dump_json(),
                )
            return True
        except Exception as exc:
            _LOG.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "cfg.pg.persist_failed",
                            "reason": str(exc),
                        }
                    }
                )
            )
            return False

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None


_store: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    global _store
    if _store is None:
        _store = ReportStore(settings)
    return _store
