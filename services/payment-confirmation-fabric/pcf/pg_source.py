"""Read-only evidence collector — every query bounded, READ ONLY transaction.

DEPRECATED (WO-2026-1004, staged 2026-10-05): superseded by mssql_source.py
under the owner-directed MSSQL-only target (PD-1). source_factory selects
mssql by default; this module is preserved for transition parity review and
is not removed until the owner orders PostgreSQL retirement.

Sources (all deployed estate tables — see config/omegafinal/payment-confirmation-
fabric.v1.yaml evidenceSources):
  railsync.canonical_payment          instruction record (never proof alone)
  settlement.bank_ack                 bank-originated acks
  settlement.inward_confirmations     pacs.002/MT199/camt.054-style evidence
  settlement.inward_statements        + inward_statement_entries (MT940/camt.053)
  settlement.settlement_confirmation  clearing-system confirmations
  railsync.reconciliation_break       open breaks
  railsync.reversal                   post-success reversals/returns
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Tuple

import psycopg2
import psycopg2.extras

_CONN_ENV = ("KORENET_PG_CONNECTION_STRING", "POSTGRES_CONNECTION_STRING")

# ADO.NET-style connstrings (Host=;Database=;Username=;Password=;Ssl Mode=)
# must be normalised to libpq keyword format for psycopg2.
_ADO_MAP = {
    "host": "host",
    "server": "host",
    "port": "port",
    "database": "dbname",
    "username": "user",
    "user id": "user",
    "userid": "user",
    "password": "password",
    "pwd": "password",
    "ssl mode": "sslmode",
    "sslmode": "sslmode",
    "trust server certificate": "trust_server_certificate",
}


def _normalize_dsn(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        return raw
    parts = {}
    for kv in raw.split(";"):
        if "=" not in kv:
            continue
        k, v = kv.split("=", 1)
        k = _ADO_MAP.get(k.strip().lower())
        if k:
            parts[k] = v.strip()
    if "sslmode" in parts and parts["sslmode"].lower() == "require":
        parts["sslmode"] = "require"

    def _q(v: str) -> str:
        return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"

    return " ".join(f"{k}={_q(v)}" for k, v in parts.items() if v)


PAYMENT_SQL = """
SELECT * FROM railsync.canonical_payment
WHERE uetr::text = %(key)s OR kore_id = %(key)s OR id::text = %(key)s
LIMIT 1
"""

EVIDENCE_SQL = {
    "bank_acks": """
        SELECT * FROM settlement.bank_ack WHERE payment_id::text = %(uetr)s
        ORDER BY created_at DESC LIMIT 20""",
    "inward_confirmations": """
        SELECT * FROM settlement.inward_confirmations WHERE uetr::text = %(uetr)s
        ORDER BY captured_at DESC LIMIT 20""",
    "settlement_confirmations": """
        SELECT * FROM settlement.settlement_confirmation WHERE payment_id::text = %(uetr)s
        ORDER BY created_at DESC LIMIT 20""",
    "statement_entries": """
        SELECT e.* FROM settlement.inward_statement_entries e
        WHERE e.uetr::text = %(uetr)s
           OR e.narrative ILIKE %(uetr_like)s
           OR e.account_servicer_reference ILIKE %(uetr_like)s
           OR e.account_owner_reference ILIKE %(uetr_like)s
           OR (%(acct)s <> '' AND e.account = %(acct)s
               AND e.created_at > now() - interval '14 days')
        ORDER BY e.created_at DESC LIMIT 50""",
    "breaks": """
        SELECT * FROM railsync.reconciliation_break
        WHERE (metadata_json::text ILIKE %(uetr_like)s)
        ORDER BY created_at DESC LIMIT 20""",
    "reversals": """
        SELECT * FROM railsync.reversal
        WHERE (canonical_payment_id::text = %(pid)s) OR (metadata_json::text ILIKE %(uetr_like)s)
        ORDER BY 1 DESC LIMIT 10""",
}


OPEN_PAYMENTS_SQL = """
SELECT * FROM railsync.canonical_payment
WHERE updated_at > now() - (%(window_h)s * interval '1 hour')
   OR finality_state NOT IN ('END_TO_END_RECONCILED', 'CLOSED')
ORDER BY updated_at DESC
LIMIT %(lim)s
"""

RECENT_ENTRIES_SQL = """
SELECT e.* FROM settlement.inward_statement_entries e
WHERE e.created_at > now() - (%(days)s * interval '1 day')
ORDER BY e.created_at DESC LIMIT 5000
"""


def open_payments(conn, window_h: int = 72, lim: int = 500) -> List[Dict[str, Any]]:
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute(OPEN_PAYMENTS_SQL, {"window_h": window_h, "lim": lim})
    return [dict(r) for r in cur.fetchall()]


def recent_statement_entries(conn, days: int = 14) -> List[Dict[str, Any]]:
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        cur.execute(RECENT_ENTRIES_SQL, {"days": days})
        return [dict(r) for r in cur.fetchall()]
    except Exception:
        conn.rollback()
        return []


def collect(
    key: str, conn=None
) -> Tuple[Dict[str, Any], Dict[str, List[Dict[str, Any]]]]:
    """Collect payment + evidence rows. Pass an open read-only conn in loops."""
    owns = conn is None
    if owns:
        dsn = next((os.environ[e] for e in _CONN_ENV if os.environ.get(e)), None)
        if not dsn:
            raise RuntimeError("no PG connection string in env — fail closed")
        conn = psycopg2.connect(
            _normalize_dsn(dsn),
            options="-c default_transaction_read_only=on " "-c statement_timeout=15000",
        )
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(PAYMENT_SQL, {"key": key})
        payment = dict(cur.fetchone() or {})
        uetr = str(payment.get("uetr") or (key if "-" in key else ""))
        ev: Dict[str, List[Dict[str, Any]]] = {}
        if uetr:
            ctx = {
                "uetr": uetr,
                "uetr_like": f"%{uetr}%",
                "pid": str(payment.get("id") or ""),
                "acct": str(
                    payment.get("nostro_account_id")
                    or payment.get("receiving_account")
                    or ""
                ),
            }
            for kind, sql in EVIDENCE_SQL.items():
                try:
                    cur.execute(sql, ctx)
                    ev[kind] = [dict(r) for r in cur.fetchall()]
                except Exception:
                    conn.rollback()
                    ev[kind] = []  # missing table/perm → absent evidence, not error
        return payment, ev
    except Exception:
        # Shared conn: a failed payment query leaves the txn aborted — roll back
        # so the next key's collect() isn't poisoned. Harmless on a healthy conn.
        conn.rollback()
        raise
    finally:
        if owns:
            conn.close()
