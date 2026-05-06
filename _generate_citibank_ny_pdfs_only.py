#!/usr/bin/env python3
"""Generate Citibank NY account confirmation PDFs using real account numbers
from _bank_accounts_citibank_ny.py (no API calls needed)."""

import os
import sys

# Set dummy secrets so the module imports without failing
os.environ.setdefault("JWT_SECRET", "pdf-generation-only")
os.environ.setdefault("LICK_HMAC_SECRET", "pdf-generation-only")
os.environ.setdefault("KORENET_PROD_TOKEN", "pdf-generation-only")

from _bank_accounts_citibank_ny import (
    BRYAN_MAIDEN_ACCOUNTS,
    KORE_COLLECTIVE_ACCOUNTS,
    NEM_ACCOUNTS,
)
from create_citibank_ny_treasury_accounts_nem_kore_maiden import (
    ALL_ENTITIES,
    CITIBANK_NY,
    MICHAEL_BERKOWITZ,
    OUTPUT_DIR,
    generate_account_confirmation_pdf,
    generate_kore_id,
)

# Map entity codes to their real account data from config
ENTITY_ACCOUNT_MAP = {
    "KORE": KORE_COLLECTIVE_ACCOUNTS,
    "NEM": NEM_ACCOUNTS,
    "BWM": BRYAN_MAIDEN_ACCOUNTS,
}

# Map suffix keys to the config categories and ordering
SUFFIX_CATEGORY_MAP = {
    "treasury": [
        ("TREASURY", "Sovereign Treasury Account"),
        ("CORRESPONDING", "Corresponding Account"),
        ("SETTLEMENT", "Settlement Account"),
        ("NOSTRO", "Nostro Account (USD)"),
        ("VOSTRO", "Vostro Account (USD)"),
    ],
    "operational": [
        ("OPERATIONAL", "Operational Account"),
        ("POSTING", "Posting Account"),
        ("SUSPENSE", "Suspense Account"),
        ("ESCROW", "Escrow Facility"),
    ],
    "corporate": [
        ("CORPORATE", "Corporate Account"),
    ],
    "personal": [
        ("PERSONAL", "Personal Account"),
    ],
}

print("=" * 80)
print("GENERATING CITIBANK N.A. NEW YORK — ACCOUNT CONFIRMATION PDFs")
print("With REAL Account Numbers from Bank Config")
print("With Biometric Verification, Full Authentication & Bank Stamp/Seal")
print("=" * 80)

all_pdfs = []

for entity in ALL_ENTITIES:
    entity_code = entity["entity_code"]
    signatory = entity["signatory"]
    entity_name = entity["legal_name"]
    treasury_kore_id = generate_kore_id("treasury")

    acct_config = ENTITY_ACCOUNT_MAP[entity_code]

    # Build account list from real config data
    created_accounts = []
    for cat_key in ["treasury", "operational", "corporate", "personal"]:
        accts_in_cat = acct_config.get(cat_key, [])
        for acct in accts_in_cat:
            account_type = acct.get("account_type", "Account")
            suffix = (
                acct.get("account_id", "").split("-")[-1]
                if "-" in acct.get("account_id", "")
                else account_type.upper().replace(" ", "_")
            )

            if acct["account_type"] == "Personal Account":
                holder = signatory["name"]
            else:
                holder = acct.get("account_holder", entity_name)

            account_record = {
                "account_id": acct["account_id"],
                "account_number": acct["account_number"],
                "account_holder": holder,
                "account_name": f"{holder} — {account_type}",
                "account_type": account_type,
                "category": acct.get("category", "TREASURY"),
                "suffix": suffix,
                "label": account_type,
                "description": f"{account_type} at Citibank N.A. New York",
                "currency": acct.get("currency", "USD"),
                "bank": CITIBANK_NY["bank_name"],
                "swift": CITIBANK_NY["swift_bic"],
                "routing": CITIBANK_NY["routing_number"],
                "branch": CITIBANK_NY["branch_name"],
                "country": CITIBANK_NY["country"],
                "status": acct.get("status", "ACTIVE"),
                "apo_state": acct.get("apo_state", "SPENDABLE"),
                "relationship_manager": MICHAEL_BERKOWITZ["name"],
                "bank_officer": MICHAEL_BERKOWITZ["name"],
                "bank_officer_email": MICHAEL_BERKOWITZ["email"],
                "bank_officer_title": MICHAEL_BERKOWITZ["title"],
                "kore_id": generate_kore_id("account"),
                "treasury_linked": True,
                "treasury_kore_id": treasury_kore_id,
            }
            created_accounts.append(account_record)

    acct_count = len(created_accounts)
    print(
        f"\n  [{entity_code}] {entity_name} — {acct_count} accounts with real numbers:"
    )
    for a in created_accounts:
        print(f"    {a['label']:35s} {a['account_number']}")

    onboarding_result = {
        "accounts": created_accounts,
        "treasuryKoreId": treasury_kore_id,
        "vaultKoreId": generate_kore_id("vault"),
        "entityKoreId": generate_kore_id("entity"),
    }

    pdf_path = generate_account_confirmation_pdf(entity, onboarding_result)
    if pdf_path:
        all_pdfs.append(pdf_path)
        print(f"  [{entity_code}] PDF: {pdf_path}")

print("\n" + "=" * 80)
print(f"Total PDFs generated: {len(all_pdfs)}")
print(f"Output directory: {OUTPUT_DIR}")
print("=" * 80)
