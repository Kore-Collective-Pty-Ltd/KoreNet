"""Persistence for ACM compliance reports.

PostgreSQL via asyncpg (Workload Identity in prod) with a bounded in-memory
fallback when no connection string is configured. ACM stores only its own
compliance-intelligence records — never party PII beyond identifiers or the
signed report it produced.
"""

from __future__ import annotations

import json
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional

from .config import Settings
from .events import EventPublisher
from .models import ComplianceReport

_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS acm;

CREATE TABLE IF NOT EXISTS acm.compliance_report (
    id                 BIGSERIAL PRIMARY KEY,
    correlation_id     UUID NOT NULL,
    generated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    overall_risk       TEXT,
    screening_hits     INTEGER,
    kyc_flagged        INTEGER,
    monitoring_alerts  INTEGER,
    overdue_obligations INTEGER,
    proposal_count     INTEGER,
    report             JSONB NOT NULL,
    lick_signature     JSONB
);
CREATE INDEX IF NOT EXISTS ix_acm_report_time ON acm.compliance_report (generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_acm_report_corr ON acm.compliance_report (correlation_id);
CREATE INDEX IF NOT EXISTS ix_acm_report_risk ON acm.compliance_report (overall_risk, generated_at DESC);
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
                "ACM_PG_INIT_FAILED",
                f"PostgreSQL init failed, using in-memory store: {exc}",
                severity="MEDIUM",
                context={"backend": "in-memory"},
            )
            self._pool = None

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def save_report(self, report: ComplianceReport) -> Optional[int]:
        payload = json.loads(report.model_dump_json(by_alias=True))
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
                    INSERT INTO acm.compliance_report
                        (correlation_id, generated_at, overall_risk, screening_hits,
                         kyc_flagged, monitoring_alerts, overdue_obligations,
                         proposal_count, report, lick_signature)
                    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) RETURNING id
                    """,
                    report.correlation_id,
                    report.generated_at,
                    report.overall_risk.value,
                    len(report.screening_hits),
                    sum(1 for g in report.kyc_gaps if g.flagged),
                    len(report.monitoring_alerts),
                    sum(1 for o in report.obligations if o.overdue),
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
                "ACM_REPORT_PERSIST_FAILED",
                f"Failed to persist compliance report: {exc}",
                severity="MEDIUM",
            )
            return None

    async def recent_reports(self, limit: int = 20) -> List[Dict[str, Any]]:
        if self._pool is None:
            return list(self._memory)[:limit]
        try:
            async with self._pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT report FROM acm.compliance_report ORDER BY generated_at DESC LIMIT $1",
                    limit,
                )
            return [json.loads(r["report"]) for r in rows]
        except Exception as exc:
            self._events.route_error(
                "00000000-0000-0000-0000-000000000000",
                "ACM_REPORT_QUERY_FAILED",
                f"Failed to query compliance reports: {exc}",
                severity="MEDIUM",
            )
            return []
