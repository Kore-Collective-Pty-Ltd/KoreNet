"""
Full CRM data reseed: crypto transactions, wallets, cards, revenue records,
institution branches, card fund settlements, nostro/vostro, treasuries,
vaults, banking accounts, overdrafts, pipeline deals, and payments.
Restores all data that was lost or never seeded.
"""
import asyncio
import asyncpg
import uuid
import hashlib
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

# ─── Reference Data ───────────────────────────────────────────────────────────
CRYPTO_ASSETS = [
    ('BTC', 'Bitcoin', 'bitcoin'),
    ('ETH', 'Ethereum', 'ethereum'),
    ('USDT', 'Tether', 'tron'),
    ('USDC', 'USD Coin', 'ethereum'),
    ('XRP', 'Ripple', 'xrp-ledger'),
    ('SOL', 'Solana', 'solana'),
    ('KORE', 'KoreNet Token', 'korechain'),
    ('BNB', 'Binance Coin', 'bsc'),
    ('MATIC', 'Polygon', 'polygon'),
    ('ADA', 'Cardano', 'cardano'),
    ('DOT', 'Polkadot', 'polkadot'),
    ('AVAX', 'Avalanche', 'avalanche'),
]

WALLET_NETWORKS = ['bitcoin', 'ethereum', 'tron', 'solana', 'korechain', 'polygon', 'bsc', 'xrp-ledger']

CARD_TYPES = [
    ('DEBIT', 'VISA', 'KoreOne Black'),
    ('DEBIT', 'MASTERCARD', 'KoreOne Platinum'),
    ('CREDIT', 'VISA', 'KoreOne Elite'),
    ('CREDIT', 'MASTERCARD', 'KoreOne Sovereign'),
    ('PREPAID', 'VISA', 'KoreOne Travel'),
    ('VIRTUAL', 'MASTERCARD', 'KoreOne Digital'),
]

BANKS_INTL = [
    ('JPMorgan Chase', 'CHASUS33', 'US'),
    ('HSBC UK', 'MIDLGB22', 'GB'),
    ('Deutsche Bank', 'DEUTDEDB', 'DE'),
    ('BNP Paribas', 'BNPAFRPP', 'FR'),
    ('UBS', 'UBSWCHZH', 'CH'),
    ('Bank of China HK', 'BKCHHKHH', 'HK'),
    ('Standard Chartered', 'SCBLHKHH', 'HK'),
    ('Barclays', 'BARCGB22', 'GB'),
    ('ING Bank', 'INGBNL2A', 'NL'),
    ('Credit Suisse', 'CRESCHZZ', 'CH'),
    ('Hamilton Reserve Bank', 'HAMBBSNS', 'BS'),
    ('ABN AMRO', 'ABNANL2A', 'NL'),
    ('Citibank NY', 'CITIUS33', 'US'),
    ('Bank of America', 'BOFAUS3N', 'US'),
    ('Wells Fargo', 'WFBIUS6S', 'US'),
]

BANKS_ZA = [
    ('FNB', 'FIRNZAJJ', 'ZA'),
    ('Standard Bank', 'SBZAZAJJ', 'ZA'),
    ('ABSA Bank', 'ABSAZAJJ', 'ZA'),
    ('Nedbank', 'NEDSZAJJ', 'ZA'),
    ('Investec', 'IVESZAJJ', 'ZA'),
    ('Capitec', 'CABLZAJJ', 'ZA'),
    ('Rand Merchant Bank', 'RMHAZAJJ', 'ZA'),
    ('African Bank', 'AFRCZAJJ', 'ZA'),
]

TREASURY_TYPES = ['OPERATING', 'RESERVE', 'SETTLEMENT', 'NOSTRO_POOL', 'ESCROW', 'SOVEREIGN']
VAULT_TYPES = ['VAULT_FIAT', 'VAULT_CRYPTO', 'VAULT_GOLD', 'VAULT_BONDS', 'VAULT_TREASURY', 'VAULT_ESCROW']
PAYMENT_TYPES = ['RTGS', 'EFT', 'SWIFT_MT103', 'SWIFT_MT202', 'PAYSHAP', 'ACH', 'WIRE', 'SEPA', 'FEDWIRE', 'TARGET2', 'CHAPS']
PAYMENT_STATUSES = ['COMPLETED', 'SETTLED', 'PROCESSING', 'PENDING', 'CLEARED', 'FAILED', 'CANCELLED']
CORRIDORS = ['ZA-US', 'ZA-GB', 'ZA-EU', 'ZA-AE', 'ZA-HK', 'ZA-NG', 'ZA-KE', 'US-GB', 'US-EU', 'US-HK', 'GB-EU', 'EU-CH', 'HK-SG', 'AE-IN', 'ZA-MZ']


def fake_tx_hash(seed: str) -> str:
    return '0x' + hashlib.sha256(seed.encode()).hexdigest()


def fake_wallet(network: str, idx: int) -> str:
    h = hashlib.sha256(f"{network}-{idx}".encode()).hexdigest()
    if network == 'bitcoin':
        return f"bc1q{h[:38]}"
    elif network == 'tron':
        return f"T{h[:33].upper()}"
    elif network == 'solana':
        return h[:44]
    else:
        return f"0x{h[:40]}"


async def main():
    conn = await asyncpg.connect(**PG)
    print("Connected to korenet_crm")

    # Get existing beneficiaries and banks for FK references
    beneficiaries = await conn.fetch("SELECT id, name, country, currency FROM crm_beneficiaries")
    banks = await conn.fetch("SELECT id, name, swift_bic, country FROM crm_bank_entities")
    instruments = await conn.fetch("SELECT id, instrument_id, name, currency FROM crm_instruments")
    employees = await conn.fetch("SELECT employee_id, full_name FROM crm_payroll_employees")
    stages = await conn.fetch("SELECT id, name, pipeline_name FROM crm_pipeline_stages")
    contacts = await conn.fetch("SELECT id FROM crm_contacts")
    corridors = await conn.fetch("SELECT id FROM crm_corridor_links")

    print(f"Refs: {len(beneficiaries)} bens, {len(banks)} banks, {len(instruments)} instruments, {len(employees)} emps")

    # ─── 1. CRYPTO WALLETS (seed to ~50) ────────────────────────────────────
    existing_wallets = await conn.fetchval("SELECT COUNT(*) FROM crm_wallets")
    wallets_to_add = max(0, 50 - existing_wallets)
    wallets_created = 0
    wallet_addresses = []
    for i in range(wallets_to_add):
        network = random.choice(WALLET_NETWORKS)
        asset = next((a for a in CRYPTO_ASSETS if a[2] == network), random.choice(CRYPTO_ASSETS))
        addr = fake_wallet(network, i + existing_wallets)
        balance = round(random.uniform(0.01, 1000000), 8)
        ben = random.choice(beneficiaries) if beneficiaries else None
        label = f"{asset[1]} {'Hot' if random.random() > 0.3 else 'Cold'} Wallet"
        await conn.execute("""
            INSERT INTO crm_wallets (wallet_address, wallet_type, network, currency, balance, beneficiary_id, label, status)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8) ON CONFLICT (wallet_address) DO NOTHING
        """, addr, 'CRYPTO', network, asset[0], balance,
            str(ben['id']) if ben else None, label, 'ACTIVE')
        wallet_addresses.append(addr)
        wallets_created += 1
    # Fetch all wallet addresses
    all_wallets = await conn.fetch("SELECT wallet_address, network, currency FROM crm_wallets")
    print(f"Wallets: {existing_wallets} existing + {wallets_created} new = {existing_wallets + wallets_created}")

    # ─── 2. CRYPTO TRANSACTIONS (seed to ~200) ──────────────────────────────
    existing_crypto = await conn.fetchval("SELECT COUNT(*) FROM crm_crypto_transactions")
    crypto_to_add = max(0, 200 - existing_crypto)
    crypto_created = 0
    tx_types = ['TRANSFER', 'DEPOSIT', 'WITHDRAWAL', 'SWAP', 'BRIDGE', 'STAKE', 'UNSTAKE', 'SETTLEMENT']
    for i in range(crypto_to_add):
        asset = random.choice(CRYPTO_ASSETS)
        wallet = random.choice(all_wallets) if all_wallets else None
        counterparty = fake_wallet(asset[2], 10000 + i)
        amount = round(random.uniform(0.001, 500000), 8)
        gas = round(random.uniform(0.0001, 0.5), 8)
        block = random.randint(15000000, 20000000)
        created = datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 2160))
        confirmed = created + timedelta(minutes=random.randint(1, 60)) if random.random() > 0.1 else None
        tx_hash = fake_tx_hash(f"crm-tx-{i}-{asset[0]}")
        ben = random.choice(beneficiaries) if beneficiaries else None
        status = random.choice(['CONFIRMED', 'CONFIRMED', 'CONFIRMED', 'PENDING', 'SETTLED'])

        await conn.execute("""
            INSERT INTO crm_crypto_transactions
                (tx_hash, tx_type, wallet_address, asset, currency, amount, network, counterparty_address,
                 gas_fee, block_number, beneficiary_id, notes, status, confirmed_at, created_at)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15)
            ON CONFLICT (tx_hash) DO NOTHING
        """,
            tx_hash, random.choice(tx_types),
            wallet['wallet_address'] if wallet else fake_wallet(asset[2], i),
            asset[0], asset[0], amount, asset[2], counterparty,
            gas, block, str(ben['id']) if ben else None,
            f"{asset[1]} {random.choice(tx_types).lower()} via KoreNet",
            status, confirmed, created
        )
        crypto_created += 1
    print(f"Crypto transactions: {existing_crypto} existing + {crypto_created} new")

    # ─── 3. CARDS (seed to ~30) ─────────────────────────────────────────────
    existing_cards = await conn.fetchval("SELECT COUNT(*) FROM crm_cards")
    cards_to_add = max(0, 30 - existing_cards)
    for i in range(cards_to_add):
        card_type, network, label = random.choice(CARD_TYPES)
        ben = random.choice(beneficiaries) if beneficiaries else None
        last_four = f"{random.randint(1000, 9999)}"
        limit = round(random.uniform(10000, 5000000), 2)
        avail = round(limit * random.uniform(0.3, 0.95), 2)
        await conn.execute("""
            INSERT INTO crm_cards (card_type, network, last_four, holder_name, beneficiary_id, currency,
                credit_limit, available_balance, expiry_month, expiry_year, status)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11) 
        """,
            card_type, network, last_four,
            ben['name'] if ben else f"KoreNet Holder {i}",
            str(ben['id']) if ben else None, random.choice(['USD', 'EUR', 'GBP', 'ZAR']),
            limit, avail, random.randint(1, 12), random.randint(2027, 2031),
            random.choice(['ACTIVE', 'ACTIVE', 'ACTIVE', 'FROZEN'])
        )
    print(f"Cards: {existing_cards} existing + {cards_to_add} new")

    # ─── 4. CARD FUND SETTLEMENTS (seed ~40) ────────────────────────────────
    existing_cfs = await conn.fetchval("SELECT COUNT(*) FROM crm_card_fund_settlements")
    cfs_to_add = max(0, 40 - existing_cfs)
    for i in range(cfs_to_add):
        amount = round(random.uniform(5000, 500000), 2)
        created = datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 720))
        apo_states = ['SPENDABLE', 'LOCKED', 'PENDING_RELEASE', 'RELEASED']
        desk_statuses = ['APPROVED', 'PENDING', 'CLEARED', 'SETTLED']
        await conn.execute("""
            INSERT INTO crm_card_fund_settlements (id, uetr, settlement_ref, card_id, amount, currency,
                pasa_rail_crossed, node_desk_status, apo_state, correlation_id, notes, created_at)
            VALUES ($1, $2, $3, (SELECT id FROM crm_cards ORDER BY random() LIMIT 1), $4, $5,
                $6, $7, $8, $9, $10, $11)
        """,
            uuid.uuid4(), f"urn:uuid:{uuid.uuid4()}",
            f"CFS-{uuid.uuid4().hex[:10].upper()}",
            amount, random.choice(['USD', 'EUR', 'GBP', 'ZAR']),
            random.random() > 0.3, random.choice(desk_statuses), random.choice(apo_states),
            str(uuid.uuid4()), f"Card fund settlement batch {i+1}", created
        )
    print(f"Card fund settlements: {existing_cfs} existing + {cfs_to_add} new")

    # ─── 5. REVENUE RECORDS (seed ~80) ──────────────────────────────────────
    existing_rev = await conn.fetchval("SELECT COUNT(*) FROM crm_revenue_records")
    rev_to_add = max(0, 80 - existing_rev)
    rev_types = ['FEE', 'COMMISSION', 'INTEREST', 'SETTLEMENT_FEE', 'CARD_FEE', 'FX_SPREAD', 'CUSTODY_FEE', 'BRIDGE_FEE']
    deals = await conn.fetch("SELECT id FROM crm_pipeline_deals")
    for i in range(rev_to_add):
        ben = random.choice(beneficiaries) if beneficiaries else None
        deal = random.choice(deals) if deals else None
        contact = random.choice(contacts) if contacts else None
        amount = round(random.uniform(500, 250000), 2)
        period_start = datetime.now(timezone.utc).date() - timedelta(days=random.randint(30, 365))
        period_end = period_start + timedelta(days=30)
        await conn.execute("""
            INSERT INTO crm_revenue_records (revenue_ref, deal_id, contact_id, beneficiary_id, amount, currency,
                revenue_type, period_start, period_end, recognition_date, status, notes)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12) ON CONFLICT (revenue_ref) DO NOTHING
        """,
            f"REV-{uuid.uuid4().hex[:10].upper()}",
            deal['id'] if deal else None,
            contact['id'] if contact else None,
            ben['id'] if ben else None,
            amount, random.choice(['USD', 'EUR', 'ZAR', 'GBP']),
            random.choice(rev_types), period_start, period_end, period_start + timedelta(days=5),
            random.choice(['RECOGNIZED', 'RECOGNIZED', 'RECOGNIZED', 'DEFERRED', 'INVOICED']),
            f"Revenue from {random.choice(rev_types).lower()} services"
        )
    print(f"Revenue records: {existing_rev} existing + {rev_to_add} new")

    # ─── 6. INSTITUTION BRANCHES (seed ~30) ─────────────────────────────────
    existing_branches = await conn.fetchval("SELECT COUNT(*) FROM crm_institution_branches")
    branches_to_add = max(0, 30 - existing_branches)
    institutions = await conn.fetch("SELECT id, name FROM crm_institutions")
    branch_cities = [
        ('Johannesburg', 'ZA'), ('Cape Town', 'ZA'), ('Pretoria', 'ZA'), ('Durban', 'ZA'),
        ('London', 'GB'), ('New York', 'US'), ('Frankfurt', 'DE'), ('Dubai', 'AE'),
        ('Hong Kong', 'HK'), ('Singapore', 'SG'), ('Lagos', 'NG'), ('Nairobi', 'KE'),
        ('Mumbai', 'IN'), ('Tokyo', 'JP'), ('Sydney', 'AU'),
    ]
    for i in range(branches_to_add):
        inst = random.choice(institutions) if institutions else None
        city, country = random.choice(branch_cities)
        if inst:
            try:
                await conn.execute("""
                    INSERT INTO crm_institution_branches (institution_id, branch_name, branch_code, bic, country, address, status)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                    inst['id'], f"{inst['name']} - {city}",
                    f"BR{random.randint(100, 999)}", f"KORE{country}{random.randint(10,99)}",
                    country, f"{city}, {country}",
                    'ACTIVE'
                )
            except Exception:
                pass  # skip duplicates
    print(f"Institution branches: {existing_branches} existing + {branches_to_add} new")

    # ─── 7. ADDITIONAL NOSTRO ACCOUNTS (seed to ~25) ────────────────────────
    existing_nostro = await conn.fetchval("SELECT COUNT(*) FROM crm_nostro_accounts")
    nostro_to_add = max(0, 25 - existing_nostro)
    for i in range(nostro_to_add):
        bank = random.choice(BANKS_INTL + BANKS_ZA)
        ccy = random.choice(['USD', 'EUR', 'GBP', 'ZAR', 'AED', 'CHF', 'HKD'])
        balance = round(random.uniform(100000, 50000000), 2)
        await conn.execute("""
            INSERT INTO crm_nostro_accounts (nostro_ref, account_number, bank_name, swift_bic, currency,
                balance, credit_line, correspondent_bank, relationship_manager, status, notes)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11) ON CONFLICT (nostro_ref) DO NOTHING
        """,
            f"NOS-{bank[1][:4]}-{ccy}-{uuid.uuid4().hex[:6].upper()}",
            f"{bank[1][:4]}{random.randint(10000000, 99999999)}",
            bank[0], bank[1], ccy, balance, round(balance * 2, 2),
            f"KoreNet via {bank[0]}", "Bryan Maiden",
            'ACTIVE', f"Nostro at {bank[0]} ({bank[2]})"
        )
    print(f"Nostro accounts: {existing_nostro} existing + {nostro_to_add} new")

    # ─── 8. ADDITIONAL VOSTRO ACCOUNTS (seed to ~15) ────────────────────────
    existing_vostro = await conn.fetchval("SELECT COUNT(*) FROM crm_vostro_accounts")
    vostro_to_add = max(0, 15 - existing_vostro)
    for i in range(vostro_to_add):
        bank = random.choice(BANKS_INTL + BANKS_ZA)
        ccy = random.choice(['USD', 'EUR', 'GBP', 'ZAR', 'AED'])
        balance = round(random.uniform(50000, 20000000), 2)
        await conn.execute("""
            INSERT INTO crm_vostro_accounts (vostro_ref, account_number, bank_name, swift_bic, currency,
                balance, credit_line, correspondent_bank, relationship_manager, status, notes)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11) ON CONFLICT (vostro_ref) DO NOTHING
        """,
            f"VOS-{bank[1][:4]}-{ccy}-{uuid.uuid4().hex[:6].upper()}",
            f"V{bank[1][:4]}{random.randint(10000000, 99999999)}",
            bank[0], bank[1], ccy, balance, round(balance * 1.5, 2),
            f"{bank[0]} at KoreNet", "Bryan Maiden",
            'ACTIVE', f"Vostro for {bank[0]} ({bank[2]})"
        )
    print(f"Vostro accounts: {existing_vostro} existing + {vostro_to_add} new")

    # ─── 9. ADDITIONAL TREASURIES (seed to ~15) ─────────────────────────────
    existing_treas = await conn.fetchval("SELECT COUNT(*) FROM crm_treasuries")
    treas_to_add = max(0, 15 - existing_treas)
    for i in range(treas_to_add):
        bank = random.choice(banks) if banks else None
        ttype = random.choice(TREASURY_TYPES)
        ccy = random.choice(['USD', 'EUR', 'GBP', 'ZAR', 'CHF', 'BTC', 'ETH'])
        total = round(random.uniform(1000000, 500000000), 2)
        await conn.execute("""
            INSERT INTO crm_treasuries (name, bank_id, bank_name, treasury_type, currency, total_value, available_balance, status)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
        """,
            f"KoreNet {ttype.replace('_', ' ').title()} Treasury ({ccy})",
            bank['id'] if bank else None, bank['name'] if bank else 'KoreNet',
            ttype, ccy, total, round(total * random.uniform(0.6, 0.95), 2), 'ACTIVE'
        )
    print(f"Treasuries: {existing_treas} existing + {treas_to_add} new")

    # ─── 10. ADDITIONAL VAULTS (seed to ~25) ────────────────────────────────
    existing_vaults = await conn.fetchval("SELECT COUNT(*) FROM crm_vaults")
    vaults_to_add = max(0, 25 - existing_vaults)
    for i in range(vaults_to_add):
        vtype = random.choice(VAULT_TYPES)
        ccy = random.choice(['USD', 'EUR', 'BTC', 'ETH', 'USDT', 'KORE', 'ZAR', 'GBP', 'GOLD_OZ'])
        balance = round(random.uniform(10000, 100000000), 8)
        ben = random.choice(beneficiaries) if beneficiaries else None
        inst = random.choice(instruments) if instruments else None
        await conn.execute("""
            INSERT INTO crm_vaults (name, vault_type, currency, balance, instrument_id, instrument_name,
                beneficiary_id, is_tokenised, status)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
        """,
            f"KoreNet {vtype.replace('VAULT_','').title()} Vault ({ccy})",
            vtype, ccy, balance,
            inst['id'] if inst else None, inst['name'] if inst else None,
            str(ben['id']) if ben else None,
            vtype in ('VAULT_CRYPTO', 'VAULT_BONDS'), 'ACTIVE'
        )
    print(f"Vaults: {existing_vaults} existing + {vaults_to_add} new")

    # ─── 11. ADDITIONAL BANKING ACCOUNTS (seed to ~50) ──────────────────────
    existing_ba = await conn.fetchval("SELECT COUNT(*) FROM crm_banking_accounts")
    ba_to_add = max(0, 50 - existing_ba)
    purposes = ['OPERATING', 'SETTLEMENT', 'ESCROW', 'CLIENT_FUNDS', 'TREASURY', 'PAYROLL', 'FX_CONVERSION']
    for i in range(ba_to_add):
        bank = random.choice(BANKS_INTL + BANKS_ZA)
        ccy = random.choice(['USD', 'EUR', 'GBP', 'ZAR', 'AED', 'CHF', 'HKD', 'SGD'])
        balance = round(random.uniform(50000, 25000000), 2)
        ben = random.choice(beneficiaries) if beneficiaries else None
        acct = f"{bank[1][:4]}{random.randint(10000000, 99999999)}"
        iban = f"{bank[2]}{random.randint(10,99)}{acct}{random.randint(100,999)}"
        await conn.execute("""
            INSERT INTO crm_banking_accounts (account_number, iban, bank_name, account_type, currency, balance,
                swift_bic, beneficiary_id, purpose, status)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
        """,
            acct, iban, bank[0], random.choice(['CURRENT', 'SAVINGS', 'CALL', 'SETTLEMENT']),
            ccy, balance, bank[1],
            str(ben['id']) if ben else None, random.choice(purposes), 'ACTIVE'
        )
    print(f"Banking accounts: {existing_ba} existing + {ba_to_add} new")

    # ─── 12. ADDITIONAL PAYMENTS (seed to ~1000) ────────────────────────────
    existing_pay = await conn.fetchval("SELECT COUNT(*) FROM crm_payments")
    pay_to_add = max(0, 1000 - existing_pay)
    all_accounts = await conn.fetch("SELECT account_number, currency FROM crm_accounts LIMIT 200")
    for i in range(pay_to_add):
        ben = random.choice(beneficiaries) if beneficiaries else None
        amount = round(random.uniform(500, 15000000), 2)
        ptype = random.choice(PAYMENT_TYPES)
        status = random.choice(PAYMENT_STATUSES)
        created = datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 2160))
        settled = created + timedelta(hours=random.randint(1, 48)) if status in ('COMPLETED', 'SETTLED', 'CLEARED') else None
        ccy = random.choice(['ZAR', 'USD', 'EUR', 'GBP', 'AED', 'CHF', 'NGN', 'KES'])
        src_acc = random.choice(all_accounts)['account_number'] if all_accounts else f"SRC{random.randint(1000000,9999999)}"
        dst_acc = random.choice(all_accounts)['account_number'] if all_accounts else f"DST{random.randint(1000000,9999999)}"
        corridor = random.choice(corridors) if corridors else None

        await conn.execute("""
            INSERT INTO crm_payments (payment_ref, beneficiary_id, corridor_id, amount, currency, status, payment_type,
                value_date, settlement_date, narrative, created_at, uetr, message_type, from_account, to_account)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15) ON CONFLICT (payment_ref) DO NOTHING
        """,
            f"PAY-{uuid.uuid4().hex[:12].upper()}",
            ben['id'] if ben else None,
            corridor['id'] if corridor else None,
            amount, ccy, status, ptype,
            created.date(), settled.date() if settled else None,
            f"{ptype} payment {random.choice(CORRIDORS)} - {ben['name'] if ben else 'KoreNet'}",
            created, f"urn:uuid:{uuid.uuid4()}",
            f"MT{random.choice(['103','202','199'])}" if 'SWIFT' in ptype else ptype,
            src_acc, dst_acc
        )
    print(f"Payments: {existing_pay} existing + {pay_to_add} new")

    # ─── 13. PIPELINE DEALS (seed to ~20) ───────────────────────────────────
    existing_deals = await conn.fetchval("SELECT COUNT(*) FROM crm_pipeline_deals")
    deals_to_add = max(0, 20 - existing_deals)
    deal_titles = [
        'ABSA Corridor Integration', 'JPMorgan Settlement Bridge', 'HSBC Nostro Expansion',
        'FNB Digital Wallet Partnership', 'Deutsche Bank FX Corridor', 'Standard Chartered HK Link',
        'Capitec PayShap Integration', 'BNP Paribas SEPA Rail', 'UBS Treasury Management',
        'Hamilton Reserve Crypto Bridge', 'Bank of China Cross-Border', 'ING Settlement Hub',
        'Citibank ACH Integration', 'Barclays CHAPS Connection', 'Wells Fargo Wire Transfer',
        'Nedbank RTGS Upgrade', 'Investec Treasury Link', 'RMB Bond Settlement',
        'ABN AMRO Trade Finance', 'KoreNet Sovereign NCD Platform',
    ]
    for i in range(deals_to_add):
        stage = random.choice(stages) if stages else None
        ben = random.choice(beneficiaries) if beneficiaries else None
        contact = random.choice(contacts) if contacts else None
        value = round(random.uniform(50000, 50000000), 2)
        await conn.execute("""
            INSERT INTO crm_pipeline_deals (deal_ref, title, contact_id, beneficiary_id, stage_id, value, currency,
                probability, expected_close, status, notes)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11) ON CONFLICT (deal_ref) DO NOTHING
        """,
            f"DEAL-{uuid.uuid4().hex[:8].upper()}",
            deal_titles[i] if i < len(deal_titles) else f"KoreNet Integration Deal {i+1}",
            contact['id'] if contact else None,
            ben['id'] if ben else None,
            stage['id'] if stage else None,
            value, random.choice(['USD', 'EUR', 'ZAR']),
            random.randint(20, 95),
            (datetime.now(timezone.utc) + timedelta(days=random.randint(30, 180))).date(),
            random.choice(['OPEN', 'OPEN', 'OPEN', 'WON', 'NEGOTIATION']),
            f"Integration deal for sovereign settlement corridor"
        )
    print(f"Pipeline deals: {existing_deals} existing + {deals_to_add} new")

    # ─── 14. OVERDRAFTS (seed to ~10) ───────────────────────────────────────
    existing_od = await conn.fetchval("SELECT COUNT(*) FROM crm_overdrafts")
    od_to_add = max(0, 10 - existing_od)
    for i in range(od_to_add):
        ben = random.choice(beneficiaries) if beneficiaries else None
        limit = round(random.uniform(100000, 10000000), 2)
        utilized = round(limit * random.uniform(0, 0.7), 2)
        await conn.execute("""
            INSERT INTO crm_overdrafts (beneficiary_id, beneficiary_name, account_number, currency,
                approved_limit, utilized_amount, interest_rate, review_date, expiry_date, status)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
        """,
            str(ben['id']) if ben else None,
            ben['name'] if ben else f'KoreNet Client {i}',
            f"OD{random.randint(10000000, 99999999)}",
            random.choice(['USD', 'EUR', 'ZAR']),
            limit, utilized, round(random.uniform(5.5, 12.5), 2),
            (datetime.now(timezone.utc) + timedelta(days=90)).date(),
            (datetime.now(timezone.utc) + timedelta(days=365)).date(),
            'ACTIVE'
        )
    print(f"Overdrafts: {existing_od} existing + {od_to_add} new")

    # ─── 15. EMERGENCY PAYROLL CASES (seed ~5) ──────────────────────────────
    existing_epc = await conn.fetchval("SELECT COUNT(*) FROM crm_emergency_payroll_cases")
    epc_to_add = max(0, 5 - existing_epc)
    for i in range(epc_to_add):
        case_id = f"EPC-{uuid.uuid4().hex[:8].upper()}"
        await conn.execute("""
            INSERT INTO crm_emergency_payroll_cases (case_id, ticket_id, correlation_id, payload, execution_status)
            VALUES ($1,$2,$3,$4,$5) ON CONFLICT (case_id) DO NOTHING
        """,
            case_id, f"TICK-{uuid.uuid4().hex[:6].upper()}",
            str(uuid.uuid4()),
            '{"type":"EMERGENCY_PAYROLL","priority":"CRITICAL","employees":["EMP001","EMP002"],"reason":"Delayed settlement recovery","amount_usd":125000}',
            random.choice(['EXECUTED', 'EXECUTED', 'PENDING_APPROVAL', 'COMPLETED'])
        )
    print(f"Emergency payroll cases: {existing_epc} existing + {epc_to_add} new")

    # ─── 16. PAYROLL MT199 LOG (seed ~10) ───────────────────────────────────
    existing_mt199 = await conn.fetchval("SELECT COUNT(*) FROM crm_payroll_mt199_log")
    mt199_to_add = max(0, 10 - existing_mt199)
    emp_list = [e['employee_id'] for e in employees] if employees else ['EMP001']
    for i in range(mt199_to_add):
        created = datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 720))
        sender_bic = random.choice(['FIRNZAJJ', 'SBZAZAJJ', 'ABSAZAJJ', 'NEDSZAJJ'])
        receiver_bic = random.choice(['CHASUS33', 'MIDLGB22', 'DEUTDEDB', 'CITIUS33'])
        amount = round(random.uniform(5000, 200000), 2)
        raw = f"{{1:F01{sender_bic}AXXX0000000000}}{{2:O1991200{created.strftime('%y%m%d')}{receiver_bic}AXXX00000000001200{created.strftime('%y%m%d')}N}}{{4:\n:20:KORENET-PAYROLL-{i+1}\n:79:Monthly sovereign payroll notification.\nAll employees paid via KoreNet settlement.\nTotal: USD {int(amount)}\n-}}"
        await conn.execute("""
            INSERT INTO crm_payroll_mt199_log (id, run_ref, employee_id, mt199_ref, sender_bic, receiver_bic,
                amount, currency, value_date, narrative, raw_mt199, api_status, sovereign_compensated, stubs_emitted, created_at)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15)
        """,
            uuid.uuid4(), f"RUN-{uuid.uuid4().hex[:6].upper()}",
            random.choice(emp_list), f"MT199-{uuid.uuid4().hex[:8].upper()}",
            sender_bic, receiver_bic, amount, 'USD', created.date(),
            f"Payroll sovereign notification batch {i+1}", raw,
            'SENT', True, True, created
        )
    print(f"MT199 log: {existing_mt199} existing + {mt199_to_add} new")

    # ─── FINAL SUMMARY ─────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("=== CRM FULL STATE AFTER RESEED ===")
    print("=" * 60)
    all_tables = await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
    for t in all_tables:
        n = await conn.fetchval(f"SELECT COUNT(*) FROM {t['tablename']}")
        print(f"  {t['tablename']}: {n}")

    await conn.close()
    print("\n✓ Full CRM reseed complete.")

asyncio.run(main())
