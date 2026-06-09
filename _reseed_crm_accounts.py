"""Reseed crm_accounts from crm_beneficiaries + crm_bank_entities, and seed crm_payments."""
import asyncio
import asyncpg
import uuid
from datetime import datetime, timezone, timedelta
import random

PG = dict(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')

CURRENCIES = ['ZAR','USD','EUR','GBP','AED','CHF','CAD','AUD','NGN','KES']
ACCOUNT_TYPES = ['CURRENT','SAVINGS','TREASURY','NOSTRO','TRUST','ESCROW','SETTLEMENT']

async def main():
    conn = await asyncpg.connect(**PG)
    
    # 1. Get beneficiaries and banks
    beneficiaries = await conn.fetch("SELECT id, name, bic, country, currency FROM crm_beneficiaries")
    banks = await conn.fetch("SELECT id, name, swift_bic, country FROM crm_bank_entities")
    print(f"Beneficiaries: {len(beneficiaries)}, Banks: {len(banks)}")
    
    # 2. Generate accounts for each beneficiary
    accounts_created = 0
    for ben in beneficiaries:
        num_accounts = random.randint(2, 5)
        used_banks = random.sample(list(banks), min(num_accounts, len(banks)))
        for bank in used_banks:
            ccy = ben['currency'] or random.choice(CURRENCIES[:5])
            acc_type = random.choice(ACCOUNT_TYPES[:4])
            bic = bank['swift_bic'] or 'SBZAZAJJ'
            acct_num = f"{bic[:4]}{random.randint(10000000, 99999999)}"
            iban = f"{(bank['country'] or 'ZA')[:2]}{random.randint(10, 99)}{acct_num}{random.randint(1000, 9999)}"
            
            await conn.execute("""
                INSERT INTO crm_accounts (id, beneficiary_id, account_number, account_type, currency, bank_entity_id, iban, bic, status, is_primary, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ON CONFLICT (id) DO NOTHING
            """,
                uuid.uuid4(), ben['id'], acct_num, acc_type, ccy,
                bank['id'], iban, bic, 'ACTIVE', (accounts_created == 0),
                datetime.now(timezone.utc) - timedelta(days=random.randint(1, 365))
            )
            accounts_created += 1
    print(f"Accounts created: {accounts_created}")
    
    # 3. Seed payments
    accounts = await conn.fetch("SELECT id, beneficiary_id, account_number, currency, bic FROM crm_accounts LIMIT 200")
    
    STATUSES = ['COMPLETED','SETTLED','PROCESSING','PENDING','CLEARED']
    TYPES = ['RTGS','EFT','SWIFT_MT103','PAYSHAP','ACH','WIRE','SEPA']
    
    payments_created = 0
    for _ in range(min(500, len(accounts) * 3)):
        src = random.choice(accounts)
        dest = random.choice(accounts)
        if src['id'] == dest['id']:
            continue
        amount = round(random.uniform(1000, 10000000), 2)
        status = random.choice(STATUSES)
        created = datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 720))
        settled = created + timedelta(hours=random.randint(1, 24)) if status in ('COMPLETED','SETTLED','CLEARED') else None
        
        await conn.execute("""
            INSERT INTO crm_payments (id, payment_ref, beneficiary_id, amount, currency, status, payment_type, 
                value_date, settlement_date, narrative, created_at, uetr, from_account, to_account)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
            ON CONFLICT (id) DO NOTHING
        """,
            uuid.uuid4(),
            f"PAY-{uuid.uuid4().hex[:12].upper()}",
            src['beneficiary_id'],
            amount, src['currency'], status, random.choice(TYPES),
            created.date(), settled.date() if settled else None,
            f"Payment from {src['account_number']} to {dest['account_number']}",
            created,
            f"urn:uuid:{uuid.uuid4()}",
            src['account_number'], dest['account_number'],
        )
        payments_created += 1
    
    # 4. Summary
    print(f"\n=== CRM PostgreSQL State ===")
    for tbl in ['crm_contacts','crm_beneficiaries','crm_bank_entities','crm_accounts','crm_payments','crm_instruments','crm_payroll_employees','crm_employee_benefits']:
        n = await conn.fetchval(f"SELECT COUNT(*) FROM {tbl}")
        print(f"  {tbl}: {n}")
    
    await conn.close()
    print("\nDone.")

asyncio.run(main())
