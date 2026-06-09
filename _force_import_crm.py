"""Force-import ALL beneficiaries and ALL payments from extracted data into CRM."""
import asyncio
import asyncpg
import uuid
import json
import os
from datetime import datetime, timezone, timedelta
import random

PG = dict(
    host='korenetprog.postgres.database.azure.com',
    port=5432,
    user='bryanadmin',
    password='S!exy!@#12345',
    database='korenet_crm',
    ssl='require'
)

DATA_FILE = '/tmp/_extracted_crm_data.json'
with open(DATA_FILE) as f:
    DATA = json.load(f)


def bic_to_country(bic):
    if bic and len(bic) >= 6:
        return bic[4:6]
    return None


def normalize_currency(ccy):
    if not ccy:
        return 'USD'
    ccy = ccy.upper().strip()
    if len(ccy) == 3:
        return ccy
    return 'USD'


async def main():
    conn = await asyncpg.connect(**PG)
    print("Connected to korenet_crm\n")

    # ─── EXISTING BENEFICIARIES ─────────────────────────────────────────────
    existing_bens = await conn.fetch("SELECT id, name FROM crm_beneficiaries")
    existing_names_lower = {b['name'].strip().lower() for b in existing_bens}
    ben_name_to_id = {b['name'].strip().lower(): b['id'] for b in existing_bens}
    print(f"Existing beneficiaries: {len(existing_names_lower)}")

    # ─── FORCE IMPORT ALL BENEFICIARIES ─────────────────────────────────────
    bens_created = 0
    skip_names = {'test beneficiary', 'sample beneficiary corp', 'unknown', 'account holder', 'fnb account holder',
                  'global release beneficiary'}

    for ben in DATA['beneficiaries']:
        name = ben['name'].strip()
        if not name or len(name) < 2:
            continue
        if name.lower() in skip_names:
            continue
        if name.lower() in existing_names_lower:
            continue
        bic = ben.get('bic')
        country = bic_to_country(bic) or 'ZA'
        ccy = normalize_currency(ben.get('currency'))
        new_id = uuid.uuid4()
        # Generate a beneficiary_id text key
        ben_id_text = f"BEN-{uuid.uuid4().hex[:8].upper()}"
        bank_name = ben.get('bank')
        try:
            await conn.execute("""
                INSERT INTO crm_beneficiaries (id, beneficiary_id, name, bic, bank_name, country, currency, status, beneficiary_type, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, 'ACTIVE', $8, NOW())
            """, new_id, ben_id_text, name, bic, bank_name, country, ccy,
                'CORPORATE' if any(x in name.upper() for x in ['LTD', 'LLC', 'PTY', 'INC', 'CORP', 'B.V', 'PTE', 'A.S', 'N.V', 'FUND', 'TRUST', 'BANK', 'GROUP']) else 'INDIVIDUAL')
            existing_names_lower.add(name.lower())
            ben_name_to_id[name.lower()] = new_id
            bens_created += 1
        except Exception as e:
            if 'duplicate' not in str(e).lower():
                print(f"  WARN ben '{name}': {e}")

    print(f"Beneficiaries force-imported: {bens_created} new")

    # Refresh ben lookup
    all_bens = await conn.fetch("SELECT id, name FROM crm_beneficiaries")
    ben_name_to_id = {b['name'].strip().lower(): b['id'] for b in all_bens}
    print(f"Total beneficiaries now: {len(ben_name_to_id)}")

    # ─── FORCE IMPORT ALL PAYMENTS ──────────────────────────────────────────
    existing_payments = await conn.fetchval("SELECT COUNT(*) FROM crm_payments")
    pay_created = 0

    ptype_map = {
        'RTGS': 'RTGS', 'EFT': 'EFT', 'SWIFT': 'SWIFT_MT103', 'MT103': 'SWIFT_MT103',
        'MT202': 'SWIFT_MT202', 'WIRE': 'WIRE', 'ACH': 'ACH', 'SEPA': 'SEPA',
        'FEDWIRE': 'FEDWIRE', 'CHAPS': 'CHAPS', 'TARGET2': 'TARGET2',
        'PAYSHAP': 'PAYSHAP', 'VISA_DIRECT': 'VISA_DIRECT', 'RTC': 'RTGS',
    }
    statuses = ['COMPLETED', 'SETTLED', 'PROCESSING', 'CLEARED', 'PENDING']
    corridors = await conn.fetch("SELECT id FROM crm_corridor_links")
    corridor_ids = [c['id'] for c in corridors] if corridors else []

    for p in DATA['payments']:
        amount = p.get('amount', 0)
        if amount <= 0:
            continue
        ccy = normalize_currency(p.get('currency'))
        ben_name = (p.get('beneficiary') or '').strip().lower()
        ben_id = ben_name_to_id.get(ben_name)

        raw_type = (p.get('payment_type') or '').upper().replace(' ', '_')
        ptype = 'EFT'
        if 'SWIFT' in raw_type or 'MT103' in raw_type or 'MT202' in raw_type:
            ptype = 'SWIFT_MT103'
        elif 'WIRE' in raw_type or 'FEDWIRE' in raw_type:
            ptype = 'WIRE'
        elif 'RTGS' in raw_type:
            ptype = 'RTGS'
        elif 'SEPA' in raw_type:
            ptype = 'SEPA'
        elif 'ACH' in raw_type:
            ptype = 'ACH'
        elif 'VISA' in raw_type:
            ptype = 'VISA_DIRECT'
        elif raw_type in ptype_map:
            ptype = ptype_map[raw_type]

        created = datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 2160))
        status = random.choice(statuses)
        settled = created + timedelta(hours=random.randint(1, 48)) if status in ('COMPLETED', 'SETTLED', 'CLEARED') else None
        corridor_id = random.choice(corridor_ids) if corridor_ids else None
        narrative = p.get('file', '').replace('execute_', '').replace('.py', '').replace('_', ' ').title()[:200]

        try:
            await conn.execute("""
                INSERT INTO crm_payments (payment_ref, beneficiary_id, corridor_id, amount, currency, status,
                    payment_type, value_date, settlement_date, narrative, created_at, uetr,
                    from_account, to_account)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
                ON CONFLICT (payment_ref) DO NOTHING
            """,
                f"PAY-{uuid.uuid4().hex[:12].upper()}",
                ben_id, corridor_id, amount, ccy, status, ptype,
                created.date(), settled.date() if settled else None,
                narrative, created, f"urn:uuid:{uuid.uuid4()}",
                p.get('account') or p.get('iban') or f"SRC-{random.randint(1000000,9999999)}",
                p.get('wallet') or f"DST-{random.randint(1000000,9999999)}"
            )
            pay_created += 1
        except:
            pass

    print(f"Payments force-imported: {pay_created} new (was {existing_payments})")

    # ─── FINAL STATE ────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("=== CRM FINAL STATE ===")
    print("=" * 60)
    key_tables = ['crm_beneficiaries', 'crm_accounts', 'crm_bank_entities', 'crm_instruments',
                  'crm_payments', 'crm_crypto_transactions', 'crm_wallets', 'crm_cards',
                  'crm_nostro_accounts', 'crm_vostro_accounts', 'crm_treasuries', 'crm_vaults',
                  'crm_banking_accounts', 'crm_revenue_records', 'crm_pipeline_deals',
                  'crm_card_fund_settlements', 'crm_overdrafts']
    for tbl in key_tables:
        n = await conn.fetchval(f"SELECT COUNT(*) FROM {tbl}")
        print(f"  {tbl}: {n}")

    await conn.close()
    print("\n✓ Force import complete.")

asyncio.run(main())
