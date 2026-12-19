<<<<<<< origin/main
import asyncio
import asyncpg
import os

DSN = os.environ["KORENET_PG_CONNECTION_STRING"]
base = DSN.rsplit("/", 1)[0]
if base.endswith("/postgres"):
    base = base[: -len("/postgres")]
=======
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

KEYWORDS = [
    "ncd", "bond", "bill", "treasury", "instrument", "audit",
    "credit", "fund", "note", "sovereign", "capital",
    "security", "securities", "asset", "ledger",
    "crypto", "wallet", "token", "coin", "blockchain",
    "eth", "btc", "kore", "digital", "defi", "contract",
    "vault", "mint", "burn", "stake", "swap",
]

<<<<<<< origin/main
# Get all DBs dynamically
async def get_all_dbs(pool):
    rows = await pool.fetchval(
        "SELECT array_agg(datname) FROM pg_database WHERE datistemplate=false"
    )
    return rows or []


async def run():
    # Connect to postgres to list all DBs
    master = await asyncpg.create_pool(
        dsn=base + "/postgres", min_size=1, max_size=2, command_timeout=20, ssl="require"
    )
    async with master.acquire() as c:
        dbs = await c.fetchval(
            "SELECT array_agg(datname) FROM pg_database WHERE datistemplate=false"
        )
    await master.close()

    print(f"Scanning {len(dbs)} databases...\n")

    results = {}
    for db in sorted(dbs):
        try:
            p = await asyncpg.create_pool(
                dsn=base + "/" + db, min_size=1, max_size=2,
                command_timeout=20, ssl="require",
            )
            async with p.acquire() as c:
                rows = await c.fetch(
                    """SELECT t.table_schema, t.table_name,
                           (SELECT reltuples::bigint
                            FROM pg_class r
                            JOIN pg_namespace n ON n.oid = r.relnamespace
                            WHERE r.relname = t.table_name
                              AND n.nspname = t.table_schema) AS est_rows
                       FROM information_schema.tables t
                       WHERE t.table_type = 'BASE TABLE'
                         AND t.table_schema NOT IN ('pg_catalog','information_schema')
                       ORDER BY est_rows DESC NULLS LAST"""
                )
                for r in rows:
                    name = r["table_name"].lower()
                    if any(k in name for k in KEYWORDS):
                        key = f"[{db}] {r['table_schema']}.{r['table_name']}"
                        results[key] = r["est_rows"] or 0
            await p.close()
        except Exception as ex:
            print(f"[{db}] ERROR: {ex}")
=======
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
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    print("=== MATCHING TABLES (sorted by row count) ===")
    for k, v in sorted(results.items(), key=lambda x: -x[1]):
        print(f"  {k}: ~{v} rows")


<<<<<<< origin/main
asyncio.run(run())
=======
run()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
