import json
import os
import sys
from typing import Any, Dict, List, Tuple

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

Q_STD = "SELECT TOP 1000 id, bank, currency, available_balance, account_number FROM {table} WHERE UPPER(currency) IN ('USD','ZAR') ORDER BY available_balance DESC"
Q_ALT = "SELECT TOP 1000 id, bank, curr as currency, balance as available_balance, account as account_number FROM {table} WHERE UPPER(curr) IN ('USD','ZAR') ORDER BY balance DESC"


def _sql_connection_string() -> str:
    for key in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__DefaultConnection",
    ):
        v = os.environ.get(key, "").strip()
        if v:
            return v
    return ""


def _to_odbc(cs: str) -> str:
    """Normalise an ADO.NET-style connection string for pyodbc."""
    pairs = {}
    for part in cs.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            pairs[k.strip().lower()] = v.strip()
    if "driver" not in pairs:
        pairs["driver"] = "{ODBC Driver 18 for SQL Server}"
    for src, dst in (("user id", "uid"), ("username", "uid"), ("user", "uid"),
                     ("password", "pwd")):
        if src in pairs and dst not in pairs:
            pairs[dst] = pairs.pop(src)
    pairs.setdefault("encrypt", "yes")
    pairs.setdefault("trustservercertificate", "no")
    pairs.setdefault("connection timeout", "20")
    return ";".join(f"{k}={v}" for k, v in pairs.items())


def connect_via_dsn(dsn: str):
    import pyodbc

    return pyodbc.connect(_to_odbc(dsn))


def connect(host: str, port: int, db: str, user: str, password: str):
    import pyodbc

    return pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={host},{port};DATABASE={db};UID={user};PWD={password};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=20;"
    )


def run_query(cur, sql: str) -> List[Tuple]:
    cur.execute(sql)
    return cur.fetchall()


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
        out["available_balance"] = float(bal)
    return out


def probe_tables(cur) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for t in CANDIDATE_TABLES:
        try:
            rows = run_query(cur, Q_STD.format(table=t))
        except Exception:
            rows = []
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
        and isinstance(x.get("available_balance"), (int, float))
    ]
    zar = [
        x
        for x in items
        if x.get("currency") == "ZAR"
        and isinstance(x.get("available_balance"), (int, float))
    ]
    usd_49 = [x for x in usd if 4.8e7 <= x["available_balance"] <= 5.2e7]
    zar_90 = [x for x in zar if 8.5e7 <= x["available_balance"] <= 9.5e7]
    usd_top = sorted(usd, key=lambda x: x["available_balance"], reverse=True)[:10]
    zar_top = sorted(zar, key=lambda x: x["available_balance"], reverse=True)[:10]
    return {
        "usd_49m_candidates": usd_49,
        "zar_90m_candidates": zar_90,
        "usd_top": usd_top,
        "zar_top": zar_top,
        "total_rows": len(items),
    }


def main():
    import pyodbc  # noqa: F401

    args = sys.argv[1:]
    conn = None
    if len(args) == 1 and ("=" in args[0] or args[0].startswith("Server")):
        conn = connect_via_dsn(args[0])
    elif len(args) >= 5:
        host = args[0]
        port = int(args[1])
        db = args[2]
        user = args[3]
        password = args[4]
        conn = connect(host, port, db, user, password)
    else:
        dsn = _sql_connection_string()
        if not dsn:
            raise SystemExit(
                "no connection info: pass an ADO.NET/ODBC connection string, "
                "host port db user password, or set KORENET_SQL_CONNECTION_STRING"
            )
        conn = connect_via_dsn(dsn)
    cur = conn.cursor()
    items = probe_tables(cur)
    out = pick_candidates(items)
    print(json.dumps(out, indent=2))
    conn.close()


if __name__ == "__main__":
    main()
