"""Persistence for SIE intelligence outputs.

Primary backend is SQL Server via omega_sql (Workload Identity connection string
in production). When no connection string is configured the repository falls
back to a bounded in-memory store so the service is fully runnable in dev
(matching the KoreNet FastAPI convention). All writes are SIE's OWN
intelligence records — SIE never writes settlement/ledger state.
"""

from __future__ import annotations

import json
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional

from .config import Settings
from .events import EventPublisher
from .models import IntelligenceReport

_SCHEMA = "SELECT TOP (0) * FROM dbo.[sie_intelligence_report];\nSELECT TOP (0) * FROM dbo.[sie_certainty_score];"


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
            # Persistence is best-effort observability storage; a DB outage
            # must not take down the read-only intelligence API. Fall back to
            # the in-memory store and route the error.
            if self._pool is not None:
                await self._pool.close()
            self._events.route_error(
                correlation_id="00000000-0000-0000-0000-000000000000",
                error_code="SIE_SQL_INIT_FAILED",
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

    async def save_report(self, report: IntelligenceReport) -> Optional[int]:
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
            outcome = report.outcome
            forecast = report.sla_forecast
            liq = report.liquidity_at_risk
            async with self._pool.acquire() as conn:
                report_id = await conn.fetchval(
                    "INSERT INTO dbo.sie_intelligence_report (correlation_id, window, generated_at, mean_certainty, at_risk_value, forecast_compliance_rate, forecast_breaches, total_at_risk, report, lick_signature) OUTPUT INSERTED.id VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7, @p8, @p9, @p10)",
                    report.correlation_id,
                    report.window,
                    report.generated_at,
                    outcome.mean_certainty if outcome else None,
                    str(outcome.at_risk_value) if outcome else None,
                    forecast.forecast_compliance_rate if forecast else None,
                    forecast.forecast_breaches if forecast else None,
                    str(liq.total_at_risk) if liq else None,
                    json.dumps(payload, default=str),
                    (
                        json.dumps(report.lick_signature)
                        if report.lick_signature
                        else None
                    ),
                )
                if outcome and outcome.scores:
                    await conn.executemany(
                        "INSERT INTO dbo.sie_certainty_score (report_id, settlement_id, corridor, certainty, band, predicted_outcome, predicted_completion_minutes, requires_attention) VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7, @p8)",
                        [
                            (
                                report_id,
                                s.settlement_id,
                                s.corridor,
                                s.certainty,
                                s.band,
                                s.predicted_outcome.value,
                                s.predicted_completion_minutes,
                                s.requires_attention,
                            )
                            for s in outcome.scores
                        ],
                    )
            return int(report_id)
        except Exception as exc:
            self._events.route_error(
                correlation_id=report.correlation_id,
                error_code="SIE_REPORT_PERSIST_FAILED",
                message=f"Failed to persist intelligence report: {exc}",
                severity="MEDIUM",
            )
            return None
            raise

    async def recent_reports(
        self, window: Optional[str], limit: int = 20
    ) -> List[Dict[str, Any]]:
        if self._pool is None:
            items = list(self._memory)
            if window:
                items = [i for i in items if i["report"].get("window") == window]
            return items[:limit]
        try:
            async with self._pool.acquire() as conn:
                if window:
                    rows = await conn.fetch(
                        "SELECT TOP (@p2) report FROM dbo.sie_intelligence_report WHERE window = @p1 ORDER BY CASE WHEN generated_at IS NULL THEN 1 ELSE 0 END DESC, generated_at DESC",
                        window,
                        limit,
                    )
                else:
                    rows = await conn.fetch(
                        "SELECT TOP (@p1) report FROM dbo.sie_intelligence_report ORDER BY CASE WHEN generated_at IS NULL THEN 1 ELSE 0 END DESC, generated_at DESC",
                        limit,
                    )
            return [json.loads(r["report"]) for r in rows]
        except Exception as exc:
            self._events.route_error(
                correlation_id="00000000-0000-0000-0000-000000000000",
                error_code="SIE_REPORT_QUERY_FAILED",
                message=f"Failed to query intelligence reports: {exc}",
                severity="MEDIUM",
            )
            return []
            raise

    async def settlement_history(
        self, settlement_id: str, limit: int = 50
    ) -> List[Dict[str, Any]]:
        if self._pool is None:
            history: List[Dict[str, Any]] = []
            for entry in self._memory:
                for s in entry["report"].get("outcome", {}).get("scores", []) or []:
                    if s.get("settlementId") == settlement_id:
                        history.append({"generatedAt": entry["generated_at"], **s})
            return history[:limit]
        try:
            async with self._pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT TOP (@p2) settlement_id, corridor, certainty, band, predicted_outcome, predicted_completion_minutes, requires_attention, generated_at FROM dbo.sie_certainty_score WHERE settlement_id = @p1 ORDER BY CASE WHEN generated_at IS NULL THEN 1 ELSE 0 END DESC, generated_at DESC",
                    settlement_id,
                    limit,
                )
            return [dict(r) for r in rows]
        except Exception as exc:
            self._events.route_error(
                correlation_id="00000000-0000-0000-0000-000000000000",
                error_code="SIE_HISTORY_QUERY_FAILED",
                message=f"Failed to query settlement history: {exc}",
                severity="MEDIUM",
            )
            return []
            raise
