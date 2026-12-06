"""
Link vault crm_instruments records to their crm_beneficiaries owners.
Uses a pool of 40 concurrent workers.

PascalCase: instrument_id = 'VAULT-{vault_id}'     <-> beneficiary_id = '{vault_id}'
snake_case:  instrument_id = 'VAULT-LC-{vault_id}' <-> beneficiary_id = '{vault_id}'
KoreNet:     instrument_id = 'VAULT-KN-{vault_id}' <-> beneficiary_id = '{vault_id}'
"""
# RETIRED (fail-closed): ungated vault-instrument-pairing write - no runbook executor gate. Reversible retirement.
raise RuntimeError("RETIRED (fail-closed): ungated vault-instrument-pairing write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use.")
import asyncio, os
import asyncpg

PARALLELISM = 40

async def link_one(pool, sem, iid, ben_id, counters):
    async with sem:
        async with pool.acquire() as conn:
            tag = await conn.execute(
                """UPDATE crm_instruments
                   SET beneficiary_id = (SELECT id FROM crm_beneficiaries WHERE beneficiary_id = $2 LIMIT 1)
                   WHERE instrument_id = $1
                     AND beneficiary_id IS NULL""",
                iid, ben_id,
            )
            if tag == "UPDATE 1":
                counters["linked"] += 1
            else:
                counters["missed"] += 1

async def main():
    dsn = os.environ["KORENET_CRM_PG_CONNECTION_STRING"]
    pool = await asyncpg.create_pool(dsn, min_size=5, max_size=PARALLELISM)

    # Fetch all vault instruments that still need linking
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT instrument_id,
                   CASE
                     WHEN instrument_id LIKE 'VAULT-LC-%' THEN SUBSTRING(instrument_id FROM 10)
                     WHEN instrument_id LIKE 'VAULT-KN-%' THEN SUBSTRING(instrument_id FROM 10)
                     WHEN instrument_id LIKE 'VAULT-%'    THEN SUBSTRING(instrument_id FROM 7)
                   END AS vault_id
            FROM crm_instruments
            WHERE instrument_id LIKE 'VAULT-%'
              AND beneficiary_id IS NULL
        """)
    print(f"Vault instruments needing link: {len(rows)}")

    sem = asyncio.Semaphore(PARALLELISM)
    counters = {"linked": 0, "missed": 0}
    tasks = [link_one(pool, sem, r["instrument_id"], r["vault_id"], counters) for r in rows]
    await asyncio.gather(*tasks)

    print(f"Linked: {counters['linked']}  |  No match found: {counters['missed']}")

    # Final summary
    async with pool.acquire() as conn:
        row = await conn.fetchrow("""
            SELECT
                COUNT(*) FILTER (WHERE instrument_id LIKE 'VAULT-%') AS vault_total,
                COUNT(*) FILTER (WHERE instrument_id LIKE 'VAULT-%' AND beneficiary_id IS NOT NULL) AS vault_linked,
                COUNT(*) FILTER (WHERE instrument_id LIKE 'VAULT-%' AND beneficiary_id IS NULL) AS vault_unlinked,
                COUNT(*) AS grand_total,
                COUNT(*) FILTER (WHERE beneficiary_id IS NOT NULL) AS grand_linked
            FROM crm_instruments
        """)
    print(f"\n=== INSTRUMENT LINK SUMMARY ===")
    print(f"Vault instruments total   : {row['vault_total']}")
    print(f"Vault instruments linked  : {row['vault_linked']}")
    print(f"Vault instruments unlinked: {row['vault_unlinked']}")
    print(f"All instruments total     : {row['grand_total']}")
    print(f"All instruments linked    : {row['grand_linked']}")

    await pool.close()

asyncio.run(main())
