import asyncio, asyncpg

async def main():
    crm = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    # Check what vault_types exist and their counts
    types = await crm.fetch("SELECT vault_type, COUNT(*), SUM(balance) as total_bal FROM crm_vaults GROUP BY vault_type ORDER BY count DESC")
    print("Vault types in CRM:")
    for t in types:
        print(f"  {t['vault_type']:20s} count={t['count']:4d}  total_balance={t['total_bal']:,.2f}")
    
    # Check crypto vaults specifically
    crypto = await crm.fetch("SELECT vault_id, name, vault_type, currency, balance FROM crm_vaults WHERE currency IN ('BTC','ETH','USDT','USDC','XRP','SOL','BNB','KORE','MATIC','ADA','DOT','AVAX') ORDER BY balance DESC LIMIT 15")
    print(f"\nCrypto-currency vaults (top 15):")
    for v in crypto:
        print(f"  {v['vault_id'] or '':25s} | {v['name'][:40]:40s} | {v['vault_type']:15s} | {v['currency']} | {v['balance']:,.2f}")
    
    # Update ALL vaults with crypto currencies to vault_type = VAULT_CRYPTO
    result = await crm.execute("""
        UPDATE crm_vaults SET vault_type = 'VAULT_CRYPTO', updated_at = NOW()
        WHERE currency IN ('BTC','ETH','USDT','USDC','XRP','SOL','BNB','KORE','MATIC','ADA','DOT','AVAX','AFRI')
        AND vault_type != 'VAULT_CRYPTO'
    """)
    print(f"\nUpdated to VAULT_CRYPTO: {result}")
    
    # Also ensure status is ACTIVE for all crypto vaults
    result2 = await crm.execute("UPDATE crm_vaults SET status = 'ACTIVE' WHERE currency IN ('BTC','ETH','USDT','USDC','XRP','SOL','BNB','KORE','MATIC','ADA','DOT','AVAX','AFRI') AND status != 'ACTIVE'")
    print(f"Set ACTIVE: {result2}")
    
    # Final counts
    crypto_count = await crm.fetchval("SELECT COUNT(*) FROM crm_vaults WHERE vault_type = 'VAULT_CRYPTO'")
    crypto_active = await crm.fetchval("SELECT COUNT(*) FROM crm_vaults WHERE vault_type = 'VAULT_CRYPTO' AND status = 'ACTIVE'")
    print(f"\nFinal: {crypto_count} VAULT_CRYPTO ({crypto_active} active)")
    
    await crm.close()

asyncio.run(main())
