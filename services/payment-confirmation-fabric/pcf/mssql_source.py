"""Read-only evidence collector — MSSQL/Azure SQL adapter (KN-107, WO-2026-1004).

MSSQL-only target per owner decision. This module is the drop-in replacement
for pg_source.py: same function signatures, same return shapes, same
fail-closed and absent-evidence semantics. PostgreSQL remains deployed
alongside until cutover evidence exists (parity-first gate) — provider
selection lives in source_factory.py (PCF_DB_PROVIDER=postgres|mssql).

Sources (same deployed estate tables as pg_source — see
config/omegafinal/payment-confirmation-fabric.v1.yaml evidenceSources):
  railsync.canonical_payment          instruction record (never proof alone)
  settlement.bank_ack                 bank-originated acks
  settlement.inward_confirmations     pacs.002/MT199/camt.054-style evidence
  settlement.bank_statements          + bank_statement_entries (MT940/camt.053)
  settlement.settlement_confirmation  clearing-system confirmations
  railsync.reconciliation_break       open breaks
  railsync.reversal                   post-success reversals/returns

Dialect notes:
  - pyodbc '?' positional params.
  - LIMIT n             -> SELECT TOP (n)
  - now() - interval    -> DATEADD(..., SYSUTCDATETIME())  (UTC)
  - ::text              -> CONVERT(nvarchar(...), col)
  - ILIKE               -> LOWER(col) LIKE lower-pattern (collation-safe)
  - RealDictCursor      -> cursor.description -> dict zip

Read-only posture: pyodbc has no session-level read-only flag like
'postgres default_transaction_read_only=on'. Enforcement is: SELECT-only
queries, ApplicationIntent=ReadOnly injected into the DSN, conn.timeout as
the statement-timeout equivalent — plus the DB login SHOULD be granted
db_datareader only (deployment concern, flagged in the work-order report).
rollback() calls are preserved for parity with pg_source error paths.
"""

from __future__ import annotations

import os
import threading
import time
import urllib.parse
from typing import Any, Callable, Dict, List, Optional, Tuple

from .ledger_store_mssql import READ_SCHEMA_SQL

_CONN_ENV = (
    "KORENET_SQL_CONNECTION_STRING",
    "AZURE_SQL_CONNECTION_STRING",
    "SQLSERVER_CONNECTION_STRING",
)

# ODBC driver override; ODBC Driver 18 is the current supported driver and
# defaults to Encrypt=Mandatory, matching Azure SQL requirements.
_DRIVER_ENV = "PCF_MSSQL_ODBC_DRIVER"
_DEFAULT_DRIVER = "ODBC Driver 18 for SQL Server"

# ADO.NET / JDBC-style connstring keys normalised to ODBC equivalents.
# pyodbc accepts ADO.NET-style Server=/Database=/User ID= on the wire anyway,
# but canonicalising keeps behaviour explicit and lets us inject the driver.
_ADO_MAP = {
    "server": "Server",
    "addr": "Server",
    "address": "Server",
    "data source": "Server",
    "host": "Server",
    "database": "Database",
    "initial catalog": "Database",
    "user id": "UID",
    "userid": "UID",
    "uid": "UID",
    "user": "UID",
    "username": "UID",
    "password": "PWD",
    "pwd": "PWD",
    "trusted_connection": "Trusted_Connection",
    "integrated security": "Trusted_Connection",
    "encrypt": "Encrypt",
    "trustservercertificate": "TrustServerCertificate",
    "trust server certificate": "TrustServerCertificate",
    "applicationintent": "ApplicationIntent",
    "application intent": "ApplicationIntent",
    "driver": "Driver",
    "authentication": "Authentication",
    "port": "Port",
}

# Optional programmatic hook: set_connection_resolver(fn) -> Optional[str].
# Used by deployments resolving the DSN from config/Key Vault rather than env.
_DSN_RESOLVER: Optional[Callable[[], Optional[str]]] = None


def set_connection_resolver(fn: Optional[Callable[[], Optional[str]]]) -> None:
    """Register a config hook returning an MSSQL connection string (or None).

    Resolution order in resolve_dsn(): env vars first (deployment/secret
    injection is primary), then this hook as the config fallback.
    """
    global _DSN_RESOLVER
    _DSN_RESOLVER = fn


def resolve_dsn() -> Optional[str]:
    """Raw (unnormalised) connection string or None — never raises."""
    raw = next((os.environ.get(e) for e in _CONN_ENV if os.environ.get(e)), None)
    if raw:
        return raw
    if _DSN_RESOLVER is not None:
        return _DSN_RESOLVER() or None
    return None


def _needs_braces(v: str) -> bool:
    return any(c in v for c in ";={}") or v != v.strip()


def _emit(k: str, v: str) -> str:
    if k.lower() == "driver" and not v.startswith("{"):
        v = "{" + v + "}"
    elif _needs_braces(v) and not v.startswith("{"):
        v = "{" + v.replace("}", "}}") + "}"
    return f"{k}={v}"


def _from_url(raw: str) -> str:
    u = urllib.parse.urlparse(raw)
    parts = {
        "Server": (u.hostname or "") + ("," + str(u.port) if u.port else ""),
        "Database": u.path.lstrip("/"),
    }
    if u.username:
        parts["UID"] = urllib.parse.unquote(u.username)
    if u.password:
        parts["PWD"] = urllib.parse.unquote(u.password)
    for k, v in urllib.parse.parse_qsl(u.query):
        canon = _ADO_MAP.get(k.lower(), k)
        parts[canon] = v
    return ";".join(_emit(k, v) for k, v in parts.items() if v)


def _normalize_dsn(raw: str) -> str:
    """Normalise an ADO.NET-style or URL connstring to an ODBC string.

    Accepts:
      - ODBC:   Driver={...};Server=...;Database=...;UID=...;PWD=...
      - ADO.NET: Server=tcp:h,1433;Database=d;User ID=u;Password=p;Encrypt=...
      - URL:    mssql[+pyodbc]://user:pass@host:port/db?driver=...&Encrypt=yes
    Injects Driver (PCF_MSSQL_ODBC_DRIVER override), Encrypt=Strict and
    ApplicationIntent=ReadOnly when absent. Fails closed on anything that
    does not look like a connection string.
    """
    raw = raw.strip()
    if not raw:
        raise ValueError("empty MSSQL connection string")
    low = raw.lower()
    if low.startswith(("mssql", "sqlserver")) and "://" in low:
        dsn = _from_url(raw)
    elif "=" in raw:
        parts: Dict[str, str] = {}
        for kv in raw.split(";"):
            if "=" not in kv:
                continue
            k, v = kv.split("=", 1)
            key = k.strip()
            canon = _ADO_MAP.get(key.lower())
            if canon is None and key:
                canon = key  # pass through unknown ODBC keys verbatim
            if canon:
                parts[canon] = v.strip()
        dsn = ";".join(_emit(k, v) for k, v in parts.items() if v)
    else:
        raise ValueError(
            "unrecognised MSSQL connection string format — expected ODBC or "
            "ADO.NET key=value pairs or a mssql:// URL (fail closed)"
        )
    low = dsn.lower()
    if "driver=" not in low:
        dsn = f"Driver={{{os.environ.get(_DRIVER_ENV, _DEFAULT_DRIVER)}}};" + dsn
        low = dsn.lower()
    if "encrypt=" not in low:
        dsn += ";Encrypt=Strict"
    if "applicationintent=" not in low and "application intent=" not in low:
        dsn += ";ApplicationIntent=ReadOnly"
    return dsn


_TOKEN_SCOPE = "https://database.windows.net/.default"
_ACCESS_TOKEN_ATTR = 1256  # SQL_COPT_SS_ACCESS_TOKEN
_TOKEN_REFRESH_MARGIN_S = 300
_TOKEN_LOCK = threading.Lock()
_TOKEN_CREDENTIAL = None
_TOKEN_ATTRS: Optional[dict] = None
_TOKEN_EXPIRES_ON = 0.0


def _needs_token(raw: str) -> bool:
    """A bare DSN (no Authentication=, no UID/User Id, no PWD/Password) is
    authenticated with a Workload-Identity token via attrs_before — the same
    mechanism db/azure-sql/apply_sql.py uses with an az-cli token."""
    low = raw.lower()
    return not any(
        k in low for k in ("authentication=", "uid=", "user id=", "pwd=", "password=")
    )


def _token_attrs() -> dict:
    """Fetch and cache a database token for the ODBC access-token attr.

    SQL logins only need the token while the connection is established.  The
    credential already caches within an instance, but creating a fresh
    DefaultAzureCredential for every probe discarded that cache and made each
    Kubernetes readiness probe dependent on a synchronous Entra round trip.
    Keep the packed token process-local until five minutes before expiry;
    transient identity-plane latency must not make an otherwise healthy SQL
    evidence store look unavailable.
    """
    global _TOKEN_ATTRS, _TOKEN_CREDENTIAL, _TOKEN_EXPIRES_ON

    import struct

    from azure.identity import DefaultAzureCredential

    with _TOKEN_LOCK:
        now = time.time()
        if (
            _TOKEN_ATTRS is not None
            and _TOKEN_EXPIRES_ON - now > _TOKEN_REFRESH_MARGIN_S
        ):
            return dict(_TOKEN_ATTRS)
        if _TOKEN_CREDENTIAL is None:
            _TOKEN_CREDENTIAL = DefaultAzureCredential()
        token = _TOKEN_CREDENTIAL.get_token(_TOKEN_SCOPE)
        raw = token.token.encode("utf-16-le")
        _TOKEN_ATTRS = {
            _ACCESS_TOKEN_ATTR: struct.pack(f"<I{len(raw)}s", len(raw), raw)
        }
        _TOKEN_EXPIRES_ON = float(token.expires_on)
        return dict(_TOKEN_ATTRS)


def pyodbc_connect(raw: str, timeout_s: int = 15, normalize: bool = True, **extra):
    """pyodbc connect with WI token injection for bare DSNs. Fail closed."""
    import pyodbc

    kwargs = {"timeout": int(timeout_s), **extra}
    if _needs_token(raw):
        try:
            kwargs["attrs_before"] = _token_attrs()
        except Exception as exc:
            raise RuntimeError(
                "bare DSN requires a Workload Identity / ambient token for "
                "database.windows.net and none was available (fail closed)"
            ) from exc
    return pyodbc.connect(_normalize_dsn(raw) if normalize else raw, **kwargs)


def connect(dsn: Optional[str] = None, timeout_s: int = 15):
    """Open a pyodbc connection. Fail closed: no DSN or no driver -> RuntimeError.

    timeout_s maps to both the login timeout and the per-query timeout
    (conn.timeout) — the MSSQL equivalent of pg_source's statement_timeout.
    """
    raw = dsn or resolve_dsn()
    if not raw:
        raise RuntimeError(
            "no MSSQL connection string in env "
            f"({', '.join(_CONN_ENV)}) or resolver hook — fail closed"
        )
    try:
        import pyodbc  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "pyodbc driver not installed — MSSQL provider requires pyodbc "
            "plus the OS-level msodbcsql18/unixodbc packages (fail closed)"
        ) from exc
    # Retry policy lives in source_factory.connect so provider callers do not
    # multiply attempts by nesting two retry loops.
    conn = pyodbc_connect(raw, timeout_s=timeout_s)
    conn.timeout = int(timeout_s)  # per-query timeout (statement_timeout parity)
    return conn


# inward_statement_entries projected onto the statement-entry shape the
# engines read (credit_debit / narrative / account_*_reference / account).
#
# Estate truth (verified 2026-12-03): settlement.bank_statements /
# bank_statement_entries are dead tables — every row is OWNER_UPLOAD or
# PG_MIGRATION, both excluded from bank evidence by split_statement_entries.
# The live bank-evidence path (bank-agent -> inward-confirmation-ingestor)
# writes settlement.inward_statements + inward_statement_entries with source
# 'bank.api'. PCF therefore reads the inward tables; without this it can
# never see bank statement evidence at all.
_ENTRY_COLUMNS = """e.statement_id AS id, e.statement_id AS statement_pk,
       CONVERT(nvarchar(32), e.statement_id) + ':' + CONVERT(nvarchar(16), e.line_number) AS entry_ref,
       CASE e.credit_debit COLLATE DATABASE_DEFAULT
                           WHEN 'CRDT' THEN 'C' WHEN 'CREDIT' THEN 'C'
                           WHEN 'DBIT' THEN 'D' WHEN 'DEBIT' THEN 'D' END AS credit_debit,
       e.amount, e.currency, e.value_date, e.entry_date,
       e.narrative, e.uetr,
       e.account_owner_reference AS end_to_end_id,
       e.account_servicer_reference,
       e.account_owner_reference,
       NULL AS counterparty, NULL AS counterparty_account,
       COALESCE(e.account COLLATE DATABASE_DEFAULT, s.account COLLATE DATABASE_DEFAULT) AS account,
       s.statement_reference,
       s.swift AS bank_bic,
       UPPER(REPLACE(s.source COLLATE DATABASE_DEFAULT, '.', '_')) AS source_channel,
       'BANK_API_JSON' AS source_format,
       TRY_CONVERT(datetime2, s.captured_at) AS created_at"""

_ENTRIES_FROM = """
FROM settlement.inward_statement_entries e
JOIN settlement.inward_statements s ON s.id = e.statement_id"""

# Statement origins that are never bank evidence: rows copied in by the
# PostgreSQL migration, and documents uploaded by the owner. Owner uploads
# may refute a claimed credit (owner_statements) but never confirm one.
MIGRATION_STATEMENT_CHANNELS = frozenset({"PG_MIGRATION"})
OWNER_STATEMENT_CHANNELS = frozenset({"OWNER_UPLOAD"})


def split_statement_entries(
    rows: List[Dict[str, Any]],
) -> Dict[str, List[Dict[str, Any]]]:
    """Route entries by origin; only bank-channel rows reach statement_entries."""
    out: Dict[str, List[Dict[str, Any]]] = {
        "statement_entries": [],
        "owner_statement_entries": [],
        "imported_statement_entries": [],
    }
    for row in rows:
        channel = str(row.get("source_channel") or "").upper()
        if not channel or channel in MIGRATION_STATEMENT_CHANNELS:
            out["imported_statement_entries"].append(row)
        elif channel in OWNER_STATEMENT_CHANNELS:
            out["owner_statement_entries"].append(row)
        else:
            out["statement_entries"].append(row)
    return out


PAYMENT_SQL = """
SELECT TOP 1 * FROM railsync.canonical_payment
WHERE CONVERT(nvarchar(64), uetr) = ? OR kore_id = ? OR CONVERT(nvarchar(64), id) = ?
"""

READINESS_SQL = (
    "SELECT TOP (0) id, uetr, kore_id, updated_at, finality_state FROM railsync.canonical_payment",
    "SELECT TOP (0) payment_id, created_at FROM settlement.bank_ack",
    "SELECT TOP (0) uetr, captured_at FROM settlement.inward_confirmations",
    "SELECT TOP (0) payment_id, created_at FROM settlement.settlement_confirmation",
    "SELECT TOP (0) statement_id, line_number, credit_debit, amount, currency, value_date, entry_date, narrative, uetr, account, account_owner_reference, account_servicer_reference FROM settlement.inward_statement_entries",
    "SELECT TOP (0) id, statement_reference, account, source, swift, bank_name, captured_at FROM settlement.inward_statements",
    "SELECT TOP (0) metadata_json, created_at FROM railsync.reconciliation_break",
    "SELECT TOP (0) original_payment_id, metadata_json FROM railsync.reversal",
    READ_SCHEMA_SQL,
)


READINESS_BATCH_SQL = ";\n".join(READINESS_SQL)


def check_read_schema(connection) -> None:
    """Validate every evidence table and column in one SQL round trip.

    The individual SELECT TOP (0) statements remain the schema contract in
    READINESS_SQL.  Sending them as one batch preserves object and column
    validation while avoiding eight extra network round trips on every
    Kubernetes readiness probe.
    """
    cursor = connection.cursor()
    try:
        cursor.execute(READINESS_BATCH_SQL)
        # SQL Server executes a multi-statement batch progressively as result
        # sets are consumed.  Drain every set so a missing object or column in
        # any statement raises here rather than leaving the tail unvalidated.
        while cursor.nextset():
            pass
    finally:
        cursor.close()


# Ordered ctx keys per evidence kind (pyodbc '?' positional binds).
EVIDENCE_SQL = {
    "bank_acks": """
        SELECT TOP 20 * FROM settlement.bank_ack
        WHERE CONVERT(nvarchar(64), payment_id) = ?
        ORDER BY created_at DESC""",
    "inward_confirmations": """
        SELECT TOP 20 * FROM settlement.inward_confirmations
        WHERE CONVERT(nvarchar(64), uetr) = ?
        ORDER BY captured_at DESC""",
    "settlement_confirmations": """
        SELECT TOP 20 * FROM settlement.settlement_confirmation
        WHERE CONVERT(nvarchar(64), payment_id) = ?
        ORDER BY created_at DESC""",
    "statement_entries": """
        SELECT TOP 50 """
    + _ENTRY_COLUMNS
    + _ENTRIES_FROM
    + """
        WHERE CONVERT(nvarchar(64), e.uetr COLLATE DATABASE_DEFAULT) = ?
           OR LOWER(e.narrative COLLATE DATABASE_DEFAULT) LIKE ?
           OR LOWER(e.account_servicer_reference COLLATE DATABASE_DEFAULT) LIKE ?
           OR LOWER(e.account_owner_reference COLLATE DATABASE_DEFAULT) LIKE ?
           OR (? <> '' AND COALESCE(e.account COLLATE DATABASE_DEFAULT, s.account COLLATE DATABASE_DEFAULT) = ?
               AND TRY_CONVERT(datetime2, s.captured_at) > DATEADD(day, -14, SYSUTCDATETIME()))
        ORDER BY TRY_CONVERT(datetime2, s.captured_at) DESC""",
    "owner_statements": """
        SELECT TOP 10 s.statement_pk AS id, s.statement_id,
               s.account_identifier AS account, s.currency, s.period_from,
               s.period_to, s.closing_balance, s.source_channel, s.source_sha256
        FROM settlement.bank_statements s
        WHERE s.source_channel = 'OWNER_UPLOAD'
          AND ? <> '' AND s.account_identifier = ?
          AND TRY_CONVERT(date, NULLIF(?, '')) IS NOT NULL
          AND s.period_to >= TRY_CONVERT(date, NULLIF(?, ''))
        ORDER BY s.period_to DESC""",
    "breaks": """
        SELECT TOP 20 * FROM railsync.reconciliation_break
        WHERE LOWER(CONVERT(nvarchar(max), metadata_json)) LIKE ?
        ORDER BY created_at DESC""",
    "reversals": """
        SELECT TOP 10 * FROM railsync.reversal
        WHERE CONVERT(nvarchar(64), original_payment_id) = ?
           OR LOWER(CONVERT(nvarchar(max), metadata_json)) LIKE ?
        ORDER BY 1 DESC""",
}

_EVIDENCE_PARAMS = {
    "bank_acks": ("uetr",),
    "inward_confirmations": ("uetr",),
    "settlement_confirmations": ("uetr",),
    "statement_entries": (
        "uetr",
        "uetr_like",
        "uetr_like",
        "uetr_like",
        "acct",
        "acct",
    ),
    "owner_statements": ("acct", "acct", "pdate", "pdate"),
    "breaks": ("uetr_like",),
    "reversals": ("pid", "uetr_like"),
}


OPEN_PAYMENTS_SQL = """
SELECT TOP (?) * FROM railsync.canonical_payment
WHERE updated_at > DATEADD(hour, -1 * ?, SYSUTCDATETIME())
   OR finality_state IS NULL
   OR finality_state NOT IN ('END_TO_END_RECONCILED', 'CLOSED')
ORDER BY updated_at DESC
"""

RECENT_ENTRIES_SQL = (
    """
SELECT TOP 5000 """
    + _ENTRY_COLUMNS
    + _ENTRIES_FROM
    + """
WHERE TRY_CONVERT(datetime2, s.captured_at) > DATEADD(day, -1 * ?, SYSUTCDATETIME())
ORDER BY TRY_CONVERT(datetime2, s.captured_at) DESC
"""
)


def _cols(cur) -> List[str]:
    return [c[0] for c in cur.description]


def _dicts(cur) -> List[Dict[str, Any]]:
    cols = _cols(cur)
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def _dict(cur) -> Dict[str, Any]:
    cols = _cols(cur)
    row = cur.fetchone()
    return dict(zip(cols, row)) if row is not None else {}


def open_payments(conn, window_h: int = 72, lim: int = 500) -> List[Dict[str, Any]]:
    cur = conn.cursor()
    cur.execute(OPEN_PAYMENTS_SQL, lim, window_h)
    return _dicts(cur)


def recent_statement_entries(conn, days: int = 14) -> List[Dict[str, Any]]:
    cur = conn.cursor()
    try:
        cur.execute(RECENT_ENTRIES_SQL, days)
        return split_statement_entries(_dicts(cur))["statement_entries"]
    except Exception:
        conn.rollback()
        return []


def collect(
    key: str, conn=None
) -> Tuple[Dict[str, Any], Dict[str, List[Dict[str, Any]]]]:
    """Collect payment + evidence rows. Pass an open read-only conn in loops.

    Identical contract to pg_source.collect: (payment_dict, evidence_dict)
    keyed by the same evidence kinds. Statement entries are split by origin:
    only bank-channel rows land in statement_entries; owner uploads and
    migration imports go to owner_/imported_statement_entries and can never
    prove a leg. Per-kind failure -> rollback + [] (absent evidence, never a
    refutation) and the kind is listed in evidence_unavailable; payment
    failure -> rollback + raise; owned conn closed in finally.
    """
    owns = conn is None
    if owns:
        conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(PAYMENT_SQL, key, key, key)
        payment = _dict(cur)
        uetr = str(payment.get("uetr") or (key if "-" in key else ""))
        ev: Dict[str, List[Dict[str, Any]]] = {}
        if uetr:
            ctx = {
                "uetr": uetr,
                "uetr_like": f"%{uetr}%".lower(),  # LOWER(col) LIKE parity
                "pid": str(payment.get("id") or ""),
                "acct": str(
                    payment.get("nostro_account_id")
                    or payment.get("receiving_account")
                    or ""
                ),
                "pdate": str(
                    payment.get("value_date_expected")
                    or payment.get("value_date")
                    or payment.get("created_at")
                    or ""
                )[:10],
            }
            unavailable: List[Dict[str, Any]] = []
            for kind, sql in EVIDENCE_SQL.items():
                params = tuple(ctx[k] for k in _EVIDENCE_PARAMS[kind])
                try:
                    cur.execute(sql, *params)
                    rows = _dicts(cur)
                except Exception:
                    conn.rollback()
                    rows = []
                    # Unreadable source: still absent evidence (never a
                    # refutation), but reported instead of silent.
                    unavailable.append(
                        {"kind": kind, "reason": "EVIDENCE_SOURCE_UNAVAILABLE"}
                    )
                if kind == "statement_entries":
                    ev.update(split_statement_entries(rows))
                else:
                    ev[kind] = rows
            ev["evidence_unavailable"] = unavailable
        return payment, ev
    except Exception:
        # Shared conn: a failed payment query leaves the txn aborted — roll
        # back so the next key's collect() isn't poisoned. Harmless otherwise.
        conn.rollback()
        raise
    finally:
        if owns:
            conn.close()
