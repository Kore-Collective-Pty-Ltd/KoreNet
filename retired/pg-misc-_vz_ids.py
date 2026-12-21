import asyncio
import os

import asyncpg

db = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING", "")


async def run():
    conn = await asyncpg.connect(db)

    rows = await conn.fetch(
        "SELECT id, instrument_id, name, currency, face_value, status "
        "FROM crm_instruments "
        "WHERE instrument_id LIKE 'VAULT-%VZ%' OR instrument_id LIKE 'VAULT-VZ%' "
        "ORDER BY instrument_id"
    )
    print(
        f"{'ACCOUNT ID (UUID)':<40}  {'INSTRUMENT ID':<25}  {'NAME':<45}  CCY      FACE VALUE"
    )
    print("-" * 145)
    for r in rows:
        print(
            f"{str(r['id']):<40}  {r['instrument_id']:<25}  {r['name']:<45}  {r['currency']:<8} {r['face_value']}"
        )

    await conn.close()


asyncio.run(run())
