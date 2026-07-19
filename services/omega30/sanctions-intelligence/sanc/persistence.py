"""Optional Postgres persistence for signed sanctions reports (idempotent)."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Any, Optional

from .config import Settings, get_settings
from .models import SanctionsReport

try:  # pragma: no cover - import guard exercised only without asyncpg present
    import asyncpg

    _ASYNCPG_AVAILABLE = True
except Exception:  # pragma: no cover
    asyncpg = None  # type: ignore[assignment]
    _ASYNCPG_AVAILABLE = False


_CREATE_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS sanc;

CREATE TABLE IF NOT EXISTS sanc.screening_report (
    correlation_id     UUID PRIMARY KEY,
    generated_at       TIMESTAMPTZ NOT NULL,
    subject_count      INTEGER NOT NULL,
    all_clear          BOOLEAN NOT NULL,
    hit_count          INTEGER NOT NULL,
    review_count       INTEGER NOT NULL,
    stale_list_count   INTEGER NOT NULL,
    list_source_count  INTEGER NOT NULL,
    proposal_count     INTEGER NOT NULL,
    report             JSONB NOT NULL,
    lick_signature     JSONB,
    stored_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_sanc_report_generated_at
    ON sanc.screening_report (generated_at DESC);
"""

_INSERT = """
INSERT INTO sanc.screening_report (
    correlation_id, generated_at, subject_count, all_clear, hit_count,
    review_count, stale_list_count, list_source_count, proposal_count,
    report, lick_signature
) VALUES (
    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10::jsonb, $11::jsonb
)
ON CONFLICT (correlation_id) DO NOTHING;
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReportStore:
    """Persists reports to Postgres when a connection string is configured."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: Any = None

    def _log(self, level: str, message: str, **fields: Any) -> None:
        record = {
            "timestamp": _now(),
            "level": level,
            "service": self._settings.service_name,
            "message": message,
        }
        record.update(fields)
        stream = sys.stderr if level in {"ERROR", "WARN"} else sys.stdout
        print(json.dumps(record, default=str), file=stream, flush=True)

    @property
    def enabled(self) -> bool:
        return bool(self._pool)

    async def start(self) -> None:
        if not self._settings.persistence_enabled:
            self._log("INFO", "sanc.persistence.disabled")
            return
        if not _ASYNCPG_AVAILABLE:  # pragma: no cover - dependency guard
            self._log("WARN", "sanc.persistence.unavailable", reason="asyncpg_missing")
            return
        try:
            self._pool = await asyncpg.create_pool(
                dsn=self._settings.pg_connection_string,
                min_size=self._settings.pg_min_pool,
                max_size=self._settings.pg_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_CREATE_SCHEMA)
            self._log("INFO", "sanc.persistence.connected")
        except Exception as exc:  # pragma: no cover - network dependent
            self._pool = None
            self._log("ERROR", "sanc.persistence.unavailable", error=str(exc))

    async def stop(self) -> None:
        if self._pool is not None:
            try:  # pragma: no cover - network dependent
                await self._pool.close()
            except Exception:  # pragma: no cover
                pass
            self._pool = None

    async def save(self, report: SanctionsReport) -> None:
        if not self._pool:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        generated_at = datetime.fromisoformat(report.generated_at)
        try:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    _INSERT,
                    report.correlation_id,
                    generated_at,
                    report.subject_count,
                    report.all_clear,
                    report.hit_count,
                    report.review_count,
                    report.stale_list_count,
                    report.list_source_count,
                    len(report.proposals),
                    json.dumps(payload, default=str),
                    json.dumps(report.lick_signature, default=str)
                    if report.lick_signature
                    else None,
                )
        except Exception as exc:  # pragma: no cover - network dependent
            self._log(
                "ERROR",
                "sanc.persistence.save_failed",
                correlationId=report.correlation_id,
                error=str(exc),
            )


_store: Optional[ReportStore] = None


def get_store() -> ReportStore:
    """Return the cached process-wide report store."""

    global _store
    if _store is None:
        _store = ReportStore(get_settings())
    return _store
