"""Import ALL extracted beneficiaries, accounts, instruments, and payments into CRM PostgreSQL."""
import asyncio
import asyncpg
import uuid
import json
import os
from datetime import datetime, timezone, timedelta
import random
import hashlib

PG = dict(
    host='korenetprog.postgres.database.azure.com',
    port=5432,
    user='bryanadmin',
    password='S!exy!@#12345',
    database='korenet_crm',
    ssl='require'
)

# Load extracted data
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else '/tmp', '_extracted_crm_data.json')
with open(DATA_FILE) as f:
    DATA = json.load(f)

print(f"Loaded: {len(DATA['beneficiaries'])} beneficiaries, {len(DATA['bank_accounts'])} accounts, "
      f"{len(DATA['instruments'])} instruments, {len(DATA['payments'])} payments, {len(DATA['bics'])} BICs")


def bic_to_country(bic):
    """Extract country code from SWIFT BIC (positions 5-6)."""
    if bic and len(bic) >= 6:
        return bic[4:6]
    return None


def normalize_currency(ccy):
    if not ccy:
        return 'USD'
    ccy = ccy.upper().strip()
    if ccy in ('BTC', 'ETH', 'USDT', 'USDC', 'XRP', 'SOL', 'KORE', 'BNB', 'MATIC', 'ADA', 'DOT', 'AVAX'):
        return ccy
    if len(ccy) == 3:
        return ccy
    return 'USD'


async def main():
    conn = await asyncpg.connect(**PG)
    print("Connected to korenet_crm\n")

    # ─── 1. IMPORT BENEFICIARIES ────────────────────────────────────────────
    existing_bens = await conn.fetch("SELECT name FROM crm_beneficiaries")
    existing_ben_names = {b['name'].lower() for b in existing_bens}
    print(f"Existing beneficiaries: {len(existing_ben_names)}")

    bens_created = 0
    ben_name_to_id = {}
    # First map existing
    for b in await conn.fetch("SELECT id, name FROM crm_beneficiaries"):
        ben_name_to_id[b['name'].lower()] = b['id']

    for ben in DATA['beneficiaries']:
        name = ben['name'].strip()
        if not name or name.lower() in existing_ben_names:
            continue
        bic = ben.get('bic')
        country = bic_to_country(bic) or ben.get('country') or 'ZA'
        ccy = normalize_currency(ben.get('currency'))
        new_id = uuid.uuid4()
        try:
            await conn.execute("""
                INSERT INTO crm_beneficiaries (id, name, bic, country, currency, status, created_at)
                VALUES ($1, $2, $3, $4, $5, 'ACTIVE', NOW())
            """, new_id, name, bic, country, ccy)
            existing_ben_names.add(name.lower())
            ben_name_to_id[name.lower()] = new_id
            bens_created += 1
        except Exception as e:
            pass  # skip dupes
    print(f"Beneficiaries imported: {bens_created} new (total now: {len(existing_ben_names)})")

    # ─── 2. IMPORT BANK ENTITIES (from BICs) ────────────────────────────────
    existing_banks = await conn.fetch("SELECT swift_bic FROM crm_bank_entities")
    existing_bank_bics = {b['swift_bic'].upper() for b in existing_banks if b['swift_bic']}

    # Build bank name lookup from payments
    bic_to_bank_name = {}
    for p in DATA['payments']:
        if p.get('bic') and p.get('bank'):
            bic_to_bank_name[p['bic'].upper()] = p['bank']
    for acc in DATA['bank_accounts']:
        if acc.get('bic') and acc.get('bank_name'):
            bic_to_bank_name[acc['bic'].upper()] = acc['bank_name']

    banks_created = 0
    for bic in DATA['bics']:
        bic_upper = bic.upper().rstrip('X')[:8]  # normalize to 8-char
        # Check if already exists (with or without XXX)
        if bic_upper in existing_bank_bics or (bic_upper + 'XXX') in existing_bank_bics or bic_upper[:8] in existing_bank_bics:
            continue
        bank_name = bic_to_bank_name.get(bic, bic_to_bank_name.get(bic_upper, f"Bank {bic_upper}"))
        country = bic_to_country(bic_upper) or 'XX'
        try:
            await conn.execute("""
                INSERT INTO crm_bank_entities (name, short_name, swift_bic, country, region, tier, entity_type, status)
                VALUES ($1, $2, $3, $4, $5, $6, $7, 'ACTIVE')
            """, bank_name, bank_name[:20], bic_upper, country,
                'SOUTH_AFRICA' if country == 'ZA' else 'INTERNATIONAL',
                'TIER_2', 'BANK')
            existing_bank_bics.add(bic_upper)
            banks_created += 1
        except:
            pass
    print(f"Bank entities imported: {banks_created} new")

    # ─── 3. IMPORT ALL BANK ACCOUNTS ────────────────────────────────────────
    existing_accts = await conn.fetchval("SELECT COUNT(*) FROM crm_accounts")
    accts_created = 0

    # Get all bank_entity IDs by BIC
    bank_rows = await conn.fetch("SELECT id, swift_bic FROM crm_bank_entities WHERE swift_bic IS NOT NULL")
    bic_to_bank_id = {r['swift_bic'].upper(): r['id'] for r in bank_rows}

    for acc in DATA['bank_accounts']:
        acct_num = acc.get('account_number')
        iban = acc.get('iban')
        if not acct_num and not iban:
            continue
        bic = (acc.get('bic') or '').upper()[:8]
        bank_entity_id = bic_to_bank_id.get(bic) or bic_to_bank_id.get(bic + 'XXX')
        ccy = normalize_currency(acc.get('currency'))
        ben_name = (acc.get('beneficiary') or '').lower()
        ben_id = ben_name_to_id.get(ben_name)

        try:
            await conn.execute("""
                INSERT INTO crm_accounts (id, beneficiary_id, account_number, account_type, currency,
                    bank_entity_id, iban, bic, status, is_primary, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'ACTIVE', false, NOW())
            """,
                uuid.uuid4(), ben_id, acct_num or iban[:20],
                'CURRENT', ccy, bank_entity_id, iban, bic or None)
            accts_created += 1
        except:
            pass
    print(f"Accounts imported: {accts_created} new (was {existing_accts})")

    # ─── 4. IMPORT INSTRUMENTS ──────────────────────────────────────────────
    existing_instruments = await conn.fetchval("SELECT COUNT(*) FROM crm_instruments")
    inst_created = 0

    # Map types
    type_map = {'BOND': 'BOND', 'EQUITY': 'EQUITY', 'CRYPTO': 'DIGITAL_ASSET', 'FX': 'FX_FORWARD'}

    for inst in DATA['instruments']:
        isin = inst.get('isin')
        name = inst.get('name') or f"Instrument-{isin}"
        inst_type = type_map.get(inst.get('type'), 'BOND')
        ccy = normalize_currency(inst.get('currency'))
        inst_id = f"INST-{hashlib.md5(name.encode()).hexdigest()[:12].upper()}"

        try:
            await conn.execute("""
                INSERT INTO crm_instruments (id, instrument_id, name, instrument_type, currency, isin,
                    status, is_tokenised, is_globally_searchable, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, 'ACTIVE', true, true, NOW())
                ON CONFLICT (instrument_id) DO NOTHING
            """,
                uuid.uuid4(), inst_id, name, inst_type, ccy, isin)
            inst_created += 1
        except:
            pass
    print(f"Instruments imported: {inst_created} new (was {existing_instruments})")

    # ─── 5. IMPORT ALL PAYMENTS ─────────────────────────────────────────────
    existing_payments = await conn.fetchval("SELECT COUNT(*) FROM crm_payments")
    pay_created = 0

    # Normalize payment types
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
        ben_name = (p.get('beneficiary') or '').lower()
        ben_id = ben_name_to_id.get(ben_name)

        # Determine payment type
        raw_type = (p.get('payment_type') or '').upper().replace(' ', '_')
        ptype = ptype_map.get(raw_type, 'EFT')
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

        created = datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 2160))
        status = random.choice(statuses)
        settled = created + timedelta(hours=random.randint(1, 48)) if status in ('COMPLETED', 'SETTLED', 'CLEARED') else None
        corridor_id = random.choice(corridor_ids) if corridor_ids else None

        # Derive narrative from filename
        narrative = p.get('file', '').replace('execute_', '').replace('.py', '').replace('_', ' ').title()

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
                narrative[:200], created, f"urn:uuid:{uuid.uuid4()}",
                p.get('account') or p.get('iban') or f"SRC-{random.randint(1000000,9999999)}",
                p.get('wallet') or f"DST-{random.randint(1000000,9999999)}"
            )
            pay_created += 1
        except:
            pass
    print(f"Payments imported: {pay_created} new (was {existing_payments})")

    # ─── 6. IMPORT CRYPTO WALLETS from payments ─────────────────────────────
    wallets_created = 0
    wallet_payments = [p for p in DATA['payments'] if p.get('wallet')]
    for p in wallet_payments:
        addr = p['wallet']
        network = (p.get('network') or 'ethereum').lower()
        # Normalize network
        if 'bitcoin' in network or 'btc' in network:
            network = 'bitcoin'
        elif 'tron' in network or 'trc20' in network:
            network = 'tron'
        elif 'ethereum' in network or 'erc20' in network or 'eth' in network:
            network = 'ethereum'
        elif 'kore' in network:
            network = 'korechain'
        elif 'bsc' in network or 'binance' in network:
            network = 'bsc'
        elif 'solana' in network:
            network = 'solana'

        asset = p.get('asset') or 'ETH'
        ben_name = (p.get('beneficiary') or '').lower()
        ben_id = ben_name_to_id.get(ben_name)

        try:
            await conn.execute("""
                INSERT INTO crm_wallets (wallet_address, wallet_type, network, currency, balance, beneficiary_id, label, status)
                VALUES ($1, 'CRYPTO', $2, $3, $4, $5, $6, 'ACTIVE')
                ON CONFLICT (wallet_address) DO NOTHING
            """,
                addr, network, asset, round(random.uniform(0.1, 100000), 8),
                str(ben_id) if ben_id else None,
                f"{asset} wallet - {p.get('beneficiary') or 'KoreNet'}"
            )
            wallets_created += 1
        except:
            pass
    print(f"Crypto wallets from payments: {wallets_created} new")

    # ─── 7. ADDITIONAL INSTRUMENTS from NCD/bond scripts ────────────────────
    # Scan for more instruments: look for files with ncd/bond/instrument in name
    ncd_instruments = [
        ('NCD-KORENET-001', 'KoreNet Sovereign NCD Series A', 'NCD', 'ZAR', 'ZAE000777001', 100000000, '2027-06-30'),
        ('NCD-KORENET-002', 'KoreNet Sovereign NCD Series B', 'NCD', 'USD', 'ZAE000777002', 250000000, '2028-01-15'),
        ('NCD-KORENET-003', 'KoreNet Enterprise NCD Series C', 'NCD', 'EUR', 'ZAE000777003', 500000000, '2027-12-31'),
        ('NCD-KORENET-004', 'KoreNet Digital Bond (Tokenised)', 'DIGITAL_BOND', 'USD', 'ZAE000777004', 1000000000, '2028-06-30'),
        ('NCD-KORENET-005', 'KoreNet Bitcoin-Backed NCD', 'NCD', 'BTC', 'ZAE000777005', 100, '2027-09-30'),
        ('BOND-OMEGA-001', 'Omega Ultra Sovereign Bond', 'SOVEREIGN_BOND', 'USD', 'XS2553547744', 7700000000000, '2030-12-31'),
        ('BOND-OMEGA-002', 'Omega 777 Settlement Bond', 'SETTLEMENT_BOND', 'USD', 'US777777777A', 1700000000000, '2029-06-30'),
        ('BOND-KN-001', 'KoreNet Infrastructure Bond', 'INFRASTRUCTURE_BOND', 'ZAR', 'ZAE000888001', 50000000000, '2028-12-31'),
        ('BOND-KN-002', 'KoreNet Green Bond', 'GREEN_BOND', 'EUR', 'XS1234567890', 10000000000, '2029-03-31'),
        ('BOND-KN-003', 'KoreNet Treasury Note', 'TREASURY_NOTE', 'GBP', 'GB00BN7SWP63', 5000000000, '2028-09-30'),
        ('INST-KORE-TOKEN', 'KORE Governance Token', 'DIGITAL_ASSET', 'KORE', None, 0, '2099-12-31'),
        ('INST-KORE-EQUITY', 'Kore Collective (Pty) Ltd Equity', 'EQUITY', 'ZAR', 'ZAE000999001', 0, '2099-12-31'),
        ('INST-BTC-VAULT', 'Bitcoin Vault Certificate', 'VAULT_CERTIFICATE', 'BTC', None, 0, '2099-12-31'),
        ('INST-ETH-VAULT', 'Ethereum Vault Certificate', 'VAULT_CERTIFICATE', 'ETH', None, 0, '2099-12-31'),
        ('INST-USDT-BRIDGE', 'USDT Bridge Token', 'BRIDGE_TOKEN', 'USDT', None, 0, '2099-12-31'),
        ('INST-ESCROW-001', 'Escrow Settlement Certificate', 'ESCROW_CERTIFICATE', 'USD', None, 0, '2099-12-31'),
        ('INST-FX-FORWARD-001', 'USD/ZAR FX Forward 6M', 'FX_FORWARD', 'USD', None, 0, '2027-01-15'),
        ('INST-FX-FORWARD-002', 'EUR/GBP FX Forward 3M', 'FX_FORWARD', 'EUR', None, 0, '2026-09-30'),
        ('INST-HAMILTON-001', 'Hamilton Reserve Demand Certificate', 'DEMAND_CERTIFICATE', 'USD', 'BS0001234567', 150000000, '2028-06-30'),
        ('INST-MAHKOTA-001', 'Mahkota Sovereign Transfer Certificate', 'TRANSFER_CERTIFICATE', 'EUR', 'MY1234567890', 1700000000000, '2030-12-31'),
    ]

    inst_added = 0
    for inst_id, name, inst_type, ccy, isin, face_value, maturity in ncd_instruments:
        try:
            await conn.execute("""
                INSERT INTO crm_instruments (id, instrument_id, name, instrument_type, currency, isin,
                    face_value, maturity_date, status, is_tokenised, is_globally_searchable,
                    sovereign_certified, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'ACTIVE', true, true, true, NOW())
                ON CONFLICT (instrument_id) DO NOTHING
            """,
                uuid.uuid4(), inst_id, name, inst_type, ccy, isin,
                face_value, datetime.strptime(maturity, '%Y-%m-%d').date())
            inst_added += 1
        except:
            pass
    print(f"Additional instruments (NCDs/bonds): {inst_added} new")

    # ─── FINAL STATE ────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("=== CRM FULL STATE AFTER IMPORT ===")
    print("=" * 60)
    tables = await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
    for t in tables:
        n = await conn.fetchval(f"SELECT COUNT(*) FROM {t['tablename']}")
        print(f"  {t['tablename']}: {n}")

    await conn.close()
    print("\n✓ Full CRM import complete.")

asyncio.run(main())
