import asyncio
import os

import asyncpg

db = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING", "")


async def run():
    conn = await asyncpg.connect(db)
    rows = await conn.fetch(
        "SELECT instrument_id, name, instrument_type FROM crm_instruments ORDER BY instrument_type, created_at DESC"
    )
    print(f"{'TYPE':<28} {'ID':<36} NAME")
    print("-" * 110)
    for r in rows:
        print(
            f"{r['instrument_type']:<28} {str(r['instrument_id'])[:34]:<36} {r['name'][:50]}"
        )
    print(f"\nTotal: {len(rows)}")
    await conn.close()


asyncio.run(run())
