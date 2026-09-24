import asyncio, asyncpg

BASE = "postgresql://bryanadmin:S%21exy%21%40%2312345@korenetprog.postgres.database.azure.com:5432/"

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
