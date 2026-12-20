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
import re
import threading
import time
from contextlib import closing
from dataclasses import fields
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from uuid import uuid4

from .ledger_live import (
    LEDGER_EVENT_FIELDS,
    AuthorityLevel,
    EvidenceType,
    LedgerEvent,
    LedgerEventType,
)

WRITER_ENV = "PCF_LEDGER_SQL_WRITER_CONNECTION_STRING"

_COLUMNS = (
    "LedgerEventId",
    "CorrelationId",
    "UETR",
    "InstructionId",
    "PaymentId",
    "SettlementId",
    "ExternalReference",
    "KoreId",
    "TenantId",
    "InstitutionId",
    "AccountId",
    "LedgerId",
    "LedgerType",
    "SourceSystem",
    "SourceNode",
    "SourceAgent",
    "SourceJurisdiction",
    "EventType",
    "DebitCreditIndicator",
    "Currency",
    "Asset",
    "Amount",
    "BalanceBefore",
    "BalanceAfter",
    "AvailableBalance",
    "BookedBalance",
    "ValueDate",
    "BookingDate",
    "TransactionTimestamp",
    "EventTimestamp",
    "ReceivedTimestamp",
    "SourceAuthorityLevel",
    "ClaimedAuthorityLevel",
    "AuthorityBasis",
    "Channel",
    "SourceId",
    "EvidenceType",
    "EvidenceReference",
    "ReconciliationState",
    "ConfirmationState",
    "SettlementState",
    "FinalityState",
    "ConfidenceScore",
    "RawPayloadReference",
    "PayloadHash",
    "Signature",
    "AuditId",
)

INSERT_SQL = (
    "INSERT INTO [ledger].[LedgerEvents] ("
    + ", ".join(f"[{c}]" for c in _COLUMNS)
    + ") VALUES ("
    + ", ".join("?" for _ in _COLUMNS)
    + ")"
)


def _connect_with_retry(connect):
    """Apply the fleet's bounded SQL login retry policy to a connection factory.

    korenet-sql-san-prod intermittently exceeds ODBC login timeouts from the
    AKS cluster.  source_factory.connect already retries ordinary read-only
    evidence connections; durable writer startup must not fail closed on a
    single transient login failure either.
    """
    attempts = int(os.environ.get("PCF_SQL_CONNECT_ATTEMPTS", "3"))
    last = None
    for attempt in range(max(1, attempts)):
        try:
            return connect()
        except Exception as exc:  # noqa: BLE001 - re-raised after retries
            last = exc
            if attempt + 1 < attempts:
                time.sleep(2**attempt)
    raise last


class MssqlLedgerWriter:
    def __init__(self, dsn: str, expected_database: str = "KoreNetProd"):
        from .mssql_source import _normalize_dsn

        # _normalize_dsn injects ApplicationIntent=ReadOnly; writers must not carry it.
        self._dsn = _normalize_dsn(dsn).replace(";ApplicationIntent=ReadOnly", "")
        self.expected_database = expected_database
        self._lock = threading.Lock()
        self._conn = None

    def assert_ready(self) -> None:
        """Verify writer connectivity, database identity and evidence schema.

        Startup must prove the durable evidence path rather than inferring it
        from the presence of a connection string.  This performs no write.
        """
        try:
            cursor = self._connection().cursor()
            identity = cursor.execute("SELECT DB_NAME()").fetchone()
            if not identity or identity[0] != self.expected_database:
                raise RuntimeError("Ledger writer database identity mismatch")
            cursor.execute(READ_SCHEMA_SQL)
        except Exception:
            self._conn = None
            raise

    def _connection(self):
        if self._conn is None:
            from .mssql_source import pyodbc_connect

            self._conn = _connect_with_retry(
                lambda: pyodbc_connect(
                    self._dsn, timeout_s=15, normalize=False, autocommit=True
                )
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
    database = os.environ.get("PCF_STATE_SQL_DATABASE", "KoreNetProd")
    return MssqlLedgerWriter(dsn, database) if dsn else None


_LOOKUP_KEYS = (
    "ledger_event_id",
    "correlation_id",
    "uetr",
    "instruction_id",
    "payment_id",
    "settlement_id",
    "external_reference",
)
READ_SCHEMA_SQL = (
    "SELECT TOP (0) "
    + ", ".join(f"[{column}]" for column in _COLUMNS)
    + " FROM [ledger].[LedgerEvents]"
)
READ_SQL = (
    "SELECT "
    + ", ".join(f"[{column}]" for column in _COLUMNS)
    + " FROM [ledger].[LedgerEvents] WHERE [TenantId]=? AND ("
    + "[LedgerEventId]=? OR [CorrelationId]=? OR [UETR]=? OR [InstructionId]=? "
    + "OR [PaymentId]=? OR [SettlementId]=? OR [ExternalReference]=?) "
    + "ORDER BY [ReceivedTimestamp],[LedgerEventId]"
)


class MssqlLedgerReader:
    def __init__(
        self,
        connect,
        tenant_id: str,
        report_error,
        expected_database: str = "KoreNetProd",
    ):
        if (
            not isinstance(tenant_id, str)
            or not tenant_id
            or len(tenant_id) > 128
            or not expected_database
        ):
            raise ValueError(
                "Ledger reader requires a tenant and expected SQL database"
            )
        self.connect = connect
        self.tenant_id = tenant_id
        self.report_error = report_error
        self.expected_database = expected_database

    def assert_ready(self) -> None:
        """Verify reader connectivity, database identity and schema without reading evidence."""
        with closing(self.connect()) as connection:
            cursor = connection.cursor()
            identity = cursor.execute("SELECT DB_NAME()").fetchone()
            if not identity or identity[0] != self.expected_database:
                raise RuntimeError("Ledger reader database identity mismatch")
            cursor.execute(READ_SCHEMA_SQL)

    def __call__(self, **keys):
        if any(key not in _LOOKUP_KEYS for key in keys):
            raise ValueError("Unsupported ledger evidence lookup key")
        if not any(keys.values()):
            return []
        if any(
            value is not None and (not isinstance(value, str) or not value)
            for value in keys.values()
        ):
            raise ValueError("Ledger evidence lookup values must be nonempty strings")
        try:
            with closing(self.connect()) as connection:
                cursor = connection.cursor()
                identity = cursor.execute("SELECT DB_NAME()").fetchone()
                if not identity or identity[0] != self.expected_database:
                    raise RuntimeError("Ledger reader database identity mismatch")
                rows = cursor.execute(
                    READ_SQL, self.tenant_id, *(keys.get(key) for key in _LOOKUP_KEYS)
                ).fetchall()
                events = []
                seen = set()
                mapping = dict(
                    zip(
                        LEDGER_EVENT_FIELDS,
                        (field.name for field in fields(LedgerEvent)),
                    )
                )
                for row in rows:
                    if len(row) != len(_COLUMNS):
                        raise RuntimeError("Persisted ledger evidence column mismatch")
                    values = dict(zip(_COLUMNS, row))
                    if (
                        values["TenantId"] != self.tenant_id
                        or values["LedgerEventId"] in seen
                    ):
                        raise RuntimeError(
                            "Persisted ledger evidence tenant or identity mismatch"
                        )
                    seen.add(values["LedgerEventId"])
                    restored = {}
                    for column, value in values.items():
                        if isinstance(value, float):
                            raise RuntimeError(
                                "Persisted ledger evidence contains an inexact float"
                            )
                        if isinstance(value, Decimal):
                            if not value.is_finite():
                                raise RuntimeError(
                                    "Persisted ledger evidence contains a nonfinite value"
                                )
                            value = str(value)
                        elif isinstance(value, (datetime, date)):
                            value = value.isoformat()
                        restored[mapping[column]] = value
                    for column in ("SourceAuthorityLevel", "ClaimedAuthorityLevel"):
                        if type(values[column]) is not int:
                            raise RuntimeError(
                                "Persisted ledger evidence authority is invalid"
                            )
                        AuthorityLevel(values[column])
                    for column in (
                        "LedgerEventId",
                        "AuditId",
                        "PayloadHash",
                        "EventTimestamp",
                        "ReceivedTimestamp",
                        "SourceSystem",
                        "EvidenceType",
                        "EventType",
                    ):
                        if (
                            not isinstance(restored[mapping[column]], str)
                            or not restored[mapping[column]]
                        ):
                            raise RuntimeError(
                                "Persisted ledger evidence required metadata is missing"
                            )
                    if not re.fullmatch(r"[a-fA-F0-9]{64}", values["PayloadHash"]):
                        raise RuntimeError(
                            "Persisted ledger evidence payload hash is malformed"
                        )
                    EvidenceType(values["EvidenceType"])
                    LedgerEventType(values["EventType"])
                    events.append(LedgerEvent(**restored))
                return events
        except Exception:
            self.report_error("PCF_LEDGER_EVIDENCE_READ_FAILED", str(uuid4()))
            raise RuntimeError(
                "Persisted ledger evidence could not be verified"
            ) from None


def reader_from_env(report_error):
    from . import source_factory
    from .mssql_source import resolve_dsn

    tenant = os.environ.get("PCF_STATE_TENANT_ID", "")
    if not resolve_dsn() or not tenant:
        return None
    database = os.environ.get("PCF_STATE_SQL_DATABASE", "KoreNetProd")
    return MssqlLedgerReader(
        lambda: source_factory.connect(timeout_s=15), tenant, report_error, database
    )
