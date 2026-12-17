"""Persistence for SHI health reports.

SQL Server via omega_sql (Workload Identity in prod), with a bounded in-memory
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

_SCHEMA = "SELECT TOP (0) * FROM dbo.[shi_health_report];\nSELECT TOP (0) * FROM dbo.[shi_service_health];"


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
                correlation_id="00000000-0000-0000-0000-000000000000",
                error_code="SHI_SQL_INIT_FAILED",
                message=f"SQL Server init failed, using in-memory store: {exc}",
                severity="MEDIUM",
                context={"backend": "in-memory"},
            )
            self._pool = None
            raise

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
                    "INSERT INTO dbo.shi_health_report (correlation_id, generated_at, overall_score, overall_state, unhealthy_count, remediation_count, report, lick_signature) OUTPUT INSERTED.id VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7, @p8)",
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
                        "INSERT INTO dbo.shi_service_health (report_id, service, namespace, score, state, crash_looping, requires_attention) VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7)",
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
            raise

    async def recent_reports(self, limit: int = 20) -> List[Dict[str, Any]]:
        if self._pool is None:
            return list(self._memory)[:limit]
        try:
            async with self._pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT TOP (@p1) report FROM dbo.shi_health_report ORDER BY CASE WHEN generated_at IS NULL THEN 1 ELSE 0 END DESC, generated_at DESC",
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
            raise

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
                    "SELECT TOP (@p2) service, namespace, score, state, crash_looping, requires_attention, generated_at FROM dbo.shi_service_health WHERE service = @p1 ORDER BY CASE WHEN generated_at IS NULL THEN 1 ELSE 0 END DESC, generated_at DESC",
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
            raise
