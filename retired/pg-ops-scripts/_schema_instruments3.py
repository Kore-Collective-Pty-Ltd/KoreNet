<<<<<<< origin/main
import asyncio, asyncpg, os

BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]

TARGETS = [
=======
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

TARGETS = [
    # (former PG db, schema, table) -- resolved to the Azure SQL schema by _sql_schema()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    ("postgres", "genesis_finalization", "corridor_records"),
    ("postgres", "genesis_finalization", "liquidity_routes"),
    ("postgres", "genesis_finalization", "signatory_records"),
    ("postgres", "genesis_finalization", "toggle_records"),
    ("postgres", "genesis_finalization", "vault_records"),
    ("postgres", "genesis_topology", "topology_graph_entries"),
    ("korenet_fabric", "public", "IssuerProcessorRegistrations"),
    ("korenet_fabric", "public", "KoreGuidRegistry"),
    ("korenet_fabric", "public", "ThreeDSecureEnrollments"),
    ("korenet_fabric", "public", "ULLSnapshots"),
    ("korenet_fabric", "reconcile", "reconcile_corridor_configuration"),
    ("korenet_fabric", "ops", "bank_profile"),
    ("korenet_fabric", "ops", "sentinel_rule"),
    ("korenet_fabric", "public", "bond_records"),
    ("korenet_fabric", "treasury_crypto", "treasury_crypto_payment_intents"),
]

<<<<<<< origin/main
async def main():
    conns = {}
    for db, sc, t in TARGETS:
        if db not in conns:
            try:
                conns[db] = await asyncpg.connect(BASE + f"/{db}?sslmode=require")
            except Exception as e:
                print(f"CONNECT ERROR {db}: {e}")
                continue
        conn = conns[db]
        try:
            cols = await conn.fetch(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_schema=$1 AND table_name=$2 ORDER BY ordinal_position", sc, t
            )
            rows = await conn.fetch(f'SELECT * FROM "{sc}"."{t}" LIMIT 2')
            print(f"\n=== {db}.{sc}.{t} ===")
            print("COLS:", [r["column_name"] for r in cols])
            for row in rows:
                print("ROW:", dict(row))
        except Exception as e:
            print(f"ERROR {db}.{sc}.{t}: {e}")
    for c in conns.values():
        await c.close()

asyncio.run(main())
=======

def _sql_schema(db, schema):
    """Former PG (db, schema) -> Azure SQL schema (db/azure-sql/010-012):
    a database's `public` schema becomes the db-derived schema
    (korenet_<x> -> <x>; korenet, postgres verbatim); named schemas are kept."""
    if schema != "public":
        return schema
    return db[len("korenet_"):] if db.startswith("korenet_") else db


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def main():
    try:
        conn = connect()
    except Exception as e:
        print(f"CONNECT ERROR: {e}")
        return
    try:
        for db, sc, t in TARGETS:
            sq = _sql_schema(db, sc)
            try:
                cols = conn.fetch(
                    "SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION", sq, t
                )
                rows = conn.fetch(f'SELECT TOP (2) * FROM {_q(sq)}.{_q(t)}')
                print(f"\n=== {db}.{sc}.{t} -> {sq}.{t} ===")
                print("COLS:", [r["column_name"] for r in cols])
                for row in rows:
                    print("ROW:", dict(row))
            except Exception as e:
                print(f"ERROR {db}.{sc}.{t} -> {sq}.{t}: {e}")
    finally:
        conn.close()

main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
