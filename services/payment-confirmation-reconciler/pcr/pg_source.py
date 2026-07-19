"""Read-only PostgreSQL source for pending payments and bank-confirmation evidence.

This is the production data path for the reconciler. It reads the authoritative
KoreNet settlement tables directly (READ-ONLY) and applies an *honest* definition
of a bank confirmation: a payment is only CONFIRMED when it carries a genuine
external ``settlement_reference`` (distinct from the UETR itself) together with a
real ``bank_swift``. Synthetic rows whose ``settlement_reference`` merely echoes
the UETR — and which have no bank SWIFT — are treated as UNCONFIRMED, never as a
real confirmation. Nothing is ever written; nothing is fabricated.

Auth: the connection string is sourced from Key Vault (``POSTGRES_CONNECTION_STRING``
/ ``KORENET_PG_CONNECTION_STRING``) — never hardcoded. Every statement runs inside a
``READ ONLY`` transaction with a statement timeout (defence in depth against a
mis-supplied writable string).
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .config import Settings
from .models import ConfirmationEvidence, PendingPayment

logger = logging.getLogger("pcr.pg_source")

# Recent-window and per-query row caps keep every scan bounded and fast.
_PENDING_WINDOW_DAYS = 180
_HARD_ROW_CAP = 500

# A genuine bank confirmation: a real external settlement reference that is NOT
# just the UETR echoed back, AND a real bank SWIFT/BIC. This is the fail-closed
# gate that separates a true confirmation from a placeholder row.
_EVIDENCE_SQL = """
SELECT uetr, settlement_reference, bank_swift, settlement_status, status
FROM settlement_transactions
WHERE uetr = %(uetr)s
  AND settlement_reference IS NOT NULL
  AND settlement_reference <> uetr
  AND bank_swift IS NOT NULL
ORDER BY settled_at DESC NULLS LAST
LIMIT 1
"""

# Dispatched payments that do NOT yet carry a genuine bank confirmation — the
# population the reconciler exists to surface.
_PENDING_SQL = """
SELECT uetr, status, settlement_status, settlement_reference, bank_swift,
       amount, currency, bank_swift AS beneficiary_bic, created_at
FROM settlement_transactions
WHERE uetr IS NOT NULL
  AND NOT (
        settlement_reference IS NOT NULL
    AND settlement_reference <> uetr
    AND bank_swift IS NOT NULL
  )
  AND created_at > now() - (%(window_days)s * interval '1 day')
ORDER BY created_at DESC
LIMIT %(limit)s
"""


def _pg_query_sync(
    conn_string: str, sql: str, params: Dict[str, Any], timeout_ms: int
) -> List[Dict[str, Any]]:
    """Run one bounded, READ-ONLY query and return rows as dicts.

    Isolated at module scope so tests can monkeypatch it without a live database.
    """
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(
        conn_string,
        connect_timeout=max(1, timeout_ms // 1000),
        autocommit=False,
    ) as conn:
        conn.read_only = True
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(f"SET LOCAL statement_timeout = {int(timeout_ms)}")
            cur.execute(sql, params)
            rows = cur.fetchall()
        conn.rollback()
        return [dict(r) for r in rows]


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

    def get_pending_payments(self, max_batch: int) -> List[PendingPayment]:
        if not self._conn:
            return []
        limit = min(max(0, max_batch), _HARD_ROW_CAP)
        if limit == 0:
            return []
        try:
            rows = _pg_query_sync(
                self._conn,
                _PENDING_SQL,
                {"window_days": _PENDING_WINDOW_DAYS, "limit": limit},
                self._timeout_ms(),
            )
        except Exception as exc:
            logger.error(
                '{"severity":"HIGH","topic":"korenet-settlement-errors",'
                '"source":"pcr.pg_source.get_pending_payments",'
                '"message":"postgres pending scan failed (fail-closed): %s"}',
                exc,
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
                        else None
                    ),
                    age_minutes=None,
                    source="pg.settlement_transactions",
                )
            )
        return out

    def get_evidence(self, uetr: str) -> Optional[ConfirmationEvidence]:
        if not (self._conn and uetr):
            return None
        try:
            rows = _pg_query_sync(
                self._conn, _EVIDENCE_SQL, {"uetr": uetr}, self._timeout_ms()
            )
        except Exception as exc:
            logger.error(
                '{"severity":"HIGH","topic":"korenet-settlement-errors",'
                '"source":"pcr.pg_source.get_evidence",'
                '"message":"postgres evidence lookup failed (fail-closed): %s"}',
                exc,
            )
            return None
        if not rows:
            return None
        row = rows[0]
        ref = (row.get("settlement_reference") or "").strip()
        if not ref:
            return None
        return ConfirmationEvidence(
            uetr=uetr,
            bank_reference=ref,
            source="pg.settlement_transactions",
            evidence_ref=(row.get("settlement_status") or row.get("status") or None),
        )
