import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

TARGETS = [
    # Already know these exist — get schemas + samples
    # (former PG db, schema, table) -- resolved to the Azure SQL schema by _sql_schema()
    ("korenet_fabric", "public", "CardVaultPairings"),
    ("korenet_fabric", "public", "FundingSourceConfigs"),
    ("korenet_fabric", "public", "CardNetworkRegistrations"),
    ("korenet_fabric", "public", "CardIssuerRegistrations"),
    ("korenet_fabric", "public", "MastercardNetworkRouting"),
    ("korenet_fabric", "public", "FundingSourceRegistrations"),
    ("korenet_fabric", "public", "CardTransactions"),
    ("korenet_fabric", "public", "TreasuryWhitelistedWallets"),
    ("korenet_fabric", "card_issuance", "issued_cards"),
    ("korenet_fabric", "card_issuance", "vault_instrument_bindings"),
    ("korenet_fabric", "card_issuance", "limits_profiles"),
    ("postgres", "genesis_finalization", "treasury_profiles"),
]

# Also do a broad scan of bond/cert/sovereign related tables
BROAD_KEYWORDS = [
    "bond",
    "cert",
    "ncd",
    "sovereign",
    "warrant",
    "treasury",
    "fund",
    "gold",
    "commodity",
    "token",
    "asset",
    "security",
    "debenture",
    "equity",
    "share",
    "isin",
]
# Azure SQL: the former korenet_fabric / korenet / postgres databases are
# consolidated into one database, so the broad scan covers every user schema.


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
    c = connect()
    try:
        for db, schema, tbl in TARGETS:
            sc = _sql_schema(db, schema)
            try:
                cols = c.fetch(
                    "SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION",
                    sc,
                    tbl,
                )
                cnt = c.fetchval(f"SELECT COUNT_BIG(*) FROM {_q(sc)}.{_q(tbl)}")
                print(f"\n=== {db}.{schema}.{tbl} -> {sc}.{tbl} ({cnt} rows) ===")
                for col in cols:
                    print(f'  {col["column_name"]}  {col["data_type"]}')
                row = c.fetchrow(f"SELECT TOP (1) * FROM {_q(sc)}.{_q(tbl)}")
                if row:
                    print(f"  SAMPLE: {dict(row)}")
            except Exception as e:
                print(f"\n=== {db}.{schema}.{tbl} -> {sc}.{tbl} ERROR: {e} ===")

        # Broad scan
        print("\n\n=== BROAD SCAN ===")
        db = c.fetchval("SELECT DB_NAME()")
        schemas = c.fetch(
            "SELECT SCHEMA_NAME AS schema_name FROM INFORMATION_SCHEMA.SCHEMATA "
            "WHERE SCHEMA_NAME NOT IN ('sys','INFORMATION_SCHEMA','guest') "
            "AND SCHEMA_NAME NOT LIKE 'db[_]%'"
        )
        for s in schemas:
            sc = s["schema_name"]
            tables = c.fetch(
                "SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES "
                "WHERE TABLE_SCHEMA=? AND TABLE_TYPE='BASE TABLE'",
                sc,
            )
            for t in tables:
                tname = t["table_name"].lower()
                if any(k in tname for k in BROAD_KEYWORDS):
                    try:
                        cnt = c.fetchval(
                            f'SELECT COUNT_BIG(*) FROM {_q(sc)}.{_q(t["table_name"])}'
                        )
                        if cnt and cnt > 0:
                            cols = c.fetch(
                                "SELECT TOP (8) COLUMN_NAME AS column_name FROM INFORMATION_SCHEMA.COLUMNS "
                                "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION",
                                sc,
                                t["table_name"],
                            )
                            col_list = ", ".join(r["column_name"] for r in cols)
                            print(
                                f"  {db}.{sc}.{t['table_name']} ({cnt} rows) — cols: {col_list}"
                            )
                    except Exception:
                        pass
    finally:
        c.close()


main()
