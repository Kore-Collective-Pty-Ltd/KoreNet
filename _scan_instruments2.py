import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

KEYWORDS = [
    "ncd",
    "bond",
    "bill",
    "treasury",
    "instrument",
    "audit",
    "credit",
    "fund",
    "note",
    "sovereign",
    "capital",
    "security",
    "securities",
    "asset",
    "ledger",
    "crypto",
    "wallet",
    "token",
    "coin",
    "blockchain",
    "eth",
    "btc",
    "kore",
    "digital",
    "defi",
    "contract",
    "vault",
    "mint",
    "burn",
    "stake",
    "swap",
]

# Azure SQL: one consolidated database (per-domain schemas) replaces the
# pg_database enumeration; sys.partitions row counts replace pg_class.reltuples.
_TABLES_SQL = """
    SELECT s.name AS table_schema, t.name AS table_name,
           SUM(p.rows) AS est_rows
    FROM sys.tables t
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    LEFT JOIN sys.partitions p ON p.object_id = t.object_id AND p.index_id IN (0, 1)
    GROUP BY s.name, t.name
    ORDER BY est_rows DESC
"""


def run():
    results = {}
    try:
        c = connect(timeout=20)
        try:
            db = c.fetchval("SELECT DB_NAME()")
            print(f"Scanning database {db}...\n")
            rows = c.fetch(_TABLES_SQL)
            for r in rows:
                name = r["table_name"].lower()
                if any(k in name for k in KEYWORDS):
                    key = f"[{db}] {r['table_schema']}.{r['table_name']}"
                    results[key] = r["est_rows"] or 0
        finally:
            c.close()
    except Exception as ex:
        print(f"ERROR: {ex}")

    print("=== MATCHING TABLES (sorted by row count) ===")
    for k, v in sorted(results.items(), key=lambda x: -x[1]):
        print(f"  {k}: ~{v} rows")


run()
