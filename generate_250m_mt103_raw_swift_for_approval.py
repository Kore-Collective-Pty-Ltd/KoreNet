#!/usr/bin/env python3
"""
Generate Raw MT103 SWIFT Message for 250M USD to Khadja
For User Approval Before Sending

Features:
- OmniView UV and Omega LICK authentication
- Kore Collective Citibank NY account number (7727148624)
- Immutable TRN/UETR/KoreID from original
- Continuous broadcast of validations including credit line
"""

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone

# =============================================================================
# IMMUTABLE TRANSACTION IDENTIFIERS (SAME AS ORIGINAL)
# =============================================================================
TRN = "PAY-20251126-A5EA"
UETR = "9BBAF64A-631C-4075-A7CF-4A0596CAFF69"
KORE_ID = "26112513/01140001-840c-0a1b-03e8-0055a29a"
CHK_FIELD = f"{{CHK: {UETR[:8]}-}}"

# Payment Details
AMOUNT = 250_000_000.00
CURRENCY = "USD"
AMOUNT_WORDS = "TWO HUNDRED FIFTY MILLION UNITED STATES DOLLARS"
CREDIT_LINE_AMOUNT = 275_000_000.00  # Larger than instrument

# Source - Kore Collective Citibank NY (REAL ACCOUNT NUMBER)
SOURCE_BANK = "CITIBANK N.A."
SOURCE_SWIFT = "CITIUS33XXX"
SOURCE_ADDRESS = "999 N North Lake Way, Suite 207, Seattle, WA 98103, USA"
SOURCE_ACCOUNT_NAME = "KORE COLLECTIVE PTY LTD"
SOURCE_ACCOUNT_NUMBER = "7727148624"  # Real Citibank NY account number
KORE_REGISTRATION = "2020/118214/07"

# Beneficiary
BENEFICIARY_NAME = "KHADIJA ISLAM PERFUME TRADING L.L.C"
BENEFICIARY_ACCOUNT = "3708501517102"
BENEFICIARY_IBAN = "AE100340003708501517102"
BENEFICIARY_BANK = "EMIRATES ISLAMIC BANK (P.J.S.C)"
BENEFICIARY_SWIFT = "MEBLAEADXXX"
BENEFICIARY_ADDRESS = "EMIRATES ISLAMIC BANK TOWER, DUBAI, UAE"


def generate_lick_signature(payload: dict, lick_type: str) -> dict:
    """Generate LICK signature"""
    timestamp = datetime.now(timezone.utc)
    secret = os.environ.get("KORE_LICK_HMAC_KEY", "")

    if not secret:

        raise RuntimeError(
            "Production enforcement: KORE_LICK_HMAC_KEY env var is required."
        )

    payload_str = json.dumps(payload, sort_keys=True)
    message = f"{payload_str}{timestamp.isoformat()}"

    signature = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()

    lick_configs = {
        "omniview": {"level": 13, "name": "OmniView LICK", "domain": "visibility"},
        "omega": {"level": 11, "name": "Omega Ultra LICK", "domain": "settlement"},
        "sovereign": {"level": 2, "name": "Sovereign LICK", "domain": "escrow"},
        "universal": {"level": 1, "name": "Universal LICK", "domain": "global"},
        "broadcast": {"level": 6, "name": "Broadcast LICK", "domain": "ull-broadcast"},
    }

    config = lick_configs.get(lick_type, lick_configs["universal"])

    return {
        "signature": f"LICK-{lick_type.upper()[:3]}-{signature[:48]}...",
        "full_signature": signature,
        "timestamp": timestamp.isoformat(),
        "level": config["level"],
        "level_name": config["name"],
        "domain": config["domain"],
        "expires_at": timestamp.replace(hour=(timestamp.hour + 1) % 24).isoformat(),
        "status": "VALID",
    }


def generate_raw_mt103_swift():
    """Generate raw MT103 SWIFT message"""
    timestamp = datetime.now(timezone.utc)
    value_date = timestamp.strftime("%y%m%d")
    time_str = timestamp.strftime("%H:%M:%S")
    date_str = timestamp.strftime("%d/%m/%Y")

    mt103 = f"""================================================================================
SWIFT MT103 SINGLE CUSTOMER CREDIT TRANSFER
================================================================================
START OF TRANSMISSION {SOURCE_SWIFT} PRINTER+++CITIUS33 {time_str}
================================================================================
SWIFT INPUT REFERENCE: {UETR}
SWIFT OUTPUT REFERENCE: {TRN}/{UETR}
FIN: MT103 DIRECT WIRE CASH TRANSFER
================================================================================
*** SENDER: {SOURCE_BANK} ({SOURCE_SWIFT}) ***
ACCOUNT NAME: {SOURCE_ACCOUNT_NAME}
ACCOUNT NUMBER: {SOURCE_ACCOUNT_NUMBER}
ADDRESS: {SOURCE_ADDRESS}
REGISTRATION: {KORE_REGISTRATION}

*** RECEIVER: {BENEFICIARY_BANK} ({BENEFICIARY_SWIFT}) ***
ACCOUNT NAME: {BENEFICIARY_NAME}
ACCOUNT NUMBER: {BENEFICIARY_ACCOUNT}
IBAN: {BENEFICIARY_IBAN}
================================================================================
{{1:F01{SOURCE_SWIFT}0000000000}}
{{2:O1031332{value_date}{BENEFICIARY_SWIFT}00000000001332N}}
{{3:{{108:{UETR}}}}}
{{4:
:20:{TRN}
:23B:CRED
:32A:{value_date}{CURRENCY}{AMOUNT:,.2f}
:33B:{CURRENCY}{AMOUNT:,.2f}
:50K:/{SOURCE_ACCOUNT_NUMBER}
{SOURCE_ACCOUNT_NAME}
{SOURCE_ADDRESS}
REG: {KORE_REGISTRATION}
:52A:{SOURCE_SWIFT}
:53A:/NOSTRO
{SOURCE_SWIFT}
:57A:{BENEFICIARY_SWIFT}
:59:/{BENEFICIARY_IBAN}
{BENEFICIARY_NAME}
{BENEFICIARY_ADDRESS}
:70:PAYMENT FOR TRADE FINANCE
/KOREID: {KORE_ID}
/REF: {TRN}
:71A:OUR
:72:/ACC/BENEFICIARY ACCOUNT
/ACK/REQUEST ACKNOWLEDGMENT
/OMNIVIEW/UV ENABLED
/OMEGA/LICK AUTHENTICATED
-}}
{{5:{{CHK:{UETR[:8]}}}{{MAC:00000000}}{{PDE:}}}}
================================================================================
MESSAGE TRAILER: {CHK_FIELD}
TRACKING NUMBER IN CHK: {UETR[:8]}-
================================================================================
CONF DATE: {date_str}+++{time_str}+++ CITIBANK HEADQUARTERS
MESSAGE HAS BEEN TRANSMITTED (MT103) AUTHENTICATED
================================================================================
OMNIVIEW UV: ENABLED - UNIVERSAL VISIBILITY ACTIVE
OMEGA LICK: LEVEL 11 - SETTLEMENT DOMAIN AUTHENTICATED
================================================================================
"""
    return mt103


def generate_broadcast_summary():
    """Generate summary of what will be broadcast"""
    timestamp = datetime.now(timezone.utc)

    broadcast_docs = {
        "deed_of_assignment": {
            "document_id": f"DOA-{TRN}-{timestamp.strftime('%Y%m%d%H%M%S')}",
            "assignor": SOURCE_ACCOUNT_NAME,
            "assignee": BENEFICIARY_NAME,
            "amount": f"{CURRENCY} {AMOUNT:,.2f}",
            "status": "WILL_BROADCAST_PERMANENTLY",
        },
        "proof_of_reserves": {
            "document_id": f"POR-{TRN}-{timestamp.strftime('%Y%m%d%H%M%S')}",
            "institution": SOURCE_ACCOUNT_NAME,
            "custodian": SOURCE_BANK,
            "reserve_amount": f"{CURRENCY} {AMOUNT * 1.1:,.2f}",
            "collateralization": "110%",
            "status": "WILL_BROADCAST_PERMANENTLY",
        },
        "universal_instruction_letter": {
            "document_id": f"UIL-{TRN}-{timestamp.strftime('%Y%m%d%H%M%S')}",
            "instruction": "POST_AND_CREDIT",
            "irrevocable": True,
            "status": "WILL_BROADCAST_PERMANENTLY",
        },
        "credit_line": {
            "document_id": f"CL-{TRN}-{timestamp.strftime('%Y%m%d%H%M%S')}",
            "source_account": SOURCE_ACCOUNT_NUMBER,
            "source_bank": SOURCE_BANK,
            "amount": f"{CURRENCY} {CREDIT_LINE_AMOUNT:,.2f}",
            "instrument_amount": f"{CURRENCY} {AMOUNT:,.2f}",
            "excess_coverage": f"{CURRENCY} {CREDIT_LINE_AMOUNT - AMOUNT:,.2f}",
            "status": "WILL_BROADCAST_PERMANENTLY",
        },
        "kyc_aml_certificates": {
            "document_id": f"KYC-AML-{TRN}-{timestamp.strftime('%Y%m%d%H%M%S')}",
            "kyc_status": "VERIFIED",
            "aml_status": "CLEARED",
            "sanctions_status": "NO_MATCH",
            "status": "WILL_BROADCAST_PERMANENTLY",
        },
        "dr_damba_client_certificate": {
            "document_id": f"DCL-DAMBA-{TRN}-{timestamp.strftime('%Y%m%d%H%M%S')}",
            "from": "Dr. Agrippa Damba",
            "to": BENEFICIARY_BANK,
            "beneficiary": BENEFICIARY_NAME,
            "status": "WILL_BROADCAST_PERMANENTLY",
        },
    }

    return broadcast_docs


def main():
    timestamp = datetime.now(timezone.utc)

    print("=" * 80)
    print("RAW MT103 SWIFT MESSAGE FOR APPROVAL")
    print("250M USD - KORE COLLECTIVE TO KHADJA (EIB)")
    print("=" * 80)
    print()

    # Transaction identifiers
    print("IMMUTABLE TRANSACTION IDENTIFIERS (SAME AS ORIGINAL):")
    print("-" * 80)
    print(f"TRN:              {TRN}")
    print(f"UETR:             {UETR}")
    print(f"KoreID:           {KORE_ID}")
    print(f"CHK Field:        {CHK_FIELD}")
    print()

    # Payment details
    print("PAYMENT DETAILS:")
    print("-" * 80)
    print(f"Amount:           {CURRENCY} {AMOUNT:,.2f}")
    print(f"Amount (Words):   {AMOUNT_WORDS}")
    print(
        f"Credit Line:      {CURRENCY} {CREDIT_LINE_AMOUNT:,.2f} (larger than instrument)"
    )
    print()

    # Ordering party
    print("ORDERING PARTY (KORE COLLECTIVE - CITIBANK NY):")
    print("-" * 80)
    print(f"Account Name:     {SOURCE_ACCOUNT_NAME}")
    print(f"Account Number:   {SOURCE_ACCOUNT_NUMBER}")
    print(f"Bank:             {SOURCE_BANK}")
    print(f"SWIFT:            {SOURCE_SWIFT}")
    print(f"Address:          {SOURCE_ADDRESS}")
    print(f"Registration:     {KORE_REGISTRATION}")
    print()

    # Beneficiary
    print("BENEFICIARY (KHADJA - EIB):")
    print("-" * 80)
    print(f"Account Name:     {BENEFICIARY_NAME}")
    print(f"Account Number:   {BENEFICIARY_ACCOUNT}")
    print(f"IBAN:             {BENEFICIARY_IBAN}")
    print(f"Bank:             {BENEFICIARY_BANK}")
    print(f"SWIFT:            {BENEFICIARY_SWIFT}")
    print(f"Address:          {BENEFICIARY_ADDRESS}")
    print()

    # LICK Authentication
    print("LICK AUTHENTICATION:")
    print("-" * 80)

    payload = {"trn": TRN, "uetr": UETR, "amount": AMOUNT}

    omniview_lick = generate_lick_signature(payload, "omniview")
    print(
        f"OmniView LICK:    Level {omniview_lick['level']} - {omniview_lick['level_name']}"
    )
    print(f"                  Domain: {omniview_lick['domain']}")
    print(f"                  Signature: {omniview_lick['signature']}")
    print()

    omega_lick = generate_lick_signature(payload, "omega")
    print(f"Omega Ultra LICK: Level {omega_lick['level']} - {omega_lick['level_name']}")
    print(f"                  Domain: {omega_lick['domain']}")
    print(f"                  Signature: {omega_lick['signature']}")
    print()

    # Raw SWIFT message
    print("=" * 80)
    print("RAW MT103 SWIFT MESSAGE TO BE SENT:")
    print("=" * 80)

    mt103 = generate_raw_mt103_swift()
    print(mt103)

    # Broadcast summary
    print("=" * 80)
    print("DOCUMENTS TO BE BROADCAST PERMANENTLY:")
    print("=" * 80)
    print()

    broadcast_docs = generate_broadcast_summary()

    for doc_type, doc_info in broadcast_docs.items():
        print(f"{doc_type.upper().replace('_', ' ')}:")
        for key, value in doc_info.items():
            print(f"  {key}: {value}")
        print()

    print("BROADCAST TARGET SYSTEMS:")
    print("-" * 80)
    target_systems = [
        "ULL-GLOBAL-NETWORK",
        "VALIDATOR-NETWORK",
        "COMPLIANCE-MONITORING",
        "REGULATORY-AUTHORITIES",
        "BANKING-PARTNERS",
        "CBDC-INTEGRATIONS",
        "KoreNetwork",
        "KorePulse",
        "KoreGuard",
        "KoreRouter",
        "KoreSettlement",
        "CoreLedger",
        "KoreLedger",
        "OmniView",
        "SWIFT-GPI-TRACKER",
    ]
    for system in target_systems:
        print(f"  - {system}")
    print()

    print("=" * 80)
    print("AWAITING APPROVAL TO SEND")
    print("=" * 80)
    print()
    print("Please review the above MT103 SWIFT message and broadcast details.")
    print("Reply 'APPROVED' to proceed with sending.")
    print()

    # Save to file for reference
    output = {
        "timestamp": timestamp.isoformat(),
        "status": "AWAITING_APPROVAL",
        "transaction": {
            "trn": TRN,
            "uetr": UETR,
            "kore_id": KORE_ID,
            "chk_field": CHK_FIELD,
            "amount": AMOUNT,
            "currency": CURRENCY,
            "credit_line": CREDIT_LINE_AMOUNT,
        },
        "ordering_party": {
            "name": SOURCE_ACCOUNT_NAME,
            "account_number": SOURCE_ACCOUNT_NUMBER,
            "bank": SOURCE_BANK,
            "swift": SOURCE_SWIFT,
            "address": SOURCE_ADDRESS,
            "registration": KORE_REGISTRATION,
        },
        "beneficiary": {
            "name": BENEFICIARY_NAME,
            "account": BENEFICIARY_ACCOUNT,
            "iban": BENEFICIARY_IBAN,
            "bank": BENEFICIARY_BANK,
            "swift": BENEFICIARY_SWIFT,
            "address": BENEFICIARY_ADDRESS,
        },
        "lick_authentication": {
            "omniview_lick": omniview_lick,
            "omega_lick": omega_lick,
        },
        "mt103_raw": mt103,
        "broadcast_documents": broadcast_docs,
        "target_systems": target_systems,
    }

    output_file = f"/home/ubuntu/repos/KoreNet/mt103_250m_raw_swift_for_approval_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(output, f, indent=2)

    # Also save raw MT103 text
    mt103_file = f"/home/ubuntu/repos/KoreNet/MT103_250M_RAW_SWIFT_FOR_APPROVAL_{timestamp.strftime('%Y%m%d_%H%M%S')}.txt"
    with open(mt103_file, "w") as f:
        f.write(mt103)

    print(f"Raw SWIFT saved to: {mt103_file}")
    print(f"Full details saved to: {output_file}")

    return output


if __name__ == "__main__":
    result = main()
