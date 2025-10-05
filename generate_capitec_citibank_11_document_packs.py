#!/usr/bin/env python3
"""
Generate 11-Document Settlement PDF Packs for Capitec and Citibank Transfers
"""

import os
import sys
import json
import uuid
from datetime import datetime, timezone
from standard_11_document_settlement_pdf_generator import generate_standard_settlement_pdf

def generate_capitec_100m_pack():
    """Generate 11-document pack for Capitec 100M ZAR transfer"""
    print("\n" + "="*80)
    print("GENERATING CAPITEC 100M ZAR 11-DOCUMENT PACK")
    print("="*80)
    
    capitec_data = {
        "kore_id": "KORE-TXN-100M-NKEZA-CAP100M01",
        "workflow_id": "CAPITEC-NKEZA-100M-1759683800",
        "uetr": str(uuid.uuid4()),
        "amount": 100000000.00,
        "currency": "ZAR",
        "beneficiary_name": "Nkeza trading and projects pty ltd",
        "account_number": "1051447178",
        "bank_name": "Capitec Bank",
        "branch_code": "450105",
        "swift_code": "CABLZAJJ",
        "settlement_type": "T+0 Immediate Settlement",
        "source_name": "Capitec Bank - KoreNet Vault",
        "source_account": "1560706447",
        "source_swift": "CABLZAJJ",
        "source_bank": "Capitec Bank",
        "country": "ZA",
        "transaction_type": "DOMESTIC PAYMENT",
        "risk_category": "LOW",
        "regulatory_framework": "SARB/PASA",
        "remittance_info": "100M ZAR Transfer to Nkeza Trading - Production Settlement",
        "instructions": "T+0 IMMEDIATE SETTLEMENT WITH FULL LEDGER RECONCILIATION"
    }
    
    pdf_file = generate_standard_settlement_pdf(capitec_data)
    
    metadata = {
        "transfer_type": "CAPITEC_100M_ZAR",
        "pdf_file": pdf_file,
        "transaction_data": capitec_data,
        "generation_timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    metadata_file = pdf_file.replace('.pdf', '_metadata.json')
    with open(metadata_file, 'w') as f:
        json.dump(metadata, f, indent=2)
    
    print(f"✅ Capitec 100M ZAR pack generated: {pdf_file}")
    print(f"✅ Metadata saved: {metadata_file}")
    
    return pdf_file


def generate_citibank_1b_pack():
    """Generate 11-document pack for Citibank 1B USD transfer"""
    print("\n" + "="*80)
    print("GENERATING CITIBANK 1B USD 11-DOCUMENT PACK")
    print("="*80)
    
    citibank_data = {
        "kore_id": "KORE-TXN-1B-PAPAS-CITI1B01",
        "workflow_id": "PAPAS-CITIBANK-1B-1759683802",
        "uetr": str(uuid.uuid4()),
        "amount": 1000000000.00,
        "currency": "USD",
        "beneficiary_name": "Elaine D. Papas, Attorney at Law, Escrow Account",
        "account_number": "6877035346",
        "bank_name": "CITIBANK N.A",
        "branch_code": "N/A",
        "swift_code": "CITIUS33",
        "settlement_type": "Multi-Stage Routing with Full Settlement",
        "source_name": "Capitec Bank - KoreNet Vault",
        "source_account": "1560706447",
        "source_swift": "CABLZAJJ",
        "source_bank": "Capitec Bank",
        "country": "US",
        "transaction_type": "INTERNATIONAL PAYMENT",
        "risk_category": "LOW",
        "regulatory_framework": "SWIFT/US Banking Regulations",
        "remittance_info": "1B USD Transfer to Elaine D. Papas Escrow Account - Production Settlement with KIP Release",
        "instructions": "MULTI-STAGE ROUTING: SETTLEMENT → COMMON LEDGER → NAMED LEDGER POOL → CREDIT ACCOUNT → CORE BANKING",
        "beneficiary_address": "1748 Broadway, New York, NY 10019, USA",
        "bank_officer": "Michael Yorio, Vice President Business Branch Manager",
        "officer_phone": "212-489-2768",
        "officer_email": "Michael.yorio@citi.com"
    }
    
    pdf_file = generate_standard_settlement_pdf(citibank_data)
    
    metadata = {
        "transfer_type": "CITIBANK_1B_USD",
        "pdf_file": pdf_file,
        "transaction_data": citibank_data,
        "generation_timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    metadata_file = pdf_file.replace('.pdf', '_metadata.json')
    with open(metadata_file, 'w') as f:
        json.dump(metadata, f, indent=2)
    
    print(f"✅ Citibank 1B USD pack generated: {pdf_file}")
    print(f"✅ Metadata saved: {metadata_file}")
    
    return pdf_file


def main():
    print("\n" + "="*80)
    print("CAPITEC & CITIBANK 11-DOCUMENT SETTLEMENT PACK GENERATOR")
    print("="*80)
    print(f"Start time: {datetime.now(timezone.utc).isoformat()}")
    
    capitec_pdf = generate_capitec_100m_pack()
    
    citibank_pdf = generate_citibank_1b_pack()
    
    print("\n" + "="*80)
    print("✅ ALL 11-DOCUMENT PACKS GENERATED SUCCESSFULLY")
    print("="*80)
    print(f"\n📄 Capitec 100M ZAR Pack: {capitec_pdf}")
    print(f"📄 Citibank 1B USD Pack: {citibank_pdf}")
    print(f"\nCompletion time: {datetime.now(timezone.utc).isoformat()}")
    print("="*80 + "\n")
    
    return {
        "capitec_pdf": capitec_pdf,
        "citibank_pdf": citibank_pdf
    }


if __name__ == "__main__":
    result = main()
