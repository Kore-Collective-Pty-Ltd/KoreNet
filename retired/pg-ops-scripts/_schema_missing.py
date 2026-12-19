<<<<<<< origin/main
import asyncio, asyncpg, os

BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]

TABLES = [
    # (db, schema, table)
=======
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

TABLES = [
    # (former PG db, schema, table) -- resolved to the Azure SQL schema by _sql_schema()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    ('korenet_fabric', 'public', 'bic_directory'),
    ('korenet_fabric', 'public', 'mirror_nostro_sync'),
    ('korenet_fabric', 'public', 'nostro_accounts'),
    ('korenet_fabric', 'public', 'nostro_ledger'),
    ('korenet_fabric', 'public', 'nostro_payment_authorizations'),
    ('korenet_fabric', 'payments_sa', 'clearing_confirmations'),
    ('korenet_fabric', 'public', 'bankserv_settlement_confirmations'),
    ('korenet_fabric', 'public', 'StagedTransactions'),
    ('korenet_fabric', 'public', 'EscrowSettlements'),
    ('korenet_fabric', 'public', 'ULLSnapshots'),
    ('korenet_fabric', 'public', 'CardRecords'),
    ('korenet_fabric', 'public', 'CardTransactions'),
    ('korenet_fabric', 'public', 'TreasuryRecipients'),
    ('korenet_fabric', 'public', 'BankAccountPairings'),
    ('korenet_fabric', 'public', 'credit_lines'),
    ('korenet_fabric', 'public', 'beneficiaries'),
    ('korenet_fabric', 'public', 'kore_id_anchors'),
    ('korenet_fabric', 'public', 'linked_bank_accounts'),
    ('korenet_fabric', 'public', 'reconciliation_reports'),
    ('korenet_fabric', 'public', 'regulatory_restrictions'),
    ('korenet_fabric', 'ledger', 'ledger_accounts'),
    ('korenet_fabric', 'ledger', 'ledger_entries'),
    ('korenet_fabric', 'ledger', 'account_balances'),
    ('postgres', 'genesis_finalization', 'account_records'),
    ('postgres', 'genesis_finalization', 'institution_records'),
    ('postgres', 'genesis_finalization', 'vault_records'),
    ('postgres', 'genesis_finalization', 'treasury_profiles'),
    ('postgres', 'genesis_audit', 'genesis_audit_entries'),
]

<<<<<<< origin/main
async def main():
    conns = {}
    for db, schema, tbl in TABLES:
        if db not in conns:
            conns[db] = await asyncpg.connect(BASE + f'/{db}?sslmode=require')
        conn = conns[db]
        try:
            cols = await conn.fetch(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_schema=$1 AND table_name=$2 ORDER BY ordinal_position",
                schema, tbl
            )
            cnt = await conn.fetchval(f'SELECT COUNT(*) FROM "{schema}"."{tbl}"')
            print(f'\n=== {db}.{schema}.{tbl} ({cnt} rows) ===')
            for c in cols:
                print(f'  {c["column_name"]}  {c["data_type"]}')
            # Sample 1 row
            row = await conn.fetchrow(f'SELECT * FROM "{schema}"."{tbl}" LIMIT 1')
            if row:
                print(f'  SAMPLE: {dict(row)}')
        except Exception as e:
            print(f'\n=== {db}.{schema}.{tbl} ERROR: {e} ===')
    for c in conns.values():
        await c.close()

asyncio.run(main())
=======

def _sql_schema(db, schema):
    """Former PG (db, schema) -> Azure SQL schema (db/azure-sql/010-012):
    a database's `public` schema becomes the db-derived schema
    (korenet_<x> -> <x>; korenet, postgres verbatim); named schemas are kept."""
    if schema != 'public':
        return schema
    return db[len('korenet_'):] if db.startswith('korenet_') else db


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def main():
    conn = connect()
    try:
        for db, schema, tbl in TABLES:
            sc = _sql_schema(db, schema)
            try:
                cols = conn.fetch(
                    "SELECT COLUMN_NAME AS column_name, DATA_TYPE AS data_type FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION",
                    sc, tbl
                )
                cnt = conn.fetchval(f'SELECT COUNT_BIG(*) FROM {_q(sc)}.{_q(tbl)}')
                print(f'\n=== {db}.{schema}.{tbl} -> {sc}.{tbl} ({cnt} rows) ===')
                for c in cols:
                    print(f'  {c["column_name"]}  {c["data_type"]}')
                # Sample 1 row
                row = conn.fetchrow(f'SELECT TOP (1) * FROM {_q(sc)}.{_q(tbl)}')
                if row:
                    print(f'  SAMPLE: {dict(row)}')
            except Exception as e:
                print(f'\n=== {db}.{schema}.{tbl} -> {sc}.{tbl} ERROR: {e} ===')
    finally:
        conn.close()

main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
