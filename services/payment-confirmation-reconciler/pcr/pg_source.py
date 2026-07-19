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
SELECT uetr, status, settlement_status, settlement_reference, bank_swift,
       amount, currency, bank_swift AS beneficiary_bic, created_at,
       floor(EXTRACT(EPOCH FROM (now() - created_at)) / 60)::bigint AS age_minutes
FROM settlement_transactions
WHERE uetr IS NOT NULL
  AND NOT (
        settlement_reference IS NOT NULL
    AND settlement_reference <> uetr
    AND bank_swift IS NOT NULL
  )
  AND created_at > now() - (%(window_minutes)s * interval '1 minute')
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

    def get_pending_payments(self, max_batch: int) -> List[PendingPayment]:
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
                    age_minutes=(
                        int(r["age_minutes"])
                        if r.get("age_minutes") is not None
                        else None
                    ),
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
