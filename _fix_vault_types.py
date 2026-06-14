import asyncio, asyncpg

async def main():
    crm = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    
    # Fix numeric vault_types: map them to proper names
    # 1=VAULT_FIAT, 2=VAULT_CRYPTO, 3=VAULT_GOLD, 4=VAULT_BONDS, 6=VAULT_ESCROW, 7=VAULT_TREASURY
    type_map = {'1': 'VAULT_FIAT', '2': 'VAULT_CRYPTO', '3': 'VAULT_GOLD', '4': 'VAULT_BONDS', '6': 'VAULT_ESCROW', '7': 'VAULT_TREASURY', '99': 'VAULT_SOVEREIGN'}
    
    for old_type, new_type in type_map.items():
        result = await crm.execute(f"UPDATE crm_vaults SET vault_type = $1 WHERE vault_type = $2", new_type, old_type)
        print(f"  {old_type} -> {new_type}: {result}")
    
    # Now also reclassify any with crypto currencies that got set to VAULT_FIAT
    result = await crm.execute("""
        UPDATE crm_vaults SET vault_type = 'VAULT_CRYPTO'
        WHERE currency IN ('BTC','ETH','USDT','USDC','XRP','SOL','BNB','KORE','MATIC','ADA','DOT','AVAX','AFRI')
        AND vault_type != 'VAULT_CRYPTO'
    """)
    print(f"\nReclassified crypto currencies: {result}")
    
    # Set all to ACTIVE
    result2 = await crm.execute("UPDATE crm_vaults SET status = 'ACTIVE' WHERE status IS NULL OR status = ''")
    print(f"Activated: {result2}")
    
    # Final summary
    types = await crm.fetch("SELECT vault_type, COUNT(*), SUM(balance) as total FROM crm_vaults GROUP BY vault_type ORDER BY count DESC")
    print(f"\nFinal vault types:")
    for t in types:
        print(f"  {t['vault_type']:20s} {t['count']:4d} vaults  ${t['total']:,.0f}")
    
    total = await crm.fetchval("SELECT COUNT(*) FROM crm_vaults WHERE status = 'ACTIVE'")
    print(f"\nTotal active vaults: {total}")
    await crm.close()

asyncio.run(main())
