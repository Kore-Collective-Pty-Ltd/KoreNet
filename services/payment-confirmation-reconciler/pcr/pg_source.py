"""Read-only PostgreSQL source for pending payments and bank-confirmation evidence.

This is the production data path for the reconciler. It reads the authoritative
KoreNet settlement tables directly (READ-ONLY).

The reference it can offer is ``settlement_reference``, which we write ourselves, so
evidence from here is returned with ``bank_sourced=False`` and classifies as
SELF_ASSERTED, never CONFIRMED. Rejecting only the degenerate case where
``settlement_reference`` echoes the UETR is not enough: any reference we minted looks
just as well-formed, and measured against the estate this tier would otherwise report
774 payments as bank-confirmed when banks have confirmed one. Real confirmations come
from ``EVIDENCE_SOURCE_URL`` (the Inward Confirmation Ingestor). Nothing is ever
written; nothing is fabricated.

Auth: the connection string is sourced from Key Vault (``POSTGRES_CONNECTION_STRING``
/ ``KORENET_PG_CONNECTION_STRING``) — never hardcoded. Every statement runs inside a
``READ ONLY`` transaction with a statement timeout (defence in depth against a
mis-supplied writable string).
"""

from __future__ import annotations

import logging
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
# population the reconciler exists to surface. Bounded to a recent dispatch window
# and annotated with age (minutes) so the engine can distinguish PENDING (still
# within the ACK window) from UNCONFIRMED (likely dropped).
_PENDING_SQL = """
SELECT st.uetr, st.status, st.settlement_status, st.settlement_reference,
       st.bank_swift, st.amount, st.currency,
       st.bank_swift AS beneficiary_bic, snd.sender_bic, st.created_at,
       floor(EXTRACT(EPOCH FROM (now() - st.created_at)) / 60)::bigint AS age_minutes
FROM settlement_transactions st
LEFT JOIN LATERAL (
    SELECT max(upper(btrim(n.swift_code))) AS sender_bic
    FROM public.nostro_accounts n
    WHERE n.account_number = st.account_number
      AND n.swift_code IS NOT NULL
      AND btrim(n.swift_code) <> ''
    HAVING count(DISTINCT upper(btrim(n.swift_code))) = 1
) snd ON true
WHERE st.uetr IS NOT NULL
  AND NOT (
        st.settlement_reference IS NOT NULL
    AND st.settlement_reference <> st.uetr
    AND st.bank_swift IS NOT NULL
  )
  AND st.created_at > now() - (%(window_minutes)s * interval '1 minute')
ORDER BY st.created_at DESC
LIMIT %(limit)s
"""

# Historical, bank-filtered union. ``public.settlement_transactions`` remains the
# primary source; ``payments_sa.transactions`` contributes payments absent there.
# Only records without an external settlement reference are eligible. UETRs are
# deduplicated before the bounded result is returned.
_HISTORICAL_UNCONFIRMED_SQL = """
WITH candidates AS (
        SELECT st.uetr, st.payment_id AS source_id, st.amount, st.currency,
                     upper(st.bank_swift) AS beneficiary_bic, snd.sender_bic, st.created_at,
                     st.settlement_reference, 'pg.settlement_transactions' AS source, 1 AS priority
        FROM public.settlement_transactions st
        LEFT JOIN LATERAL (
            SELECT max(upper(btrim(n.swift_code))) AS sender_bic
            FROM public.nostro_accounts n
            WHERE n.account_number = st.account_number
              AND n.swift_code IS NOT NULL
              AND btrim(n.swift_code) <> ''
            HAVING count(DISTINCT upper(btrim(n.swift_code))) = 1
        ) snd ON true
        WHERE st.uetr IS NOT NULL
            AND upper(st.bank_swift) = ANY(%(bank_bics)s)
        UNION ALL
        SELECT t.uetr, t.kore_id AS source_id, t.amount, t.currency,
                     upper(t.creditor_swift_bic) AS beneficiary_bic, snd.sender_bic, t.created_at,
                     t.settlement_reference, 'pg.payments_sa.transactions' AS source, 2 AS priority
        FROM payments_sa.transactions t
        LEFT JOIN LATERAL (
            SELECT max(upper(btrim(n.swift_code))) AS sender_bic
            FROM public.nostro_accounts n
            WHERE n.account_number = t.debtor_account_number
              AND n.swift_code IS NOT NULL
              AND btrim(n.swift_code) <> ''
            HAVING count(DISTINCT upper(btrim(n.swift_code))) = 1
        ) snd ON true
        WHERE t.uetr IS NOT NULL
            AND upper(t.creditor_swift_bic) = ANY(%(bank_bics)s)
), ranked AS (
        SELECT *, row_number() OVER (PARTITION BY uetr ORDER BY priority, created_at) AS rn
        FROM candidates
)
SELECT uetr, source_id, amount, currency, beneficiary_bic, sender_bic, created_at, source,
             floor(EXTRACT(EPOCH FROM (now() - created_at)) / 60)::bigint AS age_minutes
FROM ranked
WHERE rn = 1
    AND (settlement_reference IS NULL OR btrim(settlement_reference) = '' OR settlement_reference = uetr)
ORDER BY created_at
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

    connect_timeout = max(1, timeout_ms // 1000)
    kwargs = _normalize_conn(conn_string)
    kwargs["connect_timeout"] = connect_timeout
    with psycopg.connect(autocommit=False, **kwargs) as conn:
        conn.read_only = True
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(f"SET LOCAL statement_timeout = {int(timeout_ms)}")
            cur.execute(sql, params)
            rows = cur.fetchall()
        conn.rollback()
        return [dict(r) for r in rows]


# .NET/Npgsql key -> psycopg (libpq) keyword.
_DOTNET_KEYMAP = {
    "host": "host",
    "server": "host",
    "port": "port",
    "database": "dbname",
    "username": "user",
    "user id": "user",
    "userid": "user",
    "uid": "user",
    "password": "password",
    "pwd": "password",
}


def _normalize_conn(conn_string: str) -> Dict[str, Any]:
    """Return psycopg connect() kwargs for either a libpq URI/keyword string or a
    .NET/Npgsql ``Host=...;Database=...;`` string.

    A URI (``postgresql://``) or libpq keyword string is passed through as
    ``conninfo``. A .NET-style string (which psycopg rejects with
    ``invalid connection option "Host"``) is parsed into explicit kwargs and its
    ``Ssl Mode`` mapped to libpq ``sslmode``.
    """
    cs = (conn_string or "").strip()
    if "://" in cs or ("=" not in cs.split(";", 1)[0]):
        return {"conninfo": cs}
    # Heuristic: .NET style if it contains a "Host=" / "Server=" / "Database=" token.
    lowered = cs.lower()
    if not any(k in lowered for k in ("host=", "server=", "database=")):
        return {"conninfo": cs}
    out: Dict[str, Any] = {}
    sslmode: Optional[str] = None
    for part in cs.split(";"):
        if "=" not in part:
            continue
        raw_key, _, raw_val = part.partition("=")
        key = raw_key.strip().lower()
        val = raw_val.strip()
        if not val:
            continue
        if key in _DOTNET_KEYMAP:
            out[_DOTNET_KEYMAP[key]] = val
        elif key in ("ssl mode", "sslmode"):
            sslmode = {
                "require": "require",
                "prefer": "prefer",
                "disable": "disable",
                "allow": "allow",
                "verifyca": "verify-ca",
                "verify-ca": "verify-ca",
                "verifyfull": "verify-full",
                "verify-full": "verify-full",
            }.get(val.lower().replace(" ", ""), "require")
    # Azure Database for PostgreSQL requires TLS; default to require when unset.
    out["sslmode"] = sslmode or "require"
    return {"conninfo": psycopg_make_conninfo(out)}


def psycopg_make_conninfo(kwargs: Dict[str, Any]) -> str:
    """Build a libpq keyword/value conninfo string from kwargs (quote-safe)."""
    parts: List[str] = []
    for k, v in kwargs.items():
        s = str(v).replace("\\", "\\\\").replace("'", "\\'")
        parts.append(f"{k}='{s}'" if (" " in s or "'" in s) else f"{k}={s}")
    return " ".join(parts)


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
                code="PENDING_POSTGRES_SOURCE_FAILED",
                message=f"postgres pending scan failed (fail-closed): {exc}",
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
                    sender_bic=r.get("sender_bic"),
                    amount=(str(r["amount"]) if r.get("amount") is not None else None),
                    currency=r.get("currency"),
                    dispatched_at=(
                        r["created_at"].isoformat()
                        if r.get("created_at") is not None
                        and hasattr(r["created_at"], "isoformat")
                        else None
                    ),
                    age_minutes=(
                        int(r["age_minutes"])
                        if r.get("age_minutes") is not None
                        else None
                    ),
                    source="pg.settlement_transactions",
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
                code="HISTORICAL_POSTGRES_SOURCE_FAILED",
                message=f"historical payment scan failed (fail-closed): {exc}",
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
                sender_bic=row.get("sender_bic"),
                amount=str(row["amount"]) if row.get("amount") is not None else None,
                currency=row.get("currency"),
                dispatched_at=(
                    row["created_at"].isoformat()
                    if row.get("created_at") is not None
                    and hasattr(row["created_at"], "isoformat")
                    else None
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
                code="EVIDENCE_POSTGRES_SOURCE_FAILED",
                message=f"postgres evidence lookup failed (fail-closed): {exc}",
                correlation_id=correlation_id or "source-unscoped",
                causation_id=causation_id,
                category="settlement",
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
            bank_sourced=False,
        )
