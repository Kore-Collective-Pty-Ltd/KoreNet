"""Append-only SQL Server persistence for lineage reports.

The store is optional: when ``KORENET_SQL_CONNECTION_STRING`` is unset the
service computes reports in-memory only. When enabled it creates the
``lineage`` schema and ``lineage_report`` table on start and appends each
signed report with an idempotent ``ON CONFLICT DO NOTHING`` insert keyed on the
report correlation id. All SQL is parameterised.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from .config import Settings
from .models import LineageReport

_LOGGER = logging.getLogger("lin.persistence")

try:  # pragma: no cover - import guard exercised only when SDK is absent
    from . import omega_sql as sql_driver

    _SQL_DRIVER_AVAILABLE = True
except Exception:  # pragma: no cover
    sql_driver = None  # type: ignore[assignment]
    _SQL_DRIVER_AVAILABLE = False

_CREATE_SCHEMA = "SELECT TOP (0) * FROM dbo.[lineage_lineage_report];"

_INSERT = "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;\nIF NOT EXISTS (SELECT 1 FROM dbo.lineage_lineage_report WITH (UPDLOCK, HOLDLOCK) WHERE [correlation_id] = @p1)\nINSERT INTO dbo.lineage_lineage_report (correlation_id, generated_at, asset_count, edge_count, orphan_count, proposal_count, report, lick_signature) VALUES (@p1, @p2, @p3, @p4, @p5, @p6, CAST(@p7 AS NVARCHAR(MAX)), CAST(@p8 AS NVARCHAR(MAX)))"


class ReportStore:
    """Async connection-pool backed store for signed lineage reports."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: Any = None

    @property
    def enabled(self) -> bool:
        return self._settings.persistence_enabled and _SQL_DRIVER_AVAILABLE

    async def start(self) -> None:
        if not self.enabled:
            if self._settings.persistence_enabled and not _SQL_DRIVER_AVAILABLE:
                _LOGGER.warning("omega_sql unavailable; persistence disabled")
            return
        try:  # pragma: no cover - requires a live database
            self._pool = await sql_driver.create_pool(
                dsn=self._settings.sql_connection_string,
                min_size=self._settings.sql_min_pool,
                max_size=self._settings.sql_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_CREATE_SCHEMA)
        except Exception as exc:  # pragma: no cover
            if self._pool is not None:
                await self._pool.close()
            _LOGGER.error("persistence start failed: %s", exc)
            self._pool = None
            raise

    async def stop(self) -> None:
        if self._pool is not None:
            try:  # pragma: no cover - requires a live database
                await self._pool.close()
            except Exception as exc:  # pragma: no cover
                _LOGGER.warning("persistence stop failed: %s", exc)
                raise
            self._pool = None

    async def save(self, report: LineageReport) -> bool:
        if self._pool is None:
            return False
        payload = report.model_dump(mode="json", by_alias=True)
        signature = payload.get("lickSignature")
        try:  # pragma: no cover - requires a live database
            async with self._pool.acquire() as conn:
                await conn.execute(
                    _INSERT,
                    report.correlation_id,
                    report.generated_at,
                    report.asset_count,
                    report.edge_count,
                    report.orphan_count,
                    len(report.proposals),
                    json.dumps(payload, default=str),
                    (
                        json.dumps(signature, default=str)
                        if signature is not None
                        else None
                    ),
                )
            return True
        except Exception as exc:  # pragma: no cover
            _LOGGER.error("persistence save failed: %s", exc)
            return False
            raise


_STORE: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    """Return the process-wide report store singleton."""

    global _STORE
    if _STORE is None:
        _STORE = ReportStore(settings)
    return _STORE
