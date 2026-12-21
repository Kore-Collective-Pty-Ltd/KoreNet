"""Optional append-only SQL Server audit sink for signed KYC reports.

When ``KORENET_SQL_CONNECTION_STRING`` is set, each signed report is persisted to
``kyc.kyc_report`` (append-only; no UPDATE/DELETE). When unset, the store is a
no-op so the service runs statelessly. Stores only opaque customer references,
counts, and signal labels — no PII.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from .config import Settings
from .models import KycReport

_LOG = logging.getLogger("omega30.kyc.persistence")

_SCHEMA_DDL = "SELECT TOP (0) * FROM dbo.[kyc_kyc_report];"

_INSERT = "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;\nIF NOT EXISTS (SELECT 1 FROM dbo.kyc_kyc_report WITH (UPDLOCK, HOLDLOCK) WHERE [correlation_id] = @p1)\nINSERT INTO dbo.kyc_kyc_report (correlation_id, generated_at, case_count, clear, review_due_count, review_overdue_count, doc_expiring_count, doc_expired_count, edd_required_count, worst_severity, proposal_count, report, lick_signature) VALUES (@p1, @p2, @p3, @p4, @p5, @p6, @p7, @p8, @p9, @p10, @p11, CAST(@p12 AS NVARCHAR(MAX)), CAST(@p13 AS NVARCHAR(MAX)))"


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
            _LOG.info(json.dumps({"korenet_event": {"eventType": "kyc.pg.ready"}}))
        except Exception as exc:
            if self._pool is not None:
                await self._pool.close()
            _LOG.warning(
                json.dumps(
                    {
                        "korenet_event": {
                            "eventType": "kyc.pg.unavailable",
                            "reason": str(exc),
                        }
                    }
                )
            )
            self._pool = None
            raise

    async def persist(self, report: KycReport) -> bool:
        if self._pool is None:
            return False
        try:
            sig = report.lick_signature
            async with self._pool.acquire() as conn:
                await conn.execute(
                    _INSERT,
                    report.correlation_id,
                    report.generated_at,
                    report.case_count,
                    report.clear,
                    report.review_due_count,
                    report.review_overdue_count,
                    report.doc_expiring_count,
                    report.doc_expired_count,
                    report.edd_required_count,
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
                            "eventType": "kyc.pg.persist_failed",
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
