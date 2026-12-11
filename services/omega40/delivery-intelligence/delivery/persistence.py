"""Optional append-only SQL Server audit sink for delivery reports.

Enabled only when KORENET_SQL_CONNECTION_STRING is set. The service never
mutates or deletes rows: writes are INSERT-if-absent on correlation_id.
"""

from __future__ import annotations

import json
import logging
import sys
from typing import Any, Optional

from .config import Settings
from .models import DeliveryReport

logger = logging.getLogger("omega40-delivery-intelligence.persistence")
if not logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)

_CREATE_SCHEMA = "SELECT TOP (0) * FROM dbo.[delivery_shipment_report];"

_INSERT = "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;\nIF NOT EXISTS (SELECT 1 FROM dbo.delivery_shipment_report WITH (UPDLOCK, HOLDLOCK) WHERE [correlation_id] = @p1)\nINSERT INTO dbo.delivery_shipment_report (correlation_id, generated_at, shipment_count, delivered_count, in_transit_count, failed_count, on_time_rate, overdue_count, all_healthy, degraded_count, failing_count, breach_count, proposal_count, report, lick_signature) VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7, @p8, @p9, @p10, @p11, @p12, @p13, @p14, @p15)"


class ReportStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pool: Any = None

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
                await conn.execute(_CREATE_SCHEMA)
            logger.info(json.dumps({"eventType": "delivery.pg.connected"}))
        except Exception as exc:  # noqa: BLE001 - persistence is optional
            if self._pool is not None:
                await self._pool.close()
            self._pool = None
            logger.info(
                json.dumps({"eventType": "delivery.pg.unavailable", "reason": str(exc)})
            )
            raise

    async def ping(self) -> bool:
        """Readiness probe: a real SELECT 1 round-trip through the pool.

        Returns True when persistence is disabled (nothing to depend on) or
        the round-trip succeeds; False when the pool is absent or the query
        fails. Never raises — the probe's job is to report, not to crash.
        """
        if not self.enabled:
            return True
        if self._pool is None:
            return False
        try:
            async with self._pool.acquire() as conn:
                await conn.execute("SELECT 1")
            return True
        except Exception as exc:  # noqa: BLE001 - probe must not raise
            logger.info(
                json.dumps({"eventType": "delivery.pg.ping_failed", "reason": str(exc)})
            )
            return False

    async def stop(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def ping(self) -> bool:
        """Readiness probe: True when the audit sink is reachable.

        Persistence is optional — a disabled store is "ready"; an enabled
        store whose pool is gone or unreachable is not.
        """
        if not self.enabled:
            return True
        if self._pool is None:
            return False
        try:
            async with self._pool.acquire() as conn:
                await conn.execute("SELECT 1")
            return True
        except Exception:  # noqa: BLE001 - probe reports, never raises
            return False

    async def save(self, report: DeliveryReport) -> None:
        if self._pool is None:
            return
        payload = report.model_dump(mode="json", by_alias=True)
        try:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    _INSERT,
                    report.correlation_id,
                    report.generated_at,
                    report.shipment_count,
                    report.delivered_count,
                    report.in_transit_count,
                    report.failed_count,
                    (
                        str(report.on_time_rate)
                        if report.on_time_rate is not None
                        else None
                    ),
                    report.overdue_count,
                    report.all_healthy,
                    report.degraded_count,
                    report.failing_count,
                    report.breach_count,
                    len(report.proposals),
                    json.dumps(payload),
                    (
                        json.dumps(report.lick_signature)
                        if report.lick_signature
                        else None
                    ),
                )
        except Exception as exc:  # noqa: BLE001 - never crash on audit write
            logger.info(
                json.dumps(
                    {
                        "eventType": "delivery.pg.write_failed",
                        "correlationId": report.correlation_id,
                        "reason": str(exc),
                    }
                )
            )
            raise


_store: Optional[ReportStore] = None


def get_store(settings: Settings) -> ReportStore:
    global _store
    if _store is None:
        _store = ReportStore(settings)
    return _store
