<<<<<<< origin/main
#!/usr/bin/env python3
"""
Add South African and International Bank Vaults Directly to PostgreSQL Database
Ensures all SA banks and specified international banks are in the vault inventory.

Uses kubectl to execute SQL directly against the PostgreSQL database.
NO MOCKS OR SIMULATIONS - Production mode only
"""

import json
import os
import subprocess
import sys
import uuid
from datetime import datetime
from typing import Any, Dict, List

SA_INSTITUTIONAL_VAULTS = [
    {
        "name": "ABSA Bank Limited",
        "swift": "ABSAZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,  # Institutional
        "balance": 100_000_000_000.0,
        "local_bank_id": "ABSA-REF-ZA-001",
    },
    {
        "name": "First National Bank (FNB)",
        "swift": "FIRNZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 80_000_000_000.0,
        "local_bank_id": "FNB-REF-ZA-001",
    },
    {
        "name": "Nedbank Limited",
        "swift": "NEDSZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 70_000_000_000.0,
        "local_bank_id": "NEDBANK-REF-ZA-001",
    },
    {
        "name": "Capitec Bank",
        "swift": "CABLZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 50_000_000_000.0,
        "local_bank_id": "CAPITEC-REF-ZA-001",
    },
    {
        "name": "Investec Bank Limited",
        "swift": "IVESZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 60_000_000_000.0,
        "local_bank_id": "INVESTEC-REF-ZA-001",
    },
    {
        "name": "Standard Bank South Africa",
        "swift": "SBZAZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 90_000_000_000.0,
        "local_bank_id": "SBSA-REF-ZA-001",
    },
    {
        "name": "Stanbic Bank South Africa",
        "swift": "SBICZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 40_000_000_000.0,
        "local_bank_id": "STANBIC-REF-ZA-001",
    },
    {
        "name": "African Bank Limited",
        "swift": "AFRCZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 20_000_000_000.0,
        "local_bank_id": "AFRICANBANK-REF-ZA-001",
    },
    {
        "name": "TymeBank",
        "swift": "CBZAZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 15_000_000_000.0,
        "local_bank_id": "TYMEBANK-REF-ZA-001",
    },
    {
        "name": "Discovery Bank",
        "swift": "DISCZA JJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 25_000_000_000.0,
        "local_bank_id": "DISCOVERY-REF-ZA-001",
    },
]

INTERNATIONAL_INSTITUTIONAL_VAULTS = [
    {
        "name": "JPMorgan Chase",
        "swift": "CHASUS33XXX",
        "country": "United States",
        "currency": "USD",
        "vault_type": 2,
        "balance": 50_000_000_000.0,
        "local_bank_id": "JPMC-REF-US-001",
    },
    {
        "name": "HSBC UK",
        "swift": "HBUKGB4BXXX",
        "country": "United Kingdom",
        "currency": "GBP",
        "vault_type": 2,
        "balance": 30_000_000_000.0,
        "local_bank_id": "HSBC-REF-UK-001",
    },
    {
        "name": "HSBC Hong Kong",
        "swift": "HSBCHKHHXXX",
        "country": "Hong Kong",
        "currency": "HKD",
        "vault_type": 2,
        "balance": 200_000_000_000.0,
        "local_bank_id": "HSBC-REF-HK-001",
    },
    {
        "name": "Wells Fargo Bank",
        "swift": "WFBIUS6SXXX",
        "country": "United States",
        "currency": "USD",
        "vault_type": 2,
        "balance": 40_000_000_000.0,
        "local_bank_id": "WELLS-REF-US-001",
    },
    {
        "name": "Citibank N.A.",
        "swift": "CITIUS33XXX",
        "country": "United States",
        "currency": "USD",
        "vault_type": 2,
        "balance": 45_000_000_000.0,
        "local_bank_id": "CITI-REF-US-001",
    },
]


def generate_vault_id(bank_name: str) -> str:
    """Generate vault ID from bank name"""
    clean_name = (
        bank_name.upper()
        .replace(" ", "-")
        .replace(".", "")
        .replace("(", "")
        .replace(")", "")
    )
    return f"{clean_name}-{uuid.uuid4().hex[:8].upper()}"


def insert_vault_to_db(vault: Dict[str, Any]) -> bool:
    """Insert vault directly into PostgreSQL database via kubectl"""
    vault_id = generate_vault_id(vault["name"])
    vault_name = f"{vault['name']} Institutional Vault"
    owner_id = "korenet-system"

    sql = f"""
    INSERT INTO "Vaults"
    ("Id", "VaultType", "Balance", "Currency", "EncryptedOwnerId", "VaultName",
     "WeeklyLimit", "DailyLimit", "PerTxLimit", "CreatedAt", "LastModified")
    VALUES
    ('{vault_id}', {vault['vault_type']}, {vault['balance']}, '{vault['currency']}', '{owner_id}', '{vault_name}',
     1000000000, 200000000, 100000000, NOW(), NOW())
    ON CONFLICT ("Id") DO NOTHING;
    """

    try:
        get_password_cmd = [
            "kubectl",
            "get",
            "secret",
            "-n",
            "korenet-prod",
            "postgresql-credentials",
            "-o",
            "jsonpath={.data.password}",
        ]
        password_result = subprocess.run(
            get_password_cmd, capture_output=True, text=True, timeout=10
        )
        if password_result.returncode != 0:
            print(f"❌ Failed to get PostgreSQL password: {password_result.stderr}")
            return False

        import base64

        password = base64.b64decode(password_result.stdout).decode("utf-8")

        cmd = [
            "kubectl",
            "exec",
            "-i",
            "-n",
            "korenet-prod",
            "postgres-0",
            "--",
            "bash",
            "-c",
            f"PGPASSWORD={password} psql -U korenet -d korenet",
        ]

        result = subprocess.run(
            cmd, input=sql, capture_output=True, text=True, timeout=30
        )

        if result.returncode == 0:
            if "INSERT 0 1" in result.stdout:
                print(f"✅ Created vault: {vault_name}")
                return True
            elif "INSERT 0 0" in result.stdout:
                print(f"⚠️  Vault already exists: {vault_name}")
                return True
            else:
                print(f"✅ Vault processed: {vault_name}")
                return True
        else:
            print(f"❌ Failed to create vault {vault_name}: {result.stderr}")
            return False

    except subprocess.TimeoutExpired:
        print(f"❌ Timeout creating vault: {vault_name}")
        return False
    except Exception as e:
        print(f"❌ Error creating vault {vault_name}: {e}")
        return False


def main():
    """Main entry point"""
    print("\n" + "=" * 80)
    print("🏦 KORENET SA & INTERNATIONAL BANK VAULT DATABASE INSERTION")
    print("=" * 80)
    print("Adding vaults directly to PostgreSQL database")
    print(
        "SA Banks: ABSA, FNB, Nedbank, Capitec, Investec, Standard Bank, Stanbic, African Bank, TymeBank, Discovery Bank"
    )
    print("International: JP Morgan, HSBC UK, HSBC HK, Wells Fargo, Citibank")
    print("=" * 80 + "\n")

    created_count = 0
    failed_count = 0

    print(f"\n{'='*80}")
    print(f"🇿🇦 CREATING {len(SA_INSTITUTIONAL_VAULTS)} SOUTH AFRICAN BANK VAULTS")
    print(f"{'='*80}")

    for vault in SA_INSTITUTIONAL_VAULTS:
        if insert_vault_to_db(vault):
            created_count += 1
        else:
            failed_count += 1

    print(f"\n{'='*80}")
    print(
        f"🌐 CREATING {len(INTERNATIONAL_INSTITUTIONAL_VAULTS)} INTERNATIONAL BANK VAULTS"
    )
    print(f"{'='*80}")

    for vault in INTERNATIONAL_INSTITUTIONAL_VAULTS:
        if insert_vault_to_db(vault):
            created_count += 1
        else:
            failed_count += 1

    print(f"\n{'='*80}")
    print("📊 VAULT CREATION SUMMARY")
    print(f"{'='*80}")
    print(f"✅ Successfully Processed: {created_count} vaults")
    print(f"❌ Failed: {failed_count} vaults")
    print(f"{'='*80}\n")

    if failed_count > 0:
        print(f"⚠️  {failed_count} vaults failed to create")
        sys.exit(1)
    else:
        print("🎉 All vaults processed successfully!")
        sys.exit(0)


if __name__ == "__main__":
    main()
=======
#!/usr/bin/env python3
"""
Add South African and International Bank Vaults Directly to PostgreSQL Database
Ensures all SA banks and specified international banks are in the vault inventory.

Uses kubectl to execute SQL directly against the PostgreSQL database.
NO MOCKS OR SIMULATIONS - Production mode only
"""

raise RuntimeError(
    "RETIRED (fail-closed): ungated vault registration write. "
    "Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) "
    "before use."
)

import json
import os
import subprocess
import sys
import uuid
from datetime import datetime
from typing import Any, Dict, List

SA_INSTITUTIONAL_VAULTS = [
    {
        "name": "ABSA Bank Limited",
        "swift": "ABSAZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,  # Institutional
        "balance": 100_000_000_000.0,
        "local_bank_id": "ABSA-REF-ZA-001",
    },
    {
        "name": "First National Bank (FNB)",
        "swift": "FIRNZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 80_000_000_000.0,
        "local_bank_id": "FNB-REF-ZA-001",
    },
    {
        "name": "Nedbank Limited",
        "swift": "NEDSZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 70_000_000_000.0,
        "local_bank_id": "NEDBANK-REF-ZA-001",
    },
    {
        "name": "Capitec Bank",
        "swift": "CABLZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 50_000_000_000.0,
        "local_bank_id": "CAPITEC-REF-ZA-001",
    },
    {
        "name": "Investec Bank Limited",
        "swift": "IVESZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 60_000_000_000.0,
        "local_bank_id": "INVESTEC-REF-ZA-001",
    },
    {
        "name": "Standard Bank South Africa",
        "swift": "SBZAZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 90_000_000_000.0,
        "local_bank_id": "SBSA-REF-ZA-001",
    },
    {
        "name": "Stanbic Bank South Africa",
        "swift": "SBICZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 40_000_000_000.0,
        "local_bank_id": "STANBIC-REF-ZA-001",
    },
    {
        "name": "African Bank Limited",
        "swift": "AFRCZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 20_000_000_000.0,
        "local_bank_id": "AFRICANBANK-REF-ZA-001",
    },
    {
        "name": "TymeBank",
        "swift": "CBZAZAJJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 15_000_000_000.0,
        "local_bank_id": "TYMEBANK-REF-ZA-001",
    },
    {
        "name": "Discovery Bank",
        "swift": "DISCZA JJXXX",
        "country": "South Africa",
        "currency": "ZAR",
        "vault_type": 2,
        "balance": 25_000_000_000.0,
        "local_bank_id": "DISCOVERY-REF-ZA-001",
    },
]

INTERNATIONAL_INSTITUTIONAL_VAULTS = [
    {
        "name": "JPMorgan Chase",
        "swift": "CHASUS33XXX",
        "country": "United States",
        "currency": "USD",
        "vault_type": 2,
        "balance": 50_000_000_000.0,
        "local_bank_id": "JPMC-REF-US-001",
    },
    {
        "name": "HSBC UK",
        "swift": "HBUKGB4BXXX",
        "country": "United Kingdom",
        "currency": "GBP",
        "vault_type": 2,
        "balance": 30_000_000_000.0,
        "local_bank_id": "HSBC-REF-UK-001",
    },
    {
        "name": "HSBC Hong Kong",
        "swift": "HSBCHKHHXXX",
        "country": "Hong Kong",
        "currency": "HKD",
        "vault_type": 2,
        "balance": 200_000_000_000.0,
        "local_bank_id": "HSBC-REF-HK-001",
    },
    {
        "name": "Wells Fargo Bank",
        "swift": "WFBIUS6SXXX",
        "country": "United States",
        "currency": "USD",
        "vault_type": 2,
        "balance": 40_000_000_000.0,
        "local_bank_id": "WELLS-REF-US-001",
    },
    {
        "name": "Citibank N.A.",
        "swift": "CITIUS33XXX",
        "country": "United States",
        "currency": "USD",
        "vault_type": 2,
        "balance": 45_000_000_000.0,
        "local_bank_id": "CITI-REF-US-001",
    },
]


def generate_vault_id(bank_name: str) -> str:
    """Generate vault ID from bank name"""
    clean_name = (
        bank_name.upper()
        .replace(" ", "-")
        .replace(".", "")
        .replace("(", "")
        .replace(")", "")
    )
    return f"{clean_name}-{uuid.uuid4().hex[:8].upper()}"


def insert_vault_to_db(vault: Dict[str, Any]) -> bool:
    """Insert vault directly into PostgreSQL database via kubectl"""
    vault_id = generate_vault_id(vault["name"])
    vault_name = f"{vault['name']} Institutional Vault"
    owner_id = "korenet-system"

    sql = f"""
    INSERT INTO "Vaults"
    ("Id", "VaultType", "Balance", "Currency", "EncryptedOwnerId", "VaultName",
     "WeeklyLimit", "DailyLimit", "PerTxLimit", "CreatedAt", "LastModified")
    VALUES
    ('{vault_id}', {vault['vault_type']}, {vault['balance']}, '{vault['currency']}', '{owner_id}', '{vault_name}',
     1000000000, 200000000, 100000000, NOW(), NOW())
    ON CONFLICT ("Id") DO NOTHING;
    """

    try:
        get_password_cmd = [
            "kubectl",
            "get",
            "secret",
            "-n",
            "korenet-prod",
            "postgresql-credentials",
            "-o",
            "jsonpath={.data.password}",
        ]
        password_result = subprocess.run(
            get_password_cmd, capture_output=True, text=True, timeout=10
        )
        if password_result.returncode != 0:
            print(f"❌ Failed to get PostgreSQL password: {password_result.stderr}")
            return False

        import base64

        password = base64.b64decode(password_result.stdout).decode("utf-8")

        cmd = [
            "kubectl",
            "exec",
            "-i",
            "-n",
            "korenet-prod",
            "postgres-0",
            "--",
            "bash",
            "-c",
            f"PGPASSWORD={password} psql -U korenet -d korenet",
        ]

        result = subprocess.run(
            cmd, input=sql, capture_output=True, text=True, timeout=30
        )

        if result.returncode == 0:
            if "INSERT 0 1" in result.stdout:
                print(f"✅ Created vault: {vault_name}")
                return True
            elif "INSERT 0 0" in result.stdout:
                print(f"⚠️  Vault already exists: {vault_name}")
                return True
            else:
                print(f"✅ Vault processed: {vault_name}")
                return True
        else:
            print(f"❌ Failed to create vault {vault_name}: {result.stderr}")
            return False

    except subprocess.TimeoutExpired:
        print(f"❌ Timeout creating vault: {vault_name}")
        return False
    except Exception as e:
        print(f"❌ Error creating vault {vault_name}: {e}")
        return False


def main():
    """Main entry point"""
    print("\n" + "=" * 80)
    print("🏦 KORENET SA & INTERNATIONAL BANK VAULT DATABASE INSERTION")
    print("=" * 80)
    print("Adding vaults directly to PostgreSQL database")
    print(
        "SA Banks: ABSA, FNB, Nedbank, Capitec, Investec, Standard Bank, Stanbic, African Bank, TymeBank, Discovery Bank"
    )
    print("International: JP Morgan, HSBC UK, HSBC HK, Wells Fargo, Citibank")
    print("=" * 80 + "\n")

    created_count = 0
    failed_count = 0

    print(f"\n{'='*80}")
    print(f"🇿🇦 CREATING {len(SA_INSTITUTIONAL_VAULTS)} SOUTH AFRICAN BANK VAULTS")
    print(f"{'='*80}")

    for vault in SA_INSTITUTIONAL_VAULTS:
        if insert_vault_to_db(vault):
            created_count += 1
        else:
            failed_count += 1

    print(f"\n{'='*80}")
    print(
        f"🌐 CREATING {len(INTERNATIONAL_INSTITUTIONAL_VAULTS)} INTERNATIONAL BANK VAULTS"
    )
    print(f"{'='*80}")

    for vault in INTERNATIONAL_INSTITUTIONAL_VAULTS:
        if insert_vault_to_db(vault):
            created_count += 1
        else:
            failed_count += 1

    print(f"\n{'='*80}")
    print("📊 VAULT CREATION SUMMARY")
    print(f"{'='*80}")
    print(f"✅ Successfully Processed: {created_count} vaults")
    print(f"❌ Failed: {failed_count} vaults")
    print(f"{'='*80}\n")

    if failed_count > 0:
        print(f"⚠️  {failed_count} vaults failed to create")
        sys.exit(1)
    else:
        print("🎉 All vaults processed successfully!")
        sys.exit(0)


if __name__ == "__main__":
    main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
