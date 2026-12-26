import json
import os
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Tuple

_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "Scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

CANDIDATE_TABLES = [
    "vaults",
    "kore_vaults",
    "accounts",
    "ledger_vaults",
    "bank_vaults",
    "balances",
    "vault",
    "ledger",
]

# Azure SQL (T-SQL). Read-only probe; table names resolve through the caller's
# default schema exactly as the legacy unqualified names did.
Q_STD = "SELECT TOP (1000) id, bank, currency, available_balance, account_number FROM {table} WHERE UPPER(currency) IN ('USD','ZAR') ORDER BY available_balance DESC"
Q_ALT = "SELECT TOP (1000) id, bank, curr as currency, balance as available_balance, account as account_number FROM {table} WHERE UPPER(curr) IN ('USD','ZAR') ORDER BY balance DESC"
Q_EXISTS = "SELECT OBJECT_ID(?, 'U')"

USD_49M_LOW = Decimal("48000000")
USD_49M_HIGH = Decimal("52000000")
ZAR_90M_LOW = Decimal("85000000")
ZAR_90M_HIGH = Decimal("95000000")


def connect(connstr: str = ""):
    """Open an Azure SQL connection via Scripts/_sql_env (fail-closed).

    ``connstr`` may be an ADO/ODBC connection string; when empty the shared
    resolver reads KORENET_SQL_CONNECTION_STRING (and its documented fallbacks).
    """
    from _sql_env import connect as sql_connect

    return sql_connect(connstr or None)


def run_query(cur, sql: str) -> List[Tuple]:
    cur.execute(sql)
    return cur.fetchall()


def table_exists(cur, table: str) -> bool:
    cur.execute(Q_EXISTS, (table,))
    row = cur.fetchone()
    return row is not None and row[0] is not None


def _to_decimal(value: Any) -> Decimal:
    """Exact decimal conversion — never via binary float, never rounded."""
    if isinstance(value, Decimal):
        return value
    # DECIMAL/NUMERIC/MONEY columns already arrive as Decimal from pyodbc; any
    # other type goes through its text form (shortest round-trip repr), never
    # through float arithmetic.
    return Decimal(str(value))


def normalize_row(r: Tuple, keys: List[str]) -> Dict[str, Any]:
    d = {}
    for i, k in enumerate(keys):
        d[k] = r[i] if i < len(r) else None
    out = {
        "vaultId": d.get("id"),
        "bank": d.get("bank"),
        "currency": (d.get("currency") or "").upper(),
        "available_balance": None,
        "accountNumber": d.get("account_number"),
    }
    bal = d.get("available_balance")
    if bal is not None:
        out["available_balance"] = _to_decimal(bal)
    return out


def probe_tables(cur) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for t in CANDIDATE_TABLES:
        if not table_exists(cur, t):
            continue
        rows = run_query(cur, Q_STD.format(table=t))
        if rows:
            for r in rows:
                results.append(
                    normalize_row(
                        r,
                        [
                            "id",
                            "bank",
                            "currency",
                            "available_balance",
                            "account_number",
                        ],
                    )
                )
            continue
        try:
            rows2 = run_query(cur, Q_ALT.format(table=t))
        except Exception:
            rows2 = []
        if rows2:
            for r in rows2:
                results.append(
                    normalize_row(
                        r,
                        [
                            "id",
                            "bank",
                            "currency",
                            "available_balance",
                            "account_number",
                        ],
                    )
                )
    return results


def pick_candidates(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    usd = [
        x
        for x in items
        if x.get("currency") == "USD"
        and isinstance(x.get("available_balance"), Decimal)
    ]
    zar = [
        x
        for x in items
        if x.get("currency") == "ZAR"
        and isinstance(x.get("available_balance"), Decimal)
    ]
    usd_49 = [x for x in usd if USD_49M_LOW <= x["available_balance"] <= USD_49M_HIGH]
    zar_90 = [x for x in zar if ZAR_90M_LOW <= x["available_balance"] <= ZAR_90M_HIGH]
    usd_top = sorted(usd, key=lambda x: x["available_balance"], reverse=True)[:10]
    zar_top = sorted(zar, key=lambda x: x["available_balance"], reverse=True)[:10]
    return {
        "usd_49m_candidates": usd_49,
        "zar_90m_candidates": zar_90,
        "usd_top": usd_top,
        "zar_top": zar_top,
        "total_rows": len(items),
    }


def _json_default(value: Any) -> str:
    # Decimals (and any other non-JSON type) are emitted as exact strings.
    return str(value)


def main():
    args = sys.argv[1:]
    connstr = ""
    if len(args) == 1:
        connstr = args[0]
    elif len(args) > 1:
        print(
            "usage: db_probe_usd_zar.py [<Azure SQL connection string>] "
            "(default: KORENET_SQL_CONNECTION_STRING)",
            file=sys.stderr,
        )
        sys.exit(2)
    else:
        connstr = os.environ.get("KORENET_SQL_CONNECTION_STRING", "")
    conn = connect(connstr)
    try:
        cur = conn.cursor()
        items = probe_tables(cur)
        out = pick_candidates(items)
        print(json.dumps(out, indent=2, default=_json_default))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
