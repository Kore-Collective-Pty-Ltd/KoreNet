import asyncio, asyncpg

async def check():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')
    
    # Sovereign vaults with USDT or large balances
    rows = await conn.fetch("""
        SELECT "Id", "VaultName", "Balance", "Currency", "Custodian", "VaultType", "IsLocked"
        FROM public."Vaults"
        WHERE ("Currency" ILIKE '%USD%' OR "Currency" ILIKE '%USDT%' OR "Balance" > 1000000)
        AND "IsLocked" = false
        ORDER BY "Balance" DESC
        LIMIT 25
    """)
    print(f"=== Unlocked Sovereign Vaults (USD/USDT/large balance) ===")
    print(f"Found: {len(rows)}\n")
    for r in rows:
        bal = float(r["Balance"] or 0)
        print(f"  {r['VaultName']}")
        print(f"    ID:       {r['Id']}")
        print(f"    Balance:  {r['Currency']} {bal:,.2f}")
        print(f"    Type:     {r['VaultType']}")
        print(f"    Custodian:{r['Custodian']}")
        print()
    
    # Also check crypto_wallets
    wallets = await conn.fetch("""
        SELECT id, wallet_id, wallet_name, wallet_type, address, status, vault_id
        FROM public.crypto_wallets
        WHERE status = 'ACTIVE'
    """)
    print(f"\n=== Active Crypto Wallets ===")
    for w in wallets:
        print(f"  {w['wallet_name']} | type={w['wallet_type']} | addr={w['address']}")
    
    await conn.close()

asyncio.run(check())
