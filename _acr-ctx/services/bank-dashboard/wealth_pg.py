"""
KoreNet Private Wealth — read-only SQL Server data source.

Reads the owner's REAL wealth records from SQL Server
(ledger accounts + balances, issued cards, treasury/crypto, settlement
payments). Read-only access requires a SELECT-only database principal.
Effective permissions are checked before reading authoritative records.

Uses pyodbc with Microsoft ODBC Driver 18. Monetary values are stored
as *_cents bigints and converted with decimal.Decimal — never float.

Config:
    BANK_DASHBOARD_SQL_CONNECTION_STRING (service-scoped ODBC connection string)
    KORENET_SQL_CONNECTION_STRING (fallback ODBC connection string)
The compatibility filename is retained for existing callers.
"""

from __future__ import annotations

import os
from decimal import Decimal
from typing import Any, Dict, List, Optional

from korenet_observability import KoreSovereignLogger

log = KoreSovereignLogger("bank-dashboard.wealth.sql")

_CONN_STR = os.getenv("BANK_DASHBOARD_SQL_CONNECTION_STRING") or os.getenv(
    "KORENET_SQL_CONNECTION_STRING", ""
)

try:
    import pyodbc
except ImportError:  # pragma: no cover
    pyodbc = None

_TABLES = (
    "ledger.ledger_accounts",
    "ledger.ledger_entries",
    "card_issuance.issued_cards",
    "treasury_crypto.treasury_crypto_payment_intents",
    "treasury_crypto.treasury_crypto_liquidity_credits",
    "treasury_crypto.treasury_crypto_market_orders",
    "payments_sa.transactions",
    "payments_sa.clearing_confirmations",
)


def available() -> bool:
    return bool(_CONN_STR) and pyodbc is not None


def _verify_read_only(cursor, tables: tuple[str, ...]) -> None:
    cursor.execute("SELECT permission_name FROM sys.fn_my_permissions(NULL, 'DATABASE')")
    permissions = {row[0].upper() for row in cursor.fetchall()}
    if permissions - {"CONNECT", "SELECT", "VIEW DEFINITION", "VIEW DATABASE STATE",
                      "VIEW DATABASE PERFORMANCE STATE", "VIEW SECURITY DEFINITION",
                      "VIEW ANY COLUMN MASTER KEY DEFINITION",
                      "VIEW ANY COLUMN ENCRYPTION KEY DEFINITION"}:
        raise PermissionError("wealth SQL principal has non-read database permissions")
    for table in tables:
        cursor.execute(
            "SELECT permission_name FROM sys.fn_my_permissions(?, 'OBJECT')", (table,)
        )
        permissions = {row[0].upper() for row in cursor.fetchall()}
        if "SELECT" not in permissions or permissions - {"SELECT", "VIEW DEFINITION"}:
            raise PermissionError("wealth SQL principal must have SELECT-only table access")


def _rows(sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
    """Run a read-only SELECT and return list-of-dicts. Raises on failure."""
    if not available():
        raise RuntimeError("SQL Server wealth source not configured")
    tables = tuple(table for table in _TABLES if table in sql)
    if not sql.lstrip().upper().startswith("SELECT") or not tables:
        raise ValueError("wealth source accepts only its domain SELECT queries")
    try:
        conn = pyodbc.connect(_CONN_STR, timeout=10, autocommit=False,
                              attrs_before={101: 1})
        try:
            conn.timeout = 10
            cur = conn.cursor()
            try:
                cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                cur.execute("SET LOCK_TIMEOUT 10000")
                _verify_read_only(cur, tables)
                cur.execute(sql, params)
                cols = [description[0] for description in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
            finally:
                cur.close()
        finally:
            try:
                conn.rollback()
            finally:
                conn.close()
    except Exception as exc:
        log.error("Wealth SQL query failed", operation="wealth_read",
                  category="infrastructure", error_type=type(exc).__name__)
        raise RuntimeError("Wealth SQL query failed") from None


def _money(cents: Any) -> Optional[str]:
    """bigint cents -> exact decimal string (no float, no rounding)."""
    if cents is None:
        return None
    if not isinstance(cents, (int, Decimal)) or isinstance(cents, bool):
        raise ValueError("ledger cents must be an exact integer")
    if isinstance(cents, Decimal) and (
        not cents.is_finite() or cents != cents.to_integral_value()
    ):
        raise ValueError("ledger cents must be an exact integer")
    whole, remainder = divmod(abs(int(cents)), 100)
    return f"{'-' if cents < 0 else ''}{whole}.{remainder:02d}"


def _amount(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise ValueError("SQL monetary values must be exact numeric types")
    if isinstance(value, Decimal) and not value.is_finite():
        raise ValueError("SQL monetary values must be finite")
    return str(value)


# ─────────────────────────── Domain readers ──────────────────────────────────


def korenet_accounts() -> List[Dict[str, Any]]:
    """KoreNet master + nostro + beneficiary ledger accounts with balances."""
    rows = _rows(
        """
        SELECT TOP (100) account_id, account_type, account_name, currency,
               balance_cents, available_balance_cents, pending_balance_cents,
               status, owner_id, vault_id, kore_id, updated_at
        FROM ledger.ledger_accounts
        ORDER BY account_type, account_id
        """
    )
    return [
        {
            "accountId": r["account_id"],
            "type": r["account_type"],
            "name": r["account_name"],
            "currency": r["currency"],
            "balance": _money(r["balance_cents"]),
            "available": _money(r["available_balance_cents"]),
            "pending": _money(r["pending_balance_cents"]),
            "status": r["status"],
            "ownerId": r["owner_id"],
            "vaultId": r["vault_id"],
            "koreId": r["kore_id"],
            "updatedAt": r["updated_at"].isoformat() if r["updated_at"] else None,
        }
        for r in rows
    ]


def cards() -> List[Dict[str, Any]]:
    """Issued cards — masked PAN only, never full PAN/CVV."""
    rows = _rows(
        """
        SELECT TOP (50) external_card_id, program_code, masked_pan, expiry_mmyy, scheme,
               product_tier, card_type, lifecycle_status, activation_status,
               cardholder_name, activated_at
        FROM card_issuance.issued_cards
        ORDER BY created_at DESC
        """
    )
    return [
        {
            "cardId": r["external_card_id"],
            "program": r["program_code"],
            "maskedPan": r["masked_pan"],
            "expiry": r["expiry_mmyy"],
            "scheme": r["scheme"],
            "tier": r["product_tier"],
            "cardType": r["card_type"],
            "status": r["lifecycle_status"],
            "activation": r["activation_status"],
            "cardholder": r["cardholder_name"],
            "activatedAt": r["activated_at"].isoformat() if r["activated_at"] else None,
        }
        for r in rows
    ]


def treasury_positions() -> List[Dict[str, Any]]:
    """Treasury = the MASTER + NOSTRO ledger accounts (source-of-funds pool)."""
    rows = _rows(
        """
        SELECT TOP (100) account_id, account_name, currency,
               balance_cents, available_balance_cents, status
        FROM ledger.ledger_accounts
        WHERE account_type IN ('MASTER', 'NOSTRO')
        ORDER BY currency, account_id
        """
    )
    return [
        {
            "accountId": r["account_id"],
            "name": r["account_name"],
            "currency": r["currency"],
            "balance": _money(r["balance_cents"]),
            "available": _money(r["available_balance_cents"]),
            "status": r["status"],
            "fundingSource": r["status"] == "ACTIVE",
        }
        for r in rows
    ]


def recent_entries(limit: int = 20) -> List[Dict[str, Any]]:
    """Recent ledger entries (transaction history)."""
    rows = _rows(
        """
        SELECT TOP (?) e.id, e.account_id, e.entry_type, e.amount_cents, e.currency,
               e.description, e.created_at
        FROM ledger.ledger_entries e
        ORDER BY e.created_at DESC
        """,
        (max(1, min(int(limit), 100)),),
    )
    return [
        {
            "id": str(r["id"]),
            "accountId": r["account_id"],
            "type": r["entry_type"],
            "amount": _money(r["amount_cents"]),
            "currency": r["currency"],
            "description": r["description"],
            "at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]


def crypto_treasury_summary() -> Dict[str, Any]:
    rows = _rows(
        """
        SELECT
          (SELECT COUNT_BIG(*) FROM treasury_crypto.treasury_crypto_payment_intents) AS payment_intents,
          (SELECT COUNT_BIG(*) FROM treasury_crypto.treasury_crypto_liquidity_credits) AS liquidity_credits,
          (SELECT COUNT_BIG(*) FROM treasury_crypto.treasury_crypto_market_orders) AS market_orders
        """
    )
    if len(rows) != 1:
        raise RuntimeError("Crypto treasury summary row missing")
    r = rows[0]
    return {
        "paymentIntents": int(r["payment_intents"]),
        "liquidityCredits": int(r["liquidity_credits"]),
        "marketOrders": int(r["market_orders"]),
    }


def unconfirmed_settlement_gaps() -> Dict[str, Any]:
    """Transactions with no bank clearing confirmation.

    Splits HIST-* historical ingestion records from live operational gaps
    so the portal can surface only the actionable items.
    """
    rows = _rows(
        """
        SELECT TOP (100) t.kore_id, t.uetr, t.currency, t.amount,
               t.clearing_rail, t.created_at, t.remittance_information,
               t.creditor_bank_name,
            CASE WHEN t.kore_id LIKE 'HIST-%' OR t.created_by = 'sa-historical-ingestion'
                THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END AS is_historical
        FROM payments_sa.transactions t
        LEFT JOIN payments_sa.clearing_confirmations c ON c.transaction_id = t.id
        WHERE c.id IS NULL
        ORDER BY is_historical, t.created_at DESC
        """
    )
    operational = [r for r in rows if not r.get("is_historical")]
    historical = [r for r in rows if r.get("is_historical")]

    def _fmt(row):
        return {
            "koreId": row["kore_id"],
            "uetr": row["uetr"],
            "currency": row["currency"],
            "amount": _amount(row["amount"]),
            "rail": row["clearing_rail"],
            "creditorBank": row["creditor_bank_name"],
            "remittance": row["remittance_information"],
            "createdAt": row["created_at"].isoformat() if row["created_at"] else None,
        }

    return {
        "operationalCount": len(operational),
        "historicalCount": len(historical),
        "operational": [_fmt(r) for r in operational],
        "historical": [_fmt(r) for r in historical[:5]],
    }


def payments(limit: int = 25) -> List[Dict[str, Any]]:
    """Real settlement payment history (payments_sa.transactions).

    Amounts are numeric in the DB; serialised as exact strings (no float).
    Account numbers are masked to last 4 digits.
    """
    rows = _rows(
        """
        SELECT TOP (?) kore_id, uetr, transaction_type, status, visibility_state,
               amount, currency, clearing_rail, remittance_information,
               creditor_bank_name, creditor_account_number,
               value_date, settlement_date
        FROM payments_sa.transactions
        ORDER BY created_at DESC
        """,
        (max(1, min(int(limit), 100)),),
    )

    def _mask(acct: Optional[str]) -> Optional[str]:
        if not acct:
            return None
        return ("****" + acct[-4:]) if len(acct) > 4 else "****"

    return [
        {
            "koreId": r["kore_id"],
            "uetr": r["uetr"],
            "type": r["transaction_type"],
            "status": r["status"],
            "visibility": r["visibility_state"],
            "amount": _amount(r["amount"]),
            "currency": r["currency"],
            "rail": r["clearing_rail"],
            "remittance": r["remittance_information"],
            "creditorBank": r["creditor_bank_name"],
            "creditorAccount": _mask(r["creditor_account_number"]),
            "valueDate": r["value_date"].isoformat() if r["value_date"] else None,
            "settledAt": r["settlement_date"].isoformat() if r["settlement_date"] else None,
        }
        for r in rows
    ]


def payments_summary() -> Dict[str, Any]:
    """Aggregate totals by currency/status — exact SQL aggregation, no float."""
    rows = _rows(
        """
        SELECT currency, status, COUNT_BIG(*) AS n, sum(amount) AS total
        FROM payments_sa.transactions
        GROUP BY currency, status
        ORDER BY currency, status
        """
    )
    return {
        "byCurrency": [
            {
                "currency": r["currency"],
                "status": r["status"],
                "count": int(r["n"]),
                "total": _amount(r["total"]),
            }
            for r in rows
        ]
    }
