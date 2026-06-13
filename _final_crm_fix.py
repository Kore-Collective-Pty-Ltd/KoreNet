"""Final fix: import vaults + instruments with UUID5 conversion for non-UUID IDs."""
import asyncio
import asyncpg
import uuid
from datetime import datetime, timezone

PG = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', ssl='require')

def to_uuid(val):
    """Convert any ID to UUID - if it's already a UUID keep it, otherwise uuid5."""
    if val is None:
        return uuid.uuid4()
    s = str(val)
    try:
        return uuid.UUID(s)
    except (ValueError, AttributeError):
        return uuid.uuid5(uuid.NAMESPACE_DNS, s)

async def main():
    crm = await asyncpg.connect(database='korenet_crm', **PG)
    fabric = await asyncpg.connect(database='korenet_fabric', **PG)
    
    # 1. Vaults - convert non-UUID IDs
    print("--- Importing ALL Vaults ---")
    vaults = await fabric.fetch('SELECT "Id","VaultName","Balance","Currency","Custodian","OwnerId","VaultType","IsLocked","CreatedAt" FROM public."Vaults" ORDER BY "CreatedAt"')
    print(f"  Fabric Vaults: {len(vaults)}")
    imported = 0
    for v in vaults:
        vid = to_uuid(v['Id'])
        try:
            await crm.execute("""
                INSERT INTO crm_vaults (id, vault_id, name, vault_type, currency, balance, status, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (id) DO UPDATE SET balance=$6, status=$7
            """,
                vid, str(v['Id'])[:16], v['VaultName'] or f"Vault-{str(v['Id'])[:12]}",
                v['VaultType'] or 'SOVEREIGN', v['Currency'] or 'USD',
                float(v['Balance'] or 0),
                'LOCKED' if v['IsLocked'] else 'ACTIVE',
                v['CreatedAt'] or datetime.now(timezone.utc)
            )
            imported += 1
        except Exception as e:
            if imported < 2:
                print(f"    first err: {e}")
    print(f"  Imported: {imported}")
    
    # snake_case vaults
    vaults2 = await fabric.fetch("SELECT id, owner_id, balance, currency, custodian, vault_type, is_locked, created_at FROM public.vaults ORDER BY created_at LIMIT 10000")
    print(f"  snake vaults: {len(vaults2)}")
    imp2 = 0
    for v in vaults2:
        vid = to_uuid(v['id'])
        try:
            await crm.execute("""
                INSERT INTO crm_vaults (id, vault_id, name, vault_type, currency, balance, status, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (id) DO UPDATE SET balance=$6, status=$7
            """,
                vid, str(v['id'])[:16], f"Vault-{str(v['id'])[:8]}",
                v['vault_type'] or 'STANDARD', v['currency'] or 'USD',
                float(v['balance'] or 0),
                'LOCKED' if v['is_locked'] else 'ACTIVE',
                v['created_at'] or datetime.now(timezone.utc)
            )
            imp2 += 1
        except:
            pass
    print(f"  Imported snake: {imp2}")
    
    # 2. Instruments from instrument_registry
    print("\n--- Importing Instruments ---")
    instruments = await fabric.fetch("""
        SELECT id, isin, instrument_type, face_value, currency,
               maturity_date, status, is_certified, created_at
        FROM public.instrument_registry ORDER BY created_at LIMIT 5000
    """)
    print(f"  Fabric instruments: {len(instruments)}")
    imp_inst = 0
    for i in instruments:
        iid = to_uuid(i['id'])
        isin = i['isin'] or ''
        name = f"{i['instrument_type'] or 'INSTR'} {isin[:12] or str(i['id'])[:8]}"
        try:
            await crm.execute("""
                INSERT INTO crm_instruments (id, instrument_id, name, instrument_type, currency, face_value,
                    maturity_date, isin, status, sovereign_certified, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ON CONFLICT (id) DO UPDATE SET status=$9, sovereign_certified=$10
            """,
                iid, str(i['id'])[:16], name,
                i['instrument_type'] or 'NCD', i['currency'] or 'ZAR',
                float(i['face_value'] or 0),
                i['maturity_date'], isin,
                i['status'] or 'ACTIVE', i['is_certified'] or False,
                i['created_at'] or datetime.now(timezone.utc)
            )
            imp_inst += 1
        except Exception as e:
            if imp_inst < 2:
                print(f"    first err: {e}")
    print(f"  Imported: {imp_inst}")
    
    # 3. Bonds
    print("\n--- Importing Bonds ---")
    try:
        bonds = await fabric.fetch("""
            SELECT id, bond_id, bond_type, face_value, currency, beneficiary,
                   counterparty, guarantor, status, issue_date, maturity_date, is_active
            FROM public.bond_records ORDER BY issue_date LIMIT 5000
        """)
        print(f"  Fabric bonds: {len(bonds)}")
        imp_b = 0
        for b in bonds:
            bid = to_uuid(b['id'])
            name = f"{b['bond_type'] or 'BOND'} {str(b['bond_id'] or b['id'])[:12]}"
            try:
                await crm.execute("""
                    INSERT INTO crm_instruments (id, instrument_id, name, instrument_type, currency, face_value,
                        maturity_date, status, sovereign_certified, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                    ON CONFLICT (id) DO NOTHING
                """,
                    bid, str(b['bond_id'] or b['id'])[:16], name,
                    b['bond_type'] or 'SOVEREIGN_BOND', b['currency'] or 'USD',
                    float(b['face_value'] or 0),
                    b['maturity_date'], b['status'] or 'ACTIVE',
                    True, b['issue_date'] or datetime.now(timezone.utc)
                )
                imp_b += 1
            except:
                pass
        print(f"  Imported: {imp_b}")
    except Exception as e:
        print(f"  err: {e}")
    
    # 4. NCDs
    print("\n--- Importing NCDs ---")
    try:
        ncds = await fabric.fetch("""
            SELECT id, isin, issuer_name, face_value, currency, issue_date, maturity_date, status
            FROM public.ncd_issuances ORDER BY issue_date LIMIT 5000
        """)
        print(f"  Fabric NCDs: {len(ncds)}")
        imp_n = 0
        for n in ncds:
            nid = to_uuid(n['id'])
            name = f"NCD {n['isin'] or str(n['id'])[:12]}"
            try:
                await crm.execute("""
                    INSERT INTO crm_instruments (id, instrument_id, name, instrument_type, currency, face_value,
                        maturity_date, isin, status, sovereign_certified, issuer, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                    ON CONFLICT (id) DO NOTHING
                """,
                    nid, str(n['id'])[:16], name,
                    'NCD', n['currency'] or 'ZAR',
                    float(n['face_value'] or 0),
                    n['maturity_date'], n['isin'],
                    n['status'] or 'ACTIVE', True,
                    n['issuer_name'], n['issue_date'] or datetime.now(timezone.utc)
                )
                imp_n += 1
            except:
                pass
        print(f"  Imported: {imp_n}")
    except Exception as e:
        print(f"  err: {e}")
    
    # 5. T-Bills
    print("\n--- Importing T-Bills ---")
    try:
        tbills = await fabric.fetch("""
            SELECT id, isin, face_value, currency, issue_date, maturity_date, status
            FROM public.tbill_issuances ORDER BY issue_date LIMIT 5000
        """)
        print(f"  Fabric T-Bills: {len(tbills)}")
        imp_t = 0
        for t in tbills:
            tid = to_uuid(t['id'])
            name = f"T-BILL {t['isin'] or str(t['id'])[:12]}"
            try:
                await crm.execute("""
                    INSERT INTO crm_instruments (id, instrument_id, name, instrument_type, currency, face_value,
                        maturity_date, isin, status, sovereign_certified, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                    ON CONFLICT (id) DO NOTHING
                """,
                    tid, str(t['id'])[:16], name,
                    'TREASURY_BILL', t['currency'] or 'ZAR',
                    float(t['face_value'] or 0),
                    t['maturity_date'], t['isin'],
                    t['status'] or 'ACTIVE', True,
                    t['issue_date'] or datetime.now(timezone.utc)
                )
                imp_t += 1
            except:
                pass
        print(f"  Imported: {imp_t}")
    except Exception as e:
        print(f"  err: {e}")
    
    # 6. Nostro accounts (column is nostro_id not id)
    print("\n--- Importing Nostro Accounts ---")
    try:
        nos_cols = await fabric.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='nostro_accounts' AND table_schema='public' ORDER BY ordinal_position")
        print(f"  nostro_accounts columns: {[c['column_name'] for c in nos_cols]}")
        nos = await fabric.fetch("SELECT * FROM public.nostro_accounts LIMIT 100")
        print(f"  Fabric nostro_accounts: {len(nos)}")
        for n in nos:
            nid = to_uuid(dict(n).get('nostro_id') or dict(n).get('id') or str(uuid.uuid4()))
            try:
                await crm.execute("""
                    INSERT INTO crm_nostro_accounts (id, nostro_ref, account_number, bank_name, swift_bic, currency, balance, status, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, NOW())
                    ON CONFLICT (id) DO UPDATE SET balance=$7
                """,
                    nid, str(dict(n).get('nostro_id',''))[:16],
                    dict(n).get('account_number',''), dict(n).get('bank_name',''),
                    dict(n).get('swift_bic',''), dict(n).get('currency','USD'),
                    float(dict(n).get('balance',0) or 0),
                    'ACTIVE' if dict(n).get('is_active', True) else 'INACTIVE'
                )
            except:
                pass
        print(f"  Done")
    except Exception as e:
        print(f"  err: {e}")
    
    # Final
    print("\n=== FINAL CRM STATE ===")
    for tbl in ['crm_accounts','crm_payments','crm_instruments','crm_crypto_transactions',
                'crm_wallets','crm_vaults','crm_nostro_accounts','crm_vostro_accounts',
                'crm_treasuries','crm_cards','crm_payroll_employees','crm_employee_benefits']:
        n = await crm.fetchval(f"SELECT COUNT(*) FROM {tbl}")
        print(f"  {tbl}: {n}")
    
    total = await crm.fetchval("SELECT SUM(c) FROM (SELECT COUNT(*) c FROM crm_accounts UNION ALL SELECT COUNT(*) FROM crm_payments UNION ALL SELECT COUNT(*) FROM crm_instruments UNION ALL SELECT COUNT(*) FROM crm_vaults UNION ALL SELECT COUNT(*) FROM crm_wallets) x")
    print(f"\n  TOTAL key records: {total}")
    
    await crm.close()
    await fabric.close()
    print("\nDone.")

asyncio.run(main())
