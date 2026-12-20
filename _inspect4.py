import asyncio, asyncpg, os

# W26 credential scrub: no hardcoded DSN/password. Fail closed when unset.
BASE = os.environ.get("KORENET_PG_BASE_URL")
if not BASE:
    raise RuntimeError(
        "KORENET_PG_BASE_URL env var is required (postgres base DSN ending in '/') — "
        "no hardcoded DSN fallback permitted (W26)."
    )

async def check(db, tbl):
    try:
        p = await asyncpg.create_pool(dsn=BASE+db, ssl="require", min_size=1, max_size=1, command_timeout=10)
        async with p.acquire() as c:
            cnt = await c.fetchval(f'SELECT COUNT(*) FROM {tbl}')
            print(f"{db}.{tbl} count: {cnt}")
        await p.close()
    except Exception as e:
        print(f"{db}.{tbl} ERR: {str(e)[:100]}")

async def main():
    tasks = [
        check("korenet_payments", "payments"),
        check("korenet_treasury", '"TreasuryTransfers"'),
        check("korenet_treasury", '"TreasuryRecipients"'),
        check("korenet_onboarding", "applicants"),
        check("korenet_accounts", "accounts"),
        check("korenet", "customers"),
        check("korenet_ledger", "entries"),
        check("korenet_cards", "cards"),
        check("korenet_cards", "card_transactions"),
        check("korenet_crm", "crm_beneficiaries"),
    ]
    await asyncio.gather(*tasks)

asyncio.run(main())
