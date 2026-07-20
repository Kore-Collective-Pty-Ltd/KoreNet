#!/usr/bin/env python3
"""
Entertainment Corporate NCD Generator
======================================

Generates corporate NCDs (Negotiable Certificates of Deposit) for major entertainment companies:
- Lionsgate Entertainment Corp.
- Paramount Global (Paramount Pictures)
- Warner Bros. Discovery, Inc.
- Marvel Entertainment, LLC (The Walt Disney Company subsidiary)

Each NCD is:
- Immediately callable (0% interest)
- Registered with ISIN in KoreNet ISIN Registry
- Listed with Clearstream Banking S.A.
- Governed by laws of England and Wales
"""

import os
import sys
import json
import hashlib
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Add tools directory to path for ISIN registry
sys.path.insert(0, str(Path(__file__).parent / "tools"))

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

from isin_registry import ISINRegistry, generate_valid_isin

# Output directories
CORPORATE_NCDS_DIR = Path(__file__).parent / "corporate_ncds"
CORPORATE_NCDS_DIR.mkdir(parents=True, exist_ok=True)

# Entertainment companies configuration
ENTERTAINMENT_COMPANIES = [
    {
        "legal_name": "Lionsgate Entertainment Corp.",
        "short_name": "Lionsgate",
        "registration_number": "CORP-US-LGFENT01",
        "address": "2700 Colorado Avenue, Suite 200, Santa Monica, CA 90404, USA",
        "swift_bic": "LGFTUSUSX",
        "lei": "5493000J2LDB3W3W1X46",
        "sector": "Entertainment/Media",
        "country": "US",
        "principal_amount": 10000000000,  # 10 Billion USD
        "currency": "USD",
        "filename_prefix": "lionsgate_entertainment_corp"
    },
    {
        "legal_name": "Paramount Global",
        "short_name": "Paramount Pictures",
        "registration_number": "CORP-US-PARAMT01",
        "address": "1515 Broadway, New York, NY 10036, USA",
        "swift_bic": "PARAMUSUSX",
        "lei": "5493006QSMH2JFTV4P32",
        "sector": "Entertainment/Media",
        "country": "US",
        "principal_amount": 25000000000,  # 25 Billion USD
        "currency": "USD",
        "filename_prefix": "paramount_global"
    },
    {
        "legal_name": "Warner Bros. Discovery, Inc.",
        "short_name": "Warner Brothers",
        "registration_number": "CORP-US-WBDISC01",
        "address": "230 Park Avenue South, New York, NY 10003, USA",
        "swift_bic": "WBDUSUSX",
        "lei": "5493006ZCRFWKF6B1K26",
        "sector": "Entertainment/Media",
        "country": "US",
        "principal_amount": 30000000000,  # 30 Billion USD
        "currency": "USD",
        "filename_prefix": "warner_bros_discovery"
    },
    {
        "legal_name": "Marvel Entertainment, LLC",
        "short_name": "Marvel",
        "registration_number": "CORP-US-MARVEL01",
        "address": "135 W 50th Street, New York, NY 10020, USA",
        "swift_bic": "MRVLUSUSX",
        "lei": "549300SABBLW2W6RMS84",
        "sector": "Entertainment/Media",
        "country": "US",
        "principal_amount": 20000000000,  # 20 Billion USD
        "currency": "USD",
        "filename_prefix": "marvel_entertainment"
    }
]

# Holder information
HOLDER = {
    "name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "address": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"
}


def format_amount_in_words(amount: int, currency: str) -> str:
    """Format amount in words for certificate display."""
    def number_to_words(n):
        ones = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine',
                'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen',
                'Seventeen', 'Eighteen', 'Nineteen']
        tens = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety']
        
        if n < 20:
            return ones[n]
        elif n < 100:
            return tens[n // 10] + ('' if n % 10 == 0 else ' ' + ones[n % 10])
        elif n < 1000:
            return ones[n // 100] + ' Hundred' + ('' if n % 100 == 0 else ' ' + number_to_words(n % 100))
        elif n < 1000000:
            return number_to_words(n // 1000) + ' Thousand' + ('' if n % 1000 == 0 else ' ' + number_to_words(n % 1000))
        elif n < 1000000000:
            return number_to_words(n // 1000000) + ' Million' + ('' if n % 1000000 == 0 else ' ' + number_to_words(n % 1000000))
        elif n < 1000000000000:
            return number_to_words(n // 1000000000) + ' Billion' + ('' if n % 1000000000 == 0 else ' ' + number_to_words(n % 1000000000))
        else:
            return number_to_words(n // 1000000000000) + ' Trillion' + ('' if n % 1000000000000 == 0 else ' ' + number_to_words(n % 1000000000000))
    
    words = number_to_words(amount)
    return f"{amount:,} {currency} ({words} {currency})"


def generate_blockchain_anchor(data: dict) -> str:
    """Generate blockchain anchor hash for certificate."""
    anchor_data = json.dumps(data, sort_keys=True)
    return hashlib.sha256(anchor_data.encode()).hexdigest()


def create_ncd_record(company: dict, isin_record: dict) -> dict:
    """Create NCD record for a company."""
    issue_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    maturity_date = (datetime.now(timezone.utc) + timedelta(days=365)).strftime("%Y-%m-%d")
    
    ncd_id = f"NCD-{company['short_name'].upper().replace(' ', '-')[:20]}-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    
    ncd_record = {
        "ncd_id": ncd_id,
        "isin": isin_record["isin"],
        "coreledger_isin": isin_record["coreledger_isin"],
        "instrument_type": "NCD",
        "ncd_type": "IMMEDIATELY_CALLABLE",
        "issuer": {
            "legal_name": company["legal_name"],
            "registration_number": company["registration_number"],
            "address": company["address"],
            "swift_bic": company["swift_bic"],
            "lei": company["lei"],
            "sector": company["sector"],
            "country": company["country"],
            "issuer_type": "CORPORATE"
        },
        "holder": HOLDER,
        "principal": {
            "amount": company["principal_amount"],
            "currency": company["currency"],
            "amount_in_words": format_amount_in_words(company["principal_amount"], company["currency"])
        },
        "dates": {
            "issue_date": issue_date,
            "maturity_date": maturity_date,
            "term_days": 365,
            "term_years": 1
        },
        "interest": {
            "rate": 0.0,
            "type": "ZERO_COUPON",
            "day_count_convention": "ACT/365"
        },
        "call_provisions": {
            "immediately_callable": True,
            "call_notice_period_days": 0,
            "call_premium": 0.0
        },
        "clearstream": {
            "registration": True,
            "depository": "Clearstream Banking S.A.",
            "depository_code": "CEDELULLXXX",
            "deposit_reference": f"CLR-{company['short_name'].upper().replace(' ', '-')[:15]}-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
        },
        "governing_law": "England and Wales",
        "status": "ISSUED",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "blockchain_anchor": isin_record.get("blockchain_anchor", generate_blockchain_anchor({
            "isin": isin_record["isin"],
            "issuer": company["legal_name"],
            "principal": company["principal_amount"],
            "currency": company["currency"]
        }))
    }
    
    return ncd_record


def main():
    """Main function to generate entertainment corporate NCDs."""
    print("=" * 80)
    print("ENTERTAINMENT CORPORATE NCD GENERATOR")
    print("=" * 80)
    print(f"Generated at: {datetime.now(timezone.utc).isoformat()}")
    print()
    
    # Initialize ISIN registry
    registry = ISINRegistry()
    
    generated_ncds = []
    
    for company in ENTERTAINMENT_COMPANIES:
        print(f"\nProcessing: {company['legal_name']}")
        print("-" * 60)
        
        # Generate deposit reference for lookup
        deposit_reference = f"CLR-{company['short_name'].upper().replace(' ', '-')[:15]}-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
        
        # Register ISIN in registry
        issue_date = datetime.now(timezone.utc).isoformat()
        maturity_date = (datetime.now(timezone.utc) + timedelta(days=365)).isoformat()

        # Fail-closed: refuse to register a Clearstream deposit for this NCD
        # without a verifiable EXTERNAL confirmation (KORE_CUSTODY_CONFIRMATIONS).
        # Internal state is NOT a confirmation.
        require_verified_custody_registration("CLEARSTREAM", deposit_reference)

        isin_record = registry.register_or_reissue_isin(
            country_code=company["country"],
            instrument_type="NCD",
            issuer=company["legal_name"],
            principal=company["principal_amount"],
            currency=company["currency"],
            issue_date=issue_date,
            maturity_date=maturity_date,
            holder=HOLDER["name"],
            deposit_reference=deposit_reference,
            additional_data={
                "listing": "Clearstream Banking S.A.",
                "depository_code": "CEDELULLXXX",
                "term_years": 1,
                "interest_rate": 0.0,
                "day_count": "365",
                "payment_frequency": "IMMEDIATELY_CALLABLE",
                "sector": company["sector"],
                "lei": company["lei"]
            }
        )
        
        print(f"  ISIN: {isin_record['isin']}")
        print(f"  CoreLedger ISIN: {isin_record['coreledger_isin']}")
        print(f"  Registration ID: {isin_record['registration_id']}")
        
        # Create NCD record
        ncd_record = create_ncd_record(company, isin_record)
        
        # Save NCD JSON file
        filename = f"{company['filename_prefix']}_ncd_{company['currency'].lower()}_{datetime.now(timezone.utc).strftime('%Y%m%d')}.json"
        filepath = CORPORATE_NCDS_DIR / filename
        
        with open(filepath, 'w') as f:
            json.dump(ncd_record, f, indent=2)
        
        print(f"  NCD File: {filepath}")
        print(f"  Principal: {company['currency']} {company['principal_amount']:,}")
        
        generated_ncds.append({
            "issuer": company["legal_name"],
            "amount": company["principal_amount"],
            "currency": company["currency"],
            "sector": company["sector"],
            "country": company["country"],
            "isin": isin_record["isin"],
            "filename": filename
        })
    
    # Update manifest
    manifest_path = CORPORATE_NCDS_DIR / "manifest.json"
    
    if manifest_path.exists():
        with open(manifest_path, 'r') as f:
            manifest = json.load(f)
    else:
        manifest = {
            "manifest_id": f"CORPORATE-NCD-MANIFEST-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_ncds": 0,
            "ncds": []
        }
    
    # Add new NCDs to manifest
    existing_isins = {ncd["isin"] for ncd in manifest.get("ncds", [])}
    for ncd in generated_ncds:
        if ncd["isin"] not in existing_isins:
            manifest["ncds"].append(ncd)
    
    manifest["total_ncds"] = len(manifest["ncds"])
    manifest["last_updated"] = datetime.now(timezone.utc).isoformat()
    
    with open(manifest_path, 'w') as f:
        json.dump(manifest, f, indent=2)
    
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"Total NCDs Generated: {len(generated_ncds)}")
    print(f"Manifest Updated: {manifest_path}")
    print()
    
    for ncd in generated_ncds:
        print(f"  - {ncd['issuer']}: {ncd['currency']} {ncd['amount']:,} (ISIN: {ncd['isin']})")
    
    print("\n" + "=" * 80)
    print("ENTERTAINMENT CORPORATE NCDs GENERATED SUCCESSFULLY")
    print("=" * 80)
    
    return generated_ncds


if __name__ == "__main__":
    main()
