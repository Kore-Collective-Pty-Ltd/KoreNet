"""Persistence for SIE intelligence outputs.

Primary backend is PostgreSQL via asyncpg (Workload Identity connection string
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

_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS sie;

CREATE TABLE IF NOT EXISTS sie.intelligence_report (
    id              BIGSERIAL PRIMARY KEY,
    correlation_id  UUID NOT NULL,
    window          TEXT NOT NULL,
    generated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    mean_certainty  DOUBLE PRECISION,
    at_risk_value   NUMERIC(38, 2),
    forecast_compliance_rate DOUBLE PRECISION,
    forecast_breaches INTEGER,
    total_at_risk   NUMERIC(38, 2),
    report          JSONB NOT NULL,
    lick_signature  JSONB
);
CREATE INDEX IF NOT EXISTS ix_report_window ON sie.intelligence_report (window, generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_report_corr ON sie.intelligence_report (correlation_id);

CREATE TABLE IF NOT EXISTS sie.certainty_score (
    id              BIGSERIAL PRIMARY KEY,
    report_id       BIGINT REFERENCES sie.intelligence_report(id) ON DELETE CASCADE,
    settlement_id   TEXT NOT NULL,
    corridor        TEXT,
    certainty       DOUBLE PRECISION NOT NULL,
    band            TEXT,
    predicted_outcome TEXT,
    predicted_completion_minutes DOUBLE PRECISION,
    requires_attention BOOLEAN,
    generated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_score_settlement ON sie.certainty_score (settlement_id, generated_at DESC);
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
            # Persistence is best-effort observability storage; a DB outage
            # must not take down the read-only intelligence API. Fall back to
            # the in-memory store and route the error.
            self._events.route_error(
                correlation_id="00000000-0000-0000-0000-000000000000",
                error_code="SIE_PG_INIT_FAILED",
                message=f"PostgreSQL init failed, using in-memory store: {exc}",
                severity="MEDIUM",
                context={"backend": "in-memory"},
            )
            self._pool = None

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
                    """
                    INSERT INTO sie.intelligence_report
                        (correlation_id, window, generated_at, mean_certainty,
                         at_risk_value, forecast_compliance_rate, forecast_breaches,
                         total_at_risk, report, lick_signature)
                    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                    RETURNING id
                    """,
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
                        """
                        INSERT INTO sie.certainty_score
                            (report_id, settlement_id, corridor, certainty, band,
                             predicted_outcome, predicted_completion_minutes,
                             requires_attention)
                        VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                        """,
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
                        """
                        SELECT report FROM sie.intelligence_report
                        WHERE window = $1 ORDER BY generated_at DESC LIMIT $2
                        """,
                        window,
                        limit,
                    )
                else:
                    rows = await conn.fetch(
                        """
                        SELECT report FROM sie.intelligence_report
                        ORDER BY generated_at DESC LIMIT $1
                        """,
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
                    """
                    SELECT settlement_id, corridor, certainty, band, predicted_outcome,
                           predicted_completion_minutes, requires_attention, generated_at
                    FROM sie.certainty_score
                    WHERE settlement_id = $1 ORDER BY generated_at DESC LIMIT $2
                    """,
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
