import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

OTHER_DBS = [
    "korenet_ledger",
    "korenet_sovereign",
    "korenet_persistence",
    "korenet_mlg_anomaly",
    "korenet_sentinel_inbound",
    "korenet_oracle",
    "korenet_mesh",
    "korenet_bridge",
    "korenet_kma",
    "korenet",
    "korenet_payments",
    "korenet_fabric",
]


def _pg_db_schema(db):
    """Former PostgreSQL database -> Azure SQL schema holding its `public`
    tables (db/azure-sql/010-012: korenet_<x> -> <x>; korenet, postgres verbatim)."""
    return db[len("korenet_") :] if db.startswith("korenet_") else db


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def scan_one(conn, db):
    schema = _pg_db_schema(db)
    results = []
    try:
        tables = conn.fetch(
            "SELECT TABLE_SCHEMA AS schemaname, TABLE_NAME AS tablename FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_TYPE='BASE TABLE' AND TABLE_SCHEMA=? "
            "ORDER BY TABLE_SCHEMA, TABLE_NAME",
            schema,
        )
        for row in tables:
            s, t = row["schemaname"], row["tablename"]
            try:
                n = conn.fetchval(f"SELECT COUNT_BIG(*) FROM {_q(s)}.{_q(t)}")
                if n and n > 0:
                    results.append((n, s, t))
            except Exception:
                pass
    except Exception as e:
        results.append((0, "ERROR", str(e)))
    return db, results


def main():
    conn = connect(timeout=8)
    try:
        all_results = [scan_one(conn, db) for db in OTHER_DBS]
    finally:
        conn.close()
    for db, rows in all_results:
        if rows:
            print(f"\n=== {db} ===")
            for n, s, t in rows:
                if s == "ERROR":
                    print(f"  ERROR: {t}")
                else:
                    print(f"  {n:6d}  {s}.{t}")


main()
