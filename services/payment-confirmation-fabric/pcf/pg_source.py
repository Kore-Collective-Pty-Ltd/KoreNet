"""Read-only evidence collector — every query bounded, READ ONLY transaction.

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
        WHERE e.uetr::text = %(uetr)s ORDER BY e.created_at DESC LIMIT 20""",
    "breaks": """
        SELECT * FROM railsync.reconciliation_break
        WHERE (metadata_json::text ILIKE %(uetr_like)s)
        ORDER BY created_at DESC LIMIT 20""",
    "reversals": """
        SELECT * FROM railsync.reversal
        WHERE (canonical_payment_id::text = %(pid)s) OR (metadata_json::text ILIKE %(uetr_like)s)
        ORDER BY 1 DESC LIMIT 10""",
}


def collect(key: str) -> Tuple[Dict[str, Any], Dict[str, List[Dict[str, Any]]]]:
    dsn = next((os.environ[e] for e in _CONN_ENV if os.environ.get(e)), None)
    if not dsn:
        raise RuntimeError("no PG connection string in env — fail closed")
    conn = psycopg2.connect(dsn, options="-c default_transaction_read_only=on "
                                          "-c statement_timeout=15000")
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(PAYMENT_SQL, {"key": key})
        payment = dict(cur.fetchone() or {})
        uetr = str(payment.get("uetr") or (key if "-" in key else ""))
        ev: Dict[str, List[Dict[str, Any]]] = {}
        if uetr:
            ctx = {"uetr": uetr, "uetr_like": f"%{uetr}%",
                   "pid": str(payment.get("id") or "")}
            for kind, sql in EVIDENCE_SQL.items():
                try:
                    cur.execute(sql, ctx)
                    ev[kind] = [dict(r) for r in cur.fetchall()]
                except Exception:
                    conn.rollback()
                    ev[kind] = []   # missing table/perm → absent evidence, not error
        return payment, ev
    finally:
        conn.close()
