#!/usr/bin/env python3
"""
Dry Run S2S IBAN Transfer Test for UBS Switzerland
Tests IBAN validation, BIC validation, and transfer packet preparation
WITHOUT executing actual transfer
"""

import json
import re
from datetime import datetime, timezone


def validate_iban_checksum(iban: str) -> bool:
    """Validate IBAN using MOD-97 checksum algorithm"""
    # Remove spaces and convert to uppercase
    iban = iban.replace(" ", "").upper()

    # Move first 4 characters to end
    rearranged = iban[4:] + iban[:4]

    # Convert letters to numbers (A=10, B=11, ..., Z=35)
    numeric_string = ""
    for char in rearranged:
        if char.isdigit():
            numeric_string += char
        else:
            numeric_string += str(ord(char) - ord("A") + 10)

    # Calculate MOD 97
    return int(numeric_string) % 97 == 1


def validate_bic(bic: str) -> dict:
    """Validate BIC/SWIFT code format"""
    bic = bic.upper().strip()

    # BIC format: 6-letter bank code + 2-letter country + 2-letter location + optional 3-letter branch
    bic_pattern = r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$"

    if not re.match(bic_pattern, bic):
        return {"valid": False, "error": "Invalid BIC format"}

    bank_code = bic[:6]
    country_code = bic[6:8]
    location_code = bic[8:10]
    branch_code = bic[10:13] if len(bic) == 11 else None

    return {
        "valid": True,
        "bankCode": bank_code,
        "countryCode": country_code,
        "locationCode": location_code,
        "branchCode": branch_code,
        "fullBic": bic,
    }


def check_sepa_eligibility(iban: str) -> dict:
    """Check if IBAN is SEPA eligible"""
    country_code = iban[:2].upper()

    sepa_countries = [
        "AT",
        "BE",
        "BG",
        "HR",
        "CY",
        "CZ",
        "DK",
        "EE",
        "FI",
        "FR",
        "DE",
        "GR",
        "HU",
        "IS",
        "IE",
        "IT",
        "LV",
        "LI",
        "LT",
        "LU",
        "MT",
        "MC",
        "NL",
        "NO",
        "PL",
        "PT",
        "RO",
        "SM",
        "SK",
        "SI",
        "ES",
        "SE",
        "CH",
        "GB",
    ]

    is_sepa = country_code in sepa_countries

    return {
        "isSepaEligible": is_sepa,
        "countryCode": country_code,
        "supportsInstantPayments": is_sepa
        and country_code in ["DE", "FR", "IT", "ES", "NL", "AT", "BE"],
    }


def determine_settlement_rail(currency: str, iban: str, urgent: bool) -> dict:
    """Determine appropriate settlement rail"""
    country_code = iban[:2].upper()
    sepa_check = check_sepa_eligibility(iban)

    if currency == "EUR" and sepa_check["isSepaEligible"]:
        if urgent:
            return {
                "rail": "SEPA_INSTANT",
                "estimatedTime": "10 seconds",
                "cost": "LOW",
            }
        else:
            return {
                "rail": "SEPA_CREDIT_TRANSFER",
                "estimatedTime": "24 hours",
                "cost": "VERY_LOW",
            }
    elif currency in ["EUR", "USD", "GBP", "CHF"]:
        return {
            "rail": "SWIFT_MT103",
            "estimatedTime": "48 hours" if not urgent else "4 hours",
            "cost": "MEDIUM",
        }
    else:
        return {
            "rail": "CORRESPONDENT_BANKING",
            "estimatedTime": "5 days" if not urgent else "2 days",
            "cost": "HIGH",
        }


def generate_mt103_preview(transfer_data: dict) -> str:
    """Generate MT103 SWIFT message preview"""
    utc_now = datetime.now(timezone.utc)
    value_date = utc_now.strftime("%y%m%d")

    mt103 = f"""
MT103 SWIFT MESSAGE PREVIEW (DRY RUN)
=====================================

{{1:F01KORENETZXXX0000000000}}
{{2:O1031200{value_date}{transfer_data['beneficiaryBic']}XXXX00000000002510231200N}}
{{3:{{108:{transfer_data['endToEndId']}}}}}
{{4:
:20:{transfer_data['reference'][:16]}
:23B:CRED
:32A:{value_date}{transfer_data['currency']}{transfer_data['amount']},00
:50K:/{transfer_data['fromVaultId']}
KORENET UNIVERSAL SETTLEMENT SYSTEM
GENERAL BENJII COMMAND CENTER
:52A:{transfer_data.get('intermediaryBic', transfer_data['beneficiaryBic'])}
:59:/{transfer_data['beneficiaryIban']}
{transfer_data['beneficiaryName']}
{transfer_data['beneficiaryAddress']}
:70:{transfer_data['reference'][:35]}
/TEST MODE - DRY RUN
:71A:OUR
:72:/ACK/REQUEST ACKNOWLEDGMENT
/UETR/DRY-RUN-TEST-{utc_now.strftime('%Y%m%d%H%M%S')}
-}}
{{5:{{MAC:XXXXXXXX}}{{CHK:XXXXXXXXXXXX}}}}

** THIS IS A DRY RUN - NO ACTUAL TRANSFER WILL BE EXECUTED **
"""
    return mt103


def run_dry_run_test(transfer_file: str):
    """Execute dry run validation tests"""
    print("=" * 80)
    print("KORENET S2S IBAN TRANSFER - DRY RUN TEST")
    print("=" * 80)
    print()

    # Load transfer data
    with open(transfer_file, "r") as f:
        transfer_data = json.load(f)

    print("📋 TRANSFER DETAILS")
    print("-" * 80)
    print(f"From Vault: {transfer_data['fromVaultId']}")
    print(f"To IBAN: {transfer_data['beneficiaryIban']}")
    print(f"Beneficiary: {transfer_data['beneficiaryName']}")
    print(f"Amount: {transfer_data['amount']:,.2f} {transfer_data['currency']}")
    print(f"Reference: {transfer_data['reference']}")
    print()

    # Server Details
    server_details = transfer_data["metadata"]["serverDetails"]
    print("🖥️  UBS SWITZERLAND SERVER DETAILS")
    print("-" * 80)
    print(f"Server ID: {server_details['serverId']}")
    print(f"Server IP: {server_details['serverIp']}")
    print(f"WTS Server: {server_details['wtsServer']}")
    print(f"Bank Server ID: {server_details['bankServerId']}")
    print(f"Bank Address: {server_details['bankAddress']}")
    print(f"Head Office: {server_details['headOffice']}")
    print()

    # IBAN Validation
    print("✅ IBAN VALIDATION")
    print("-" * 80)
    iban = transfer_data["beneficiaryIban"]
    iban_valid = validate_iban_checksum(iban)
    print(f"IBAN: {iban}")
    print(f"Format Valid: {'✓ YES' if iban_valid else '✗ NO'}")
    print(f"Country Code: {iban[:2]}")
    print(f"Check Digits: {iban[2:4]}")
    print(f"BBAN: {iban[4:]}")
    print()

    # BIC Validation
    print("✅ BIC/SWIFT VALIDATION")
    print("-" * 80)
    bic_result = validate_bic(transfer_data["beneficiaryBic"])
    if bic_result["valid"]:
        print(f"BIC: {bic_result['fullBic']}")
        print(f"Bank Code: {bic_result['bankCode']}")
        print(f"Country: {bic_result['countryCode']}")
        print(f"Location: {bic_result['locationCode']}")
        print(f"Branch: {bic_result['branchCode'] or 'PRIMARY'}")
        print(f"Valid: ✓ YES")
    else:
        print(f"Valid: ✗ NO - {bic_result['error']}")
    print()

    # SEPA Eligibility
    print("🇪🇺 SEPA ELIGIBILITY CHECK")
    print("-" * 80)
    sepa_check = check_sepa_eligibility(iban)
    print(f"SEPA Eligible: {'✓ YES' if sepa_check['isSepaEligible'] else '✗ NO'}")
    print(f"Country: {sepa_check['countryCode']}")
    print(
        f"Instant Payments: {'✓ YES' if sepa_check['supportsInstantPayments'] else '✗ NO'}"
    )
    print()

    # Settlement Rail
    print("🚄 SETTLEMENT RAIL DETERMINATION")
    print("-" * 80)
    rail = determine_settlement_rail(
        transfer_data["currency"], iban, transfer_data["urgentPayment"]
    )
    print(f"Selected Rail: {rail['rail']}")
    print(f"Estimated Time: {rail['estimatedTime']}")
    print(f"Cost Level: {rail['cost']}")
    print()

    # Compliance Checks
    print("🔒 COMPLIANCE & SECURITY")
    print("-" * 80)
    print(
        f"Multi-Signature Required: {'✓ YES' if transfer_data['amount'] >= 1000000 else '✗ NO'}"
    )
    print(f"Signers: {', '.join(transfer_data['signers'])}")
    print(
        f"Approved Execution: {'✓ YES' if transfer_data['approvedExecution'] else '✗ NO (DRY RUN)'}"
    )
    print(f"Generate MT103: {'✓ YES' if transfer_data['generateMt103'] else '✗ NO'}")
    print(
        f"Generate pain.001: {'✓ YES' if transfer_data['generatePain001'] else '✗ NO'}"
    )
    print()

    # MT103 Preview
    print("📄 MT103 SWIFT MESSAGE PREVIEW")
    print("-" * 80)
    mt103_preview = generate_mt103_preview(transfer_data)
    print(mt103_preview)

    # Summary
    print()
    print("=" * 80)
    print("DRY RUN TEST SUMMARY")
    print("=" * 80)
    print(f"✓ IBAN Validation: {'PASSED' if iban_valid else 'FAILED'}")
    print(f"✓ BIC Validation: {'PASSED' if bic_result['valid'] else 'FAILED'}")
    print(
        f"✓ SEPA Check: {'ELIGIBLE' if sepa_check['isSepaEligible'] else 'NOT ELIGIBLE'}"
    )
    print(f"✓ Settlement Rail: {rail['rail']}")
    print(f"✓ Compliance: DRY RUN MODE - NO ACTUAL TRANSFER")
    print()
    print("⚠️  THIS WAS A DRY RUN TEST - NO FUNDS WERE TRANSFERRED")
    print("⚠️  To execute actual transfer, set approvedExecution: true")
    print("=" * 80)


if __name__ == "__main__":
    run_dry_run_test("/tmp/dry_run_s2s_iban_ubs.json")
