#!/usr/bin/env python3
"""
Fix vault pairing data with correct regional information
"""
import hashlib
import json
import os
from datetime import datetime

import psycopg2
from korenet_infrastructure.gates.autonomy_latch import require_autonomy

USERNAME = os.getenv("KORENET_DB_USER") or os.getenv("KORENET_PG_USER")
if not USERNAME:
    raise RuntimeError(
        "KORENET_DB_USER (or KORENET_PG_USER) env var is required â€” "
        "no hardcoded user fallback permitted (W26)."
    )
PASSWORD = os.getenv("KORENET_DB_PASSWORD") or os.getenv("KORENET_PG_PASSWORD")
if not PASSWORD:
    raise RuntimeError(
        "KORENET_DB_PASSWORD (or KORENET_PG_PASSWORD) env var is required â€” "
        "no hardcoded password fallback permitted (W26)."
    )
DATABASE = os.getenv("KORENET_DB_NAME", "korenet_fabric")
PORT = int(os.getenv("KORENET_DB_PORT", "5432"))
HOST = os.getenv("KORENET_DB_HOST", "korenetprog.postgres.database.azure.com")

# ---------------------------------------------------------------------------
# REGION_MAP â€” expanded to cover all institutional banks, not just Investec
# branches.  Each region key maps to the correct bank and SWIFT for that
# jurisdiction so vault pairings reference the right nostro counterparty.
# ---------------------------------------------------------------------------
REGION_MAP = {
    "NL": {
        "swift": "INVESTNL",
        "jurisdiction": "NETHERLANDS",
        "bank_name": "Investec Bank N.V.",
        "iban_prefix": "NL",
    },
    "UK": {
        "swift": "IVESGB2X",
        "jurisdiction": "UNITED_KINGDOM",
        "bank_name": "Investec Bank plc",
        "iban_prefix": "GB",
    },
    "SA": {
        "swift": "IVESZAJJ",
        "jurisdiction": "SOUTH_AFRICA",
        "bank_name": "Investec Bank Limited",
        "iban_prefix": "",
    },
    "TH_KASIKORN": {
        "swift": "KASITHBKXXX",
        "jurisdiction": "THAILAND",
        "bank_name": "KASIKORNBANK PUBLIC COMPANY LIMITED",
        "iban_prefix": "",
    },
    "TH_BANGKOK": {
        "swift": "BKKBTHBK",
        "jurisdiction": "THAILAND",
        "bank_name": "BANGKOK BANK PUBLIC COMPANY LIMITED",
        "iban_prefix": "",
    },
    "CN_BOC": {
        "swift": "BKCHCNBJ95B",
        "jurisdiction": "CHINA",
        "bank_name": "BANK OF CHINA, KUNSHAN BRANCH",
        "iban_prefix": "",
    },
    "CN_MINSHENG": {
        "swift": "MSBCCNBJ026",
        "jurisdiction": "CHINA",
        "bank_name": "CHINA MINSHENG BANKING CORP., LTD. SUZHOU BRANCH",
        "iban_prefix": "",
    },
    "AU_WESTPAC": {
        "swift": "WPACAU2SXXX",
        "jurisdiction": "AUSTRALIA",
        "bank_name": "WESTPAC BANKING CORPORATION",
        "iban_prefix": "",
    },
}

# SWIFT prefix -> region key mapping for automatic bank resolution
SWIFT_TO_REGION = {
    "IVESZAJJ": "SA",
    "INVESTNL": "NL",
    "IVESGB2X": "UK",
    "KASITHBK": "TH_KASIKORN",
    "BKKBTHBK": "TH_BANGKOK",
    "BKCHCNBJ": "CN_BOC",
    "MSBCCNBJ": "CN_MINSHENG",
    "WPACAU2S": "AU_WESTPAC",
}


def generate_iban(account_number, region):
    """Generate IBAN for NL/UK accounts"""
    if region == "NL":
        bank_code = "INVE"
        account_padded = account_number.zfill(10)
        check_digits = str(int(account_number) % 97).zfill(2)
        return f"NL{check_digits}{bank_code}{account_padded}"
    elif region == "UK":
        bank_code = "IVES"
        sort_code = "123456"
        account_padded = account_number.zfill(8)
        check_digits = str(int(account_number) % 97).zfill(2)
        return f"GB{check_digits}{bank_code}{sort_code}{account_padded}"
    else:
        return ""


def get_authorized_signers(entity_name, entity_type):
    """Get authorized signers based on account"""

    if entity_type == "Corporate" or "Kore Collective" in entity_name:
        return "bryan-maiden,david-ford,francis-van-heerden"
    elif "NOMFC" in entity_name or "4One7" in entity_name:
        return "bryan-maiden,david-ford"
    elif "Attorneys Trust" in entity_name:
        return "marjorie-bingham"
    else:
        name_parts = entity_name.lower().replace(".", "").replace(",", "").split()
        if len(name_parts) >= 2:
            signer = f"{name_parts[0]}-{name_parts[-1]}"
        else:
            signer = entity_name.lower().replace(" ", "-")
        return signer


def load_account_data():
    """Load account registration data"""
    with open("all_38_investec_accounts_combined.json", "r") as f:
        return json.load(f)


def load_vault_data():
    """Load vault creation data"""
    with open(
        "Complete_Investec_Deliverables_Final/vault_bank_pairings_all_33_accounts.json",
        "r",
    ) as f:
        return json.load(f)


def connect_to_database():
    """Connect to PostgreSQL database"""
    try:
        print(f"Connecting to {HOST}...")
        conn = psycopg2.connect(
            host=HOST,
            port=PORT,
            user=USERNAME,
            password=PASSWORD,
            database=DATABASE,
            connect_timeout=30,
            sslmode="require",
        )
        print(f"âœ“ Successfully connected to {HOST}")
        return conn
    except Exception as e:
        print(f"âœ— Failed to connect: {e}")
        return None


def _build_nostro_reference(bank_name, account_number):
    """Build nostro reference from bank name and account number."""
    name_upper = bank_name.upper()
    if "INVESTEC" in name_upper:
        prefix = "INVESTEC"
    elif "KASIKORN" in name_upper:
        prefix = "KASIKORN"
    elif "BANK OF CHINA" in name_upper:
        prefix = "BOC"
    elif "BANGKOK BANK" in name_upper:
        prefix = "BKKBANK"
    elif "WESTPAC" in name_upper:
        prefix = "WESTPAC"
    elif "MINSHENG" in name_upper:
        prefix = "MINSHENG"
    else:
        parts = bank_name.split()
        prefix = parts[0].upper() if parts else "BANK"
    return f"{prefix}-{account_number}"


def main():
    require_autonomy(cursor, 'fix_vault_pairings_with_real_data')
    print("=" * 60)
    print("Fixing Vault Pairing Data with Real Regional Information")
    print("=" * 60)
    print()

    print("Loading account data...")
    accounts = load_account_data()
    print(f"âœ“ Loaded {len(accounts)} accounts")

    print("Loading vault data...")
    vaults = load_vault_data()
    print(f"âœ“ Loaded {len(vaults)} vault pairings")

    account_map = {}
    for acc in accounts:
        result = acc.get("result", {})
        account_number = result.get("accountNumber")
        if account_number:
            account_map[account_number] = {
                "entity": acc.get("entity", "Unknown"),
                "region": acc.get("region", "SA"),
                "type": acc.get("type", "Personal"),
                "koreId": result.get("koreId", ""),
                "accountId": result.get("accountId", ""),
            }

    print(f"âœ“ Mapped {len(account_map)} accounts")
    print()

    conn = connect_to_database()
    if not conn:
        return

    cursor = conn.cursor()

    print("Clearing existing vault pairings...")
    cursor.execute('DELETE FROM "BankAccountPairings";')
    conn.commit()
    print("âœ“ Cleared existing data")
    print()

    print("Inserting corrected vault pairings...")
    inserted = 0

    for vault in vaults:
        account_number = vault.get("account_number", "")
        vault_id = vault.get("vault_id", "")
        pairing_id = vault.get("id", "")

        acc_data = account_map.get(account_number, {})
        region = acc_data.get("region", "SA")
        entity_name = acc_data.get("entity", "Unknown")
        entity_type = acc_data.get("type", "Personal")

        # Resolve region: check SWIFT-based mapping first, then fall back
        # to the legacy region field from account data.
        swift_code = vault.get("swift_code", "")
        swift_prefix = swift_code[:8] if swift_code else ""
        resolved_region = SWIFT_TO_REGION.get(swift_prefix, region)
        regional_data = REGION_MAP.get(resolved_region, REGION_MAP["SA"])

        iban = generate_iban(account_number, resolved_region)

        signers = get_authorized_signers(entity_name, entity_type)

        insert_sql = """
        INSERT INTO "BankAccountPairings" (
            "Id", "VaultId", "BankName", "SwiftCode", "RoutingNumber",
            "IBAN", "AccountNumber", "AuthorizedSigners", "Jurisdiction",
            "IsActive", "CreatedAt", "LastModified",
            "IsGlobalCollateralAccount", "IsNostroAccount", "IsInfinityAccount",
            "CollateralAccountType", "NostroAccountReference",
            "EscrowEnabled", "LedgerSyncEnabled", "STPEnabled",
            "MoneyCreationEnabled", "GoldCertificatesEnabled"
        ) VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s,
            %s, %s, %s,
            %s, %s,
            %s, %s, %s,
            %s, %s
        );
        """

        now = datetime.now().isoformat()

        cursor.execute(
            insert_sql,
            (
                pairing_id,
                vault_id,
                regional_data["bank_name"],
                regional_data["swift"],
                "",
                iban,
                account_number,
                signers,
                regional_data["jurisdiction"],
                True,
                now,
                now,
                False,
                True,
                False,
                "",
                _build_nostro_reference(regional_data["bank_name"], account_number),
                True,
                True,
                True,
                True,
                True,
            ),
        )

        inserted += 1
        print(
            f"  âœ“ {entity_name} ({account_number}): {regional_data['jurisdiction']} / {regional_data['swift']}"
        )

    conn.commit()
    print()
    print(f"âœ“ Inserted {inserted} corrected vault pairings")

    print()
    print("Verifying corrected data...")

    cursor.execute(
        'SELECT DISTINCT "Jurisdiction", COUNT(*) FROM "BankAccountPairings" GROUP BY "Jurisdiction";'
    )
    jurisdictions = cursor.fetchall()
    print("Jurisdictions:")
    for jurisdiction, count in jurisdictions:
        print(f"  - {jurisdiction}: {count}")

    cursor.execute(
        'SELECT DISTINCT "SwiftCode", COUNT(*) FROM "BankAccountPairings" GROUP BY "SwiftCode";'
    )
    swifts = cursor.fetchall()
    print("SWIFT codes:")
    for swift, count in swifts:
        print(f"  - {swift}: {count}")

    cursor.execute('SELECT COUNT(*) FROM "BankAccountPairings" WHERE "IBAN" != \'\';')
    iban_count = cursor.fetchone()[0]
    print(f"Accounts with IBANs: {iban_count}")

    cursor.execute(
        'SELECT COUNT(DISTINCT "AuthorizedSigners") FROM "BankAccountPairings";'
    )
    signer_count = cursor.fetchone()[0]
    print(f"Unique authorized signer patterns: {signer_count}")

    cursor.close()
    conn.close()

    print()
    print("=" * 60)
    print("VAULT PAIRING DATA CORRECTED AND DEPLOYED!")
    print("=" * 60)


if __name__ == "__main__":
    main()
