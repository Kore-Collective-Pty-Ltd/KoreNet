import asyncio
import os

import asyncpg


async def main():
    c = await asyncpg.connect(os.environ["KORENET_PG_CONNECTION_STRING"])
    # columns
    cols = await c.fetch(
        """
        SELECT column_name, data_type, character_maximum_length, column_default
        FROM information_schema.columns
        WHERE table_name='crm_beneficiaries' ORDER BY ordinal_position
    """
    )
    print("=== crm_beneficiaries columns ===")
    for r in cols:
        print(f"  {r['column_name']:35s} {r['data_type']}")
    # search for blackstone
    rows = await c.fetch(
        "SELECT beneficiary_id, name, beneficiary_type, bic, country FROM crm_beneficiaries WHERE name ILIKE '%black%' LIMIT 20"
    )
    print(f"\n=== Blackstone search: {len(rows)} rows ===")
    for r in rows:
        print(dict(r))
    # crm_instruments columns
    icols = await c.fetch(
        """
        SELECT column_name, data_type FROM information_schema.columns
        WHERE table_name='crm_instruments' ORDER BY ordinal_position
    """
    )
    print("\n=== crm_instruments columns ===")
    for r in icols:
        print(f"  {r['column_name']:35s} {r['data_type']}")
    await c.close()


asyncio.run(main())
