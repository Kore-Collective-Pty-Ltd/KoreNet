import asyncio, asyncpg, os

# W26 credential scrub: no hardcoded DSN/password. Fail closed when unset.
BASE = os.environ.get("KORENET_PG_BASE_URL")
if not BASE:
    raise RuntimeError(
        "KORENET_PG_BASE_URL env var is required (postgres base DSN ending in '/') — "
        "no hardcoded DSN fallback permitted (W26)."
    )

async def count(db, tbl):
    try:
        p = await asyncpg.create_pool(dsn=BASE+db, ssl="require", min_size=1, max_size=1, command_timeout=10)
        async with p.acquire() as c:
            cnt = await c.fetchval(f'SELECT COUNT(*) FROM "{tbl}"')
            if cnt and cnt > 0:
                # Get first row's columns
                row = await c.fetchrow(f'SELECT * FROM "{tbl}" LIMIT 1')
                cols = list(row.keys()) if row else []
                print(f"[DATA] {db}.{tbl}: {cnt} rows. Cols: {cols[:8]}")
            else:
                print(f"[EMPTY] {db}.{tbl}: 0 rows")
        await p.close()
    except Exception as e:
        print(f"[ERR] {db}.{tbl}: {str(e)[:80]}")

async def main():
    checks = [
        ("korenet_payments", "approvals"),
        ("korenet_payments", "cases"),
        ("korenet_payments", "bankserv_items"),
        ("korenet_payments", "bankserv_batches"),
        ("korenet", "vaults"),
        ("korenet", "LinkedBankAccounts"),
        ("korenet_ledger", "LedgerEntries"),
        ("korenet_ledger", "InstitutionalIdentities"),
        ("korenet_ledger", "AuthorizedSignatories"),
        ("korenet_ledger", "RoleAssignments"),
        ("korenet_ledger", "SentinelAlerts"),
        ("postgres", "entities"),
        ("postgres", "TreasuryRecipients"),
        ("postgres", "TreasuryTransfers"),
        ("postgres", "card_transactions"),
        ("postgres", "linked_bank_accounts"),
    ]
    for db, tbl in checks:
        await count(db, tbl)

asyncio.run(main())
