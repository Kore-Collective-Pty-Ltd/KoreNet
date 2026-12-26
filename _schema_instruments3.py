import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

TARGETS = [
    # (former PG db, schema, table) -- resolved to the Azure SQL schema by _sql_schema()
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


def _sql_schema(db, schema):
    """Former PG (db, schema) -> Azure SQL schema (db/azure-sql/010-012):
    a database's `public` schema becomes the db-derived schema
    (korenet_<x> -> <x>; korenet, postgres verbatim); named schemas are kept."""
    if schema != "public":
        return schema
    return db[len("korenet_") :] if db.startswith("korenet_") else db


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
                    "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION",
                    sq,
                    t,
                )
                rows = conn.fetch(f"SELECT TOP (2) * FROM {_q(sq)}.{_q(t)}")
                print(f"\n=== {db}.{sc}.{t} -> {sq}.{t} ===")
                print("COLS:", [r["column_name"] for r in cols])
                for row in rows:
                    print("ROW:", dict(row))
            except Exception as e:
                print(f"ERROR {db}.{sc}.{t} -> {sq}.{t}: {e}")
    finally:
        conn.close()


main()
