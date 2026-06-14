"""Import vaults + instruments from fabric into CRM using correct schema."""
import asyncio
import asyncpg
import uuid
from datetime import datetime, timezone

PG = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', ssl='require')

async def main():
    crm = await asyncpg.connect(database='korenet_crm', **PG)
    fabric = await asyncpg.connect(database='korenet_fabric', **PG)
    
    # 1. Import Vaults (PascalCase) → crm_vaults
    # crm_vaults: id, vault_id, name, vault_type, currency, balance, instrument_id, instrument_name, beneficiary_id, paired_vault_id, is_tokenised, status, created_at, updated_at
    print("--- Importing Vaults ---")
    vaults = await fabric.fetch('SELECT "Id","VaultName","Balance","Currency","Custodian","OwnerId","VaultType","IsLocked","CreatedAt" FROM public."Vaults" ORDER BY "CreatedAt"')
    print(f"  Fabric Vaults (PascalCase): {len(vaults)}")
    imported = 0
    for v in vaults:
        vid = v['Id']
        try:
            await crm.execute("""
                INSERT INTO crm_vaults (id, vault_id, name, vault_type, currency, balance, status, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (id) DO UPDATE SET balance=$6, status=$7
            """,
                vid, str(vid)[:16], v['VaultName'] or f"Vault-{str(vid)[:8]}",
                v['VaultType'] or 'SOVEREIGN', v['Currency'] or 'USD',
                float(v['Balance'] or 0),
                'LOCKED' if v['IsLocked'] else 'ACTIVE',
                v['CreatedAt'] or datetime.now(timezone.utc)
            )
            imported += 1
        except Exception as e:
            if imported < 3:
                print(f"    err: {e}")
    print(f"  Imported: {imported}")
    
    # Also snake_case vaults
    vaults2 = await fabric.fetch("SELECT id, owner_id, balance, currency, custodian, vault_type, is_locked, created_at FROM public.vaults ORDER BY created_at LIMIT 10000")
    print(f"  Fabric vaults (snake): {len(vaults2)}")
    imported2 = 0
    for v in vaults2:
        try:
            await crm.execute("""
                INSERT INTO crm_vaults (id, vault_id, name, vault_type, currency, balance, status, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (id) DO UPDATE SET balance=$6, status=$7
            """,
                v['id'], str(v['id'])[:16], f"Vault-{str(v['id'])[:8]}",
                v['vault_type'] or 'STANDARD', v['currency'] or 'USD',
                float(v['balance'] or 0),
                'LOCKED' if v['is_locked'] else 'ACTIVE',
                v['created_at'] or datetime.now(timezone.utc)
            )
            imported2 += 1
        except:
            pass
    print(f"  Imported snake vaults: {imported2}")
    
    # 2. Import instruments
    # crm_instruments: id, instrument_id, name, instrument_type, issuer_entity_id, beneficiary_id, currency, face_value, maturity_date, isin, ...status, sovereign_certified...
    print("\n--- Importing Instruments ---")
    instruments = await fabric.fetch("""
        SELECT id, isin, instrument_type, face_value, currency,
               maturity_date, status, is_certified, settlement_status, created_at
        FROM public.instrument_registry
        ORDER BY created_at LIMIT 5000
    """)
    print(f"  Fabric instrument_registry: {len(instruments)}")
    imported_inst = 0
    for i in instruments:
        isin = i['isin'] or ''
        name = f"{i['instrument_type'] or 'INSTRUMENT'} {isin[:12]}"
        try:
            await crm.execute("""
                INSERT INTO crm_instruments (id, instrument_id, name, instrument_type, currency, face_value,
                    maturity_date, isin, status, sovereign_certified, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ON CONFLICT (id) DO UPDATE SET status=$9, sovereign_certified=$10
            """,
                i['id'], str(i['id'])[:16], name,
                i['instrument_type'] or 'NCD', i['currency'] or 'ZAR',
                float(i['face_value'] or 0),
                i['maturity_date'], isin,
                i['status'] or 'ACTIVE', i['is_certified'] or False,
                i['created_at'] or datetime.now(timezone.utc)
            )
            imported_inst += 1
        except Exception as e:
            if imported_inst < 3:
                print(f"    err: {e}")
    print(f"  Imported instruments: {imported_inst}")
    
    # 3. Import bonds
    print("\n--- Importing Bonds ---")
    try:
        bonds = await fabric.fetch("""
            SELECT id, bond_id, bond_type, face_value, currency, beneficiary,
                   counterparty, guarantor, status, issue_date, maturity_date, is_active
            FROM public.bond_records ORDER BY issue_date LIMIT 5000
        """)
        print(f"  Fabric bond_records: {len(bonds)}")
        imported_bonds = 0
        for b in bonds:
            name = f"{b['bond_type'] or 'BOND'} {str(b['bond_id'] or b['id'])[:12]}"
            try:
                await crm.execute("""
                    INSERT INTO crm_instruments (id, instrument_id, name, instrument_type, currency, face_value,
                        maturity_date, status, sovereign_certified, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                    ON CONFLICT (id) DO NOTHING
                """,
                    b['id'], str(b['bond_id'] or b['id'])[:16], name,
                    b['bond_type'] or 'SOVEREIGN_BOND', b['currency'] or 'USD',
                    float(b['face_value'] or 0),
                    b['maturity_date'], b['status'] or 'ACTIVE',
                    True, b['issue_date'] or datetime.now(timezone.utc)
                )
                imported_bonds += 1
            except:
                pass
        print(f"  Imported bonds: {imported_bonds}")
    except Exception as e:
        print(f"  Bonds err: {e}")
    
    # 4. Import NCDs
    print("\n--- Importing NCDs ---")
    try:
        ncds = await fabric.fetch("""
            SELECT id, isin, issuer_name, face_value, currency, issue_date, maturity_date, status
            FROM public.ncd_issuances ORDER BY issue_date LIMIT 5000
        """)
        print(f"  Fabric ncd_issuances: {len(ncds)}")
        imported_ncds = 0
        for n in ncds:
            name = f"NCD {n['isin'] or str(n['id'])[:12]}"
            try:
                await crm.execute("""
                    INSERT INTO crm_instruments (id, instrument_id, name, instrument_type, currency, face_value,
                        maturity_date, isin, status, sovereign_certified, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                    ON CONFLICT (id) DO NOTHING
                """,
                    n['id'], str(n['id'])[:16], name,
                    'NCD', n['currency'] or 'ZAR',
                    float(n['face_value'] or 0),
                    n['maturity_date'], n['isin'],
                    n['status'] or 'ACTIVE', True,
                    n['issue_date'] or datetime.now(timezone.utc)
                )
                imported_ncds += 1
            except:
                pass
        print(f"  Imported NCDs: {imported_ncds}")
    except Exception as e:
        print(f"  NCDs err: {e}")
    
    # 5. Import wallets → crm_wallets
    # crm_wallets: id, wallet_address, wallet_type, network, currency, balance, beneficiary_id, label, status, created_at
    print("\n--- Importing Wallets ---")
    try:
        wallets = await fabric.fetch("""
            SELECT id, wallet_id, user_id, wallet_name, wallet_type, chain_id,
                   address, status, is_active, vault_id, created_at
            FROM public.crypto_wallets ORDER BY created_at LIMIT 10000
        """)
        print(f"  Fabric crypto_wallets: {len(wallets)}")
        for w in wallets:
            try:
                await crm.execute("""
                    INSERT INTO crm_wallets (id, wallet_address, wallet_type, network, currency, balance, label, status, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                    ON CONFLICT (id) DO UPDATE SET status=$8
                """,
                    w['id'], w['address'] or '0x0000', w['wallet_type'] or 'HOT',
                    w['chain_id'] or 'ethereum', 'USD', 0.0,
                    w['wallet_name'] or f"Wallet-{w['wallet_id']}",
                    w['status'] or 'ACTIVE', w['created_at'] or datetime.now(timezone.utc)
                )
            except:
                pass
        print(f"  Done")
    except Exception as e:
        print(f"  Wallets err: {e}")
    
    # 6. Import nostro_accounts → crm_nostro_accounts
    # crm_nostro_accounts: id, nostro_ref, account_number, bank_name, swift_bic, currency, balance, credit_line, account_type, correspondent_bank, beneficiary_id, bank_entity_id, relationship_manager, status
    print("\n--- Importing Nostro Accounts ---")
    try:
        nos = await fabric.fetch("""
            SELECT nostro_id, bank_name, account_name, account_number, currency, swift_bic,
                   country, balance, status, is_active
            FROM public.nostro_accounts ORDER BY nostro_id LIMIT 10000
        """)
        print(f"  Fabric nostro_accounts: {len(nos)}")
        for n in nos:
            nid = uuid.uuid5(uuid.NAMESPACE_DNS, str(n['nostro_id']))
            try:
                await crm.execute("""
                    INSERT INTO crm_nostro_accounts (id, nostro_ref, account_number, bank_name, swift_bic, currency, balance, status, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, NOW())
                    ON CONFLICT (id) DO UPDATE SET balance=$7, status=$8
                """,
                    nid, str(n['nostro_id'])[:16], n['account_number'] or '',
                    n['bank_name'] or '', n['swift_bic'] or '',
                    n['currency'] or 'USD', float(n['balance'] or 0),
                    'ACTIVE' if n['is_active'] else 'INACTIVE'
                )
            except:
                pass
        print(f"  Done")
    except Exception as e:
        print(f"  Nostro accounts err: {e}")
    
    # Final
    print("\n=== FINAL CRM STATE ===")
    for tbl in ['crm_accounts','crm_payments','crm_instruments','crm_crypto_transactions',
                'crm_wallets','crm_vaults','crm_nostro_accounts','crm_vostro_accounts',
                'crm_treasuries','crm_cards','crm_payroll_employees','crm_employee_benefits',
                'crm_liquidity_positions','crm_contacts','crm_beneficiaries','crm_bank_entities']:
        n = await crm.fetchval(f"SELECT COUNT(*) FROM {tbl}")
        print(f"  {tbl}: {n}")
    
    await crm.close()
    await fabric.close()
    print("\nDone.")

asyncio.run(main())
