"""Persistence for TOS treasury reports.

PostgreSQL via asyncpg (Workload Identity in prod) with a bounded in-memory
fallback when no connection string is configured. TOS stores only its own
treasury-intelligence records — never account balances or ledger state beyond
the signed report snapshot it produced.
"""

from __future__ import annotations

import json
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional

from .config import Settings
from .events import EventPublisher
from .models import TreasuryReport

_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS tos;

CREATE TABLE IF NOT EXISTS tos.treasury_report (
    id                    BIGSERIAL PRIMARY KEY,
    correlation_id        UUID NOT NULL,
    generated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    base_currency         TEXT,
    total_available_base  NUMERIC(38, 2),
    lcr                   DOUBLE PRECISION,
    lcr_compliant         BOOLEAN,
    proposal_count        INTEGER,
    report                JSONB NOT NULL,
    lick_signature        JSONB
);
CREATE INDEX IF NOT EXISTS ix_tos_report_time ON tos.treasury_report (generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_tos_report_corr ON tos.treasury_report (correlation_id);
"""


class Repository:
    def __init__(self, settings: Settings, events: EventPublisher) -> None:
        self._settings = settings
        self._events = events
        self._pool = None
        self._memory: Deque[Dict[str, Any]] = deque(maxlen=1000)

    @property
    def backend(self) -> str:
        return "postgres" if self._pool is not None else "in-memory"

    async def start(self) -> None:
        if not self._settings.persistence_enabled:
            return
        try:
            import asyncpg  # type: ignore

            self._pool = await asyncpg.create_pool(
                dsn=self._settings.pg_connection_string,
                min_size=self._settings.pg_min_pool,
                max_size=self._settings.pg_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_SCHEMA)
        except Exception as exc:
            self._events.route_error(
                "00000000-0000-0000-0000-000000000000",
                "TOS_PG_INIT_FAILED",
                f"PostgreSQL init failed, using in-memory store: {exc}",
                severity="MEDIUM",
                context={"backend": "in-memory"},
            )
            self._pool = None

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def save_report(self, report: TreasuryReport) -> Optional[int]:
        payload = json.loads(report.model_dump_json(by_alias=True))
        cov = report.liquidity_coverage
        if self._pool is None:
            self._memory.appendleft(
                {
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "report": payload,
                }
            )
            return None
        try:
            async with self._pool.acquire() as conn:
                rid = await conn.fetchval(
                    """
                    INSERT INTO tos.treasury_report
                        (correlation_id, generated_at, base_currency, total_available_base,
                         lcr, lcr_compliant, proposal_count, report, lick_signature)
                    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING id
                    """,
                    report.correlation_id,
                    report.generated_at,
                    report.base_currency,
                    str(report.total_available_base),
                    cov.lcr if cov else None,
                    cov.compliant if cov else None,
                    len(report.proposals),
                    json.dumps(payload, default=str),
                    (
                        json.dumps(report.lick_signature)
                        if report.lick_signature
                        else None
                    ),
                )
            return int(rid)
        except Exception as exc:
            self._events.route_error(
                report.correlation_id,
                "TOS_REPORT_PERSIST_FAILED",
                f"Failed to persist treasury report: {exc}",
                severity="MEDIUM",
            )
            return None

    async def recent_reports(self, limit: int = 20) -> List[Dict[str, Any]]:
        if self._pool is None:
            return list(self._memory)[:limit]
        try:
            async with self._pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT report FROM tos.treasury_report ORDER BY generated_at DESC LIMIT $1",
                    limit,
                )
            return [json.loads(r["report"]) for r in rows]
        except Exception as exc:
            self._events.route_error(
                "00000000-0000-0000-0000-000000000000",
                "TOS_REPORT_QUERY_FAILED",
                f"Failed to query treasury reports: {exc}",
                severity="MEDIUM",
            )
            return []
