#!/usr/bin/env python3
"""
Seed nostro accounts and historical payments into fabric-data PostgreSQL.

This script populates:
1. Nostro accounts for major South African and international correspondent banks
2. Historical payment transactions (settlement_transactions)
3. Nostro ledger entries (mirror ledger)
4. Payment authorizations

Run: python3 tools/seed_nostro_and_payments.py
"""

import hashlib
import os
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone

try:
    import psycopg2
    from psycopg2.extras import execute_values
except ImportError:
    print("Installing psycopg2-binary...")
    os.system(f"{sys.executable} -m pip install psycopg2-binary -q")
    import psycopg2
    from psycopg2.extras import execute_values


DB_HOST = os.environ["DB_HOST"]  # e.g. your-server.postgres.database.azure.com
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_NAME = os.environ.get("DB_NAME", "korenet_fabric")
DB_USER = os.environ["DB_USER"]  # e.g. admin username
DB_PASS = os.environ["DB_PASS"]  # Required — set via environment variable


def get_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        sslmode="require",
        **{"password": DB_PASS},
    )


def generate_kore_id(prefix="KORE"):
    return f"{prefix}-{uuid.uuid4().hex[:16].upper()}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


# ═══════════════════════════════════════════════════════════════
# South African Banks + International Correspondents
# ═══════════════════════════════════════════════════════════════

NOSTRO_ACCOUNTS = [
    # South African Big 5
    {
        "nostro_account_id": "NOSTRO-ABSA-ZAR-001",
        "vault_id": "VAULT-KORE-TREASURY-ZAR",
        "bank_name": "ABSA Bank",
        "swift_code": "ABSAZAJJ",
        "account_number": "4078012345",
        "currency": "ZAR",
        "jurisdiction": "SARB",
        "current_balance": 125_000_000.00,
        "minimum_balance": 10_000_000.00,
        "maximum_balance": 500_000_000.00,
    },
    {
        "nostro_account_id": "NOSTRO-FNB-ZAR-001",
        "vault_id": "VAULT-KORE-TREASURY-ZAR",
        "bank_name": "First National Bank",
        "swift_code": "FIABORJ1",
        "account_number": "6250012345",
        "currency": "ZAR",
        "jurisdiction": "SARB",
        "current_balance": 98_500_000.00,
        "minimum_balance": 5_000_000.00,
        "maximum_balance": 500_000_000.00,
    },
    {
        "nostro_account_id": "NOSTRO-NEDBANK-ZAR-001",
        "vault_id": "VAULT-KORE-TREASURY-ZAR",
        "bank_name": "Nedbank",
        "swift_code": "NEDSZAJJ",
        "account_number": "1980012345",
        "currency": "ZAR",
        "jurisdiction": "SARB",
        "current_balance": 87_250_000.00,
        "minimum_balance": 5_000_000.00,
        "maximum_balance": 500_000_000.00,
    },
    {
        "nostro_account_id": "NOSTRO-SBSA-ZAR-001",
        "vault_id": "VAULT-KORE-TREASURY-ZAR",
        "bank_name": "Standard Bank",
        "swift_code": "SBZAZAJJ",
        "account_number": "0010012345",
        "currency": "ZAR",
        "jurisdiction": "SARB",
        "current_balance": 215_750_000.00,
        "minimum_balance": 20_000_000.00,
        "maximum_balance": 1_000_000_000.00,
    },
    {
        "nostro_account_id": "NOSTRO-INVESTEC-ZAR-001",
        "vault_id": "VAULT-KORE-TREASURY-ZAR",
        "bank_name": "Investec Bank",
        "swift_code": "ABORZA01",
        "account_number": "1000112345",
        "currency": "ZAR",
        "jurisdiction": "SARB",
        "current_balance": 175_000_000.00,
        "minimum_balance": 10_000_000.00,
        "maximum_balance": 750_000_000.00,
    },
    # USD Correspondent Accounts
    {
        "nostro_account_id": "NOSTRO-JPMC-USD-001",
        "vault_id": "VAULT-KORE-TREASURY-USD",
        "bank_name": "JPMorgan Chase",
        "swift_code": "CHASUS33",
        "account_number": "066012345",
        "currency": "USD",
        "jurisdiction": "FED",
        "current_balance": 45_000_000.00,
        "minimum_balance": 5_000_000.00,
        "maximum_balance": 200_000_000.00,
        "intermediary_bank": "Federal Reserve Bank of New York",
        "intermediary_swift": "FRNYUS33",
    },
    {
        "nostro_account_id": "NOSTRO-CITI-USD-001",
        "vault_id": "VAULT-KORE-TREASURY-USD",
        "bank_name": "Citibank",
        "swift_code": "CITIUS33",
        "account_number": "3601012345",
        "currency": "USD",
        "jurisdiction": "FED",
        "current_balance": 32_500_000.00,
        "minimum_balance": 2_000_000.00,
        "maximum_balance": 150_000_000.00,
    },
    # EUR Correspondent
    {
        "nostro_account_id": "NOSTRO-DB-EUR-001",
        "vault_id": "VAULT-KORE-TREASURY-EUR",
        "bank_name": "Deutsche Bank",
        "swift_code": "DEUTDEFF",
        "account_number": "100912345",
        "currency": "EUR",
        "jurisdiction": "ECB",
        "current_balance": 28_750_000.00,
        "minimum_balance": 2_000_000.00,
        "maximum_balance": 100_000_000.00,
    },
    # GBP Correspondent
    {
        "nostro_account_id": "NOSTRO-BARC-GBP-001",
        "vault_id": "VAULT-KORE-TREASURY-GBP",
        "bank_name": "Barclays Bank",
        "swift_code": "BARCGB22",
        "account_number": "2000612345",
        "currency": "GBP",
        "jurisdiction": "BOE",
        "current_balance": 18_250_000.00,
        "minimum_balance": 1_000_000.00,
        "maximum_balance": 75_000_000.00,
    },
    # African Corridor Banks
    {
        "nostro_account_id": "NOSTRO-SBKE-KES-001",
        "vault_id": "VAULT-KORE-TREASURY-KES",
        "bank_name": "Stanbic Bank Kenya",
        "swift_code": "SBICKENA",
        "account_number": "0100012345",
        "currency": "KES",
        "jurisdiction": "CBK",
        "current_balance": 850_000_000.00,
        "minimum_balance": 50_000_000.00,
        "maximum_balance": 5_000_000_000.00,
    },
    {
        "nostro_account_id": "NOSTRO-SBNG-NGN-001",
        "vault_id": "VAULT-KORE-TREASURY-NGN",
        "bank_name": "Stanbic IBTC Nigeria",
        "swift_code": "SBICNGLX",
        "account_number": "0039012345",
        "currency": "NGN",
        "jurisdiction": "CBN",
        "current_balance": 2_500_000_000.00,
        "minimum_balance": 100_000_000.00,
        "maximum_balance": 10_000_000_000.00,
    },
    {
        "nostro_account_id": "NOSTRO-SBGH-GHS-001",
        "vault_id": "VAULT-KORE-TREASURY-GHS",
        "bank_name": "Stanbic Bank Ghana",
        "swift_code": "SBICGHAC",
        "account_number": "0200012345",
        "currency": "GHS",
        "jurisdiction": "BOG",
        "current_balance": 120_000_000.00,
        "minimum_balance": 5_000_000.00,
        "maximum_balance": 500_000_000.00,
    },
]

# Payment types and statuses for historical data
PAYMENT_TYPES = [
    "SWIFT_MT103",
    "SWIFT_MT202",
    "RTGS",
    "EFT",
    "BANKSERV",
    "ACH",
    "CROSS_BORDER",
    "INTRA_BANK",
    "TREASURY_TRANSFER",
]

CUSTOMER_NAMES = [
    "Sasol Limited",
    "MTN Group",
    "Shoprite Holdings",
    "Naspers Limited",
    "Anglo American Platinum",
    "Gold Fields Limited",
    "Sibanye Stillwater",
    "Discovery Limited",
    "Capitec Bank",
    "Vodacom Group",
    "Clicks Group",
    "Tiger Brands",
    "Woolworths Holdings",
    "Bidvest Group",
    "Remgro Limited",
    "Sanlam Limited",
    "Old Mutual",
    "Momentum Metropolitan",
    "Telkom SA",
    "MultiChoice Group",
    "Aspen Pharmacare",
    "Sappi Limited",
    "Kumba Iron Ore",
    "Exxaro Resources",
    "Harmony Gold Mining",
    "Mediclinic International",
    "Netcare Limited",
    "Life Healthcare",
    "Dis-Chem Pharmacies",
    "Mr Price Group",
    "Truworths International",
    "The Foschini Group",
    "Pick n Pay Stores",
    "Massmart Holdings",
    "Imperial Logistics",
    "Barloworld Limited",
    "Super Group",
    "KoreNet Treasury",
    "KoreNet Settlement",
    "KoreNet Escrow",
]

GL_ACCOUNTS = [
    "GL-1001-NOSTRO-ZAR",
    "GL-1002-NOSTRO-USD",
    "GL-1003-NOSTRO-EUR",
    "GL-1004-NOSTRO-GBP",
    "GL-1005-NOSTRO-KES",
    "GL-1006-NOSTRO-NGN",
    "GL-2001-SETTLEMENT",
    "GL-2002-CLEARING",
    "GL-3001-ESCROW",
]


def seed_nostro_accounts(conn):
    """Seed nostro accounts for all major correspondent banks."""
    print("\n=== Seeding Nostro Accounts ===")
    cur = conn.cursor()

    now = datetime.now(timezone.utc)
    for acct in NOSTRO_ACCOUNTS:
        cur.execute(
            """
            INSERT INTO nostro_accounts (
                nostro_account_id, vault_id, bank_name, swift_code,
                account_number, currency, jurisdiction, current_balance,
                minimum_balance, maximum_balance, intermediary_bank,
                intermediary_swift, status, is_active, is_reconciled,
                enable_auto_reconciliation, enable_real_time_settlement,
                authorized_signers, pending_transactions, pending_amount,
                created_at, updated_at, created_by, kore_id, account_role
            ) VALUES (
                %(nostro_account_id)s, %(vault_id)s, %(bank_name)s, %(swift_code)s,
                %(account_number)s, %(currency)s, %(jurisdiction)s, %(current_balance)s,
                %(minimum_balance)s, %(maximum_balance)s, %(intermediary_bank)s,
                %(intermediary_swift)s, 'Active', true, false,
                true, true,
                'Bryan Maiden,System', 0, 0,
                %(created_at)s, %(updated_at)s, 'system-seed', %(kore_id)s, 'Nostro'
            ) ON CONFLICT (nostro_account_id) DO UPDATE SET
                current_balance = EXCLUDED.current_balance,
                status = 'Active',
                is_active = true,
                updated_at = EXCLUDED.updated_at
        """,
            {
                **acct,
                "intermediary_bank": acct.get("intermediary_bank", ""),
                "intermediary_swift": acct.get("intermediary_swift", ""),
                "created_at": now - timedelta(days=365),
                "updated_at": now,
                "kore_id": generate_kore_id("NOSTRO"),
            },
        )

    conn.commit()
    print(f"  Seeded {len(NOSTRO_ACCOUNTS)} nostro accounts")


def seed_payment_authorizations(conn):
    """Seed payment authorizations for each nostro account."""
    print("\n=== Seeding Payment Authorizations ===")
    cur = conn.cursor()

    now = datetime.now(timezone.utc)
    count = 0
    for acct in NOSTRO_ACCOUNTS:
        for ptype in ["SWIFT_MT103", "RTGS", "EFT", "CROSS_BORDER"]:
            auth_id = f"AUTH-{acct['nostro_account_id']}-{ptype}"
            cur.execute(
                """
                INSERT INTO nostro_payment_authorizations (
                    authorization_id, vault_id, nostro_account_id, payment_type,
                    daily_limit, transaction_limit, allowed_currencies,
                    allowed_rails, require_multi_signature, multi_signature_threshold,
                    authorized_signers, enable_auto_approval, enable_compliance_checks,
                    status, is_active, activated_at, created_at, updated_at
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s, %s, %s
                ) ON CONFLICT (authorization_id) DO NOTHING
            """,
                (
                    auth_id,
                    acct["vault_id"],
                    acct["nostro_account_id"],
                    ptype,
                    acct["maximum_balance"] * 0.1,
                    acct["maximum_balance"] * 0.02,
                    acct["currency"],
                    "SWIFT,RTGS,EFT,BANKSERV,ACH",
                    True,
                    2,
                    "Bryan Maiden,System",
                    True,
                    True,
                    "Active",
                    True,
                    now - timedelta(days=365),
                    now - timedelta(days=365),
                    now,
                ),
            )
            count += 1

    conn.commit()
    print(f"  Seeded {count} payment authorizations")


def seed_historical_payments(conn, num_payments=500):
    """Seed historical payment/settlement transactions spanning 12 months."""
    print(f"\n=== Seeding {num_payments} Historical Payments ===")
    cur = conn.cursor()

    now = datetime.now(timezone.utc)
    start_date = now - timedelta(days=365)

    statuses_weights = [
        ("Pending", 15),
        ("Processing", 5),
        ("Settled", 50),
        ("Failed", 8),
        ("Cancelled", 2),
        ("Reconciled", 20),
    ]
    statuses = []
    for s, w in statuses_weights:
        statuses.extend([s] * w)

    count = 0
    for i in range(num_payments):
        acct = random.choice(NOSTRO_ACCOUNTS)
        status = random.choice(statuses)
        days_ago = random.randint(0, 365)
        created = start_date + timedelta(
            days=days_ago, hours=random.randint(0, 23), minutes=random.randint(0, 59)
        )

        # Amount varies by currency
        if acct["currency"] == "ZAR":
            amount = round(random.uniform(5_000, 25_000_000), 2)
        elif acct["currency"] == "USD":
            amount = round(random.uniform(1_000, 5_000_000), 2)
        elif acct["currency"] == "EUR":
            amount = round(random.uniform(1_000, 3_000_000), 2)
        elif acct["currency"] in ("KES", "NGN", "GHS"):
            amount = round(random.uniform(50_000, 100_000_000), 2)
        else:
            amount = round(random.uniform(1_000, 1_000_000), 2)

        payment_id = f"PAY-{created.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        uetr = generate_uetr()
        customer = random.choice(CUSTOMER_NAMES)
        gl_account = random.choice(GL_ACCOUNTS)
        settlement_ref = f"SREF-{created.strftime('%Y%m%d')}-{i:06d}"
        branch_code = f"{random.randint(100, 999)}{random.randint(100, 999)}"

        settled_at = (
            created + timedelta(hours=random.randint(1, 48))
            if status in ("Settled", "Reconciled")
            else None
        )
        reconciled_at = (
            settled_at + timedelta(hours=random.randint(1, 24))
            if status == "Reconciled" and settled_at
            else None
        )
        gl_posted = status in ("Settled", "Reconciled")
        posted_at = settled_at if gl_posted else None

        description = f"{random.choice(PAYMENT_TYPES)} payment from {customer} via {acct['bank_name']}"
        last_error = f"Settlement timeout after 30s" if status == "Failed" else None

        try:
            cur.execute(
                """
                INSERT INTO settlement_transactions (
                    id, payment_id, status, gl_posted, amount, currency,
                    customer_id, customer_name, bank_name, bank_swift,
                    vault_id, settlement_reference, uetr, account_number,
                    branch_code, gl_account, description, metadata,
                    created_at, settled_at, posted_at, reconciled_at,
                    last_error, retry_count
                ) VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s
                ) ON CONFLICT (payment_id) DO NOTHING
            """,
                (
                    str(uuid.uuid4()),
                    payment_id,
                    status,
                    gl_posted,
                    amount,
                    acct["currency"],
                    generate_kore_id("CUST"),
                    customer,
                    acct["bank_name"],
                    acct["swift_code"],
                    acct["vault_id"],
                    settlement_ref,
                    uetr,
                    acct["account_number"],
                    branch_code,
                    gl_account,
                    description,
                    None,
                    created,
                    settled_at,
                    posted_at,
                    reconciled_at,
                    last_error,
                    random.randint(0, 3) if status == "Failed" else 0,
                ),
            )
            count += 1
        except Exception as e:
            print(f"  Warning: Failed to insert payment {i}: {e}")

    conn.commit()
    print(f"  Seeded {count} historical payment transactions")
    return count


def seed_nostro_transactions(conn, num_txns=200):
    """Seed nostro transactions (funding deposits, withdrawals)."""
    print(f"\n=== Seeding {num_txns} Nostro Transactions ===")
    cur = conn.cursor()

    now = datetime.now(timezone.utc)
    start_date = now - timedelta(days=365)

    count = 0
    for i in range(num_txns):
        acct = random.choice(NOSTRO_ACCOUNTS)
        days_ago = random.randint(0, 365)
        created = start_date + timedelta(days=days_ago, hours=random.randint(0, 23))

        if acct["currency"] == "ZAR":
            amount = round(random.uniform(100_000, 50_000_000), 2)
        elif acct["currency"] == "USD":
            amount = round(random.uniform(10_000, 10_000_000), 2)
        else:
            amount = round(random.uniform(10_000, 5_000_000), 2)

        status = random.choice(
            ["Completed", "Completed", "Completed", "Pending", "Failed"]
        )
        txn_id = f"NTX-{created.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        payment_id = f"PAY-{created.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        uetr = generate_uetr()
        executed_at = created if status == "Completed" else None
        settlement_date = (
            (created + timedelta(days=random.choice([0, 1, 2])))
            if status == "Completed"
            else None
        )

        try:
            cur.execute(
                """
                INSERT INTO nostro_transactions (
                    transaction_id, payment_id, uetr, source_vault_id,
                    target_nostro_account_id, amount, currency,
                    payment_reference, payment_purpose, status,
                    executed_at, settlement_date, created_at,
                    signers, enable_t0_settlement
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s,
                    %s, %s
                ) ON CONFLICT (transaction_id) DO NOTHING
            """,
                (
                    txn_id,
                    payment_id,
                    uetr,
                    acct["vault_id"],
                    acct["nostro_account_id"],
                    amount,
                    acct["currency"],
                    f"NREF-{i:06d}",
                    f"Nostro funding {acct['bank_name']}",
                    status,
                    executed_at,
                    settlement_date,
                    created,
                    "Bryan Maiden,System",
                    True,
                ),
            )
            count += 1
        except Exception as e:
            print(f"  Warning: Failed to insert nostro txn {i}: {e}")

    conn.commit()
    print(f"  Seeded {count} nostro transactions")


def seed_nostro_ledger(conn, num_entries=300):
    """Seed nostro ledger entries (mirror ledger for reconciliation)."""
    print(f"\n=== Seeding {num_entries} Nostro Ledger Entries ===")
    cur = conn.cursor()

    now = datetime.now(timezone.utc)
    start_date = now - timedelta(days=365)

    regions = ["ZA", "US", "EU", "UK", "KE", "NG", "GH"]
    directions = ["IN", "OUT"]

    count = 0
    for i in range(num_entries):
        days_ago = random.randint(0, 365)
        created = start_date + timedelta(days=days_ago, hours=random.randint(0, 23))
        region = random.choice(regions)
        direction = random.choice(directions)
        currency = {
            "ZA": "ZAR",
            "US": "USD",
            "EU": "EUR",
            "UK": "GBP",
            "KE": "KES",
            "NG": "NGN",
            "GH": "GHS",
        }[region]

        if currency == "ZAR":
            amount = round(random.uniform(10_000, 25_000_000), 2)
        elif currency == "USD":
            amount = round(random.uniform(1_000, 5_000_000), 2)
        else:
            amount = round(random.uniform(5_000, 10_000_000), 2)

        status = random.choice(
            ["MATCHED", "MATCHED", "MATCHED", "UNMATCHED", "PENDING", "EXCEPTION"]
        )
        txn_id = f"NLED-{created.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        nostro_ref = f"NREF-{uuid.uuid4().hex[:12].upper()}"
        mirror_ref = f"MREF-{uuid.uuid4().hex[:12].upper()}"
        processed_at = (
            created + timedelta(minutes=random.randint(1, 120))
            if status == "MATCHED"
            else None
        )

        try:
            cur.execute(
                """
                INSERT INTO nostro_ledger (
                    region, txn_id, amount, currency, direction,
                    status, created_at, processed_at, nostro_ref, mirror_ref, updated_at
                ) VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s
                )
            """,
                (
                    region,
                    txn_id,
                    amount,
                    currency,
                    direction,
                    status,
                    created,
                    processed_at,
                    nostro_ref,
                    mirror_ref,
                    now,
                ),
            )
            count += 1
        except Exception as e:
            print(f"  Warning: Failed to insert ledger entry {i}: {e}")

    conn.commit()
    print(f"  Seeded {count} nostro ledger entries")


def print_summary(conn):
    """Print summary of seeded data."""
    cur = conn.cursor()

    tables = [
        ("nostro_accounts", "Nostro Accounts"),
        ("nostro_payment_authorizations", "Payment Authorizations"),
        ("settlement_transactions", "Settlement/Payment Transactions"),
        ("nostro_transactions", "Nostro Transactions"),
        ("nostro_ledger", "Nostro Ledger Entries"),
    ]

    print("\n" + "=" * 60)
    print("SEED SUMMARY")
    print("=" * 60)

    for table, label in tables:
        cur.execute(f"SELECT count(*) FROM {table}")
        count = cur.fetchone()[0]
        print(f"  {label}: {count:,}")

    # Payment status breakdown
    cur.execute(
        """
        SELECT status, count(*), sum(amount)
        FROM settlement_transactions
        GROUP BY status
        ORDER BY count(*) DESC
    """
    )
    rows = cur.fetchall()
    if rows:
        print("\n  Settlement Transaction Status Breakdown:")
        for status, count, total in rows:
            print(f"    {status}: {count:,} txns, {total:,.2f} total")

    # Nostro account balances
    cur.execute(
        """
        SELECT bank_name, currency, current_balance
        FROM nostro_accounts
        WHERE is_active = true
        ORDER BY current_balance DESC
    """
    )
    rows = cur.fetchall()
    if rows:
        print("\n  Active Nostro Account Balances:")
        for bank, currency, balance in rows:
            print(f"    {bank} ({currency}): {balance:,.2f}")

    print("=" * 60)


def main():
    print("KoreNet Nostro & Historical Payment Seeder")
    print(f"Database: {DB_HOST}/{DB_NAME}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")

    conn = get_connection()

    try:
        seed_nostro_accounts(conn)
        seed_payment_authorizations(conn)
        seed_historical_payments(conn, num_payments=500)
        seed_nostro_transactions(conn, num_txns=200)
        seed_nostro_ledger(conn, num_entries=300)
        print_summary(conn)
    finally:
        conn.close()

    print("\nSeeding complete. Run the orchestrator to honour all payments.")


if __name__ == "__main__":
    main()
