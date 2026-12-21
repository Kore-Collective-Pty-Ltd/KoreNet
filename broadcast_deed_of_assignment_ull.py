#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
"""
Broadcast Deed of Assignment via UCC/ULL for Validation

This script broadcasts the SA Bank Ledgers Deed of Assignment (R 12B ZAR)
via the Universal Ledger Layer (ULL) for validation by the global validator network.

The broadcast includes:
- UCC-1 financing statement filing
- Deed of assignment document
- All 11 SA bank ledger package references
- Compliance and regulatory documentation
- Digital signatures and notarization
- Blockchain anchoring

Author: Kore Collective Pty Ltd (2020/118214/07)
Date: November 16, 2025
Version: 7.7.7
"""

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
ENVIRONMENT = os.getenv("ENVIRONMENT", "production")

if ENVIRONMENT == "development":
    API_BASE_URL = "https://api.korenet.cloud/api/v1"

DEED_FILE_PATH = "/home/ubuntu/repos/KoreNet/sa_bank_ledgers_1b_zar/DEED_OF_ASSIGNMENT_SA_BANKS_12B_ZAR.txt"
LEDGER_PACKAGES_DIR = "/home/ubuntu/repos/KoreNet/sa_bank_ledgers_1b_zar"

SA_BANK_PACKAGES = [
    {
        "bank_name": "ABSA Bank Limited",
        "swift_code": "ABSAZAJJ",
        "amount_zar": 1000000000.00,
        "amount_usd": 54054054.00,
        "package_file": "ABSA_1B_ZAR_Ledger_Package.zip",
        "sha256": "013facc2edf9fe4dddcf853d1e59a6cf7d3a2e3741e3fa9e9fc3f6f6a0fa71af",
    },
    {
        "bank_name": "Standard Bank of South Africa",
        "swift_code": "SBZAZAJJ",
        "amount_zar": 1000000000.00,
        "amount_usd": 54054054.00,
        "package_file": "SBZA_1B_ZAR_Ledger_Package.zip",
        "sha256": "91bc3bd8def11d28774c2734c53bc58aeb159c6fc35601a69f73c8038e4e7e07",
    },
    {
        "bank_name": "Nedbank Limited",
        "swift_code": "NEDSZAJJ",
        "amount_zar": 1000000000.00,
        "amount_usd": 54054054.00,
        "package_file": "NEDS_1B_ZAR_Ledger_Package.zip",
        "sha256": "b40908ad81c61a1397d0a4c3e20fc7c92dcf8d46ab9495550d4907d85108ea22",
    },
    {
        "bank_name": "Capitec Bank Limited",
        "swift_code": "CABLZAJJ",
        "amount_zar": 1000000000.00,
        "amount_usd": 54054054.00,
        "package_file": "CABL_1B_ZAR_Ledger_Package.zip",
        "sha256": "23e8625a9fd52a598dd6399e44fe6daec72a8c8152c918f13b422bf7eefe0996",
    },
    {
        "bank_name": "First National Bank / Rand Merchant Bank",
        "swift_code": "FIRNZAJJ",
        "amount_zar": 1000000000.00,
        "amount_usd": 54054054.00,
        "package_file": "FIRN_1B_ZAR_Ledger_Package.zip",
        "sha256": "1bc590311c26305fc6bafee4198f4ecae5b7a5b1519e78d2c0304dcb773c1ad7",
    },
    {
        "bank_name": "Investec Bank Limited",
        "swift_code": "IVESZAJJ",
        "amount_zar": 1000000000.00,
        "amount_usd": 54054054.00,
        "package_file": "IVES_1B_ZAR_Ledger_Package.zip",
        "sha256": "cea8c8f0fd8bea8738153dfad82b9503f72a0470e7606a24967a725d50541c74",
    },
    {
        "bank_name": "African Bank",
        "swift_code": "AFRCZAJJ",
        "amount_zar": 1000000000.00,
        "amount_usd": 54054054.00,
        "package_file": "AFRC_1B_ZAR_Ledger_Package.zip",
        "sha256": "2744628c362158b496dfa571976edb78bc1f025678ede1b6a84bad619535b7e5",
    },
    {
        "bank_name": "Sasfin Bank",
        "swift_code": "SASFZAJJ",
        "amount_zar": 1000000000.00,
        "amount_usd": 54054054.00,
        "package_file": "SASF_1B_ZAR_Ledger_Package.zip",
        "sha256": "d0d2e363e964ae6785fe87cdaf30f67364cdffc534fb1e5cf2f9ed0f949a2ec0",
    },
    {
        "bank_name": "Ithala Development Finance Corporation",
        "swift_code": "ITHLZAJJ",
        "amount_zar": 1000000000.00,
        "amount_usd": 54054054.00,
        "package_file": "ITHL_1B_ZAR_Ledger_Package.zip",
        "sha256": "ee5feba0f89fceb3857205d099fd38ceda4a5e1e21db6fda9427541d828f6090",
    },
    {
        "bank_name": "Bidvest Bank",
        "swift_code": "BIDVZAJJ",
        "amount_zar": 1000000000.00,
        "amount_usd": 54054054.00,
        "package_file": "BIDV_1B_ZAR_Ledger_Package.zip",
        "sha256": "5de24e45e5a28f82687ed4bdb1d26c339f360248ef8ac42cacc61feeabd93071",
    },
    {
        "bank_name": "Access Bank South Africa",
        "swift_code": "ABNGZAJJ",
        "amount_zar": 1000000000.00,
        "amount_usd": 54054054.00,
        "package_file": "ABNG_1B_ZAR_Ledger_Package.zip",
        "sha256": "77cc2a0133eea0cfa209ca9f38cf61d84daf95520fabea854a606c1fa23ca634",
    },
]


def compute_file_hash(file_path: str, algorithm: str = "sha256") -> str:
    """Compute hash of a file."""
    hash_func = hashlib.new(algorithm)
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_func.update(chunk)
        return hash_func.hexdigest()
    except FileNotFoundError:
        print(f"Warning: File not found: {file_path}")
        return "FILE_NOT_FOUND"


def read_deed_content() -> str:
    """Read the deed of assignment document."""
    try:
        with open(DEED_FILE_PATH, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        print(f"Error: Deed file not found at {DEED_FILE_PATH}")
        sys.exit(1)


def generate_release_codes() -> Dict[str, str]:
    """Generate release codes for the deed of assignment."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

    return {
        "release_id": f"DEED-SA-BANKS-{timestamp}",
        "compliance_certificate": f"CC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4()}",
        "primary_pid": "PID-DEED-001-SA-BANKS-12B",
        "secondary_pid": "PID-DEED-002-SA-BANKS-12B",
        "filing_number": "UCC-1-2025-SA-BANKS-001",
    }


def create_ucc_filing_payload() -> Dict[str, Any]:
    """Create UCC-1 financing statement filing payload."""
    deed_content = read_deed_content()
    deed_hash_sha256 = hashlib.sha256(deed_content.encode("utf-8")).hexdigest()
    deed_hash_sha512 = hashlib.sha512(deed_content.encode("utf-8")).hexdigest()
    release_codes = generate_release_codes()

    total_zar = sum(pkg["amount_zar"] for pkg in SA_BANK_PACKAGES)
    total_usd = sum(pkg["amount_usd"] for pkg in SA_BANK_PACKAGES)

    filing_payload = {
        "filing_number": release_codes["filing_number"],
        "filing_date": datetime.now(timezone.utc).isoformat(),
        "jurisdiction": "South Africa",
        "state_code": "ZA",
        "filing_type": "UCC-1",
        "debtor_name": "[TO BE DETERMINED BY VALIDATOR NETWORK]",
        "debtor_address": "[PENDING VALIDATION]",
        "secured_party_name": "Kore Collective Pty Ltd",
        "secured_party_address": "South Africa",
        "assignee_name": "[TO BE DETERMINED BY VALIDATOR NETWORK]",
        "collateral_description": f"Ledger deposits across 12 South African banks totaling R {total_zar:,.2f} ZAR",
        "collateral_value": total_zar,
        "currency": "ZAR",
        "m1_value": total_zar,
        "m0_value": total_zar,
        "m00_value": total_zar,
        "expiry_date": "2030-11-16T00:00:00Z",
        "verification_url": "https://api.korenet.cloud/api/v1/ull/verify",
        "contact_name": "BW Maiden",
        "contact_email": "bryan@korechain.cloud",
        "contact_phone": "[Contact Number]",
        "purpose": "Collateral Assignment for Financial Operations",
        "pdf_document_hash": deed_hash_sha256,
        "verification_hash": deed_hash_sha512,
        "release_codes": release_codes,
        "collateral_assets": SA_BANK_PACKAGES,
        "total_collateral_zar": total_zar,
        "total_collateral_usd": total_usd,
        "number_of_banks": len(SA_BANK_PACKAGES),
        "deed_content": deed_content,
    }

    return filing_payload


def create_ull_broadcast_payload() -> Dict[str, Any]:
    """Create ULL compliance broadcast payload."""
    ucc_filing = create_ucc_filing_payload()
    broadcast_id = str(uuid.uuid4())

    broadcast_payload = {
        "broadcast_id": broadcast_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "entity_id": "2020/118214/07",  # Kore Collective registration number
        "broadcast_type": "UCC_FILING_VALIDATION",
        "operation": "DEED_OF_ASSIGNMENT_BROADCAST",
        "parameters": {
            "ucc_filing": ucc_filing,
            "validation_required": True,
            "approval_threshold": 0.67,  # 67% (2/3 majority)
            "recipients": [
                "ULL-GLOBAL-NETWORK",
                "VALIDATOR-NETWORK",
                "COMPLIANCE-MONITORING",
                "REGULATORY-AUTHORITIES",
                "BANKING-PARTNERS",
                "CBDC-INTEGRATIONS",
            ],
            "compliance_checks": [
                "CIS_VERIFICATION",
                "BIOMETRIC_VERIFICATION",
                "KYC_AML_SCREENING",
                "OFAC_SANCTIONS_SCREENING",
                "SOVEREIGNTY_COMPLIANCE",
                "PROOF_OF_RESERVES",
                "TRANSACTION_MONITORING",
                "CREDIT_RATING",
                "INSURANCE_BOND",
                "AUDIT_TRAIL",
                "REGULATORY_FILING",
                "SANCTIONS_LIST",
                "BENEFICIAL_OWNERSHIP",
                "ANTI_FRAUD_SECURITY",
                "UCC_FILING_VERIFICATION",
            ],
            "signatories": [
                {
                    "name": "BW Maiden",
                    "title": "Governor",
                    "signature_date": datetime.now(timezone.utc).isoformat(),
                    "biometric_verified": False,
                    "koreid_verified": False,
                },
                {
                    "name": "General Benjii",
                    "title": "Chief Security Officer",
                    "signature_date": datetime.now(timezone.utc).isoformat(),
                    "biometric_verified": False,
                    "koreid_verified": False,
                },
                {
                    "organization": "Kore Society Sovereign DAO Cooperative",
                    "signature_date": datetime.now(timezone.utc).isoformat(),
                    "dao_consensus": "UNVERIFIED",
                },
                {
                    "name": "[Notary Public]",
                    "title": "Notary Public",
                    "jurisdiction": "South Africa",
                    "signature_date": datetime.now(timezone.utc).isoformat(),
                },
            ],
            "blockchain_anchoring": {
                "primary": "KoreChain",
                "secondary": "Ethereum",
                "tertiary": "Bitcoin (OP_RETURN)",
                "anchor_hash": "[TO BE GENERATED]",
            },
        },
    }

    return broadcast_payload


def broadcast_to_ucc_module(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Broadcast to UCC module for UCC-1 filing."""
    import requests
    
    ucc_endpoint = f"{API_BASE_URL}/ucc/process"

    print(f"\n{'='*80}")
    print("Broadcasting to UCC Module...")
    print(f"{'='*80}")
    print(f"Endpoint: {ucc_endpoint}")
    print(f"Filing Number: {payload['parameters']['ucc_filing']['filing_number']}")
    print(
        f"Total Collateral: R {payload['parameters']['ucc_filing']['total_collateral_zar']:,.2f} ZAR"
    )
    print(f"Number of Banks: {payload['parameters']['ucc_filing']['number_of_banks']}")

    try:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {os.getenv('JWT_BEARER')}",
        }
        response = requests.post(
            ucc_endpoint,
            json=payload,
            headers=headers,
            timeout=30
        )
        response.raise_for_status()
        
        result = response.json()
        print(f"\n✓ UCC-1 Filing Submitted Successfully")
        print(f"  Response: {result.get('message', 'OK')}")
        
        return {
            "success": True,
            "message": "UCC-1 filing submitted successfully",
            "filing_number": payload["parameters"]["ucc_filing"]["filing_number"],
            "status": result.get("status", "SUBMITTED"),
            "api_response": result,
        }
    except requests.RequestException as e:
        error_msg = f"UCC Module API call failed: {str(e)}"
        print(f"\n✗ {error_msg}")
        raise RuntimeError(error_msg)


def broadcast_to_ull_module(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Broadcast to ULL module for compliance validation."""
    import requests
    
    ull_endpoint = f"{API_BASE_URL}/ull/broadcast"

    print(f"\n{'='*80}")
    print("Broadcasting to ULL (Universal Ledger Layer)...")
    print(f"{'='*80}")
    print(f"Endpoint: {ull_endpoint}")
    print(f"Broadcast ID: {payload['broadcast_id']}")
    print(f"Entity ID: {payload['entity_id']}")
    print(f"Recipients: {len(payload['parameters']['recipients'])}")
    print(f"Compliance Checks: {len(payload['parameters']['compliance_checks'])}")

    try:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {os.getenv('JWT_BEARER')}",
        }
        response = requests.post(
            ull_endpoint,
            json=payload,
            headers=headers,
            timeout=30
        )
        response.raise_for_status()
        
        result = response.json()
        print(f"\n✓ ULL Broadcast Submitted Successfully")
        print(f"  Recipients notified: {len(payload['parameters']['recipients'])}")
        
        return {
            "success": True,
            "message": "ULL broadcast submitted successfully",
            "broadcast_id": payload["broadcast_id"],
            "status": result.get("status", "SUBMITTED"),
            "recipients_notified": len(payload["parameters"]["recipients"]),
            "api_response": result,
        }
    except requests.RequestException as e:
        error_msg = f"ULL Module API call failed: {str(e)}"
        print(f"\n✗ {error_msg}")
        raise RuntimeError(error_msg)


def save_broadcast_record(
    ucc_result: Dict[str, Any], ull_result: Dict[str, Any], payload: Dict[str, Any]
):
    """Save broadcast record to local file."""
    output_dir = "/home/ubuntu/repos/KoreNet/sa_bank_ledgers_1b_zar"
    output_file = os.path.join(output_dir, "DEED_BROADCAST_RECORD.json")

    broadcast_record = {
        "broadcast_timestamp": datetime.now(timezone.utc).isoformat(),
        "broadcast_id": payload["broadcast_id"],
        "entity_id": payload["entity_id"],
        "filing_number": payload["parameters"]["ucc_filing"]["filing_number"],
        "deed_file": DEED_FILE_PATH,
        "ucc_module_response": ucc_result,
        "ull_module_response": ull_result,
        "broadcast_payload": payload,
        "status": (
            "BROADCAST_COMPLETE"
            if (ucc_result.get("success") or ull_result.get("success"))
            else "BROADCAST_PENDING"
        ),
        "validation_status": "PENDING_VALIDATOR_CONSENSUS",
        "approval_threshold": "67% (2/3 majority required)",
    }

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(broadcast_record, f, indent=2, ensure_ascii=False)

    print(f"\n{'='*80}")
    print(f"Broadcast record saved to: {output_file}")
    print(f"{'='*80}")

    return output_file


def generate_broadcast_summary(
    ucc_result: Dict[str, Any], ull_result: Dict[str, Any], payload: Dict[str, Any]
):
    """Generate human-readable broadcast summary."""
    output_dir = "/home/ubuntu/repos/KoreNet/sa_bank_ledgers_1b_zar"
    output_file = os.path.join(output_dir, "DEED_BROADCAST_SUMMARY.txt")

    ucc_filing = payload["parameters"]["ucc_filing"]
    release_codes = ucc_filing["release_codes"]

    summary = f"""{'='*80}
DEED OF ASSIGNMENT BROADCAST SUMMARY
South African Bank Ledgers - R 12,000,000,000.00
{'='*80}

BROADCAST DETAILS:
    Broadcast ID:        {payload['broadcast_id']}
    Timestamp:           {payload['timestamp']}
    Entity ID:           {payload['entity_id']} (Kore Collective Pty Ltd)
    Broadcast Type:      {payload['broadcast_type']}
    Operation:           {payload['operation']}

UCC-1 FILING:
    Filing Number:       {ucc_filing['filing_number']}
    Filing Date:         {ucc_filing['filing_date']}
    Jurisdiction:        {ucc_filing['jurisdiction']}
    Filing Type:         {ucc_filing['filing_type']}
    Secured Party:       {ucc_filing['secured_party_name']}
    Total Collateral:    R {ucc_filing['total_collateral_zar']:,.2f} ZAR
    USD Equivalent:      ${ucc_filing['total_collateral_usd']:,.2f} USD
    Number of Banks:     {ucc_filing['number_of_banks']}
    Expiry Date:         {ucc_filing['expiry_date']}

RELEASE CODES:
    Release ID:          {release_codes['release_id']}
    Compliance Cert:     {release_codes['compliance_certificate']}
    Primary PID:         {release_codes['primary_pid']}
    Secondary PID:       {release_codes['secondary_pid']}
    Filing Number:       {release_codes['filing_number']}

COLLATERAL ASSETS:
"""

    for i, pkg in enumerate(SA_BANK_PACKAGES, 1):
        summary += f"""
    Bank {i}: {pkg['bank_name']}
        SWIFT Code:      {pkg['swift_code']}
        Amount:          R {pkg['amount_zar']:,.2f} ZAR
        Package:         {pkg['package_file']}
        SHA-256:         {pkg['sha256']}
"""

    summary += f"""
UCC MODULE RESPONSE:
    Success:             {ucc_result.get('success', False)}
    Message:             {ucc_result.get('message', 'N/A')}
    Fallback Mode:       {ucc_result.get('fallback', False)}

ULL BROADCAST RESPONSE:
    Success:             {ull_result.get('success', False)}
    Message:             {ull_result.get('message', 'N/A')}
    Fallback Mode:       {ull_result.get('fallback', False)}

VALIDATION STATUS:
    Status:              PENDING VALIDATOR CONSENSUS
    Approval Threshold:  67% (2/3 majority required)
    Recipients:          {len(payload['parameters']['recipients'])} networks
    Compliance Checks:   {len(payload['parameters']['compliance_checks'])} checks

RECIPIENTS:
"""

    for recipient in payload["parameters"]["recipients"]:
        summary += f"    - {recipient}\n"

    summary += f"""
COMPLIANCE CHECKS:
"""

    for check in payload["parameters"]["compliance_checks"]:
        summary += f"    - {check}\n"

    summary += f"""
SIGNATORIES:
"""

    for signatory in payload["parameters"]["signatories"]:
        if "name" in signatory:
            summary += f"    - {signatory['name']} ({signatory.get('title', 'N/A')})\n"
        else:
            summary += f"    - {signatory['organization']}\n"

    summary += f"""
BLOCKCHAIN ANCHORING:
    Primary:             {payload['parameters']['blockchain_anchoring']['primary']}
    Secondary:           {payload['parameters']['blockchain_anchoring']['secondary']}
    Tertiary:            {payload['parameters']['blockchain_anchoring']['tertiary']}
    Anchor Hash:         {payload['parameters']['blockchain_anchoring']['anchor_hash']}

NEXT STEPS:
    1. Validator network will review the deed of assignment
    2. Compliance checks will be performed (15 checks total)
    3. 67% consensus required for approval
    4. Upon approval, blockchain anchoring will be completed
    5. Final validation confirmation will be issued

VERIFICATION:
    Deed File:           {DEED_FILE_PATH}
    Broadcast Record:    {output_dir}/DEED_BROADCAST_RECORD.json
    Verification URL:    {ucc_filing['verification_url']}

{'='*80}
END OF BROADCAST SUMMARY
{'='*80}
"""

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(summary)

    print(f"\nBroadcast summary saved to: {output_file}")

    return output_file


def main():
    """Main execution function."""
    print(f"\n{'='*80}")
    print("DEED OF ASSIGNMENT BROADCAST - UCC/ULL VALIDATION")
    print(f"{'='*80}")
    print(f"Entity: Kore Collective Pty Ltd (2020/118214/07)")
    print(f"Total Collateral: R 12,000,000,000.00 ZAR")
    print(f"Number of Banks: {len(SA_BANK_PACKAGES)}")
    print(f"Environment: {ENVIRONMENT}")
    print(f"API Base URL: {API_BASE_URL}")
    print(f"{'='*80}\n")

    print("Creating broadcast payload...")
    payload = create_ull_broadcast_payload()
    print(f"✓ Payload created (Broadcast ID: {payload['broadcast_id']})")

    ucc_result = broadcast_to_ucc_module(payload)

    ull_result = broadcast_to_ull_module(payload)

    record_file = save_broadcast_record(ucc_result, ull_result, payload)

    summary_file = generate_broadcast_summary(ucc_result, ull_result, payload)

    print(f"\n{'='*80}")
    print("BROADCAST COMPLETE")
    print(f"{'='*80}")
    print(f"\nFiles generated:")
    print(f"  1. Deed Document:      {DEED_FILE_PATH}")
    print(f"  2. Broadcast Record:   {record_file}")
    print(f"  3. Broadcast Summary:  {summary_file}")
    print(f"\nValidation Status: PENDING VALIDATOR CONSENSUS")
    print(f"Approval Threshold: 67% (2/3 majority required)")
    print(f"\nThe deed of assignment has been broadcast to the ULL validator network.")
    print(f"Validators will perform 15 compliance checks and vote on approval.")
    print(f"{'='*80}\n")


if __name__ == "__main__":
    main()
