import asyncio
import decimal
import json
import os

import asyncpg

dsn = (
    os.environ.get("KORENET_CRM_PG_CONNECTION_STRING")
    or os.environ.get("CRM_DSN")
    or os.environ.get("DATABASE_URL")
)


def ser(v):
    if isinstance(v, decimal.Decimal):
        return str(v)
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


async def q():
    pool = await asyncpg.create_pool(
        dsn=dsn, min_size=1, max_size=2, ssl="require", command_timeout=30
    )
    async with pool.acquire() as conn:
        tables = await conn.fetch(
            "SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_name LIKE 'crm_%' ORDER BY table_name"
        )
        print("TABLES:", [r["table_name"] for r in tables])
        try:
            cols = await conn.fetch(
                "SELECT column_name FROM information_schema.columns WHERE table_name='crm_nostro_accounts' ORDER BY ordinal_position"
            )
            print("NOSTRO COLS:", [r["column_name"] for r in cols])
            rows = await conn.fetch(
                "SELECT * FROM crm_nostro_accounts ORDER BY balance DESC NULLS LAST LIMIT 5"
            )
            for r in rows:
                print(json.dumps({k: ser(v) for k, v in dict(r).items()}))
        except Exception as e:
            print("nostro:", e)
        try:
            cols = await conn.fetch(
                "SELECT column_name FROM information_schema.columns WHERE table_name='crm_liquidity_positions' ORDER BY ordinal_position"
            )
            print("LIQ COLS:", [r["column_name"] for r in cols])
            rows = await conn.fetch(
                "SELECT currency, position_type, nostro_balance, vostro_balance, available_credit FROM crm_liquidity_positions ORDER BY nostro_balance DESC NULLS LAST LIMIT 10"
            )
            for r in rows:
                print(json.dumps({k: ser(v) for k, v in dict(r).items()}))
        except Exception as e:
            print("liq:", e)


asyncio.run(q())
