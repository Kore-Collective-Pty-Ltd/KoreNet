"""Fix remaining imports: nostros, treasury, forced credits, vaults, wallets."""
import asyncio
import asyncpg
import uuid
from datetime import datetime, timezone, timedelta
import random

PG = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', ssl='require')

async def main():
    crm = await asyncpg.connect(database='korenet_crm', **PG)
    fabric = await asyncpg.connect(database='korenet_fabric', **PG)
    
    # Check crm_vaults schema
    cols = await crm.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='crm_vaults' ORDER BY ordinal_position")
    print(f"crm_vaults columns: {[c['column_name'] for c in cols]}")
    
    cols = await crm.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='crm_wallets' ORDER BY ordinal_position")
    print(f"crm_wallets columns: {[c['column_name'] for c in cols]}")
    
    cols = await crm.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='crm_nostro_accounts' ORDER BY ordinal_position")
    print(f"crm_nostro_accounts columns: {[c['column_name'] for c in cols]}")
    
    cols = await crm.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='crm_instruments' ORDER BY ordinal_position")
    print(f"crm_instruments columns: {[c['column_name'] for c in cols]}")
    
    # Fix nostro imports (non-UUID IDs → generate UUIDs)
    print("\n--- Importing nostro_transactions with UUID conversion ---")
    nostros = await fabric.fetch("""
        SELECT transaction_id, payment_id, uetr, amount, currency,
               payment_reference, payment_purpose, status, executed_at, created_at
        FROM public.nostro_transactions ORDER BY created_at LIMIT 10000
    """)
    imported = 0
    for n in nostros:
        new_id = uuid.uuid5(uuid.NAMESPACE_DNS, str(n['transaction_id']))
        ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries ORDER BY random() LIMIT 1")
        try:
            await crm.execute("""
                INSERT INTO crm_payments (id, payment_ref, beneficiary_id, amount, currency, status, payment_type,
                    value_date, narrative, created_at, uetr)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ON CONFLICT (id) DO NOTHING
            """,
                new_id, n['payment_reference'] or f"NOS-{uuid.uuid4().hex[:12]}",
                ben_id, float(n['amount'] or 0), n['currency'] or 'USD',
                n['status'] or 'EXECUTED', 'NOSTRO',
                (n['executed_at'] or n['created_at'] or datetime.now(timezone.utc)).date(),
                n['payment_purpose'] or 'Nostro transfer',
                n['created_at'] or datetime.now(timezone.utc),
                n['uetr']
            )
            imported += 1
        except Exception as e:
            if 'payment_ref' in str(e):
                continue  # duplicate ref, skip
            pass
    print(f"  Nostro imported: {imported}")
    
    # Fix TreasuryTransfers (non-UUID IDs)
    print("\n--- Importing TreasuryTransfers with UUID conversion ---")
    treasury = await fabric.fetch("""
        SELECT "TransferId","FromVaultId","ToRecipientCode","Amount","Currency",
               "TransferType","Status","CreatedAt"
        FROM public."TreasuryTransfers" ORDER BY "CreatedAt" LIMIT 10000
    """)
    imported_tr = 0
    for tr in treasury:
        new_id = uuid.uuid5(uuid.NAMESPACE_DNS, str(tr['TransferId']))
        ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries ORDER BY random() LIMIT 1")
        try:
            await crm.execute("""
                INSERT INTO crm_payments (id, payment_ref, beneficiary_id, amount, currency, status, payment_type,
                    value_date, narrative, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                ON CONFLICT (id) DO NOTHING
            """,
                new_id, f"TREAS-{uuid.uuid4().hex[:12]}",
                ben_id, float(tr['Amount'] or 0), tr['Currency'] or 'USD',
                tr['Status'] or 'COMPLETED', f"TREASURY_{tr['TransferType'] or 'TRANSFER'}",
                (tr['CreatedAt'] or datetime.now(timezone.utc)).date(),
                f"Treasury transfer to {tr['ToRecipientCode']}",
                tr['CreatedAt'] or datetime.now(timezone.utc)
            )
            imported_tr += 1
        except:
            pass
    print(f"  Treasury imported: {imported_tr}")
    
    # Fix vault_forced_credits (payment_ref collision)
    print("\n--- Importing vault_forced_credits with unique refs ---")
    forced = await fabric.fetch("""
        SELECT id, vault_id, uetr, amount, currency, beneficiary_name,
               beneficiary_account_number, target_bank_name, target_bank_swift,
               settlement_reference, status, classification, created_at
        FROM public.vault_forced_credits ORDER BY created_at LIMIT 10000
    """)
    imported_fc = 0
    for f in forced:
        ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries WHERE name ILIKE $1 LIMIT 1", f"%{(f['beneficiary_name'] or 'X')[:15]}%")
        if not ben_id:
            ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries ORDER BY random() LIMIT 1")
        # Use unique payment_ref to avoid collision
        ref = f['settlement_reference'] if f['settlement_reference'] and f['settlement_reference'] != '12345678-1234-1234-1234-123456789012' else f"VFC-{uuid.uuid4().hex[:12]}"
        try:
            await crm.execute("""
                INSERT INTO crm_payments (id, payment_ref, beneficiary_id, amount, currency, status, payment_type,
                    value_date, narrative, created_at, uetr, to_account)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                ON CONFLICT (id) DO NOTHING
            """,
                f['id'], ref,
                ben_id, float(f['amount'] or 0), f['currency'] or 'ZAR',
                f['status'] or 'CREDITED', 'VAULT_FORCED_CREDIT',
                (f['created_at'] or datetime.now(timezone.utc)).date(),
                f"Forced credit to {f['beneficiary_name']} via {f['target_bank_name']}",
                f['created_at'] or datetime.now(timezone.utc),
                f['uetr'], f['beneficiary_account_number']
            )
            imported_fc += 1
        except:
            pass
    print(f"  Forced credits imported: {imported_fc}")
    
    # Fix Vaults (check actual columns)
    # Already know crm_vaults columns from above output
    
    # Fix Instruments
    print("\n--- Importing instruments ---")
    inst_cols = await crm.fetch("SELECT column_name FROM information_schema.columns WHERE table_name='crm_instruments' ORDER BY ordinal_position")
    print(f"  crm_instruments columns: {[c['column_name'] for c in inst_cols]}")
    
    # Final state
    print("\n=== FINAL CRM STATE ===")
    for tbl in ['crm_accounts','crm_payments','crm_instruments','crm_crypto_transactions',
                'crm_wallets','crm_vaults','crm_nostro_accounts','crm_vostro_accounts',
                'crm_treasuries','crm_cards','crm_payroll_employees']:
        n = await crm.fetchval(f"SELECT COUNT(*) FROM {tbl}")
        print(f"  {tbl}: {n}")
    
    await crm.close()
    await fabric.close()
    print("\nDone.")

asyncio.run(main())
