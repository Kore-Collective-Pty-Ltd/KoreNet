"""Read-only SQL Server source; module and source labels retain compatibility.

This is the production data path for the reconciler. It reads the authoritative
KoreNet settlement tables directly (READ-ONLY) and applies an *honest* definition
of a bank confirmation: a payment is only CONFIRMED when it carries a genuine
external ``settlement_reference`` (distinct from the UETR itself) together with a
real ``bank_swift``. Synthetic rows whose ``settlement_reference`` merely echoes
the UETR — and which have no bank SWIFT — are treated as UNCONFIRMED, never as a
real confirmation. Nothing is ever written; nothing is fabricated.

Auth: SQL_CONNECTION_STRING / KORENET_SQL_CONNECTION_STRING must contain an ODBC
connection string for a SELECT-only database principal. ApplicationIntent=ReadOnly
is a routing hint, not authorization; SQL Server grants enforce the read boundary.
"""

from __future__ import annotations

import logging
import os
import re
import struct
import threading
import time
from typing import Any, Dict, List, Optional

from .config import Settings
from .events import emit_error
from .models import ConfirmationEvidence, PendingPayment

logger = logging.getLogger("pcr.pg_source")

# Recent-window and per-query row caps keep every scan bounded and fast.
_DEFAULT_PENDING_WINDOW_MINUTES = (
    2880  # 48h; overridden by Settings.pending_window_minutes
)
_HARD_ROW_CAP = 500

# A genuine bank confirmation: a real external settlement reference that is NOT
# just the UETR echoed back, AND a real bank SWIFT/BIC. This is the fail-closed
# gate that separates a true confirmation from a placeholder row.
_EVIDENCE_SQL = """
SELECT TOP (1) uetr, settlement_reference, bank_swift, settlement_status, status
FROM dbo.settlement_transactions
WHERE uetr = ?
  AND settlement_reference IS NOT NULL
    AND LTRIM(RTRIM(settlement_reference)) <> ''
  AND settlement_reference <> uetr
  AND bank_swift IS NOT NULL
    AND LTRIM(RTRIM(bank_swift)) <> ''
ORDER BY settled_at DESC
"""

# Dispatched payments that do NOT yet carry a genuine bank confirmation — the
# population the reconciler exists to surface. Bounded to a recent dispatch window
# and annotated with age (minutes) so the engine can distinguish PENDING (still
# within the ACK window) from UNCONFIRMED (likely dropped).
_PENDING_SQL = """
SELECT TOP (?) uetr, status, settlement_status, settlement_reference, bank_swift,
    amount, currency, beneficiary_bic, sender_bic, gl_posted,
    CONVERT(nvarchar(48), posted_at, 127) AS posted_at,
    CONVERT(nvarchar(48), created_at, 127) AS created_at,
    FLOOR(DATEDIFF_BIG(SECOND, created_at, SYSUTCDATETIME()) / 60.0) AS age_minutes
FROM dbo.settlement_transactions
WHERE uetr IS NOT NULL
  AND NOT (
        settlement_reference IS NOT NULL
        AND LTRIM(RTRIM(settlement_reference)) <> ''
    AND settlement_reference <> uetr
    AND bank_swift IS NOT NULL
        AND LTRIM(RTRIM(bank_swift)) <> ''
  )
    AND created_at > DATEADD(MINUTE, -?, SYSUTCDATETIME())
ORDER BY created_at DESC
"""

# Historical, bank-filtered union. ``public.settlement_transactions`` remains the
# primary source; ``payments_sa.transactions`` contributes payments absent there.
# Only records without an external settlement reference are eligible. UETRs are
# deduplicated before the bounded result is returned.
_HISTORICAL_UNCONFIRMED_SQL = """
WITH candidates AS (
        SELECT uetr, payment_id AS source_id, amount, currency,
                     upper(bank_swift) AS beneficiary_bic, created_at,
                     settlement_reference, 'pg.settlement_transactions' AS source, 1 AS priority
        FROM dbo.settlement_transactions
        WHERE uetr IS NOT NULL
            AND upper(bank_swift) IN (SELECT value FROM OPENJSON(?))
        UNION ALL
        SELECT uetr, kore_id AS source_id, amount, currency,
                     upper(creditor_swift_bic) AS beneficiary_bic, created_at,
                     settlement_reference, 'pg.payments_sa.transactions' AS source, 2 AS priority
        FROM payments_sa.transactions
        WHERE uetr IS NOT NULL
            AND upper(creditor_swift_bic) IN (SELECT value FROM OPENJSON(?))
), ranked AS (
        SELECT *, row_number() OVER (PARTITION BY uetr ORDER BY priority, created_at) AS rn
        FROM candidates
)
SELECT TOP (?) uetr, source_id, amount, currency, beneficiary_bic,
             CONVERT(nvarchar(48), created_at, 127) AS created_at, source,
             FLOOR(DATEDIFF_BIG(SECOND, created_at, SYSUTCDATETIME()) / 60.0) AS age_minutes
FROM ranked
WHERE rn = 1
    AND (settlement_reference IS NULL OR LTRIM(RTRIM(settlement_reference)) = '' OR settlement_reference = uetr)
ORDER BY created_at
"""


_SQL_TOKEN_SCOPE = "https://database.windows.net/.default"
_SQL_COPT_SS_ACCESS_TOKEN = 1256
_TOKEN_PROVIDER = None


class _SqlTokenProvider:
    """Cache Entra SQL access tokens in-process instead of re-authenticating per query."""

    def __init__(self) -> None:
        self._credential = None
        self._token_struct = b""
        self._expires_on = 0.0
        self._lock = threading.Lock()

    def token_struct(self) -> bytes:
        now = time.time()
        with self._lock:
            if self._token_struct and now < self._expires_on - 300:
                return self._token_struct
            if self._credential is None:
                from azure.identity import DefaultAzureCredential

                kwargs = (
                    {"exclude_environment_credential": True}
                    if os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
                    else {}
                )
                self._credential = DefaultAzureCredential(**kwargs)
            token = self._credential.get_token(_SQL_TOKEN_SCOPE)
            raw = token.token.encode("utf-16-le")
            self._token_struct = struct.pack(f"<I{len(raw)}s", len(raw), raw)
            self._expires_on = float(token.expires_on)
            return self._token_struct


def _token_provider() -> _SqlTokenProvider:
    global _TOKEN_PROVIDER
    if _TOKEN_PROVIDER is None:
        _TOKEN_PROVIDER = _SqlTokenProvider()
    return _TOKEN_PROVIDER


def _connection_parts(conn_string: str) -> Dict[str, str]:
    parts: Dict[str, str] = {}
    for item in conn_string.split(";"):
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        parts[key.strip().lower()] = value.strip()
    return parts


def _uses_entra_token(conn_string: str) -> bool:
    parts = _connection_parts(conn_string)
    auth = re.sub(r"[\s_-]+", "", parts.get("authentication", "").lower())
    trusted = parts.get("trusted_connection", "").strip().lower()
    if auth in {"activedirectorypassword", "sqlpassword"} or trusted in {"yes", "true", "1"}:
        return False
    return bool(auth) or not parts.get("uid")


def _without_driver_auth(conn_string: str) -> str:
    excluded = {"authentication", "uid", "user id", "pwd", "password"}
    return ";".join(
        item
        for item in conn_string.split(";")
        if item.strip()
        and item.split("=", 1)[0].strip().lower() not in excluded
    )


def _connect_pyodbc(conn_string: str, timeout_ms: int):
    """Open a pyodbc connection with bounded retries for transient AAD/SQL login timeouts."""
    import pyodbc

    timeout_s = max(1, (timeout_ms + 999) // 1000)
    transient_prefixes = ("HYT00", "HYT01", "08S01")
    attempts = 3
    entra_token = _uses_entra_token(conn_string)
    effective_conn_string = (
        _without_driver_auth(conn_string) if entra_token else conn_string
    )
    attrs_before = None
    if entra_token:
        try:
            attrs_before = {
                _SQL_COPT_SS_ACCESS_TOKEN: _token_provider().token_struct()
            }
        except Exception as exc:
            logger.warning(
                "Entra SQL token acquisition failed; trying driver-native authentication: %s",
                type(exc).__name__,
            )
            effective_conn_string = conn_string
    for attempt in range(attempts):
        try:
            connect_kwargs = {"autocommit": False, "timeout": timeout_s}
            if attrs_before is not None:
                connect_kwargs["attrs_before"] = attrs_before
            return pyodbc.connect(
                effective_conn_string,
                **connect_kwargs,
            )
        except pyodbc.OperationalError as exc:
            sqlstate = str(getattr(exc, "args", [""])[0] or "")
            if attempt == attempts - 1 or not sqlstate.startswith(transient_prefixes):
                raise
            time.sleep(0.2 * (attempt + 1))


def _pg_query_sync(
    conn_string: str, sql: str, params: Dict[str, Any], timeout_ms: int
) -> List[Dict[str, Any]]:
    """Execute only one of the static SELECT contracts; always rollback and close."""
    import json

    if sql == _PENDING_SQL:
        values = (params["limit"], params["window_minutes"])
    elif sql == _EVIDENCE_SQL:
        values = (params["uetr"],)
    elif sql == _HISTORICAL_UNCONFIRMED_SQL:
        bics = json.dumps(params["bank_bics"])
        values = (bics, bics, params["limit"])
    else:
        raise ValueError("Only registered read-only source queries are permitted")
    conn = _connect_pyodbc(_normalize_conn(conn_string), timeout_ms)
    try:
        conn.timeout = max(1, (timeout_ms + 999) // 1000)
        cur = conn.cursor()
        try:
            cur.execute(sql, values)
            columns = [column[0] for column in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]
        finally:
            cur.close()
    finally:
        try:
            conn.rollback()
        finally:
            conn.close()


def _normalize_conn(conn_string: str) -> str:
    """Require ODBC syntax; never reinterpret a PostgreSQL DSN as SQL Server."""
    cs = (conn_string or "").strip()
    if not cs or cs.lower().startswith(("postgres://", "postgresql://")):
        raise ValueError("A SQL Server ODBC connection string is required")
    aliases = {
        "data source": "server",
        "initial catalog": "database",
        "user id": "uid",
        "username": "uid",
        "password": "pwd",
    }
    options = {}
    pattern = re.compile(r"\s*([^;=]+?)\s*=\s*(\{(?:[^}]|}})*\}|[^;{}]*)(?:;|$)")
    position = 0
    while position < len(cs):
        match = pattern.match(cs, position)
        if match is None:
            raise ValueError("Malformed SQL Server connection string")
        key = aliases.get(match[1].lower(), match[1].lower())
        if key in options or key in {"host", "port", "dbname", "sslmode", "ssl mode"}:
            raise ValueError("Duplicate or PostgreSQL connection option")
        options[key] = match[2].strip()
        position = match.end()
    for key, allowed, default in (
        (
            "driver",
            {"odbc driver 18 for sql server"},
            "{ODBC Driver 18 for SQL Server}",
        ),
        ("encrypt", {"yes", "true", "mandatory", "strict"}, "yes"),
        ("trustservercertificate", {"no", "false"}, "no"),
        ("applicationintent", {"readonly"}, "ReadOnly"),
    ):
        value = options.get(key, default)
        if value.strip("{}").lower() not in allowed:
            raise ValueError("Unsafe SQL Server connection option")
        options[key] = {"true": "yes", "false": "no"}.get(
            value.strip("{}").lower(), value
        )
    if not options.get("server") or not options.get("database"):
        raise ValueError("Explicit SQL Server and database are required")
    return ";".join(f"{key}={value}" for key, value in options.items()) + ";"


class PgSources:
    """READ-ONLY settlement-table source implementing the ``Sources`` protocol."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._conn = settings.pg_connection_string

    @property
    def enabled(self) -> bool:
        return bool(self._conn)

    def _timeout_ms(self) -> int:
        return max(1000, int(self._settings.backend_timeout_s * 1000))

    def get_pending_payments(
        self,
        max_batch: int,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> List[PendingPayment]:
        if not self._conn:
            return []
        limit = min(max(0, max_batch), _HARD_ROW_CAP)
        if limit == 0:
            return []
        window = getattr(
            self._settings, "pending_window_minutes", _DEFAULT_PENDING_WINDOW_MINUTES
        )
        try:
            rows = _pg_query_sync(
                self._conn,
                _PENDING_SQL,
                {"window_minutes": int(window), "limit": limit},
                self._timeout_ms(),
            )
        except Exception as exc:
            emit_error(
                self._settings,
                code="PENDING_SQL_SOURCE_FAILED",
                message=f"SQL Server pending scan failed (fail-closed): {type(exc).__name__}",
                correlation_id=correlation_id or "source-unscoped",
                causation_id=causation_id,
                category="settlement",
            )
            return []
        out: List[PendingPayment] = []
        for r in rows:
            uetr = (r.get("uetr") or "").strip()
            if not uetr:
                continue
            out.append(
                PendingPayment(
                    uetr=uetr,
                    trn=None,
                    kore_id=None,
                    beneficiary_bic=r.get("beneficiary_bic"),
                    amount=(str(r["amount"]) if r.get("amount") is not None else None),
                    currency=r.get("currency"),
                    dispatched_at=(
                        r["created_at"].isoformat()
                        if r.get("created_at") is not None
                        and hasattr(r["created_at"], "isoformat")
                        else r.get("created_at")
                    ),
                    age_minutes=(
                        int(r["age_minutes"])
                        if r.get("age_minutes") is not None
                        else None
                    ),
                    source="pg.settlement_transactions",
                    sender_bic=(r.get("sender_bic") or None),
                    gl_posted=(
                        bool(r["gl_posted"]) if r.get("gl_posted") is not None else None
                    ),
                    posted_at=r.get("posted_at"),
                    settlement_reference=r.get("settlement_reference"),
                )
            )
        return out

    def get_historical_unconfirmed_payments(
        self,
        bank_bics: List[str],
        max_batch: int,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> List[PendingPayment]:
        if not self._conn:
            return []
        limit = min(max(0, max_batch), _HARD_ROW_CAP)
        normalized_bics = sorted(
            {bic.strip().upper() for bic in bank_bics if bic.strip()}
        )
        if limit == 0 or not normalized_bics:
            return []
        try:
            rows = _pg_query_sync(
                self._conn,
                _HISTORICAL_UNCONFIRMED_SQL,
                {"bank_bics": normalized_bics, "limit": limit},
                self._timeout_ms(),
            )
        except Exception as exc:
            emit_error(
                self._settings,
                code="HISTORICAL_SQL_SOURCE_FAILED",
                message=f"historical payment scan failed (fail-closed): {type(exc).__name__}",
                correlation_id=correlation_id or "source-unscoped",
                causation_id=causation_id,
                category="settlement",
            )
            return []
        return [
            PendingPayment(
                uetr=str(row["uetr"]),
                trn=str(row["source_id"]) if row.get("source_id") else None,
                beneficiary_bic=row.get("beneficiary_bic"),
                amount=str(row["amount"]) if row.get("amount") is not None else None,
                currency=row.get("currency"),
                dispatched_at=(
                    row["created_at"].isoformat()
                    if row.get("created_at") is not None
                    and hasattr(row["created_at"], "isoformat")
                    else row.get("created_at")
                ),
                age_minutes=(
                    int(row["age_minutes"])
                    if row.get("age_minutes") is not None
                    else None
                ),
                source=row.get("source") or "pg.historical",
            )
            for row in rows
            if row.get("uetr") and row.get("beneficiary_bic")
        ]

    def get_evidence(
        self,
        uetr: str,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> Optional[ConfirmationEvidence]:
        if not (self._conn and uetr):
            return None
        try:
            rows = _pg_query_sync(
                self._conn, _EVIDENCE_SQL, {"uetr": uetr}, self._timeout_ms()
            )
        except Exception as exc:
            emit_error(
                self._settings,
                code="EVIDENCE_SQL_SOURCE_FAILED",
                message=f"SQL Server evidence lookup failed (fail-closed): {type(exc).__name__}",
                correlation_id=correlation_id or "source-unscoped",
                causation_id=causation_id,
                category="settlement",
            )
            return None
        if not rows:
            return None
        row = rows[0]
        ref = (row.get("settlement_reference") or "").strip()
        bic = (row.get("bank_swift") or "").strip()
        if not ref or ref == uetr or not bic or str(row.get("uetr")) != uetr:
            return None
        from .truth_labels import canonical_evidence_class

        return ConfirmationEvidence(
            uetr=uetr,
            bank_reference=ref,
            source="pg.settlement_transactions",
            evidence_ref=(row.get("settlement_status") or row.get("status") or None),
            # settlement_reference + bank SWIFT = rail-level settlement record;
            # never destination_posting/beneficiary_credit (see truth_labels).
            evidence_class=canonical_evidence_class("pg.settlement_transactions"),
        )
