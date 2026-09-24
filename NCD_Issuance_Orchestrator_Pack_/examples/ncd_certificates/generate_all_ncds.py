#!/usr/bin/env python3
"""
Generate all NCD certificate payloads with proper ISINs from the KoreNet ISIN Registry.
"""

import sys
import os
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Add tools directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "tools"))
from isin_registry import ISINRegistry, generate_valid_isin

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, str(Path(__file__).parent.parent.parent.parent / "services" / "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

# Initialize registry
registry = ISINRegistry()

# Output directory
OUTPUT_DIR = Path(__file__).parent

def generate_ncd_payload(
    certificate_type: str,
    issuing_bank: str,
    issuing_bank_jurisdiction: str,
    issuing_bank_address: str,
    holder_name: str,
    principal_amount: float,
    currency: str,
    interest_rate: float,
    tenor_years: int,
    delivery_method: str,
    isin: str,
    certificate_number: str,
    governing_law: str,
    interest_payment_frequency: str = "NONE",
    day_count: int = 365,
    funding_rail: str = "SWIFT_MT103_TREASURY",
    beneficiary_bank: str = None,
    beneficiary_account: str = None,
    clearstream_ref: str = None
) -> dict:
    """Generate a complete NCD payload for the orchestrator."""
    
    issue_date = datetime.now(timezone.utc)
    maturity_date = issue_date + timedelta(days=tenor_years * 365)
    
    # Format principal amount in words
    def amount_to_words(amount, curr):
        billions = int(amount // 1_000_000_000)
        millions = int((amount % 1_000_000_000) // 1_000_000)
        
        if billions > 0 and millions > 0:
            return f"{curr} {amount:,.0f} ({billions} Billion {millions} Million {curr})"
        elif billions > 0:
            return f"{curr} {amount:,.0f} ({billions} Billion {curr})"
        elif millions > 0:
            return f"{curr} {amount:,.0f} ({millions} Million {curr})"
        else:
            return f"{curr} {amount:,.0f}"
    
    principal_formatted = amount_to_words(principal_amount, currency)
    
    payload = {
        "ISSUING_BANK_LEGAL_NAME": issuing_bank,
        "ISSUING_BANK_JURISDICTION": issuing_bank_jurisdiction,
        "ISSUING_BANK_ADDRESS": issuing_bank_address,
        "ISSUING_BANK_RATING": "A+",
        
        "CLIENT_TREASURY_ENTITY_NAME": "Kore Collective Pty Ltd",
        "CLIENT_LOCAL_TREASURY_JURISDICTION": "South Africa",
        "CLIENT_LOCAL_TREASURY_ACCOUNT_NAME": "Kore Collective Treasury",
        "CLIENT_LOCAL_TREASURY_ACCOUNT_NUMBER": "KCSA-TREASURY-001",
        "CLIENT_LOCAL_TREASURY_BANK_NAME": "Standard Bank of South Africa",
        
        "ISSUING_BANK_TREASURY_RECEIVING_ACCOUNT_NAME": f"{issuing_bank} Treasury",
        "ISSUING_BANK_TREASURY_RECEIVING_ACCOUNT_NUMBER": f"TREAS-{issuing_bank[:4].upper()}-001",
        "ISSUING_BANK_TREASURY_BANK_NAME": issuing_bank,
        
        "FUNDING_RAIL": funding_rail,
        "FUNDING_REFERENCE": f"FUND-{certificate_number}",
        
        "TOTAL_PROGRAM_AMOUNT": principal_amount,
        "FIRST_TRANCHE_AMOUNT": principal_amount,
        "FIRST_TRANCHE_CURRENCY": currency,
        "NUMBER_OF_ADDITIONAL_TRANCHES": 0,
        "ADDITIONAL_TRANCHES": [],
        
        "TENOR_DAYS": tenor_years * 365,
        "IMMEDIATE_CALLABLE_PERCENTAGE": 100 if certificate_type == "IMMEDIATELY_CALLABLE" else 0,
        "REMAINING_CALLABLE_RULE": "HOLDER_DISCRETION" if certificate_type == "IMMEDIATELY_CALLABLE" else "MATURITY_ONLY",
        
        "SUSPENSIVE_CONDITIONS_ALLOWED": ["DELIVERY_CONFIRMED", "ISIN_ACTIVATED"],
        
        "DELIVERY_METHOD": delivery_method,
        "PRIMARY_BENEFICIARY_NAME": holder_name,
        "PRIMARY_BENEFICIARY_ACCOUNT_OR_CUSTODY": beneficiary_account or f"CUSTODY-{holder_name[:10].upper().replace(' ', '-')}",
        "PRIMARY_BENEFICIARY_BANK_OR_CUSTODIAN": beneficiary_bank or "Clearstream Banking S.A.",
        "PRIMARY_DELIVERY_DETAILS": clearstream_ref or f"CLR-{certificate_number}",
        
        "ISIN_MODE": "DEDICATED",
        "COMMON_ISIN": isin,
        "TRANCHE_ALLOCATION_ID": f"TRANCHE-{certificate_number}",
        
        "ISSUING_CURRENCY": currency,
        "UNDERWRITTEN_CURRENCY": currency,
        "CALLABLE_CURRENCY": currency,
        "FX_REFERENCE_RATE_SOURCE": "WM_REUTERS",
        "FX_FAILSAFE": "SETTLE_IN_ISSUING_CURRENCY_IF_NO_SAME_DAY_FX",
        
        "SUPPLEMENTARY_CERT_COUNT": 1,
        "SUPPLEMENTARY_CERT_PERCENT_OF_MAIN": 5,
        "SUPPLEMENTARY_BASE": "FIRST_TRANCHE",
        "SUPPLEMENTARY_BENEFICIARIES": [
            {
                "NAME": "Kore Collective Pty Ltd",
                "ACCOUNT_OR_CUSTODY": "KCSA-CUSTODY-001",
                "BANK_OR_CUSTODIAN": "Standard Bank of South Africa",
                "DELIVERY_DETAILS": "SBSA Custody Services"
            }
        ],
        
        "CERTIFICATE_TYPE": certificate_type,
        "CERTIFICATE_HOLDER_NAME": holder_name,
        "CERTIFICATE_NUMBER": certificate_number,
        "ISSUE_DATE": issue_date.strftime("%Y-%m-%d"),
        "MATURITY_DATE": maturity_date.strftime("%Y-%m-%d"),
        "INTEREST_RATE": interest_rate,
        "INTEREST_PAYMENT_FREQUENCY": interest_payment_frequency,
        "DAY_COUNT_CONVENTION": day_count,
        "GOVERNING_LAW_JURISDICTION": governing_law,
        "DENOMINATION_MINIMUM": f"{currency} 100,000",
        "PRINCIPAL_AMOUNT_FORMATTED": principal_formatted,
        "ISSUER_SIGNATORIES": [
            {"NAME": "Authorized Signatory 1", "TITLE": "Bank Officer"},
            {"NAME": "Authorized Signatory 2", "TITLE": "Bank Officer"}
        ]
    }
    
    return payload


def main():
    print("=" * 80)
    print("KoreNet NCD Certificate Payload Generator")
    print("=" * 80)
    # Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3):
    # abort the entire Clearstream NCD batch unless externally verified.
    require_verified_custody_registration("CLEARSTREAM", "NCD-ALL-NCDS-BATCH")
    
    ncds_to_generate = []
    
    # 1. 3x 10B EUR Barclays 5% coupon NCDs - reassign existing ISINs to new holders
    existing_barclays_isins = ["GB9BAFA78579", "GBB1C9C0B367", "GBF241B52CE6"]
    barclays_holders = [
        "Blackstone UK Investments",
        "Zayeed al Hassan",
        "First Fideliter Holdings Inc."
    ]
    
    for i, (isin, holder) in enumerate(zip(existing_barclays_isins, barclays_holders)):
        ncds_to_generate.append({
            "filename": f"barclays_10b_eur_coupon_{holder.lower().replace(' ', '_')[:20]}.json",
            "payload": generate_ncd_payload(
                certificate_type="COUPON_BEARING",
                issuing_bank="Barclays Bank Plc",
                issuing_bank_jurisdiction="England and Wales",
                issuing_bank_address="1 Churchill Place, Canary Wharf, London E14 5HP, United Kingdom",
                holder_name=holder,
                principal_amount=10_000_000_000,
                currency="EUR",
                interest_rate=5.0,
                tenor_years=5,
                delivery_method="CLEARSTREAM",
                isin=isin,
                certificate_number=f"NCD-BARC-2025-{i+1:03d}",
                governing_law="England and Wales",
                interest_payment_frequency="ANNUALLY",
                clearstream_ref=f"CLEARSTREAM-BARC-10B-EUR-{i+1:03d}"
            )
        })
    
    # 2. 500M EUR HSBC Manila immediately callable (Merle Thomas)
    hsbc_isin = registry.register_isin(
        country_code="PH",
        instrument_type="NCD",
        issuer="HSBC Manila",
        principal=500_000_000,
        currency="EUR",
        issue_date=datetime.now(timezone.utc).isoformat(),
        maturity_date=(datetime.now(timezone.utc) + timedelta(days=365)).isoformat(),
        holder="Merle Thomas",
        deposit_reference="CLR-500M-EUR-HSBC-MANILA",
        additional_data={"listing": "Clearstream Banking S.A.", "interest_rate": 0.0, "payment_frequency": "IMMEDIATELY_CALLABLE"}
    )
    ncds_to_generate.append({
        "filename": "hsbc_manila_500m_eur_immediately_callable_merle_thomas.json",
        "payload": generate_ncd_payload(
            certificate_type="IMMEDIATELY_CALLABLE",
            issuing_bank="HSBC Manila",
            issuing_bank_jurisdiction="Philippines",
            issuing_bank_address="HSBC Centre, 3058 Fifth Avenue West, Bonifacio Global City, Taguig City 1634, Philippines",
            holder_name="Merle Thomas",
            principal_amount=500_000_000,
            currency="EUR",
            interest_rate=0,
            tenor_years=1,
            delivery_method="CLEARSTREAM",
            isin=hsbc_isin["isin"],
            certificate_number="NCD-HSBC-MNL-2025-001",
            governing_law="England and Wales"
        )
    })
    
    # 3. 500M ZAR Absa immediately callable (Marjory Bingham Attorneys Trust)
    absa_500m_isin = registry.register_isin(
        country_code="ZA",
        instrument_type="NCD",
        issuer="Absa Bank Limited",
        principal=500_000_000,
        currency="ZAR",
        issue_date=datetime.now(timezone.utc).isoformat(),
        maturity_date=(datetime.now(timezone.utc) + timedelta(days=365)).isoformat(),
        holder="Marjory Bingham Attorneys Trust",
        deposit_reference="CLR-500M-ZAR-ABSA-MBAT",
        additional_data={"listing": "Clearstream Banking S.A.", "interest_rate": 0.0, "payment_frequency": "IMMEDIATELY_CALLABLE"}
    )
    ncds_to_generate.append({
        "filename": "absa_500m_zar_immediately_callable_marjory_bingham.json",
        "payload": generate_ncd_payload(
            certificate_type="IMMEDIATELY_CALLABLE",
            issuing_bank="Absa Bank Limited",
            issuing_bank_jurisdiction="the Republic of South Africa",
            issuing_bank_address="Absa Towers West, 15 Troye Street, Johannesburg, 2001, South Africa",
            holder_name="Marjory Bingham Attorneys Trust",
            principal_amount=500_000_000,
            currency="ZAR",
            interest_rate=0,
            tenor_years=1,
            delivery_method="CLEARSTREAM",
            isin=absa_500m_isin["isin"],
            certificate_number="NCD-ABSA-2025-MBAT-001",
            governing_law="the Republic of South Africa"
        )
    })
    
    # 4. 10x 5M ZAR Investec immediately callable
    for i in range(10):
        investec_isin = registry.register_isin(
            country_code="ZA",
            instrument_type="NCD",
            issuer="Investec Bank Limited",
            principal=5_000_000,
            currency="ZAR",
            issue_date=datetime.now(timezone.utc).isoformat(),
            maturity_date=(datetime.now(timezone.utc) + timedelta(days=365)).isoformat(),
            holder="Kore Collective Pty Ltd",
            deposit_reference=f"CLR-5M-ZAR-INVESTEC-{i+1:03d}",
            additional_data={"listing": "Clearstream Banking S.A.", "interest_rate": 0.0, "payment_frequency": "IMMEDIATELY_CALLABLE"}
        )
        ncds_to_generate.append({
            "filename": f"investec_5m_zar_immediately_callable_{i+1:02d}.json",
            "payload": generate_ncd_payload(
                certificate_type="IMMEDIATELY_CALLABLE",
                issuing_bank="Investec Bank Limited",
                issuing_bank_jurisdiction="the Republic of South Africa",
                issuing_bank_address="100 Grayston Drive, Sandown, Sandton, 2196, South Africa",
                holder_name="Kore Collective Pty Ltd",
                principal_amount=5_000_000,
                currency="ZAR",
                interest_rate=0,
                tenor_years=1,
                delivery_method="CLEARSTREAM",
                isin=investec_isin["isin"],
                certificate_number=f"NCD-INVESTEC-2025-{i+1:03d}",
                governing_law="the Republic of South Africa"
            )
        })
    
    # 5. 2x 50M USD BoA immediately callable
    for i in range(2):
        boa_isin = registry.register_isin(
            country_code="US",
            instrument_type="NCD",
            issuer="Bank of America",
            principal=50_000_000,
            currency="USD",
            issue_date=datetime.now(timezone.utc).isoformat(),
            maturity_date=(datetime.now(timezone.utc) + timedelta(days=365)).isoformat(),
            holder="Kore Collective Pty Ltd",
            deposit_reference=f"CLR-50M-USD-BOA-{i+1:03d}",
            additional_data={"listing": "Clearstream Banking S.A.", "interest_rate": 0.0, "payment_frequency": "IMMEDIATELY_CALLABLE"}
        )
        ncds_to_generate.append({
            "filename": f"boa_50m_usd_immediately_callable_{i+1:02d}.json",
            "payload": generate_ncd_payload(
                certificate_type="IMMEDIATELY_CALLABLE",
                issuing_bank="Bank of America",
                issuing_bank_jurisdiction="United States of America",
                issuing_bank_address="100 North Tryon Street, Charlotte, NC 28255, USA",
                holder_name="Kore Collective Pty Ltd",
                principal_amount=50_000_000,
                currency="USD",
                interest_rate=0,
                tenor_years=1,
                delivery_method="CLEARSTREAM",
                isin=boa_isin["isin"],
                certificate_number=f"NCD-BOA-2025-{i+1:03d}",
                governing_law="State of New York"
            )
        })
    
    # 6. 50M USD Wells Fargo immediately callable (Equity Holdings International LLC)
    wf_isin = registry.register_isin(
        country_code="US",
        instrument_type="NCD",
        issuer="Wells Fargo Bank",
        principal=50_000_000,
        currency="USD",
        issue_date=datetime.now(timezone.utc).isoformat(),
        maturity_date=(datetime.now(timezone.utc) + timedelta(days=365)).isoformat(),
        holder="Wells Fargo Equity Holdings International LLC",
        deposit_reference="CLR-50M-USD-WF-EHILLC",
        additional_data={"listing": "Clearstream Banking S.A.", "interest_rate": 0.0, "payment_frequency": "IMMEDIATELY_CALLABLE"}
    )
    ncds_to_generate.append({
        "filename": "wells_fargo_50m_usd_immediately_callable_equity_holdings.json",
        "payload": generate_ncd_payload(
            certificate_type="IMMEDIATELY_CALLABLE",
            issuing_bank="Wells Fargo Bank",
            issuing_bank_jurisdiction="United States of America",
            issuing_bank_address="420 Montgomery Street, San Francisco, CA 94104, USA",
            holder_name="Wells Fargo Equity Holdings International LLC",
            principal_amount=50_000_000,
            currency="USD",
            interest_rate=0,
            tenor_years=1,
            delivery_method="CLEARSTREAM",
            isin=wf_isin["isin"],
            certificate_number="NCD-WF-2025-EHILLC-001",
            governing_law="State of California"
        )
    })
    
    # 7. 100M USD Citibank immediately callable (Harvey Portes)
    citi_isin = registry.register_isin(
        country_code="US",
        instrument_type="NCD",
        issuer="Citibank N.A.",
        principal=100_000_000,
        currency="USD",
        issue_date=datetime.now(timezone.utc).isoformat(),
        maturity_date=(datetime.now(timezone.utc) + timedelta(days=365)).isoformat(),
        holder="Harvey Portes",
        deposit_reference="CLR-100M-USD-CITI-HP",
        additional_data={"listing": "Clearstream Banking S.A.", "interest_rate": 0.0, "payment_frequency": "IMMEDIATELY_CALLABLE"}
    )
    ncds_to_generate.append({
        "filename": "citibank_100m_usd_immediately_callable_harvey_portes.json",
        "payload": generate_ncd_payload(
            certificate_type="IMMEDIATELY_CALLABLE",
            issuing_bank="Citibank N.A.",
            issuing_bank_jurisdiction="United States of America",
            issuing_bank_address="388 Greenwich Street, New York, NY 10013, USA",
            holder_name="Harvey Portes",
            principal_amount=100_000_000,
            currency="USD",
            interest_rate=0,
            tenor_years=1,
            delivery_method="CLEARSTREAM",
            isin=citi_isin["isin"],
            certificate_number="NCD-CITI-2025-HP-001",
            governing_law="State of New York"
        )
    })
    
    # 8. 2M ZAR Absa immediately callable (Dawn Ford)
    absa_2m_isin = registry.register_isin(
        country_code="ZA",
        instrument_type="NCD",
        issuer="Absa Bank Limited",
        principal=2_000_000,
        currency="ZAR",
        issue_date=datetime.now(timezone.utc).isoformat(),
        maturity_date=(datetime.now(timezone.utc) + timedelta(days=365)).isoformat(),
        holder="Dawn Ford",
        deposit_reference="CLR-2M-ZAR-ABSA-DF",
        additional_data={"listing": "Clearstream Banking S.A.", "interest_rate": 0.0, "payment_frequency": "IMMEDIATELY_CALLABLE"}
    )
    ncds_to_generate.append({
        "filename": "absa_2m_zar_immediately_callable_dawn_ford.json",
        "payload": generate_ncd_payload(
            certificate_type="IMMEDIATELY_CALLABLE",
            issuing_bank="Absa Bank Limited",
            issuing_bank_jurisdiction="the Republic of South Africa",
            issuing_bank_address="Absa Towers West, 15 Troye Street, Johannesburg, 2001, South Africa",
            holder_name="Dawn Ford",
            principal_amount=2_000_000,
            currency="ZAR",
            interest_rate=0,
            tenor_years=1,
            delivery_method="CLEARSTREAM",
            isin=absa_2m_isin["isin"],
            certificate_number="NCD-ABSA-2025-DF-001",
            governing_law="the Republic of South Africa"
        )
    })
    
    # 9. 400M USD Emirates Islamic Bank immediately callable (Khadija Perfumes)
    eib_isin = registry.register_isin(
        country_code="AE",
        instrument_type="NCD",
        issuer="Emirates Islamic Bank",
        principal=400_000_000,
        currency="USD",
        issue_date=datetime.now(timezone.utc).isoformat(),
        maturity_date=(datetime.now(timezone.utc) + timedelta(days=365)).isoformat(),
        holder="Khadija Perfumes",
        deposit_reference="CLR-400M-USD-EIB-KP",
        additional_data={"listing": "Clearstream Banking S.A.", "interest_rate": 0.0, "payment_frequency": "IMMEDIATELY_CALLABLE"}
    )
    ncds_to_generate.append({
        "filename": "emirates_islamic_400m_usd_immediately_callable_khadija_perfumes.json",
        "payload": generate_ncd_payload(
            certificate_type="IMMEDIATELY_CALLABLE",
            issuing_bank="Emirates Islamic Bank",
            issuing_bank_jurisdiction="United Arab Emirates",
            issuing_bank_address="P.O. Box 6564, Dubai, United Arab Emirates",
            holder_name="Khadija Perfumes",
            principal_amount=400_000_000,
            currency="USD",
            interest_rate=0,
            tenor_years=1,
            delivery_method="CLEARSTREAM",
            isin=eib_isin["isin"],
            certificate_number="NCD-EIB-2025-KP-001",
            governing_law="United Arab Emirates"
        )
    })
    
    # 10. 350B EUR Absa zero-coupon on Clearstream (use existing ISIN)
    ncds_to_generate.append({
        "filename": "absa_350b_eur_zero_coupon_clearstream.json",
        "payload": generate_ncd_payload(
            certificate_type="ZERO_COUPON",
            issuing_bank="Absa Bank Limited",
            issuing_bank_jurisdiction="the Republic of South Africa",
            issuing_bank_address="Absa Towers West, 15 Troye Street, Johannesburg, 2001, South Africa",
            holder_name="Kore Collective Pty Ltd",
            principal_amount=350_000_000_000,
            currency="EUR",
            interest_rate=0,
            tenor_years=5,
            delivery_method="CLEARSTREAM",
            isin="ZANCDABS3503",  # Existing registered ISIN
            certificate_number="NCD-ABSA-2025-350B-001",
            governing_law="the Republic of South Africa",
            clearstream_ref="CLR-350B-EUR-ABSA"
        )
    })
    
    # Write all payloads
    print(f"\nGenerating {len(ncds_to_generate)} NCD certificate payloads...\n")
    
    for ncd in ncds_to_generate:
        filepath = OUTPUT_DIR / ncd["filename"]
        with open(filepath, 'w') as f:
            json.dump(ncd["payload"], f, indent=2)
        print(f"  Created: {ncd['filename']}")
        print(f"    - Issuer: {ncd['payload']['ISSUING_BANK_LEGAL_NAME']}")
        print(f"    - Holder: {ncd['payload']['CERTIFICATE_HOLDER_NAME']}")
        print(f"    - Amount: {ncd['payload']['ISSUING_CURRENCY']} {ncd['payload']['FIRST_TRANCHE_AMOUNT']:,.0f}")
        print(f"    - Type: {ncd['payload']['CERTIFICATE_TYPE']}")
        print(f"    - ISIN: {ncd['payload']['COMMON_ISIN']}")
        print()
    
    # Create summary file
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_ncds": len(ncds_to_generate),
        "ncds": [
            {
                "filename": ncd["filename"],
                "issuer": ncd["payload"]["ISSUING_BANK_LEGAL_NAME"],
                "holder": ncd["payload"]["CERTIFICATE_HOLDER_NAME"],
                "amount": ncd["payload"]["FIRST_TRANCHE_AMOUNT"],
                "currency": ncd["payload"]["ISSUING_CURRENCY"],
                "type": ncd["payload"]["CERTIFICATE_TYPE"],
                "isin": ncd["payload"]["COMMON_ISIN"],
                "certificate_number": ncd["payload"]["CERTIFICATE_NUMBER"]
            }
            for ncd in ncds_to_generate
        ]
    }
    
    with open(OUTPUT_DIR / "ncd_summary.json", 'w') as f:
        json.dump(summary, f, indent=2)
    
    print("=" * 80)
    print(f"Generated {len(ncds_to_generate)} NCD certificate payloads")
    print(f"Summary saved to: ncd_summary.json")
    print("=" * 80)
    
    # Print registry stats
    stats = registry.get_registry_stats()
    print(f"\nISIN Registry Stats:")
    print(f"  Total ISINs: {stats['total_isins']}")
    print(f"  By Issuer: {stats['by_issuer']}")


if __name__ == "__main__":
    main()
