"""Optional SQL Server persistence for factory reports (audit trail).

Stores each authoritative FactoryReport for later reconciliation and audit.
Persistence is optional: when no connection string is configured the store is a
no-op. Writes are parameterized (no string interpolation). ASF reads delivery
data upstream — this store is purely an append-only audit sink of the reports
ASF itself produced.
"""

from __future__ import annotations

import json
from typing import Optional

from .config import Settings
from .models import FactoryReport

_CREATE_SCHEMA = "SELECT TOP (0) * FROM dbo.[asf_factory_report];"

_INSERT_REPORT = "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;\nIF NOT EXISTS (SELECT 1 FROM dbo.asf_factory_report WITH (UPDLOCK, HOLDLOCK) WHERE [correlation_id] = @p1)\nINSERT INTO dbo.asf_factory_report (correlation_id, generated_at, overall_delivery_health, pipeline_count, flaky_count, pr_risk_count, proposal_count, dora_overall_band, report, lick_signature) VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7, @p8, @p9, @p10)"


class ReportStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool = None

    @property
    def enabled(self) -> bool:
        return self._settings.persistence_enabled

    async def start(self) -> None:
        if not self.enabled or self._pool is not None:
            return
        try:
            from . import omega_sql as sql_driver

            self._pool = await sql_driver.create_pool(
                dsn=self._settings.sql_connection_string,
                min_size=self._settings.sql_min_pool,
                max_size=self._settings.sql_max_pool,
            )
            async with self._pool.acquire() as conn:
                await conn.execute(_CREATE_SCHEMA)

        except Exception:  # noqa: BLE001 - persistence must not crash startup
            if self._pool is not None:
                await self._pool.close()
            self._pool = None
            raise

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def save(self, report: FactoryReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        dora_band = report.dora.overall_band.value if report.dora else None
        async with self._pool.acquire() as conn:
            await conn.execute(
                _INSERT_REPORT,
                report.correlation_id,
                report.generated_at,
                report.overall_delivery_health,
                len(report.pipelines),
                len(report.flaky_tests),
                len(report.pr_risks),
                len(report.proposals),
                dora_band,
                json.dumps(payload, default=str),
                (
                    json.dumps(report.lick_signature, default=str)
                    if report.lick_signature
                    else None
                ),
            )


_store: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    global _store
    if _store is None:
        _store = ReportStore(settings)
    return _store
