import sys
import json
import os
from typing import List, Dict, Any, Tuple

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

Q_STD = "SELECT id, bank, currency, available_balance, account_number FROM {table} WHERE UPPER(currency) IN ('USD','ZAR') ORDER BY available_balance DESC LIMIT 1000"
Q_ALT = "SELECT id, bank, curr as currency, balance as available_balance, account as account_number FROM {table} WHERE UPPER(curr) IN ('USD','ZAR') ORDER BY balance DESC LIMIT 1000"


def connect_via_dsn(dsn: str):
    import psycopg2

    return psycopg2.connect(dsn)


def connect(host: str, port: int, db: str, user: str, password: str):
    import psycopg2

    return psycopg2.connect(
        host=host,
        port=port,
        dbname=db,
        user=user,
        password=password,
    )


def run_query(cur, sql: str) -> List[Tuple]:
    try:
        cur.execute(sql)
        return cur.fetchall()
    except Exception:
        return []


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
    try:
        out["available_balance"] = float(bal) if bal is not None else None
    except Exception:
        out["available_balance"] = None
    return out


def probe_tables(cur) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for t in CANDIDATE_TABLES:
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
        rows2 = run_query(cur, Q_ALT.format(table=t))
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
    try:
        import psycopg2  # noqa: F401
    except Exception:
        print(
            "psycopg2 is required. Install with: pip install psycopg2-binary",
            file=sys.stderr,
        )
        sys.exit(3)
    args = sys.argv[1:]
    conn = None
    try:
        if len(args) == 1 and args[0].startswith("postgres"):
            conn = connect_via_dsn(args[0])
        elif len(args) >= 5:
            host = args[0]
            port = int(args[1])
            db = args[2]
            user = args[3]
            password = args[4]
            conn = connect(host, port, db, user, password)
        else:
            dsn = os.environ.get("PG_DSN", "")
            if not dsn:
                host = os.environ.get("PGHOST", "127.0.0.1")
                port = int(os.environ.get("PGPORT", "15432"))
                db = os.environ.get("PGDATABASE", "korenet_fabric")
                user = os.environ.get("PGUSER", "korenet")
                password = os.environ.get("PGPASSWORD", "")
                conn = connect(host, port, db, user, password)
            else:
                conn = connect_via_dsn(dsn)
        cur = conn.cursor()
        items = probe_tables(cur)
        out = pick_candidates(items)
        print(json.dumps(out, indent=2))
    finally:
        try:
            if conn:
                conn.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
