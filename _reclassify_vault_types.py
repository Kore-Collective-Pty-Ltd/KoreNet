"""
Reclassify vault instruments where VaultType=0 (FIAT) was stored
but currency indicates CRYPTO. Updates crm_instruments in place.
"""
# RETIRED (fail-closed): ungated financial write - no runbook executor gate. Reversible retirement.
raise RuntimeError("RETIRED (fail-closed): ungated financial write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use.")
import asyncio, os
import asyncpg

CRYPTO_CURRENCIES = {
    "BTC","ETH","BNB","USDT","USDC","XRP","SOL","ADA","DOT",
    "MATIC","AVAX","LINK","LTC","XLM","ATOM","ALGO","VET","FIL","NEAR","TRX"
}

async def main():
    dsn = os.environ["KORENET_CRM_PG_CONNECTION_STRING"]
    conn = await asyncpg.connect(dsn)

    # Show before
    before = await conn.fetch("""
        SELECT instrument_type, COUNT(*) AS n
        FROM crm_instruments
        WHERE instrument_id LIKE 'VAULT-%'
        GROUP BY instrument_type ORDER BY n DESC
    """)
    print("BEFORE:")
    for r in before:
        print(f"  {r['instrument_type']:<30} {r['n']}")

    # Reclassify
    placeholders = ", ".join(f"${i+1}" for i in range(len(CRYPTO_CURRENCIES)))
    tag = await conn.execute(
        f"""UPDATE crm_instruments
            SET instrument_type = 'VAULT_CRYPTO',
                updated_at = NOW()
            WHERE instrument_id LIKE 'VAULT-%'
              AND instrument_type = 'VAULT_FIAT'
              AND UPPER(currency) = ANY($1::text[])""",
        list(CRYPTO_CURRENCIES),
    )
    print(f"\nReclassified: {tag}")

    # Show after
    after = await conn.fetch("""
        SELECT instrument_type, COUNT(*) AS n
        FROM crm_instruments
        WHERE instrument_id LIKE 'VAULT-%'
        GROUP BY instrument_type ORDER BY n DESC
    """)
    print("\nAFTER:")
    for r in after:
        print(f"  {r['instrument_type']:<30} {r['n']}")

    await conn.close()

asyncio.run(main())
