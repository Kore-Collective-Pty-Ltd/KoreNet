"""Optional append-only PostgreSQL audit sink for signed liquidity reports.

When ``KORENET_PG_CONNECTION_STRING`` is set, each signed report is persisted to
``liquidity.liq_report`` (append-only; no UPDATE/DELETE). When unset, the store
is a no-op so the service runs statelessly. Stores only entity/currency
references, ratios, counts, and signal labels — no account-level detail.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from .config import Settings
from .models import LiquidityReport

_LOG = logging.getLogger("omega30.liq.persistence")

_SCHEMA_DDL = """
CREATE SCHEMA IF NOT EXISTS liquidity;
CREATE TABLE IF NOT EXISTS liquidity.liq_report (
    correlation_id   UUID PRIMARY KEY,
    generated_at     TIMESTAMPTZ NOT NULL,
    position_count   INTEGER NOT NULL,
    clear            BOOLEAN NOT NULL,
    breach_count     INTEGER NOT NULL,
    at_risk_count    INTEGER NOT NULL,
    worst_severity   TEXT NOT NULL,
    proposal_count   INTEGER NOT NULL,
    report           JSONB NOT NULL,
    lick_signature   JSONB,
    persisted_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_liq_report_generated_at
    ON liquidity.liq_report (generated_at DESC);
CREATE INDEX IF NOT EXISTS ix_liq_report_worst_severity
    ON liquidity.liq_report (worst_severity);
"""

_INSERT = """
INSERT INTO liquidity.liq_report (
    correlation_id, generated_at, position_count, clear, breach_count,
    at_risk_count, worst_severity, proposal_count, report, lick_signature
) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9::jsonb,$10::jsonb)
ON CONFLICT (correlation_id) DO NOTHING;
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
            _LOG.info(json.dumps({"korenet_event": {"eventType": "liq.pg.ready"}}))
        except Exception as exc:
            _LOG.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "liq.pg.unavailable",
                            "reason": str(exc),
                        }
                    }
                )
            )
            self._pool = None

    async def persist(self, report: LiquidityReport) -> bool:
        if self._pool is None:
            return False
        try:
            sig = report.lick_signature
            async with self._pool.acquire() as conn:
                await conn.execute(
                    _INSERT,
                    report.correlation_id,
                    report.generated_at,
                    report.position_count,
                    report.clear,
                    report.breach_count,
                    report.at_risk_count,
                    report.worst_severity.value,
                    len(report.proposals),
                    report.model_dump_json(by_alias=True),
                    json.dumps(sig) if sig else None,
                )
            return True
        except Exception as exc:
            _LOG.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "liq.pg.persist_failed",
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
