"""
KoreNet Private Wealth — read-only Postgres data source.

Reads the owner's REAL wealth records from the KoreNet Azure PostgreSQL
(ledger accounts + balances, issued cards, treasury/crypto, settlement
payments). Strictly read-only: every connection opens a READ ONLY
transaction; no INSERT/UPDATE/DELETE/DDL anywhere.

Uses psycopg (v3) if available, else psycopg2. Monetary values are stored
as *_cents bigints and converted with decimal.Decimal — never float.

Config:
  POSTGRES_CONNECTION_STRING  (Key Vault-sourced k8s secret bank-dashboard-pg)
"""

from __future__ import annotations

import logging
import os
from decimal import Decimal
from typing import Any, Dict, List, Optional

log = logging.getLogger("korenet.wealth.pg")

_CONN_STR = os.getenv("POSTGRES_CONNECTION_STRING", "")

try:  # psycopg v3
    import psycopg  # type: ignore

    _DRIVER = "psycopg"
except Exception:  # pragma: no cover
    try:
        import psycopg2 as psycopg  # type: ignore

        _DRIVER = "psycopg2"
    except Exception:
        psycopg = None  # type: ignore
        _DRIVER = ""


def available() -> bool:
    return bool(_CONN_STR) and psycopg is not None


def _rows(sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
    """Run a read-only SELECT and return list-of-dicts. Raises on failure."""
    if not available():
        raise RuntimeError("postgres wealth source not configured")
    conn = psycopg.connect(_CONN_STR)  # type: ignore[union-attr]
    try:
        with conn.cursor() as cur:
            cur.execute("BEGIN TRANSACTION READ ONLY")
            cur.execute("SET LOCAL statement_timeout = 10000")
            cur.execute(sql, params)
            cols = [d[0] for d in cur.description]
            out = [dict(zip(cols, r)) for r in cur.fetchall()]
        conn.rollback()
        return out
    finally:
        conn.close()


def _money(cents: Any) -> str:
    """bigint cents -> exact decimal string (no float, no rounding)."""
    if cents is None:
        return "0.00"
    d = Decimal(int(cents)) / Decimal(100)
    return f"{d:.2f}"


# ─────────────────────────── Domain readers ──────────────────────────────────


def korenet_accounts() -> List[Dict[str, Any]]:
    """KoreNet master + nostro + beneficiary ledger accounts with balances."""
    rows = _rows(
        """
        SELECT account_id, account_type, account_name, currency,
               balance_cents, available_balance_cents, pending_balance_cents,
               status, owner_id, vault_id, kore_id, updated_at
        FROM ledger.ledger_accounts
        ORDER BY account_type, account_id
        LIMIT 100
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
        SELECT external_card_id, program_code, masked_pan, expiry_mmyy, scheme,
               product_tier, card_type, lifecycle_status, activation_status,
               cardholder_name, activated_at
        FROM card_issuance.issued_cards
        ORDER BY created_at DESC
        LIMIT 50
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
        SELECT account_id, account_name, currency,
               balance_cents, available_balance_cents, status
        FROM ledger.ledger_accounts
        WHERE account_type IN ('MASTER', 'NOSTRO')
        ORDER BY currency, account_id
        LIMIT 100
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
        SELECT e.id, e.account_id, e.entry_type, e.amount_cents, e.currency,
               e.description, e.created_at
        FROM ledger.ledger_entries e
        ORDER BY e.created_at DESC
        LIMIT %s
        """,
        (min(int(limit), 100),),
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
          (SELECT count(*) FROM treasury_crypto.treasury_crypto_payment_intents) AS payment_intents,
          (SELECT count(*) FROM treasury_crypto.treasury_crypto_liquidity_credits) AS liquidity_credits,
          (SELECT count(*) FROM treasury_crypto.treasury_crypto_market_orders) AS market_orders
        """
    )
    r = rows[0] if rows else {}
    return {
        "paymentIntents": int(r.get("payment_intents", 0)),
        "liquidityCredits": int(r.get("liquidity_credits", 0)),
        "marketOrders": int(r.get("market_orders", 0)),
    }


def unconfirmed_settlement_gaps() -> Dict[str, Any]:
    """Transactions with no bank clearing confirmation.

    Splits HIST-* historical ingestion records from live operational gaps
    so the portal can surface only the actionable items.
    """
    rows = _rows(
        """
        SELECT t.kore_id, t.uetr, t.currency, t.amount::text AS amount,
               t.clearing_rail, t.created_at, t.remittance_information,
               t.creditor_bank_name,
               CASE WHEN t.kore_id LIKE 'HIST-%%' OR t.created_by = 'sa-historical-ingestion'
                    THEN true ELSE false END AS is_historical
        FROM payments_sa.transactions t
        LEFT JOIN payments_sa.clearing_confirmations c ON c.transaction_id = t.id
        WHERE c.id IS NULL
        ORDER BY is_historical, t.created_at DESC
        LIMIT 100
        """
    )
    operational = [r for r in rows if not r.get("is_historical")]
    historical = [r for r in rows if r.get("is_historical")]

    def _fmt(row):
        return {
            "koreId": row["kore_id"],
            "uetr": row["uetr"],
            "currency": row["currency"],
            "amount": row["amount"],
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


    """Real settlement payment history (payments_sa.transactions).

    Amounts are numeric in the DB; serialised as exact strings (no float).
    Account numbers are masked to last 4 digits.
    """
    rows = _rows(
        """
        SELECT kore_id, uetr, transaction_type, status, visibility_state,
               amount, currency, clearing_rail, remittance_information,
               creditor_bank_name, creditor_account_number,
               value_date, settlement_date
        FROM payments_sa.transactions
        ORDER BY created_at DESC
        LIMIT %s
        """,
        (min(int(limit), 100),),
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
            "amount": str(r["amount"]) if r["amount"] is not None else "0",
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


def payments(limit: int = 25) -> List[Dict[str, Any]]:
    """Real settlement payment history (payments_sa.transactions).

    Amounts are numeric in the DB; serialised as exact strings (no float).
    Account numbers are masked to last 4 digits.
    """
    rows = _rows(
        """
        SELECT kore_id, uetr, transaction_type, status, visibility_state,
               amount, currency, clearing_rail, remittance_information,
               creditor_bank_name, creditor_account_number,
               value_date, settlement_date
        FROM payments_sa.transactions
        ORDER BY created_at DESC
        LIMIT %s
        """,
        (min(int(limit), 100),),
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
            "amount": str(r["amount"]) if r["amount"] is not None else "0",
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
        SELECT currency, status, count(*) AS n, sum(amount) AS total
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
                "total": str(r["total"]) if r["total"] is not None else "0",
            }
            for r in rows
        ]
    }
