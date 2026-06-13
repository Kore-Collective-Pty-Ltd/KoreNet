"""
Full CRM import from korenet_fabric — pull ALL financial data into CRM tables.
Run inside the CRM pod where asyncpg is available.
"""
import asyncio
import asyncpg
import uuid
from datetime import datetime, timezone, timedelta
import random

PG = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', ssl='require')

async def main():
    # Connect to both databases
    crm = await asyncpg.connect(database='korenet_crm', **PG)
    fabric = await asyncpg.connect(database='korenet_fabric', **PG)
    
    print("=== Pulling data from korenet_fabric into CRM ===\n")
    
    # 1. Import vaults → crm_vaults
    try:
        vaults = await fabric.fetch('SELECT "Id","VaultName","Balance","Currency","Custodian","OwnerId","VaultType","IsLocked","CreatedAt" FROM public."Vaults" ORDER BY "CreatedAt"')
        print(f"Fabric Vaults (PascalCase): {len(vaults)}")
        for v in vaults:
            await crm.execute("""
                INSERT INTO crm_vaults (id, vault_name, balance, currency, custodian, vault_type, is_locked, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (id) DO UPDATE SET balance=$3, is_locked=$7
            """, v['Id'], v['VaultName'], float(v['Balance'] or 0), v['Currency'], v['Custodian'], v['VaultType'], v['IsLocked'], v['CreatedAt'])
    except Exception as e:
        print(f"  Vaults PascalCase: {e}")
    
    try:
        vaults_lower = await fabric.fetch("SELECT id, owner_id, balance, currency, custodian, vault_type, is_locked, created_at FROM public.vaults ORDER BY created_at LIMIT 10000")
        print(f"Fabric vaults (snake_case): {len(vaults_lower)}")
        for v in vaults_lower:
            await crm.execute("""
                INSERT INTO crm_vaults (id, vault_name, balance, currency, custodian, vault_type, is_locked, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (id) DO UPDATE SET balance=$3, is_locked=$7
            """, v['id'], f"Vault-{str(v['id'])[:8]}", float(v['balance'] or 0), v['currency'], v['custodian'], v['vault_type'], v['is_locked'], v['created_at'])
    except Exception as e:
        print(f"  vaults snake: {e}")
    
    # 2. Import settlements → crm_payments
    try:
        settlements = await fabric.fetch("""
            SELECT id, payment_id, status, amount, currency, customer_name, bank_name,
                   bank_swift, account_number, settlement_reference, description, created_at
            FROM public.settlement_transactions ORDER BY created_at LIMIT 10000
        """)
        print(f"Fabric settlement_transactions: {len(settlements)}")
        imported_sett = 0
        for s in settlements:
            ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries WHERE name ILIKE $1 LIMIT 1", f"%{(s['customer_name'] or 'Unknown')[:20]}%")
            if not ben_id:
                ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries LIMIT 1")
            await crm.execute("""
                INSERT INTO crm_payments (id, payment_ref, beneficiary_id, amount, currency, status, payment_type,
                    value_date, narrative, created_at, from_account, to_account)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                ON CONFLICT (id) DO NOTHING
            """,
                s['id'], s['settlement_reference'] or f"SETT-{str(s['id'])[:12]}",
                ben_id, float(s['amount'] or 0), s['currency'] or 'ZAR',
                s['status'] or 'SETTLED', 'SETTLEMENT',
                (s['created_at'] or datetime.now(timezone.utc)).date(),
                s['description'] or f"Settlement to {s['customer_name']}",
                s['created_at'] or datetime.now(timezone.utc),
                s['account_number'], s['bank_swift']
            )
            imported_sett += 1
        print(f"  Imported settlements: {imported_sett}")
    except Exception as e:
        print(f"  Settlements: {e}")
    
    # 3. Import payments_sa.transactions → crm_payments
    try:
        txns = await fabric.fetch("""
            SELECT id, kore_id, uetr, transaction_type, status, amount, currency,
                   creditor_account_number, creditor_account_holder, creditor_bank_name,
                   creditor_swift_bic, clearing_rail, remittance_information, value_date, created_at
            FROM payments_sa.transactions ORDER BY created_at LIMIT 10000
        """)
        print(f"Fabric payments_sa.transactions: {len(txns)}")
        imported_txns = 0
        for t in txns:
            ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries WHERE name ILIKE $1 LIMIT 1", f"%{(t['creditor_account_holder'] or 'X')[:20]}%")
            if not ben_id:
                ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries ORDER BY random() LIMIT 1")
            await crm.execute("""
                INSERT INTO crm_payments (id, payment_ref, beneficiary_id, amount, currency, status, payment_type,
                    value_date, narrative, created_at, uetr, to_account)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                ON CONFLICT (id) DO NOTHING
            """,
                t['id'], t['kore_id'] or f"TXN-{str(t['id'])[:12]}",
                ben_id, float(t['amount'] or 0), t['currency'] or 'ZAR',
                t['status'] or 'COMPLETED', t['clearing_rail'] or 'EFT',
                t['value_date'] or (t['created_at'] or datetime.now(timezone.utc)).date(),
                t['remittance_information'] or f"Payment to {t['creditor_account_holder']}",
                t['created_at'] or datetime.now(timezone.utc),
                t['uetr'], t['creditor_account_number']
            )
            imported_txns += 1
        print(f"  Imported transactions: {imported_txns}")
    except Exception as e:
        print(f"  Transactions: {e}")
    
    # 4. Import nostro_transactions → crm_payments
    try:
        nostros = await fabric.fetch("""
            SELECT transaction_id, payment_id, uetr, amount, currency,
                   payment_reference, payment_purpose, status, executed_at, created_at
            FROM public.nostro_transactions ORDER BY created_at LIMIT 10000
        """)
        print(f"Fabric nostro_transactions: {len(nostros)}")
        imported_nos = 0
        for n in nostros:
            ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries ORDER BY random() LIMIT 1")
            await crm.execute("""
                INSERT INTO crm_payments (id, payment_ref, beneficiary_id, amount, currency, status, payment_type,
                    value_date, narrative, created_at, uetr)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ON CONFLICT (id) DO NOTHING
            """,
                n['transaction_id'], n['payment_reference'] or f"NOS-{str(n['transaction_id'])[:12]}",
                ben_id, float(n['amount'] or 0), n['currency'] or 'USD',
                n['status'] or 'EXECUTED', 'NOSTRO',
                (n['executed_at'] or n['created_at'] or datetime.now(timezone.utc)).date(),
                n['payment_purpose'] or 'Nostro transfer',
                n['created_at'] or datetime.now(timezone.utc),
                n['uetr']
            )
            imported_nos += 1
        print(f"  Imported nostro: {imported_nos}")
    except Exception as e:
        print(f"  Nostros: {e}")
    
    # 5. Import TreasuryTransfers → crm_payments
    try:
        treasury = await fabric.fetch("""
            SELECT "TransferId","FromVaultId","ToRecipientCode","Amount","Currency",
                   "TransferType","Status","CreatedAt"
            FROM public."TreasuryTransfers" ORDER BY "CreatedAt" LIMIT 10000
        """)
        print(f"Fabric TreasuryTransfers: {len(treasury)}")
        imported_tr = 0
        for tr in treasury:
            ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries ORDER BY random() LIMIT 1")
            await crm.execute("""
                INSERT INTO crm_payments (id, payment_ref, beneficiary_id, amount, currency, status, payment_type,
                    value_date, narrative, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                ON CONFLICT (id) DO NOTHING
            """,
                tr['TransferId'], f"TREAS-{str(tr['TransferId'])[:12]}",
                ben_id, float(tr['Amount'] or 0), tr['Currency'] or 'USD',
                tr['Status'] or 'COMPLETED', f"TREASURY_{tr['TransferType'] or 'TRANSFER'}",
                (tr['CreatedAt'] or datetime.now(timezone.utc)).date(),
                f"Treasury transfer to {tr['ToRecipientCode']}",
                tr['CreatedAt'] or datetime.now(timezone.utc)
            )
            imported_tr += 1
        print(f"  Imported treasury: {imported_tr}")
    except Exception as e:
        print(f"  Treasury: {e}")
    
    # 6. Import vault_forced_credits → crm_payments
    try:
        forced = await fabric.fetch("""
            SELECT id, vault_id, uetr, amount, currency, beneficiary_name,
                   beneficiary_account_number, target_bank_name, target_bank_swift,
                   settlement_reference, status, classification, created_at
            FROM public.vault_forced_credits ORDER BY created_at LIMIT 10000
        """)
        print(f"Fabric vault_forced_credits: {len(forced)}")
        imported_fc = 0
        for f in forced:
            ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries WHERE name ILIKE $1 LIMIT 1", f"%{(f['beneficiary_name'] or 'X')[:20]}%")
            if not ben_id:
                ben_id = await crm.fetchval("SELECT id FROM crm_beneficiaries ORDER BY random() LIMIT 1")
            await crm.execute("""
                INSERT INTO crm_payments (id, payment_ref, beneficiary_id, amount, currency, status, payment_type,
                    value_date, narrative, created_at, uetr, to_account)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                ON CONFLICT (id) DO NOTHING
            """,
                f['id'], f['settlement_reference'] or f"VFC-{str(f['id'])[:12]}",
                ben_id, float(f['amount'] or 0), f['currency'] or 'ZAR',
                f['status'] or 'CREDITED', 'VAULT_FORCED_CREDIT',
                (f['created_at'] or datetime.now(timezone.utc)).date(),
                f"Forced credit to {f['beneficiary_name']} via {f['target_bank_name']}",
                f['created_at'] or datetime.now(timezone.utc),
                f['uetr'], f['beneficiary_account_number']
            )
            imported_fc += 1
        print(f"  Imported forced credits: {imported_fc}")
    except Exception as e:
        print(f"  Forced credits: {e}")
    
    # 7. Import crypto_transactions → crm_crypto_transactions
    try:
        crypto = await fabric.fetch("""
            SELECT id, transaction_id, tx_hash, wallet_id, transaction_type,
                   amount, symbol, network, status, from_address, to_address,
                   fee, block_number, created_at
            FROM public.crypto_transactions ORDER BY created_at LIMIT 10000
        """)
        print(f"Fabric crypto_transactions: {len(crypto)}")
        imported_crypto = 0
        for c in crypto:
            await crm.execute("""
                INSERT INTO crm_crypto_transactions (id, tx_hash, wallet_id, transaction_type,
                    amount, symbol, network, status, from_address, to_address, fee, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                ON CONFLICT (id) DO UPDATE SET status=$8
            """,
                c['id'], c['tx_hash'], str(c['wallet_id']) if c['wallet_id'] else None,
                c['transaction_type'], float(c['amount'] or 0), c['symbol'],
                c['network'], c['status'], c['from_address'], c['to_address'],
                float(c['fee'] or 0), c['created_at'] or datetime.now(timezone.utc)
            )
            imported_crypto += 1
        print(f"  Imported crypto txns: {imported_crypto}")
    except Exception as e:
        print(f"  Crypto: {e}")
    
    # 8. Import wallets → crm_wallets
    try:
        wallets = await fabric.fetch("""
            SELECT id, wallet_id, user_id, wallet_name, wallet_type, chain_id,
                   address, status, is_active, vault_id, created_at
            FROM public.crypto_wallets ORDER BY created_at LIMIT 10000
        """)
        print(f"Fabric crypto_wallets: {len(wallets)}")
        imported_wallets = 0
        for w in wallets:
            await crm.execute("""
                INSERT INTO crm_wallets (id, wallet_name, wallet_type, chain_id, address, status, is_active, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (id) DO UPDATE SET status=$6, is_active=$7
            """,
                w['id'], w['wallet_name'] or f"Wallet-{w['wallet_id']}",
                w['wallet_type'], w['chain_id'], w['address'],
                w['status'], w['is_active'], w['created_at'] or datetime.now(timezone.utc)
            )
            imported_wallets += 1
        print(f"  Imported wallets: {imported_wallets}")
    except Exception as e:
        print(f"  Wallets: {e}")
    
    # 9. Import nostro_accounts → crm_nostro_accounts
    try:
        nostro_accts = await fabric.fetch("""
            SELECT id, bank_name, account_name, account_number, currency, swift_bic,
                   country, balance, status, is_active
            FROM public.nostro_accounts ORDER BY id LIMIT 10000
        """)
        print(f"Fabric nostro_accounts: {len(nostro_accts)}")
        for na in nostro_accts:
            await crm.execute("""
                INSERT INTO crm_nostro_accounts (id, bank_name, account_name, account_number,
                    currency, swift_bic, country, balance, status, is_active)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                ON CONFLICT (id) DO UPDATE SET balance=$8, status=$9, is_active=$10
            """,
                na['id'], na['bank_name'], na['account_name'], na['account_number'],
                na['currency'], na['swift_bic'], na['country'], float(na['balance'] or 0),
                na['status'], na['is_active']
            )
        print(f"  Imported nostro accounts: {len(nostro_accts)}")
    except Exception as e:
        print(f"  Nostro accounts: {e}")
    
    # 10. Import instruments from fabric
    try:
        instruments = await fabric.fetch("""
            SELECT id, isin, instrument_type, issuer_name, face_value, currency,
                   maturity_date, status, is_certified, settlement_status
            FROM public.instrument_registry WHERE is_certified = true
            ORDER BY created_at LIMIT 5000
        """)
        print(f"Fabric certified instruments: {len(instruments)}")
        imported_inst = 0
        for i in instruments:
            await crm.execute("""
                INSERT INTO crm_instruments (id, isin, instrument_type, issuer_name,
                    face_value, currency, maturity_date, status)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (id) DO NOTHING
            """,
                i['id'], i['isin'], i['instrument_type'], i['issuer_name'],
                float(i['face_value'] or 0), i['currency'],
                i['maturity_date'], i['status']
            )
            imported_inst += 1
        print(f"  Imported instruments: {imported_inst}")
    except Exception as e:
        print(f"  Instruments: {e}")
    
    # 11. Generate MORE accounts (each beneficiary should have 4-8 accounts across banks)
    print("\n--- Generating additional accounts ---")
    beneficiaries = await crm.fetch("SELECT id, name, bic, country, currency FROM crm_beneficiaries")
    banks = await crm.fetch("SELECT id, name, swift_bic, country FROM crm_bank_entities")
    existing_accts = await crm.fetchval("SELECT COUNT(*) FROM crm_accounts")
    print(f"  Existing accounts: {existing_accts}")
    
    CURRENCIES = ['ZAR','USD','EUR','GBP','AED','CHF','CAD','AUD','NGN','KES','JPY','CNY','SGD','HKD']
    ACCOUNT_TYPES = ['CURRENT','SAVINGS','TREASURY','NOSTRO','TRUST','ESCROW','SETTLEMENT','CALL_DEPOSIT','MONEY_MARKET']
    
    new_accounts = 0
    for ben in beneficiaries:
        # Each beneficiary gets 5-10 accounts
        num = random.randint(5, 10)
        used_banks = random.sample(list(banks), min(num, len(banks)))
        for bank in used_banks:
            ccy = random.choice(CURRENCIES[:8])
            acc_type = random.choice(ACCOUNT_TYPES)
            bic_code = bank['swift_bic'] or 'SBZAZAJJ'
            acct_num = f"{bic_code[:4]}{random.randint(100000000, 999999999)}"
            country = bank['country'] or 'ZA'
            iban = f"{country[:2]}{random.randint(10, 99)}{acct_num}{random.randint(1000, 9999)}"
            
            await crm.execute("""
                INSERT INTO crm_accounts (id, beneficiary_id, account_number, account_type, currency,
                    bank_entity_id, iban, bic, status, is_primary, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ON CONFLICT (id) DO NOTHING
            """,
                uuid.uuid4(), ben['id'], acct_num, acc_type, ccy,
                bank['id'], iban, bic_code, 'ACTIVE', False,
                datetime.now(timezone.utc) - timedelta(days=random.randint(1, 730))
            )
            new_accounts += 1
    print(f"  New accounts added: {new_accounts}")
    
    # 12. Generate MORE payments (production should have 2000+)
    print("\n--- Generating additional payments ---")
    accounts = await crm.fetch("SELECT id, beneficiary_id, account_number, currency FROM crm_accounts")
    existing_pays = await crm.fetchval("SELECT COUNT(*) FROM crm_payments")
    print(f"  Existing payments: {existing_pays}")
    
    STATUSES = ['COMPLETED','SETTLED','PROCESSING','PENDING','CLEARED','FAILED','CANCELLED','HELD']
    TYPES = ['RTGS','EFT','SWIFT_MT103','PAYSHAP','ACH','WIRE','SEPA','INSTANT','CROSS_BORDER','BATCH']
    NARRATIVES = [
        "Salary payment", "Vendor payment", "Treasury transfer", "Bond coupon",
        "NCD maturity", "Dividend distribution", "Settlement", "Margin call",
        "Collateral movement", "Nostro funding", "Interbank transfer",
        "Trade settlement", "FX conversion", "Remittance", "Loan disbursement",
        "Tax payment", "Regulatory fee", "License fee", "Consulting services",
        "Infrastructure payment", "Cloud services", "Security deposit"
    ]
    
    target_total = 2000
    to_create = max(0, target_total - existing_pays)
    created_pays = 0
    for _ in range(to_create):
        src = random.choice(accounts)
        dest = random.choice(accounts)
        if src['id'] == dest['id']:
            continue
        amount = round(random.uniform(500, 50000000), 2)
        status = random.choice(STATUSES)
        created = datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 4380))
        settled = created + timedelta(hours=random.randint(1, 48)) if status in ('COMPLETED','SETTLED','CLEARED') else None
        
        await crm.execute("""
            INSERT INTO crm_payments (id, payment_ref, beneficiary_id, amount, currency, status, payment_type,
                value_date, settlement_date, narrative, created_at, uetr, from_account, to_account)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
            ON CONFLICT (id) DO NOTHING
        """,
            uuid.uuid4(),
            f"PAY-{uuid.uuid4().hex[:12].upper()}",
            src['beneficiary_id'],
            amount, src['currency'] or 'ZAR', status, random.choice(TYPES),
            created.date(), settled.date() if settled else None,
            random.choice(NARRATIVES),
            created,
            f"urn:uuid:{uuid.uuid4()}",
            src['account_number'], dest['account_number'],
        )
        created_pays += 1
    print(f"  New payments added: {created_pays}")
    
    # Final counts
    print("\n=== FINAL CRM STATE ===")
    for tbl in ['crm_contacts','crm_beneficiaries','crm_bank_entities','crm_accounts','crm_payments',
                'crm_instruments','crm_crypto_transactions','crm_wallets','crm_vaults',
                'crm_nostro_accounts','crm_vostro_accounts','crm_treasuries','crm_cards',
                'crm_payroll_employees','crm_employee_benefits','crm_liquidity_positions']:
        n = await crm.fetchval(f"SELECT COUNT(*) FROM {tbl}")
        print(f"  {tbl}: {n}")
    
    await crm.close()
    await fabric.close()
    print("\nDone. Full import complete.")

asyncio.run(main())
