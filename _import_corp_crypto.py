import asyncio, asyncpg

async def main():
    crm = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    fab = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')

    # Get all vaults from fabric that look like corporate crypto vaults
    vaults = await fab.fetch("""
        SELECT id, vault_name, vault_type, currency, balance, custodian, created_at
        FROM vaults
        WHERE currency IN ('BTC','ETH','USDT','USDC','XRP','SOL','BNB','MATIC','ADA','DOT','AVAX','KORE','AFRI')
           OR vault_name ILIKE '%crypto%'
           OR vault_name ILIKE '%bitcoin%'
           OR vault_name ILIKE '%ethereum%'
           OR vault_name ILIKE '%token%'
        ORDER BY balance DESC
    """)
    print(f"Corporate crypto vaults in fabric: {len(vaults)}")
    for v in vaults[:10]:
        print(f"  {v['id'][:30]:30s} | {(v['vault_name'] or '')[:40]:40s} | {v['currency']} | {v['balance']}")

    # Import to CRM as VAULT_CRYPTO type
    imported = 0
    for v in vaults:
        try:
            await crm.execute("""
                INSERT INTO crm_vaults (vault_id, name, vault_type, currency, balance, status, created_at)
                VALUES ($1, $2, 'VAULT_CRYPTO', $3, $4, 'ACTIVE', $5)
                ON CONFLICT (vault_id) DO UPDATE SET balance = EXCLUDED.balance, vault_type = 'VAULT_CRYPTO', updated_at = NOW()
            """, v['id'], v['vault_name'] or f"Crypto Vault {v['id'][:12]}",
                v['currency'] or 'BTC', v['balance'] or 0,
                v['created_at'])
            imported += 1
        except:
            pass

    # Also get all non-crypto vaults that are corporate (high balance, corporate custodian)
    corp_vaults = await fab.fetch("""
        SELECT id, vault_name, vault_type, currency, balance, custodian, created_at
        FROM vaults
        WHERE balance > 100000000
           OR custodian ILIKE '%corporate%'
           OR custodian ILIKE '%enterprise%'
           OR vault_name ILIKE '%corporate%'
           OR vault_name ILIKE '%enterprise%'
           OR vault_name ILIKE '%master%'
        ORDER BY balance DESC
    """)
    print(f"\nCorporate high-value vaults: {len(corp_vaults)}")
    corp_imported = 0
    for v in corp_vaults:
        vtype = 'VAULT_CRYPTO' if v['currency'] in ('BTC','ETH','USDT','USDC','XRP','KORE') else 'VAULT_FIAT'
        try:
            await crm.execute("""
                INSERT INTO crm_vaults (vault_id, name, vault_type, currency, balance, status, created_at)
                VALUES ($1, $2, $3, $4, $5, 'ACTIVE', $6)
                ON CONFLICT (vault_id) DO UPDATE SET balance = EXCLUDED.balance, updated_at = NOW()
            """, v['id'], v['vault_name'] or f"Corporate Vault {v['id'][:12]}",
                vtype, v['currency'] or 'USD', v['balance'] or 0, v['created_at'])
            corp_imported += 1
        except:
            pass

    total = await crm.fetchval("SELECT COUNT(*) FROM crm_vaults")
    crypto_count = await crm.fetchval("SELECT COUNT(*) FROM crm_vaults WHERE vault_type = 'VAULT_CRYPTO'")
    print(f"\nImported: {imported} crypto + {corp_imported} corporate")
    print(f"CRM vaults total: {total} (crypto: {crypto_count})")

    await crm.close()
    await fab.close()
    print("\n Done.")

asyncio.run(main())
