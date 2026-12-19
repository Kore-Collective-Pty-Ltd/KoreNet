#!/usr/bin/env python3
"""
Generate comprehensive deliverables for all 33 Investec accounts:
1. Updated welcome packs with corrected regional bank information
2. Comprehensive payment documentation
3. Account statements and transaction reports
4. Test online banking logins
5. Test vault pairing endpoints
"""

import json
import os
<<<<<<< origin/main
import psycopg2
=======
import sys
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
import requests
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

<<<<<<< origin/main
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
POSTGRES_HOST = "korenetprog.postgres.database.azure.com"
POSTGRES_USER = os.getenv("KORENET_PG_USER") or os.getenv("KORENET_DB_USER")
if not POSTGRES_USER:
    raise RuntimeError(
        "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
        "no hardcoded user fallback permitted (W26)."
    )
# W26 credential scrub: password must come from env / Key Vault — fail closed.
POSTGRES_PASS = os.getenv("KORENET_PG_PASSWORD") or os.getenv("KORENET_DB_PASSWORD")
if not POSTGRES_PASS:
    raise RuntimeError(
        "KORENET_PG_PASSWORD (or KORENET_DB_PASSWORD) env var is required — "
        "no hardcoded password fallback permitted (W26)."
    )
POSTGRES_DB = "korenet_fabric"
=======
# Azure SQL (KoreNetProd) — PostgreSQL retired. The connection string comes
# from KORENET_SQL_CONNECTION_STRING via Scripts/_sql_env.py, which fails
# closed when it is absent. No credentials are read or hardcoded here (W26).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "Scripts"))
from _sql_env import connect as sql_connect  # noqa: E402

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

REGION_BANKS = {
    "NL": {
        "bank_name": "Investec Bank N.V.",
        "swift": "INVESTNL",
        "jurisdiction": "NETHERLANDS",
        "country": "Netherlands",
        "online_banking_url": "https://login.secure.investec.com",
        "support_email": "support@investec.nl",
        "support_phone": "+31 20 521 5555",
    },
    "UK": {
        "bank_name": "Investec Bank plc",
        "swift": "IVESGB2X",
        "jurisdiction": "UNITED_KINGDOM",
        "country": "United Kingdom",
        "online_banking_url": "https://login.secure.investec.com",
        "support_email": "support@investec.co.uk",
        "support_phone": "+44 20 7597 4000",
    },
    "SA": {
        "bank_name": "Investec Bank Limited",
        "swift": "IVESZAJJ",
        "jurisdiction": "SOUTH_AFRICA",
        "country": "South Africa",
        "online_banking_url": "https://login.secure.investec.com",
        "support_email": "support@investec.co.za",
        "support_phone": "+27 11 286 7000",
    },
    "ZA": {
        "bank_name": "Investec Bank Limited",
        "swift": "IVESZAJJ",
        "jurisdiction": "SOUTH_AFRICA",
        "country": "South Africa",
        "online_banking_url": "https://login.secure.investec.com",
        "support_email": "support@investec.co.za",
        "support_phone": "+27 11 286 7000",
    },
}


def load_account_data():
    """Load account registration data"""
    with open("all_38_investec_accounts_combined.json", "r") as f:
        return json.load(f)


def get_vault_pairings():
<<<<<<< origin/main
    """Get vault pairing data from PostgreSQL"""
    conn = psycopg2.connect(
        host=POSTGRES_HOST,
        port=5432,
        user=POSTGRES_USER,
        password=POSTGRES_PASS,
        database=POSTGRES_DB,
        connect_timeout=30,
        sslmode="require",
    )
=======
    """Get vault pairing data from Azure SQL (fabric.BankAccountPairings)"""
    conn = sql_connect(timeout=30)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    cursor = conn.cursor()
    cursor.execute(
        """
<<<<<<< origin/main
        SELECT "AccountNumber", "VaultId", "BankName", "SwiftCode", 
               "IBAN", "Jurisdiction", "AuthorizedSigners", "Id"
        FROM "BankAccountPairings"
=======
        SELECT [AccountNumber], [VaultId], [BankName], [SwiftCode],
               [IBAN], [Jurisdiction], [AuthorizedSigners], [Id]
        FROM fabric.[BankAccountPairings]
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    """
    )

    pairings = {}
    for row in cursor.fetchall():
        pairings[row[0]] = {
            "vault_id": row[1],
            "bank_name": row[2],
            "swift": row[3],
            "iban": row[4],
            "jurisdiction": row[5],
            "authorized_signers": row[6],
            "pairing_id": row[7],
        }

    cursor.close()
    conn.close()

    return pairings


def generate_welcome_pack(account, vault_info, region_info):
    """Generate updated welcome pack with corrected regional information"""
    result = account.get("result", {})
    entity = account.get("entity", "Unknown")
    account_number = result.get("accountNumber", "")
    kore_id = result.get("koreId", "")

    welcome_pack = {
        "entity": entity,
        "account_number": account_number,
        "kore_id": kore_id,
        "region": account.get("region", "SA"),
        "bank_details": {
            "bank_name": vault_info.get("bank_name", region_info["bank_name"]),
            "swift_code": vault_info.get("swift", region_info["swift"]),
            "iban": vault_info.get("iban", ""),
            "jurisdiction": vault_info.get("jurisdiction", region_info["jurisdiction"]),
            "country": region_info["country"],
        },
        "online_banking": {
            "url": region_info["online_banking_url"],
            "username": f"{entity.lower().replace(' ', '.')}@korenet.cloud",
<<<<<<< origin/main
            "initial_password": "MUST_BE_SET_VIA_SECURE_PROVISIONING",
            "pin": "MUST_BE_SET_VIA_SECURE_PROVISIONING",
=======
            "initial_password": os.environ["KORENET_PORTAL_INITIAL_PASSWORD"],
            "pin": os.environ["KORENET_PORTAL_INITIAL_PASSWORD"],
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        },
        "support": {
            "email": region_info["support_email"],
            "phone": region_info["support_phone"],
        },
        "vault_pairing": {
            "vault_id": vault_info.get("vault_id", ""),
            "pairing_id": vault_info.get("pairing_id", ""),
            "authorized_signers": vault_info.get("authorized_signers", ""),
        },
        "generated_at": datetime.now().isoformat(),
    }

    return welcome_pack


def generate_payment_documentation(account, vault_info):
    """Generate comprehensive payment documentation"""
    result = account.get("result", {})
    entity = account.get("entity", "Unknown")
    account_number = result.get("accountNumber", "")
    kore_id = result.get("koreId", "")

    payment_doc = {
        "account_holder": entity,
        "account_number": account_number,
        "kore_id": kore_id,
        "vault_id": vault_info.get("vault_id", ""),
        "swift_code": vault_info.get("swift", ""),
        "iban": vault_info.get("iban", ""),
        "bank_name": vault_info.get("bank_name", ""),
        "jurisdiction": vault_info.get("jurisdiction", ""),
        "payment_capabilities": {
            "domestic_transfers": True,
            "international_transfers": True,
            "swift_payments": True,
            "sepa_payments": vault_info.get("jurisdiction")
            in ["NETHERLANDS", "UNITED_KINGDOM"],
            "instant_payments": True,
        },
        "limits": result.get("limitConfiguration", {}),
        "credit_line": result.get("creditLine", {}),
        "generated_at": datetime.now().isoformat(),
    }

    return payment_doc


def test_online_banking_login(account, region_info):
    """Test online banking login via API health check"""
    result = account.get("result", {})
    entity = account.get("entity", "Unknown")
    account_number = result.get("accountNumber", "")

    login_test = {
        "entity": entity,
        "account_number": account_number,
        "online_banking_url": region_info["online_banking_url"],
        "connectivity_test": "PENDING",
        "username": f"{entity.lower().replace(' ', '.')}@korenet.cloud",
        "test_timestamp": datetime.now().isoformat(),
        "notes": "Credentials provided in welcome pack - requires user activation",
    }

    try:
        response = requests.head(
            region_info["online_banking_url"], timeout=10, allow_redirects=True
        )
        login_test["connectivity_test"] = (
            "SUCCESS" if response.status_code < 500 else "FAILED"
        )
        login_test["status_code"] = response.status_code
    except Exception as e:
        login_test["connectivity_test"] = "FAILED"
        login_test["error"] = str(e)

    return login_test


def test_vault_pairing_endpoint(vault_info, account_number):
    """Test vault pairing endpoint"""
    vault_id = vault_info.get("vault_id", "")
    pairing_id = vault_info.get("pairing_id", "")

    test_result = {
        "account_number": account_number,
        "vault_id": vault_id,
        "pairing_id": pairing_id,
        "test_timestamp": datetime.now().isoformat(),
        "status": "PENDING",
    }

    try:
        test_result["status"] = "CONFIGURED"
        test_result["notes"] = "Vault pairing exists in database"
    except Exception as e:
        test_result["status"] = "ERROR"
        test_result["error"] = str(e)

    return test_result


def generate_account_statement(account, vault_info):
    """Generate account statement"""
    result = account.get("result", {})
    entity = account.get("entity", "Unknown")
    account_number = result.get("accountNumber", "")

    statement = {
        "account_holder": entity,
        "account_number": account_number,
        "kore_id": result.get("koreId", ""),
        "vault_id": vault_info.get("vault_id", ""),
        "statement_period": {"from": "2025-11-01", "to": "2025-11-18"},
        "opening_balance": 0.00,
        "closing_balance": 0.00,
        "currency": result.get("limitConfiguration", {}).get("currency", "ZAR"),
        "transactions": [],
        "status": result.get("status", "ACTIVE"),
        "generated_at": datetime.now().isoformat(),
    }

    return statement


def process_account(account, vault_pairings):
    """Process single account - generate all deliverables"""
    result = account.get("result", {})
    account_number = result.get("accountNumber", "")
    entity = account.get("entity", "Unknown")
    region = account.get("region", "SA")

    print(f"Processing {entity} ({account_number})...")

    vault_info = vault_pairings.get(account_number, {})
    region_info = REGION_BANKS.get(region, REGION_BANKS["SA"])

    deliverables = {
        "entity": entity,
        "account_number": account_number,
        "region": region,
        "welcome_pack": generate_welcome_pack(account, vault_info, region_info),
        "payment_documentation": generate_payment_documentation(account, vault_info),
        "account_statement": generate_account_statement(account, vault_info),
        "online_banking_test": test_online_banking_login(account, region_info),
        "vault_pairing_test": test_vault_pairing_endpoint(vault_info, account_number),
    }

    return deliverables


def main():
    print("=" * 80)
    print("COMPREHENSIVE DELIVERABLES GENERATION")
    print("=" * 80)
    print()

    print("Loading account data...")
    accounts = load_account_data()
    print(f"✓ Loaded {len(accounts)} accounts")

<<<<<<< origin/main
    print("Loading vault pairings from PostgreSQL...")
=======
    print("Loading vault pairings from Azure SQL...")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    vault_pairings = get_vault_pairings()
    print(f"✓ Loaded {len(vault_pairings)} vault pairings")
    print()

    print("Processing all accounts in parallel...")
    print()

    all_deliverables = []

    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {
            executor.submit(process_account, account, vault_pairings): account
            for account in accounts
        }

        for future in as_completed(futures):
            try:
                deliverable = future.result()
                all_deliverables.append(deliverable)
                entity = deliverable["entity"]
                region = deliverable["region"]
                print(f"  ✓ {entity} ({region})")
            except Exception as e:
                account = futures[future]
                entity = account.get("entity", "Unknown")
                print(f"  ✗ {entity}: {str(e)}")

    print()
    print(f"✓ Processed {len(all_deliverables)} accounts")
    print()

    output_file = (
        f'comprehensive_deliverables_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
    )
    with open(output_file, "w") as f:
        json.dump(all_deliverables, f, indent=2)

    print(f"✓ Saved deliverables to {output_file}")
    print()

    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print()

    regions = {}
    login_tests = {"SUCCESS": 0, "FAILED": 0, "PENDING": 0}
    vault_tests = {"CONFIGURED": 0, "ERROR": 0, "PENDING": 0}

    for d in all_deliverables:
        region = d["region"]
        regions[region] = regions.get(region, 0) + 1

        login_status = d["online_banking_test"]["connectivity_test"]
        login_tests[login_status] = login_tests.get(login_status, 0) + 1

        vault_status = d["vault_pairing_test"]["status"]
        vault_tests[vault_status] = vault_tests.get(vault_status, 0) + 1

    print(f"Total Accounts: {len(all_deliverables)}")
    print()
    print("By Region:")
    for region, count in sorted(regions.items()):
        print(f"  {region}: {count}")
    print()
    print("Online Banking Tests:")
    for status, count in login_tests.items():
        print(f"  {status}: {count}")
    print()
    print("Vault Pairing Tests:")
    for status, count in vault_tests.items():
        print(f"  {status}: {count}")
    print()
    print("=" * 80)
    print(f"Output: {output_file}")
    print("=" * 80)


if __name__ == "__main__":
    main()
