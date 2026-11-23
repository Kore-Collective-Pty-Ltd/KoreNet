"""Persistence for ACM compliance reports.

SQL Server via omega_sql (Workload Identity in prod) with a bounded in-memory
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

_SCHEMA = "SELECT TOP (0) * FROM dbo.[acm_compliance_report];"


class Repository:
    def __init__(self, settings: Settings, events: EventPublisher) -> None:
        self._settings = settings
        self._events = events
        self._pool = None
        self._memory: Deque[Dict[str, Any]] = deque(maxlen=1000)

    @property
    def backend(self) -> str:
        return "sqlserver" if self._pool is not None else "in-memory"

    async def start(self) -> None:
        if not self._settings.persistence_enabled:
            return
        try:
            from . import omega_sql as sql_driver  # type: ignore

            self._pool = await sql_driver.create_pool(
                dsn=self._settings.sql_connection_string,
                min_size=self._settings.sql_min_pool,
                max_size=self._settings.sql_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_SCHEMA)
        except Exception as exc:
            if self._pool is not None:
                await self._pool.close()
            self._events.route_error(
                "00000000-0000-0000-0000-000000000000",
                "ACM_SQL_INIT_FAILED",
                f"SQL Server init failed, using in-memory store: {exc}",
                severity="MEDIUM",
                context={"backend": "in-memory"},
            )
            self._pool = None
            raise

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
                    "INSERT INTO dbo.acm_compliance_report (correlation_id, generated_at, overall_risk, screening_hits, kyc_flagged, monitoring_alerts, overdue_obligations, proposal_count, report, lick_signature) OUTPUT INSERTED.id VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7, @p8, @p9, @p10)",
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
            raise

    async def recent_reports(self, limit: int = 20) -> List[Dict[str, Any]]:
        if self._pool is None:
            return list(self._memory)[:limit]
        try:
            async with self._pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT TOP (@p1) report FROM dbo.acm_compliance_report ORDER BY CASE WHEN generated_at IS NULL THEN 1 ELSE 0 END DESC, generated_at DESC",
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
            raise
