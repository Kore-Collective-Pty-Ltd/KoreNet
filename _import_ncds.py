import asyncio, asyncpg, uuid
from datetime import datetime, timezone

def to_uuid(val):
    s = str(val)
    try: return uuid.UUID(s)
    except: return uuid.uuid5(uuid.NAMESPACE_DNS, s)

PG = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', ssl='require')

async def go():
    crm = await asyncpg.connect(database='korenet_crm', **PG)
    fabric = await asyncpg.connect(database='korenet_fabric', **PG)
    
    cols = await fabric.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='ncd_issuances' ORDER BY ordinal_position")
    print(f"ncd_issuances cols: {[c['column_name'] for c in cols[:20]]}")
    
    ncds = await fabric.fetch("SELECT id, instrument_name, bank_name, country_name, currency, face_value_usd, maturity_date, isin FROM public.ncd_issuances LIMIT 5000")
    print(f"NCDs: {len(ncds)}")
    imp = 0
    for n in ncds:
        nid = to_uuid(n['id'])
        isin = n['isin'] or ''
        name = n['instrument_name'] or f"NCD {isin or str(n['id'])[:12]}"
        try:
            await crm.execute(
                "INSERT INTO crm_instruments (id, instrument_id, name, instrument_type, currency, face_value, maturity_date, isin, status, sovereign_certified, issuer, created_at) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12) ON CONFLICT (id) DO NOTHING",
                nid, str(n['id'])[:16], name, 'NCD', n['currency'] or 'ZAR',
                float(n['face_value_usd'] or 0), n['maturity_date'], isin,
                'ACTIVE', True, n['bank_name'],
                datetime.now(timezone.utc)
            )
            imp += 1
        except:
            pass
    print(f"Imported NCDs: {imp}")
    
    # Also update nostro_accounts with correct columns
    nos = await fabric.fetch("SELECT nostro_account_id, vault_id, bank_name, swift_code, account_number, currency, current_balance, status, is_active FROM public.nostro_accounts LIMIT 200")
    print(f"\nNostro accounts: {len(nos)}")
    for n in nos:
        nid = to_uuid(n['nostro_account_id'])
        try:
            await crm.execute(
                "INSERT INTO crm_nostro_accounts (id, nostro_ref, account_number, bank_name, swift_bic, currency, balance, status, created_at) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,NOW()) ON CONFLICT (id) DO UPDATE SET balance=$7",
                nid, str(n['nostro_account_id'])[:16], n['account_number'] or '',
                n['bank_name'] or '', n['swift_code'] or '', n['currency'] or 'USD',
                float(n['current_balance'] or 0),
                'ACTIVE' if n['is_active'] else 'INACTIVE'
            )
        except:
            pass
    print("Done nostro")
    
    # Final counts
    print("\n=== FINAL STATE ===")
    for tbl in ['crm_accounts','crm_payments','crm_instruments','crm_vaults','crm_nostro_accounts','crm_wallets','crm_crypto_transactions']:
        cnt = await crm.fetchval(f"SELECT COUNT(*) FROM {tbl}")
        print(f"  {tbl}: {cnt}")
    
    await crm.close()
    await fabric.close()

asyncio.run(go())
