#!/usr/bin/env python3
"""Generate Citibank NY account confirmation PDFs only (no API calls needed)."""

import os
import sys

# Set dummy secrets so the module imports without failing
os.environ.setdefault("JWT_SECRET", "pdf-generation-only")
os.environ.setdefault("LICK_HMAC_SECRET", "pdf-generation-only")
os.environ.setdefault("KORENET_PROD_TOKEN", "pdf-generation-only")

# Now import from the main script
from create_citibank_ny_treasury_accounts_nem_kore_maiden import (
    ALL_ENTITIES,
    CITIBANK_NY,
    MICHAEL_BERKOWITZ,
    OUTPUT_DIR,
    SUB_ACCOUNT_TYPES,
    generate_account_confirmation_pdf,
    generate_citi_account_number,
    generate_kore_id,
)

print("=" * 80)
print("GENERATING CITIBANK N.A. NEW YORK — ACCOUNT CONFIRMATION PDFs")
print("With Biometric Verification, Full Authentication & Bank Stamp/Seal")
print("=" * 80)

all_pdfs = []

for entity in ALL_ENTITIES:
    entity_code = entity["entity_code"]
    signatory = entity["signatory"]
    entity_name = entity["legal_name"]
    treasury_kore_id = generate_kore_id("treasury")

    created_accounts = []
    for sub_type in SUB_ACCOUNT_TYPES:
        acct_number = generate_citi_account_number()
        acct_id = f"CITI-{entity_code}-{sub_type['suffix']}-20260506"
        label = sub_type["label"]
        if sub_type["suffix"] == "PERSONAL":
            holder = signatory["name"]
        else:
            holder = entity_name

        account_record = {
            "account_id": acct_id,
            "account_number": acct_number,
            "account_holder": holder,
            "account_name": f"{holder} — {label}",
            "account_type": label,
            "category": sub_type["category"],
            "suffix": sub_type["suffix"],
            "label": label,
            "description": sub_type["description"],
            "currency": "USD",
            "bank": CITIBANK_NY["bank_name"],
            "swift": CITIBANK_NY["swift_bic"],
            "routing": CITIBANK_NY["routing_number"],
            "branch": CITIBANK_NY["branch_name"],
            "country": CITIBANK_NY["country"],
            "status": "ACTIVE",
            "apo_state": "SPENDABLE",
            "relationship_manager": MICHAEL_BERKOWITZ["name"],
            "bank_officer": MICHAEL_BERKOWITZ["name"],
            "bank_officer_email": MICHAEL_BERKOWITZ["email"],
            "bank_officer_title": MICHAEL_BERKOWITZ["title"],
            "kore_id": generate_kore_id("account"),
            "treasury_linked": True,
            "treasury_kore_id": treasury_kore_id,
        }
        created_accounts.append(account_record)

    onboarding_result = {
        "accounts": created_accounts,
        "treasuryKoreId": treasury_kore_id,
        "vaultKoreId": generate_kore_id("vault"),
        "entityKoreId": generate_kore_id("entity"),
    }

    pdf_path = generate_account_confirmation_pdf(entity, onboarding_result)
    if pdf_path:
        all_pdfs.append(pdf_path)
        print(f"  [{entity_code}] {pdf_path}")

print("=" * 80)
print(f"Total PDFs generated: {len(all_pdfs)}")
print(f"Output directory: {OUTPUT_DIR}")
print("=" * 80)
