"""Optional append-only SQL Server audit sink for signed liquidity reports.

When ``KORENET_SQL_CONNECTION_STRING`` is set, each signed report is persisted to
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

_SCHEMA_DDL = "SELECT TOP (0) * FROM dbo.[liquidity_liq_report];"

_INSERT = "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;\nIF NOT EXISTS (SELECT 1 FROM dbo.liquidity_liq_report WITH (UPDLOCK, HOLDLOCK) WHERE [correlation_id] = @p1)\nINSERT INTO dbo.liquidity_liq_report (correlation_id, generated_at, position_count, clear, breach_count, at_risk_count, worst_severity, proposal_count, report, lick_signature) VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7, @p8, CAST(@p9 AS NVARCHAR(MAX)), CAST(@p10 AS NVARCHAR(MAX)))"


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
            from . import omega_sql as sql_driver

            self._pool = await sql_driver.create_pool(
                dsn=self._settings.sql_connection_string,
                min_size=self._settings.sql_min_pool,
                max_size=self._settings.sql_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_SCHEMA_DDL)
            _LOG.info(json.dumps({"korenet_event": {"eventType": "liq.pg.ready"}}))
        except Exception as exc:
            if self._pool is not None:
                await self._pool.close()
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
            raise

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
            raise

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
