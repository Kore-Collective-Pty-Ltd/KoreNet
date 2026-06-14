"""Import all crypto vaults, wallets, and transactions from korenet_fabric into CRM."""
import asyncio
import asyncpg
import uuid
from datetime import datetime, timezone

PG_CRM = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
PG_FABRIC = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_fabric', ssl='require')


async def main():
    crm = await asyncpg.connect(**PG_CRM)
    fab = await asyncpg.connect(**PG_FABRIC)

    print("Connected to both DBs")
    print(f"CRM before: wallets={await crm.fetchval('SELECT COUNT(*) FROM crm_wallets')}, "
          f"vaults={await crm.fetchval('SELECT COUNT(*) FROM crm_vaults')}, "
          f"crypto_txs={await crm.fetchval('SELECT COUNT(*) FROM crm_crypto_transactions')}")

    # ─── 1. Import vaults from fabric (lowercase table) ────────────────────
    vaults_imported = 0
    try:
        fab_vaults = await fab.fetch("""
            SELECT vault_id, vault_name, vault_type, currency, balance, status, created_at
            FROM vaults ORDER BY created_at
        """)
        print(f"\nFabric vaults table: {len(fab_vaults)} rows")
        for v in fab_vaults:
            try:
                await crm.execute("""
                    INSERT INTO crm_vaults (vault_id, name, vault_type, currency, balance, status, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    ON CONFLICT (vault_id) DO UPDATE SET balance = EXCLUDED.balance, status = EXCLUDED.status, updated_at = NOW()
                """, v['vault_id'], v['vault_name'], v['vault_type'] or 'VAULT_FIAT',
                    v['currency'] or 'USD', v['balance'] or 0, v['status'] or 'ACTIVE',
                    v['created_at'] or datetime.now(timezone.utc))
                vaults_imported += 1
            except Exception as e:
                if 'duplicate' not in str(e).lower() and 'unique' not in str(e).lower():
                    pass
    except Exception as e:
        print(f"  vaults error: {e}")

    # ─── 2. Import vault_balances ───────────────────────────────────────────
    vb_imported = 0
    try:
        vb_rows = await fab.fetch("SELECT vault_id, currency, balance, updated_at FROM vault_balances")
        print(f"Fabric vault_balances: {len(vb_rows)} rows")
        for vb in vb_rows:
            try:
                await crm.execute("""
                    INSERT INTO crm_vaults (name, vault_type, currency, balance, status, created_at)
                    VALUES ($1, $2, $3, $4, 'ACTIVE', NOW())
                """, f"Vault {vb['vault_id']}", 'VAULT_FIAT', vb['currency'] or 'USD', vb['balance'] or 0)
                vb_imported += 1
            except:
                pass
    except Exception as e:
        print(f"  vault_balances error: {e}")

    # ─── 3. Import crypto_wallets ───────────────────────────────────────────
    wallets_imported = 0
    try:
        fab_wallets = await fab.fetch("""
            SELECT wallet_address, wallet_type, network, currency, balance, label, status, created_at
            FROM crypto_wallets ORDER BY created_at
        """)
        print(f"Fabric crypto_wallets: {len(fab_wallets)} rows")
        for w in fab_wallets:
            try:
                await crm.execute("""
                    INSERT INTO crm_wallets (wallet_address, wallet_type, network, currency, balance, label, status, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    ON CONFLICT (wallet_address) DO UPDATE SET balance = EXCLUDED.balance, status = EXCLUDED.status, updated_at = NOW()
                """, w['wallet_address'], w['wallet_type'] or 'CRYPTO', w['network'] or 'ethereum',
                    w['currency'] or 'ETH', w['balance'] or 0, w['label'],
                    w['status'] or 'ACTIVE', w['created_at'] or datetime.now(timezone.utc))
                wallets_imported += 1
            except:
                pass
    except Exception as e:
        print(f"  crypto_wallets error: {e}")

    # ─── 4. Import crypto_transactions ──────────────────────────────────────
    txs_imported = 0
    try:
        fab_txs = await fab.fetch("""
            SELECT tx_hash, tx_type, wallet_address, asset, amount, network,
                   counterparty_address, gas_fee, block_number, status, confirmed_at, created_at
            FROM crypto_transactions ORDER BY created_at LIMIT 500
        """)
        print(f"Fabric crypto_transactions: {len(fab_txs)} rows")
        for tx in fab_txs:
            try:
                await crm.execute("""
                    INSERT INTO crm_crypto_transactions
                        (tx_hash, tx_type, wallet_address, asset, currency, amount, network,
                         counterparty_address, gas_fee, block_number, status, confirmed_at, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
                    ON CONFLICT (tx_hash) DO NOTHING
                """, tx['tx_hash'], tx['tx_type'], tx['wallet_address'], tx['asset'],
                    tx['asset'], tx['amount'], tx['network'], tx['counterparty_address'],
                    tx['gas_fee'], tx['block_number'], tx['status'] or 'CONFIRMED',
                    tx['confirmed_at'], tx['created_at'])
                txs_imported += 1
            except:
                pass
    except Exception as e:
        print(f"  crypto_transactions error: {e}")

    # ─── 5. Import crypto_balances ──────────────────────────────────────────
    bal_imported = 0
    try:
        fab_bals = await fab.fetch("SELECT * FROM crypto_balances LIMIT 200")
        print(f"Fabric crypto_balances: {len(fab_bals)} rows")
        # Add as wallets with balance
        for b in fab_bals:
            keys = list(b.keys())
            addr = b.get('wallet_address') or b.get('address') or b.get('account_id', '')
            currency = b.get('currency') or b.get('asset') or 'ETH'
            balance = b.get('balance') or b.get('available') or 0
            if addr:
                try:
                    await crm.execute("""
                        INSERT INTO crm_wallets (wallet_address, wallet_type, network, currency, balance, status)
                        VALUES ($1, 'CRYPTO', 'multi', $2, $3, 'ACTIVE')
                        ON CONFLICT (wallet_address) DO UPDATE SET balance = EXCLUDED.balance, updated_at = NOW()
                    """, str(addr), currency, balance)
                    bal_imported += 1
                except:
                    pass
    except Exception as e:
        print(f"  crypto_balances error: {e}")

    # ─── 6. Import blockchain_transactions ──────────────────────────────────
    btx_imported = 0
    try:
        btxs = await fab.fetch("SELECT * FROM blockchain_transactions LIMIT 300")
        print(f"Fabric blockchain_transactions: {len(btxs)} rows")
        for tx in btxs:
            tx_hash = tx.get('tx_hash') or tx.get('transaction_hash') or str(uuid.uuid4())
            try:
                await crm.execute("""
                    INSERT INTO crm_crypto_transactions
                        (tx_hash, tx_type, asset, currency, amount, network, status, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    ON CONFLICT (tx_hash) DO NOTHING
                """, tx_hash, tx.get('tx_type') or tx.get('type') or 'TRANSFER',
                    tx.get('asset') or tx.get('currency') or 'ETH',
                    tx.get('currency') or 'ETH',
                    tx.get('amount') or tx.get('value') or 0,
                    tx.get('network') or tx.get('chain') or 'ethereum',
                    tx.get('status') or 'CONFIRMED',
                    tx.get('created_at') or datetime.now(timezone.utc))
                btx_imported += 1
            except:
                pass
    except Exception as e:
        print(f"  blockchain_transactions error: {e}")

    # ─── 7. Import crypto_staking_records ───────────────────────────────────
    stk_imported = 0
    try:
        stk = await fab.fetch("SELECT * FROM crypto_staking_records LIMIT 100")
        print(f"Fabric crypto_staking_records: {len(stk)} rows")
        for s in stk:
            try:
                await crm.execute("""
                    INSERT INTO crm_crypto_transactions
                        (tx_hash, tx_type, asset, currency, amount, network, status, notes, created_at)
                    VALUES ($1, 'STAKE', $2, $3, $4, $5, $6, $7, $8)
                    ON CONFLICT (tx_hash) DO NOTHING
                """, f"STAKE-{uuid.uuid4().hex[:12]}",
                    s.get('asset') or s.get('token') or 'ETH',
                    s.get('currency') or s.get('asset') or 'ETH',
                    s.get('amount') or s.get('staked_amount') or 0,
                    s.get('network') or 'ethereum',
                    s.get('status') or 'STAKED',
                    f"Staking reward: {s.get('reward_amount', 0)}",
                    s.get('created_at') or datetime.now(timezone.utc))
                stk_imported += 1
            except:
                pass
    except Exception as e:
        print(f"  crypto_staking_records error: {e}")

    # ─── SUMMARY ───────────────────────────────────────────────────────────
    print(f"\n{'='*60}")
    print(f"IMPORT COMPLETE:")
    print(f"  Vaults imported: {vaults_imported} + {vb_imported} vault_balances")
    print(f"  Wallets imported: {wallets_imported} + {bal_imported} from balances")
    print(f"  Crypto transactions: {txs_imported} + {btx_imported} blockchain + {stk_imported} staking")
    print(f"\nCRM AFTER:")
    print(f"  crm_wallets: {await crm.fetchval('SELECT COUNT(*) FROM crm_wallets')}")
    print(f"  crm_vaults: {await crm.fetchval('SELECT COUNT(*) FROM crm_vaults')}")
    print(f"  crm_crypto_transactions: {await crm.fetchval('SELECT COUNT(*) FROM crm_crypto_transactions')}")

    await crm.close()
    await fab.close()
    print("\n✓ Done.")

asyncio.run(main())
