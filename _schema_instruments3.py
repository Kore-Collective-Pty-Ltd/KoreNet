
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]

TARGETS = [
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
