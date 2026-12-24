import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

KEYWORDS = [
    "bond",
    "cert",
    "token",
    "credit",
    "card",
    "instrument",
    "warrant",
    "note",
    "facility",
    "fund",
    "asset",
    "security",
    "collateral",
    "escrow",
    "sovereign",
    "treasury",
    "ledger",
    "isin",
    "cusip",
    "policy",
    "contract",
    "guarantee",
    "letter",
    "debenture",
    "equity",
    "share",
    "gold",
    "commodity",
    "ncd",
    "deposit",
    "bill",
    "tranche",
    "loan",
    "line",
    "limit",
    "lien",
    "swap",
    "option",
    "future",
    "derivative",
    "spv",
    "trust",
]

# Azure SQL: the former databases (korenet_fabric, korenet, korenet_payments,
# postgres) are consolidated into ONE database with per-domain schemas
# (db/azure-sql/010/011/012), so one pass over every user schema replaces the
# per-database loop.


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def scan(conn, db):
    schemas = conn.fetch(
        "SELECT SCHEMA_NAME AS schema_name FROM INFORMATION_SCHEMA.SCHEMATA "
        "WHERE SCHEMA_NAME NOT IN ('sys','INFORMATION_SCHEMA','guest') "
        "AND SCHEMA_NAME NOT LIKE 'db[_]%' "
        "ORDER BY SCHEMA_NAME"
    )
    results = []
    for s in schemas:
        sc = s["schema_name"]
        tables = conn.fetch(
            "SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_SCHEMA=? AND TABLE_TYPE='BASE TABLE'",
            sc,
        )
        for t in tables:
            tname = t["table_name"].lower()
            if any(k in tname for k in KEYWORDS):
                try:
                    cnt = conn.fetchval(
                        f'SELECT COUNT_BIG(*) FROM {_q(sc)}.{_q(t["table_name"])}'
                    )
                    if cnt and cnt > 0:
                        results.append((db, sc, t["table_name"], cnt))
                except Exception:
                    pass
    return results


def main():
    all_results = []
    try:
        conn = connect()
        try:
            db = conn.fetchval("SELECT DB_NAME()")
            all_results.extend(scan(conn, db))
        finally:
            conn.close()
    except Exception as e:
        print(f"ERROR: {e}")

    all_results.sort(key=lambda x: x[3], reverse=True)
    print(f"\n{'DB':<22} {'Schema':<22} {'Table':<50} {'Rows':>8}")
    print("-" * 108)
    for db, sc, tbl, cnt in all_results:
        print(f"{db:<22} {sc:<22} {tbl:<50} {cnt:>8,}")


main()
