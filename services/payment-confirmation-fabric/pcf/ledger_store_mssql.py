"""MSSQL persistence for Ledger Live evidence (``ledger.LedgerEvents``).

Writes evidence records only — never balances, postings or instructions.
Uses a dedicated writer login (``PCF_LEDGER_SQL_WRITER_CONNECTION_STRING``,
Key Vault-projected) granted INSERT on the ``ledger`` evidence tables only;
the read-only evidence DSN used by mssql_source is never reused for writes.
Idempotency is enforced by the database: a duplicate ``LedgerEventId``
(unique key violation 2627/2601) is reported as a duplicate, not an error.
"""

from __future__ import annotations

import os
import threading
from typing import Optional

from .ledger_live import LedgerEvent

WRITER_ENV = "PCF_LEDGER_SQL_WRITER_CONNECTION_STRING"

_COLUMNS = (
    "LedgerEventId", "CorrelationId", "UETR", "InstructionId", "PaymentId", "SettlementId",
    "ExternalReference", "KoreId", "TenantId", "InstitutionId", "AccountId", "LedgerId",
    "LedgerType", "SourceSystem", "SourceNode", "SourceAgent", "SourceJurisdiction", "EventType",
    "DebitCreditIndicator", "Currency", "Asset", "Amount", "BalanceBefore", "BalanceAfter",
    "AvailableBalance", "BookedBalance", "ValueDate", "BookingDate", "TransactionTimestamp",
    "EventTimestamp", "ReceivedTimestamp", "SourceAuthorityLevel", "ClaimedAuthorityLevel",
    "AuthorityBasis", "Channel", "SourceId", "EvidenceType", "EvidenceReference",
    "ReconciliationState", "ConfirmationState", "SettlementState", "FinalityState",
    "ConfidenceScore", "RawPayloadReference", "PayloadHash", "Signature", "AuditId",
)

INSERT_SQL = (
    "INSERT INTO [ledger].[LedgerEvents] ("
    + ", ".join(f"[{c}]" for c in _COLUMNS)
    + ") VALUES ("
    + ", ".join("?" for _ in _COLUMNS)
    + ")"
)


class MssqlLedgerWriter:
    def __init__(self, dsn: str):
        from .mssql_source import _normalize_dsn

        # _normalize_dsn injects ApplicationIntent=ReadOnly; writers must not carry it.
        self._dsn = _normalize_dsn(dsn).replace(";ApplicationIntent=ReadOnly", "")
        self._lock = threading.Lock()
        self._conn = None

    def _connection(self):
        if self._conn is None:
            from .mssql_source import pyodbc_connect

            self._conn = pyodbc_connect(
                self._dsn, timeout_s=15, normalize=False, autocommit=True
            )
            self._conn.timeout = 15
        return self._conn

    def __call__(self, event: LedgerEvent) -> bool:
        d = event.to_dict()
        row = [d.get(c) for c in _COLUMNS]
        with self._lock:
            try:
                self._connection().cursor().execute(INSERT_SQL, row)
                return True
            except Exception as exc:
                msg = str(exc)
                if "2627" in msg or "2601" in msg:
                    return False  # duplicate LedgerEventId — idempotent replay
                self._conn = None
                raise


def writer_from_env() -> Optional[MssqlLedgerWriter]:
    dsn = os.environ.get(WRITER_ENV)
    return MssqlLedgerWriter(dsn) if dsn else None
