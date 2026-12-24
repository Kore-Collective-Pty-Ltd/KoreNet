
# RETIRED (PostgreSQL): ad-hoc probe against the decommissioned
# korenetprog estate. KoreNetProd (Azure SQL) is authoritative; this file is
# provenance only.
raise RuntimeError("RETIRED: PostgreSQL-era ad-hoc tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import asyncio, asyncpg, os

BASE = os.environ['KORENET_PG_CONNECTION_STRING'].rsplit('/', 1)[0]

TABLES = [
    # (db, schema, table)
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
