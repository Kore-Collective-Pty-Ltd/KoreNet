"""Persistence for SHI health reports.

PostgreSQL via asyncpg (Workload Identity in prod), with a bounded in-memory
fallback when no connection string is configured. SHI writes only its own
health-intelligence records — never cluster or settlement state.
"""

from __future__ import annotations

import json
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional

from .config import Settings
from .events import EventPublisher
from .models import HealthReport

_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS shi;

CREATE TABLE IF NOT EXISTS shi.health_report (
    id              BIGSERIAL PRIMARY KEY,
    correlation_id  UUID NOT NULL,
    generated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    overall_score   DOUBLE PRECISION,
    overall_state   TEXT,
    unhealthy_count INTEGER,
    remediation_count INTEGER,
    report          JSONB NOT NULL,
    lick_signature  JSONB
);
CREATE INDEX IF NOT EXISTS ix_shi_report_time ON shi.health_report (generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_shi_report_corr ON shi.health_report (correlation_id);

CREATE TABLE IF NOT EXISTS shi.service_health (
    id              BIGSERIAL PRIMARY KEY,
    report_id       BIGINT REFERENCES shi.health_report(id) ON DELETE CASCADE,
    service         TEXT NOT NULL,
    namespace       TEXT,
    score           DOUBLE PRECISION,
    state           TEXT,
    crash_looping   BOOLEAN,
    requires_attention BOOLEAN,
    generated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_shi_service ON shi.service_health (service, generated_at DESC);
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
                correlation_id="00000000-0000-0000-0000-000000000000",
                error_code="SHI_PG_INIT_FAILED",
                message=f"PostgreSQL init failed, using in-memory store: {exc}",
                severity="MEDIUM",
                context={"backend": "in-memory"},
            )
            self._pool = None

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def save_report(self, report: HealthReport) -> Optional[int]:
        payload = json.loads(report.model_dump_json(by_alias=True))
        unhealthy = sum(
            1 for s in report.services if s.state.value in ("UNHEALTHY", "CRITICAL")
        )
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
                report_id = await conn.fetchval(
                    """
                    INSERT INTO shi.health_report
                        (correlation_id, generated_at, overall_score, overall_state,
                         unhealthy_count, remediation_count, report, lick_signature)
                    VALUES ($1,$2,$3,$4,$5,$6,$7,$8) RETURNING id
                    """,
                    report.correlation_id,
                    report.generated_at,
                    report.overall_score,
                    report.overall_state.value,
                    unhealthy,
                    len(report.remediations),
                    json.dumps(payload, default=str),
                    (
                        json.dumps(report.lick_signature)
                        if report.lick_signature
                        else None
                    ),
                )
                if report.services:
                    await conn.executemany(
                        """
                        INSERT INTO shi.service_health
                            (report_id, service, namespace, score, state,
                             crash_looping, requires_attention)
                        VALUES ($1,$2,$3,$4,$5,$6,$7)
                        """,
                        [
                            (
                                report_id,
                                s.name,
                                s.namespace,
                                s.score,
                                s.state.value,
                                s.crash_looping,
                                s.requires_attention,
                            )
                            for s in report.services
                        ],
                    )
            return int(report_id)
        except Exception as exc:
            self._events.route_error(
                correlation_id=report.correlation_id,
                error_code="SHI_REPORT_PERSIST_FAILED",
                message=f"Failed to persist health report: {exc}",
                severity="MEDIUM",
            )
            return None

    async def recent_reports(self, limit: int = 20) -> List[Dict[str, Any]]:
        if self._pool is None:
            return list(self._memory)[:limit]
        try:
            async with self._pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT report FROM shi.health_report ORDER BY generated_at DESC LIMIT $1",
                    limit,
                )
            return [json.loads(r["report"]) for r in rows]
        except Exception as exc:
            self._events.route_error(
                correlation_id="00000000-0000-0000-0000-000000000000",
                error_code="SHI_REPORT_QUERY_FAILED",
                message=f"Failed to query health reports: {exc}",
                severity="MEDIUM",
            )
            return []

    async def service_history(
        self, service: str, limit: int = 50
    ) -> List[Dict[str, Any]]:
        if self._pool is None:
            history: List[Dict[str, Any]] = []
            for entry in self._memory:
                for s in entry["report"].get("services", []) or []:
                    if s.get("name") == service:
                        history.append({"generatedAt": entry["generated_at"], **s})
            return history[:limit]
        try:
            async with self._pool.acquire() as conn:
                rows = await conn.fetch(
                    """
                    SELECT service, namespace, score, state, crash_looping,
                           requires_attention, generated_at
                    FROM shi.service_health WHERE service = $1
                    ORDER BY generated_at DESC LIMIT $2
                    """,
                    service,
                    limit,
                )
            return [dict(r) for r in rows]
        except Exception as exc:
            self._events.route_error(
                correlation_id="00000000-0000-0000-0000-000000000000",
                error_code="SHI_HISTORY_QUERY_FAILED",
                message=f"Failed to query service history: {exc}",
                severity="MEDIUM",
            )
            return []
