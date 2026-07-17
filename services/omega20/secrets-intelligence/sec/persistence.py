"""Optional append-only PostgreSQL audit sink for signed reports.

When ``KORENET_PG_CONNECTION_STRING`` is set, each signed report is persisted to
``secrets.sec_report`` (append-only; no UPDATE/DELETE). When unset, the store is
a no-op so the service runs statelessly.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from .config import Settings
from .models import SecretsReport

_LOG = logging.getLogger("omega20.sec.persistence")

_SCHEMA_DDL = """
CREATE SCHEMA IF NOT EXISTS secrets;
CREATE TABLE IF NOT EXISTS secrets.sec_report (
    report_id            TEXT PRIMARY KEY,
    correlation_id       TEXT NOT NULL,
    generated_at         TIMESTAMPTZ NOT NULL,
    item_count           INTEGER NOT NULL,
    healthy_count        INTEGER NOT NULL,
    expiring_count       INTEGER NOT NULL,
    expired_count        INTEGER NOT NULL,
    rotation_stale_count INTEGER NOT NULL,
    exposed_count        INTEGER NOT NULL,
    worst_severity       TEXT NOT NULL,
    lick_key_id          TEXT,
    report_json          JSONB NOT NULL,
    persisted_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_sec_report_generated_at
    ON secrets.sec_report (generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_sec_report_worst_severity
    ON secrets.sec_report (worst_severity);
"""

_INSERT = """
INSERT INTO secrets.sec_report (
    report_id, correlation_id, generated_at, item_count, healthy_count,
    expiring_count, expired_count, rotation_stale_count, exposed_count,
    worst_severity, lick_key_id, report_json
) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12::jsonb)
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
            _LOG.info(json.dumps({"korenet_event": {"eventType": "sec.pg.ready"}}))
        except Exception as exc:
            _LOG.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "sec.pg.unavailable",
                            "reason": str(exc),
                        }
                    }
                )
            )
            self._pool = None

    async def persist(self, report: SecretsReport) -> bool:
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
                    report.item_count,
                    report.healthy_count,
                    report.expiring_count,
                    report.expired_count,
                    report.rotation_stale_count,
                    report.exposed_count,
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
                            "eventType": "sec.pg.persist_failed",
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
