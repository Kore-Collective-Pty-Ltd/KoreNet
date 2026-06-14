"""Import crypto vaults and wallets from korenet_fabric into CRM using correct schemas."""
import asyncio
import asyncpg
import uuid
from datetime import datetime, timezone

PG_CRM = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
PG_FABRIC = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')


async def main():
    crm = await asyncpg.connect(**PG_CRM)
    fab = await asyncpg.connect(**PG_FABRIC)
    print("Connected.")

    # ─── 1. Import 143 vaults from fabric ──────────────────────────────────
    fab_vaults = await fab.fetch("SELECT id, vault_name, vault_type, currency, balance, custodian, jurisdiction, created_at FROM vaults")
    print(f"\nFabric vaults: {len(fab_vaults)}")
    vaults_imported = 0
    for v in fab_vaults:
        vault_id = v['id']
        name = v['vault_name'] or f"Vault {vault_id}"
        vtype_raw = str(v['vault_type'] or '1')
        vtype_map = {'1': 'VAULT_FIAT', '2': 'VAULT_CRYPTO', '3': 'VAULT_GOLD', '4': 'VAULT_BONDS', '5': 'VAULT_ESCROW'}
        vtype = vtype_map.get(vtype_raw, 'VAULT_FIAT')
        currency = v['currency'] or 'USD'
        balance = v['balance'] or 0
        try:
            await crm.execute("""
                INSERT INTO crm_vaults (vault_id, name, vault_type, currency, balance, status, created_at)
                VALUES ($1, $2, $3, $4, $5, 'ACTIVE', $6)
                ON CONFLICT (vault_id) DO UPDATE SET balance = EXCLUDED.balance, updated_at = NOW()
            """, vault_id, name, vtype, currency, balance, v['created_at'] or datetime.now(timezone.utc))
            vaults_imported += 1
        except:
            pass
    print(f"  Vaults imported/updated: {vaults_imported}")

    # ─── 2. Import 3 crypto_wallets from fabric ────────────────────────────
    fab_wallets = await fab.fetch("SELECT wallet_id, user_id, wallet_name, wallet_type, chain_id, address, supported_networks, status, vault_id, created_at FROM crypto_wallets")
    print(f"\nFabric crypto_wallets: {len(fab_wallets)}")
    wallets_imported = 0
    for w in fab_wallets:
        addr = w['address'] or w['wallet_id']
        network = 'korechain' if '7777' in str(w['chain_id'] or '') else 'ethereum'
        try:
            await crm.execute("""
                INSERT INTO crm_wallets (wallet_address, wallet_type, network, currency, balance, beneficiary_id, label, status, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, 'ACTIVE', $8)
                ON CONFLICT (wallet_address) DO UPDATE SET status = 'ACTIVE', updated_at = NOW()
            """, addr, w['wallet_type'] or 'CRYPTO', network, 'KORE',
                0, w['user_id'], w['wallet_name'] or f"Wallet {w['wallet_id']}",
                w['created_at'] or datetime.now(timezone.utc))
            wallets_imported += 1
        except:
            pass
    print(f"  Wallets imported: {wallets_imported}")

    # ─── 3. Also pull TreasuryWhitelistedWallets ───────────────────────────
    tww_imported = 0
    try:
        tww = await fab.fetch('SELECT * FROM "TreasuryWhitelistedWallets"')
        print(f"\nTreasuryWhitelistedWallets: {len(tww)}")
        for w in tww:
            keys = list(w.keys())
            addr = w.get('wallet_address') or w.get('address') or w.get('WalletAddress') or str(w[keys[1]] if len(keys) > 1 else uuid.uuid4())
            try:
                await crm.execute("""
                    INSERT INTO crm_wallets (wallet_address, wallet_type, network, currency, balance, label, status)
                    VALUES ($1, 'TREASURY', 'multi', 'USD', 0, $2, 'ACTIVE')
                    ON CONFLICT (wallet_address) DO NOTHING
                """, str(addr), f"Treasury Whitelisted - {addr[:20]}")
                tww_imported += 1
            except:
                pass
    except Exception as e:
        print(f"  TWW error: {e}")
    print(f"  Treasury wallets imported: {tww_imported}")

    # ─── SUMMARY ───────────────────────────────────────────────────────────
    print(f"\n{'='*60}")
    print(f"CRM AFTER IMPORT:")
    print(f"  crm_wallets: {await crm.fetchval('SELECT COUNT(*) FROM crm_wallets')}")
    print(f"  crm_vaults: {await crm.fetchval('SELECT COUNT(*) FROM crm_vaults')}")
    print(f"  crm_crypto_transactions: {await crm.fetchval('SELECT COUNT(*) FROM crm_crypto_transactions')}")

    await crm.close()
    await fab.close()
    print("\n✓ Done.")

asyncio.run(main())
