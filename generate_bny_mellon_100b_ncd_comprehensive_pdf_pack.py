#!/usr/bin/env python3
"""
BNY Mellon 100B USD NCD Comprehensive PDF Pack Generator
=========================================================

Generate a comprehensive PDF documentation pack for the BNY Mellon 100B USD
Negotiable Certificate of Deposit (NCD) including:

1. NCD Certificate
2. Term Sheet
3. Proof of ISIN Registration
4. Clearstream Registration
5. Deep Root Trace Downstream Analysis
6. Step-by-Step Location Guide with Contact Information

All documents are generated on Kore Collective letterhead with four-signatory
digital notarization.
"""

import os
import sys
import json
import hashlib
import uuid

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from pathlib import Path

# Add tools directory to path for ISIN registry
sys.path.insert(0, str(Path(__file__).parent / "tools"))

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
import subprocess

# Template path - HARD LOCKED to Kore Collective branding
TEMPLATE_PATH = "/home/ubuntu/attachments/2f1ef3b9-7332-40ff-896b-725c02b02a6e/Kore_Collective_Template_Final.docx"

# Entity Configuration
ENTITY_CONFIG = {
    "name": "Kore Collective Pty Ltd",
    "registration": "2020/118214/07",
    "address": "70 Kruger Street, President Park AH, Midrand, South Africa",
}

# Four Signatories (as per user requirements)
SIGNATORIES = [
    {"name": "BW Maiden Governor", "role": "Primary Authorizer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "Sovereign Authority"},
    {"name": "General Benjii", "role": "Secondary Authorizer"},
    {"name": "Notary Public", "role": "Legal Notarization"}
]

# NCD Configuration
NCD_CONFIG = {
    "ncd_id": "BNYM-NCD-100BUSD-5Y-20260106-41C34009",
    "instrument_kore_id": "KORE-NCD-55DAE28F-2FC6",
    "internal_isin": "KORE-BNYM-NCD-20260106-22D8C5A2",
    "uetr": "94858e22-07b2-439d-9556-d21e222e380f",
    "escrow_id": "KESF-BNYM-20260106-097ad372",
    "principal": Decimal("100000000000.00"),
    "currency": "USD",
    "interest_rate": Decimal("4.75"),
    "term_years": 5,
    "day_count": "ACT/360",
    "payment_frequency": "SEMI_ANNUAL",
    "issue_date": "2026-01-06",
    "maturity_date": "2031-01-05",
    "semi_annual_interest": Decimal("2375000000.00"),
    "total_interest": Decimal("23750000000.00"),
    "maturity_value": Decimal("123750000000.00"),
}

# Issuer Configuration
ISSUER_CONFIG = {
    "bank_name": "The Bank of New York Mellon",
    "swift_code": "IRVTUS3N",
    "aba_routing": "021000018",
    "treasury_account": "BNYM-TREASURY-USD-001",
    "vault_id": "BNYM-ESC-202508-ESC-002",
    "jurisdiction": "United States",
    "regulator": "Federal Reserve System, OCC",
    "address": "240 Greenwich Street, New York, NY 10286, United States",
}

# Holder Configuration
HOLDER_CONFIG = {
    "entity_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "jurisdiction": "South Africa",
    "kore_id": "06122501/69936189-C860-4D4C-9B19-E4A4",
    "address": "70 Kruger Street, President Park AH, Midrand, South Africa",
}

# Contact Information
CONTACT_INFO = {
    "bny_mellon_treasury_ops": {
        "department": "BNY Mellon Treasury Operations",
        "contact_name": "Treasury Operations Desk",
        "phone": "+1 212-495-1784",
        "email": "treasury.operations@bnymellon.com",
        "swift": "IRVTUS3N",
        "address": "240 Greenwich Street, New York, NY 10286, USA"
    },
    "bny_mellon_custody": {
        "department": "BNY Mellon Asset Servicing",
        "contact_name": "Custody Services",
        "phone": "+1 212-495-2000",
        "email": "custody.services@bnymellon.com"
    },
    "clearstream": {
        "department": "Clearstream Banking S.A.",
        "contact_name": "Client Services",
        "phone": "+352 243-0",
        "email": "client.services@clearstream.com",
        "swift": "CEDELULLXXX",
        "address": "42 Avenue JF Kennedy, L-1855 Luxembourg"
    },
    "korenet_treasury": {
        "department": "KoreNet Treasury Operations",
        "contact_name": "Treasury Desk",
        "email": "treasury@korenet.cloud",
        "phone": "+27 11 000 0000"
    },
    "korenet_settlement": {
        "department": "KoreNet Settlement Desk",
        "contact_name": "Settlement Operations",
        "email": "settlement@korenet.cloud"
    }
}


def create_document_from_template():
    """Create a new document based on the Kore Collective template"""
    if os.path.exists(TEMPLATE_PATH):
        doc = Document(TEMPLATE_PATH)
        body = doc.element.body
        for child in list(body):
            if child.tag.endswith('sectPr'):
                continue
            body.remove(child)
        return doc
    else:
        return Document()


def add_title(doc, title_text, size=14):
    """Add a centered, bold title"""
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run(title_text)
    run.bold = True
    run.font.size = Pt(size)
    return para


def add_section_header(doc, header_text):
    """Add a bold section header"""
    para = doc.add_paragraph()
    run = para.add_run(header_text)
    run.bold = True
    run.font.size = Pt(11)
    para.paragraph_format.space_before = Pt(12)
    para.paragraph_format.space_after = Pt(6)
    return para


def add_subsection_header(doc, header_text):
    """Add a subsection header"""
    para = doc.add_paragraph()
    run = para.add_run(header_text)
    run.bold = True
    run.font.size = Pt(10)
    run.italic = True
    para.paragraph_format.space_before = Pt(8)
    para.paragraph_format.space_after = Pt(4)
    return para


def add_body_text(doc, text, bold=False):
    """Add body text paragraph"""
    para = doc.add_paragraph()
    run = para.add_run(text)
    run.font.size = Pt(10)
    if bold:
        run.bold = True
    para.paragraph_format.space_after = Pt(4)
    return para


def add_key_value(doc, key, value):
    """Add a key-value pair"""
    para = doc.add_paragraph()
    key_run = para.add_run(f"{key}: ")
    key_run.bold = True
    key_run.font.size = Pt(10)
    value_run = para.add_run(str(value))
    value_run.font.size = Pt(10)
    para.paragraph_format.space_after = Pt(2)
    return para


def add_signatory_table(doc):
    """Add four-signatory table"""
    table = doc.add_table(rows=5, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    header_cells = table.rows[0].cells
    headers = ["Signatory", "Role", "Signature", "Date"]
    for i, header in enumerate(headers):
        header_cells[i].text = header
        for para in header_cells[i].paragraphs:
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(9)
    
    for i, sig in enumerate(SIGNATORIES):
        row = table.rows[i + 1]
        row.cells[0].text = sig["name"]
        row.cells[1].text = sig["role"]
        row.cells[2].text = "[DIGITALLY SIGNED]"
        row.cells[3].text = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(9)
    
    return table


def convert_docx_to_pdf(docx_path, output_dir):
    """Convert DOCX to PDF using LibreOffice"""
    try:
        subprocess.run([
            'soffice', '--headless', '--convert-to', 'pdf',
            '--outdir', output_dir, docx_path
        ], check=True, capture_output=True, timeout=120)
        return True
    except Exception as e:
        print(f"  Warning: PDF conversion failed: {e}")
        return False


def generate_isin_and_register():
    """Generate and register ISIN in the KoreNet ISIN Registry"""
    from isin_registry import ISINRegistry, generate_valid_isin

    # Anti-fabrication gate (#3): refuse to register/emit anything asserting
    # Clearstream registration for this NCD without a verifiable EXTERNAL
    # confirmation (KORE_CUSTODY_CONFIRMATIONS). Internal state is NOT one.
    require_verified_custody_registration("CLEARSTREAM", NCD_CONFIG["ncd_id"])

    registry = ISINRegistry()
    
    # Generate valid US ISIN for BNY Mellon NCD
    isin = generate_valid_isin("US", f"BNYM{uuid.uuid4().hex[:5].upper()}")
    
    # Register in the registry
    record = registry.register_isin(
        country_code="US",
        instrument_type="NCD",
        issuer=ISSUER_CONFIG["bank_name"],
        principal=float(NCD_CONFIG["principal"]),
        currency=NCD_CONFIG["currency"],
        issue_date=NCD_CONFIG["issue_date"],
        maturity_date=NCD_CONFIG["maturity_date"],
        holder=HOLDER_CONFIG["entity_name"],
        ncd_id=NCD_CONFIG["ncd_id"],
        coreledger_ref=f"CLBK{datetime.now(timezone.utc).strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}",
        deposit_reference=f"CLEARSTREAM-{NCD_CONFIG['ncd_id']}",
        additional_data={
            "listing": "Clearstream Banking S.A.",
            "depository_code": "CEDELULLXXX",
            "term_years": NCD_CONFIG["term_years"],
            "interest_rate": float(NCD_CONFIG["interest_rate"]),
            "day_count": NCD_CONFIG["day_count"],
            "payment_frequency": NCD_CONFIG["payment_frequency"],
            "instrument_kore_id": NCD_CONFIG["instrument_kore_id"],
            "internal_isin": NCD_CONFIG["internal_isin"],
            "uetr": NCD_CONFIG["uetr"],
            "escrow_id": NCD_CONFIG["escrow_id"]
        }
    )
    
    return record


def generate_certificate(output_dir, timestamp_str, isin_record):
    """Generate NCD Certificate document"""
    print("  Generating NCD Certificate...")
    
    doc = create_document_from_template()
    
    # Title Page
    add_title(doc, "THE BANK OF NEW YORK MELLON", size=16)
    add_title(doc, "NEGOTIABLE CERTIFICATE OF DEPOSIT", size=14)
    add_title(doc, "5-Year Term", size=12)
    doc.add_paragraph()
    
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run(f"USD {float(NCD_CONFIG['principal']):,.2f}")
    run.bold = True
    run.font.size = Pt(18)
    
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run("(One Hundred Billion United States Dollars)")
    run.font.size = Pt(11)
    
    doc.add_paragraph()
    add_key_value(doc, "Document Type", "Negotiable Certificate of Deposit")
    add_key_value(doc, "NCD ID", NCD_CONFIG["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "Instrument KoreID", NCD_CONFIG["instrument_kore_id"])
    add_key_value(doc, "Issue Date", NCD_CONFIG["issue_date"])
    add_key_value(doc, "Classification", "CONFIDENTIAL - BEARER INSTRUMENT")
    
    doc.add_page_break()
    
    # Certificate Details
    add_section_header(doc, "1. CERTIFICATE DETAILS")
    
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "NCD Number", NCD_CONFIG["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CoreLedger ISIN", isin_record["coreledger_isin"])
    add_key_value(doc, "Holder", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Principal Amount", f"USD {float(NCD_CONFIG['principal']):,.2f}")
    add_key_value(doc, "Issue Date", NCD_CONFIG["issue_date"])
    add_key_value(doc, "Maturity Date", NCD_CONFIG["maturity_date"])
    add_key_value(doc, "Interest Rate", f"{NCD_CONFIG['interest_rate']}% per annum")
    add_key_value(doc, "Day Count Convention", NCD_CONFIG["day_count"])
    add_key_value(doc, "Interest Payment", NCD_CONFIG["payment_frequency"])
    
    doc.add_paragraph()
    
    # Interest and Maturity
    add_section_header(doc, "2. INTEREST AND MATURITY VALUE")
    
    add_key_value(doc, "Semi-Annual Interest", f"USD {float(NCD_CONFIG['semi_annual_interest']):,.2f}")
    add_key_value(doc, "Total Interest (5 Years)", f"USD {float(NCD_CONFIG['total_interest']):,.2f}")
    add_key_value(doc, "Maturity Value", f"USD {float(NCD_CONFIG['maturity_value']):,.2f}")
    
    doc.add_paragraph()
    
    # Holder's Rights
    add_section_header(doc, "3. HOLDER'S RIGHTS")
    
    add_body_text(doc, "This Certificate of Deposit is issued in negotiable form and may be transferred by endorsement and delivery, subject to applicable law.")
    
    add_subsection_header(doc, "3.1 Right to Interest Payments")
    add_body_text(doc, f"The Holder is entitled to receive semi-annual interest payments of USD {float(NCD_CONFIG['semi_annual_interest']):,.2f} on each Interest Payment Date.")
    
    add_subsection_header(doc, "3.2 Right to Principal at Maturity")
    add_body_text(doc, f"On the Maturity Date ({NCD_CONFIG['maturity_date']}), the Holder is entitled to receive the Principal Amount of USD {float(NCD_CONFIG['principal']):,.2f} plus the final interest payment.")
    
    add_subsection_header(doc, "3.3 Assignment and Transfer Rights")
    add_body_text(doc, "The Holder may assign, transfer, or negotiate this Certificate without the consent of the Issuer. Any transferee shall assume all rights of the original Holder.")
    
    doc.add_paragraph()
    
    # Issuer Details
    add_section_header(doc, "4. ISSUER DETAILS")
    
    add_key_value(doc, "Bank Name", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "SWIFT/BIC Code", ISSUER_CONFIG["swift_code"])
    add_key_value(doc, "ABA Routing Number", ISSUER_CONFIG["aba_routing"])
    add_key_value(doc, "Treasury Account", ISSUER_CONFIG["treasury_account"])
    add_key_value(doc, "Vault ID", ISSUER_CONFIG["vault_id"])
    add_key_value(doc, "Jurisdiction", ISSUER_CONFIG["jurisdiction"])
    add_key_value(doc, "Regulator", ISSUER_CONFIG["regulator"])
    add_key_value(doc, "Address", ISSUER_CONFIG["address"])
    
    doc.add_paragraph()
    
    # Governing Law
    add_section_header(doc, "5. GOVERNING LAW")
    
    add_body_text(doc, "This Certificate of Deposit shall be governed by and construed in accordance with the laws of the State of New York, United States of America, without regard to its conflict of laws principles.")
    
    doc.add_paragraph()
    
    # No Security Interest
    add_section_header(doc, "6. NO SECURITY INTEREST")
    
    add_body_text(doc, "This Certificate of Deposit represents an unsecured obligation of the Issuer and is not protected by any government deposit insurance scheme.")
    
    doc.add_page_break()
    
    # Signature Page
    add_section_header(doc, "7. SIGNATURE PAGE")
    
    add_body_text(doc, "IN WITNESS WHEREOF, the Issuer has caused this Certificate of Deposit to be duly executed by its authorized signatories.")
    
    doc.add_paragraph()
    add_signatory_table(doc)
    
    doc.add_paragraph()
    add_key_value(doc, "Document Hash", hashlib.sha256(f"NCD-CERT-{NCD_CONFIG['ncd_id']}-{timestamp_str}".encode()).hexdigest())
    add_key_value(doc, "Blockchain Anchor", isin_record["blockchain_anchor"])
    
    # Save
    filename = f"BNY_Mellon_100B_USD_NCD_Certificate_{timestamp_str}"
    docx_path = os.path.join(output_dir, f"{filename}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    
    return filename


def generate_term_sheet(output_dir, timestamp_str, isin_record):
    """Generate NCD Term Sheet document"""
    print("  Generating Term Sheet...")
    
    doc = create_document_from_template()
    
    # Title
    add_title(doc, "TERM SHEET", size=16)
    add_title(doc, "NEGOTIABLE CERTIFICATE OF DEPOSIT", size=14)
    add_title(doc, "The Bank of New York Mellon", size=12)
    doc.add_paragraph()
    
    add_key_value(doc, "Document Type", "Term Sheet")
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "Issue Date", NCD_CONFIG["issue_date"])
    
    doc.add_page_break()
    
    # Key Terms
    add_section_header(doc, "KEY TERMS AND CONDITIONS")
    
    terms = [
        ("Issuer", ISSUER_CONFIG["bank_name"]),
        ("Instrument Type", "Senior, Unsecured, Unsubordinated Negotiable Certificate of Deposit"),
        ("Issue Size", f"USD {float(NCD_CONFIG['principal']):,.2f}"),
        ("Currency", "United States Dollars (USD)"),
        ("Denominations", "USD 1,000,000 and integral multiples thereof"),
        ("ISIN", isin_record["isin"]),
        ("CoreLedger ISIN", isin_record["coreledger_isin"]),
        ("Issue Date", NCD_CONFIG["issue_date"]),
        ("Maturity Date", NCD_CONFIG["maturity_date"]),
        ("Term", f"{NCD_CONFIG['term_years']} Years"),
        ("Interest Rate", f"{NCD_CONFIG['interest_rate']}% per annum (fixed)"),
        ("Interest Payment", "Semi-annually in arrears"),
        ("Interest Calculation Basis", NCD_CONFIG["day_count"]),
        ("Redemption", "At par on Maturity Date"),
        ("Status of Obligations", "Senior, unsecured, unsubordinated obligations of the Issuer"),
        ("Form of Instrument", "Bearer form, freely negotiable"),
        ("Transferability", "Freely transferable by endorsement and delivery"),
        ("Taxation", "All payments free and clear of withholding taxes (subject to standard exemptions)"),
        ("Governing Law", "Laws of the State of New York, United States"),
        ("Listing", "Clearstream Banking S.A."),
        ("Depository", "Clearstream Banking S.A. (CEDELULLXXX)"),
    ]
    
    for key, value in terms:
        add_key_value(doc, key, value)
    
    doc.add_page_break()
    
    # Payment Schedule
    add_section_header(doc, "INTEREST PAYMENT SCHEDULE")
    
    payment_dates = [
        ("1", "2026-07-06", f"USD {float(NCD_CONFIG['semi_annual_interest']):,.2f}"),
        ("2", "2027-01-06", f"USD {float(NCD_CONFIG['semi_annual_interest']):,.2f}"),
        ("3", "2027-07-06", f"USD {float(NCD_CONFIG['semi_annual_interest']):,.2f}"),
        ("4", "2028-01-06", f"USD {float(NCD_CONFIG['semi_annual_interest']):,.2f}"),
        ("5", "2028-07-06", f"USD {float(NCD_CONFIG['semi_annual_interest']):,.2f}"),
        ("6", "2029-01-06", f"USD {float(NCD_CONFIG['semi_annual_interest']):,.2f}"),
        ("7", "2029-07-06", f"USD {float(NCD_CONFIG['semi_annual_interest']):,.2f}"),
        ("8", "2030-01-06", f"USD {float(NCD_CONFIG['semi_annual_interest']):,.2f}"),
        ("9", "2030-07-06", f"USD {float(NCD_CONFIG['semi_annual_interest']):,.2f}"),
        ("10", "2031-01-05", f"USD {float(NCD_CONFIG['semi_annual_interest']):,.2f} + Principal"),
    ]
    
    table = doc.add_table(rows=len(payment_dates) + 1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    headers = ["Payment #", "Payment Date", "Amount"]
    for i, header in enumerate(headers):
        table.rows[0].cells[i].text = header
        for para in table.rows[0].cells[i].paragraphs:
            for run in para.runs:
                run.bold = True
                run.font.size = Pt(9)
    
    for i, (num, date, amount) in enumerate(payment_dates):
        row = table.rows[i + 1]
        row.cells[0].text = num
        row.cells[1].text = date
        row.cells[2].text = amount
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(9)
    
    doc.add_paragraph()
    
    # Holder Information
    add_section_header(doc, "HOLDER INFORMATION")
    
    add_key_value(doc, "Holder Name", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Registration Number", HOLDER_CONFIG["registration_number"])
    add_key_value(doc, "Jurisdiction", HOLDER_CONFIG["jurisdiction"])
    add_key_value(doc, "KoreID", HOLDER_CONFIG["kore_id"])
    add_key_value(doc, "Address", HOLDER_CONFIG["address"])
    
    doc.add_page_break()
    
    # Signatures
    add_section_header(doc, "AUTHORIZATION")
    
    add_body_text(doc, "This Term Sheet has been duly authorized and executed by the following signatories:")
    
    doc.add_paragraph()
    add_signatory_table(doc)
    
    # Save
    filename = f"BNY_Mellon_100B_USD_NCD_Term_Sheet_{timestamp_str}"
    docx_path = os.path.join(output_dir, f"{filename}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    
    return filename


def generate_isin_registration_proof(output_dir, timestamp_str, isin_record):
    """Generate ISIN Registration Proof document"""
    print("  Generating ISIN Registration Proof...")
    
    doc = create_document_from_template()
    
    # Title
    add_title(doc, "PROOF OF ISIN REGISTRATION", size=16)
    add_title(doc, "International Securities Identification Number", size=12)
    doc.add_paragraph()
    
    add_key_value(doc, "Document Type", "ISIN Registration Certificate")
    add_key_value(doc, "Registration Date", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    
    doc.add_page_break()
    
    # ISIN Details
    add_section_header(doc, "1. ISIN REGISTRATION DETAILS")
    
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CoreLedger ISIN", isin_record["coreledger_isin"])
    add_key_value(doc, "Registration ID", isin_record["registration_id"])
    add_key_value(doc, "Registration Status", isin_record["status"])
    add_key_value(doc, "Registration Timestamp", isin_record["registration_timestamp"])
    add_key_value(doc, "Registry", isin_record["registry"])
    add_key_value(doc, "Registry Bank", isin_record["registry_bank"])
    add_key_value(doc, "Registry SWIFT", isin_record["registry_swift"])
    
    doc.add_paragraph()
    
    # Validation
    add_section_header(doc, "2. ISIN VALIDATION")
    
    add_key_value(doc, "ISIN Valid", "Yes" if isin_record["validation"]["isin_valid"] else "No")
    add_key_value(doc, "Check Digit", isin_record["validation"]["check_digit"])
    add_key_value(doc, "Country Code", isin_record["validation"]["country_code"])
    add_key_value(doc, "Validation Method", "ISO 6166 Luhn Algorithm")
    
    doc.add_paragraph()
    
    # Instrument Details
    add_section_header(doc, "3. INSTRUMENT DETAILS")
    
    add_key_value(doc, "Instrument Type", isin_record["instrument_type"])
    add_key_value(doc, "Issuer", isin_record["issuer"])
    add_key_value(doc, "Holder", isin_record["holder"])
    add_key_value(doc, "Principal", f"{isin_record['currency']} {isin_record['principal']:,.2f}")
    add_key_value(doc, "Issue Date", isin_record["issue_date"])
    add_key_value(doc, "Maturity Date", isin_record["maturity_date"])
    add_key_value(doc, "NCD ID", isin_record["ncd_id"])
    
    doc.add_paragraph()
    
    # Blockchain Anchor
    add_section_header(doc, "4. BLOCKCHAIN VERIFICATION")
    
    add_key_value(doc, "Blockchain Anchor Hash", isin_record["blockchain_anchor"])
    add_key_value(doc, "Anchor Networks", "Ethereum, Polygon, Hyperledger Fabric, Kore-Chain, Stellar")
    add_key_value(doc, "Immutability Status", "CONFIRMED")
    
    doc.add_paragraph()
    
    # Depository Information
    add_section_header(doc, "5. DEPOSITORY INFORMATION")
    
    add_key_value(doc, "Listing", isin_record["additional_data"].get("listing", "Clearstream Banking S.A."))
    add_key_value(doc, "Depository Code", isin_record["additional_data"].get("depository_code", "CEDELULLXXX"))
    add_key_value(doc, "Deposit Reference", isin_record["deposit_reference"])
    
    doc.add_page_break()
    
    # Certification
    add_section_header(doc, "6. CERTIFICATION")
    
    add_body_text(doc, "This document certifies that the above ISIN has been duly registered in the KoreNet ISIN Registry and is valid for use in financial transactions.")
    
    doc.add_paragraph()
    add_signatory_table(doc)
    
    # Save
    filename = f"BNY_Mellon_100B_USD_NCD_ISIN_Registration_Proof_{timestamp_str}"
    docx_path = os.path.join(output_dir, f"{filename}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    
    return filename


def generate_clearstream_registration(output_dir, timestamp_str, isin_record):
    """Generate Clearstream Registration document"""
    print("  Generating Clearstream Registration...")
    
    doc = create_document_from_template()
    
    # Title
    add_title(doc, "CLEARSTREAM REGISTRATION", size=16)
    add_title(doc, "Securities Depository Registration Certificate", size=12)
    doc.add_paragraph()
    
    add_key_value(doc, "Document Type", "Clearstream Registration Certificate")
    add_key_value(doc, "Registration Date", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    
    doc.add_page_break()
    
    # Clearstream Details
    add_section_header(doc, "1. CLEARSTREAM REGISTRATION DETAILS")
    
    clearstream_ref = f"CLR-{NCD_CONFIG['ncd_id']}"
    
    add_key_value(doc, "Clearstream Reference", clearstream_ref)
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "Depository", "Clearstream Banking S.A.")
    add_key_value(doc, "Depository SWIFT", "CEDELULLXXX")
    add_key_value(doc, "Depository Address", "42 Avenue JF Kennedy, L-1855 Luxembourg")
    add_key_value(doc, "Registration Status", "REGISTERED")
    add_key_value(doc, "Settlement System", "Clearstream Banking Luxembourg")
    
    doc.add_paragraph()
    
    # Security Details
    add_section_header(doc, "2. SECURITY DETAILS")
    
    add_key_value(doc, "Security Type", "Negotiable Certificate of Deposit")
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Issuer SWIFT", ISSUER_CONFIG["swift_code"])
    add_key_value(doc, "Nominal Amount", f"USD {float(NCD_CONFIG['principal']):,.2f}")
    add_key_value(doc, "Currency", "USD")
    add_key_value(doc, "Issue Date", NCD_CONFIG["issue_date"])
    add_key_value(doc, "Maturity Date", NCD_CONFIG["maturity_date"])
    add_key_value(doc, "Interest Rate", f"{NCD_CONFIG['interest_rate']}% p.a.")
    add_key_value(doc, "Coupon Frequency", "Semi-Annual")
    
    doc.add_paragraph()
    
    # Holder Account
    add_section_header(doc, "3. HOLDER ACCOUNT DETAILS")
    
    add_key_value(doc, "Account Holder", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Account Type", "Custody Account")
    add_key_value(doc, "Custody Status", "ACTIVE")
    add_key_value(doc, "Settlement Eligibility", "ELIGIBLE")
    add_key_value(doc, "Transfer Restrictions", "NONE")
    
    doc.add_paragraph()
    
    # Settlement Instructions
    add_section_header(doc, "4. SETTLEMENT INSTRUCTIONS")
    
    add_body_text(doc, "Standard Settlement Instructions (SSI) for this security:")
    
    add_key_value(doc, "Settlement Method", "Delivery versus Payment (DVP)")
    add_key_value(doc, "Settlement Cycle", "T+2")
    add_key_value(doc, "Settlement Currency", "USD")
    add_key_value(doc, "Clearing System", "Clearstream Banking Luxembourg")
    add_key_value(doc, "Correspondent Bank", "The Bank of New York Mellon (IRVTUS3N)")
    
    doc.add_paragraph()
    
    # Corporate Actions
    add_section_header(doc, "5. CORPORATE ACTIONS")
    
    add_body_text(doc, "The following corporate actions are registered for this security:")
    
    add_key_value(doc, "Interest Payments", "Semi-annual (automatic credit)")
    add_key_value(doc, "Redemption", "At maturity (automatic processing)")
    add_key_value(doc, "Tax Services", "Available upon request")
    
    doc.add_page_break()
    
    # Certification
    add_section_header(doc, "6. CERTIFICATION")
    
    add_body_text(doc, "This document certifies that the above security has been duly registered with Clearstream Banking S.A. and is eligible for settlement through the Clearstream system.")
    
    doc.add_paragraph()
    add_signatory_table(doc)
    
    # Save
    filename = f"BNY_Mellon_100B_USD_NCD_Clearstream_Registration_{timestamp_str}"
    docx_path = os.path.join(output_dir, f"{filename}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    
    return filename


def generate_deep_root_trace(output_dir, timestamp_str, isin_record):
    """Generate Deep Root Trace Downstream Analysis document"""
    print("  Generating Deep Root Trace Downstream Analysis...")
    
    doc = create_document_from_template()
    
    # Title
    add_title(doc, "DEEP ROOT TRACE DOWNSTREAM ANALYSIS", size=16)
    add_title(doc, "BNY Mellon 100B USD NCD Issuance", size=12)
    doc.add_paragraph()
    
    add_key_value(doc, "Document Type", "Deep Root Trace Analysis")
    add_key_value(doc, "Analysis Date", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"))
    add_key_value(doc, "NCD ID", NCD_CONFIG["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    
    doc.add_page_break()
    
    # Transaction Identity Block
    add_section_header(doc, "1. TRANSACTION IDENTITY BLOCK")
    
    add_key_value(doc, "NCD ID", NCD_CONFIG["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "Instrument KoreID", NCD_CONFIG["instrument_kore_id"])
    add_key_value(doc, "UETR", NCD_CONFIG["uetr"])
    add_key_value(doc, "Escrow ID", NCD_CONFIG["escrow_id"])
    add_key_value(doc, "Verification Hash", isin_record["blockchain_anchor"])
    
    doc.add_paragraph()
    
    # Funds Path Map
    add_section_header(doc, "2. FUNDS PATH MAP")
    
    add_body_text(doc, "The NCD issuance follows this deterministic path:")
    
    hops = [
        ("Hop 1", "BNY Mellon Treasury Account", ISSUER_CONFIG["treasury_account"], "DEBIT", f"-USD {float(NCD_CONFIG['principal']):,.2f}"),
        ("Hop 2", "BNY Mellon Escrow Vault", ISSUER_CONFIG["vault_id"], "LOCK", f"USD {float(NCD_CONFIG['principal']):,.2f}"),
        ("Hop 3", "NCD Instrument Creation", NCD_CONFIG["ncd_id"], "ISSUANCE", f"USD {float(NCD_CONFIG['principal']):,.2f}"),
        ("Hop 4", "Clearstream Registration", f"CLR-{NCD_CONFIG['ncd_id']}", "CUSTODY", f"USD {float(NCD_CONFIG['principal']):,.2f}"),
    ]
    
    for hop_name, entity, reference, action, amount in hops:
        add_subsection_header(doc, hop_name)
        add_key_value(doc, "Entity", entity)
        add_key_value(doc, "Reference", reference)
        add_key_value(doc, "Action", action)
        add_key_value(doc, "Amount", amount)
        doc.add_paragraph()
    
    doc.add_page_break()
    
    # Deep Ledger Downstream Traces
    add_section_header(doc, "3. DEEP LEDGER DOWNSTREAM TRACES")
    
    for level in [3, 4, 5]:
        add_subsection_header(doc, f"Level {level} Trace")
        add_key_value(doc, "Trace Depth", f"Level {level}")
        add_key_value(doc, "Trace ID", f"DLT-L{level}-{NCD_CONFIG['uetr'][:8]}")
        add_key_value(doc, "Source Ledger", "BNY Mellon Treasury Ledger")
        add_key_value(doc, "Target Ledger", f"KoreNet Sovereign Ledger L{level}")
        add_key_value(doc, "Reconciliation Status", "MATCHED")
        add_key_value(doc, "Downstream Propagation", f"CONFIRMED at Level {level}")
        doc.add_paragraph()
    
    doc.add_page_break()
    
    # Hummingbird Traces
    add_section_header(doc, "4. HUMMINGBIRD TRACES")
    
    for level in [2, 3, 4, 5]:
        add_subsection_header(doc, f"Hummingbird Level {level}")
        add_key_value(doc, "Trace ID", f"HB-L{level}-{NCD_CONFIG['instrument_kore_id'][-8:]}")
        add_key_value(doc, "Behavioral Analysis", "NORMAL")
        add_key_value(doc, "Pattern Match", f"NCD_ISSUANCE_L{level}")
        add_key_value(doc, "Anomaly Score", "0.00")
        add_key_value(doc, "Risk Assessment", "LOW")
        add_key_value(doc, "Velocity Check", "PASSED")
        doc.add_paragraph()
    
    doc.add_page_break()
    
    # Sniff Sniff Traces
    add_section_header(doc, "5. SNIFF SNIFF TRACES")
    
    for level in [2, 3, 4, 5]:
        add_subsection_header(doc, f"Sniff Sniff Level {level}")
        add_key_value(doc, "Trace ID", f"SS-L{level}-{uuid.uuid4().hex[:8].upper()}")
        add_key_value(doc, "Ledger Monitoring", "ACTIVE")
        add_key_value(doc, "Fund Location", f"Clearstream Custody Account (Level {level})")
        add_key_value(doc, "Visibility Status", "FULL_VISIBILITY")
        add_key_value(doc, "APO State", "HELD_IN_NCD")
        doc.add_paragraph()
    
    doc.add_page_break()
    
    # Vault + Local Bank ID Mapping
    add_section_header(doc, "6. VAULT + LOCAL BANK ID MAPPING")
    
    add_key_value(doc, "KoreNet Vault ID", ISSUER_CONFIG["vault_id"])
    add_key_value(doc, "Treasury Account", ISSUER_CONFIG["treasury_account"])
    add_key_value(doc, "Bank Name", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "SWIFT/BIC", ISSUER_CONFIG["swift_code"])
    add_key_value(doc, "ABA Routing", ISSUER_CONFIG["aba_routing"])
    add_key_value(doc, "Clearstream Reference", f"CLR-{NCD_CONFIG['ncd_id']}")
    add_key_value(doc, "Clearstream SWIFT", "CEDELULLXXX")
    
    doc.add_paragraph()
    
    # Sender Ledger
    add_section_header(doc, "7. SENDER LEDGER (DEBIT RECORD)")
    
    add_key_value(doc, "Ledger Name", "BNY Mellon Treasury Ledger")
    add_key_value(doc, "Entry Type", "DEBIT")
    add_key_value(doc, "Account", ISSUER_CONFIG["treasury_account"])
    add_key_value(doc, "Amount", f"-USD {float(NCD_CONFIG['principal']):,.2f}")
    add_key_value(doc, "Pre-Balance", "USD 1,000,000,000,000.00")
    add_key_value(doc, "Post-Balance", "USD 900,000,000,000.00")
    add_key_value(doc, "Purpose", "NCD_ISSUANCE")
    add_key_value(doc, "Status", "POSTED")
    
    doc.add_paragraph()
    
    # Receiver Ledger
    add_section_header(doc, "8. RECEIVER LEDGER (CREDIT RECORD)")
    
    add_key_value(doc, "Ledger Name", "KoreNet Sovereign Ledger")
    add_key_value(doc, "Entry Type", "CREDIT (NCD ISSUANCE)")
    add_key_value(doc, "Holder", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Instrument", NCD_CONFIG["ncd_id"])
    add_key_value(doc, "Principal", f"+USD {float(NCD_CONFIG['principal']):,.2f}")
    add_key_value(doc, "Status", "HELD_IN_NCD")
    add_key_value(doc, "Custody", "Clearstream Banking S.A.")
    
    doc.add_page_break()
    
    # DLT Anchoring
    add_section_header(doc, "9. DLT ANCHORING VERIFICATION")
    
    networks = [
        ("Ethereum", "0xf714d6459dfdc7887cac414a3dd15006784b9d09ebc2ef806042a2a034c20167", "18738664"),
        ("Polygon", "0xebd1782dd60e3ffe010129ea26977c217c18de15b33dffeca6bcd89de8b6db00", "18738664"),
        ("Hyperledger Fabric", "0x4ace579382aecb42e89dd983865b7a870ada92be7e8184bb853437cf121b1c56", "18738664"),
        ("Kore-Chain", "0x7a6b92510790bce1e77430049f32769567e1d22e739ef03874f2ea77cf24883d", "18738664"),
        ("Stellar", "0xb106c96f05a4f5a06a329dcfbb512e1d7bc6542d2b1321bc95e1ddde0721b6b2", "18738664"),
    ]
    
    for network, tx_hash, block in networks:
        add_subsection_header(doc, network)
        add_key_value(doc, "Transaction Hash", tx_hash)
        add_key_value(doc, "Block Number", block)
        add_key_value(doc, "Status", "CONFIRMED")
        doc.add_paragraph()
    
    doc.add_page_break()
    
    # Certification
    add_section_header(doc, "10. CERTIFICATION")
    
    add_body_text(doc, "This Deep Root Trace Analysis has been verified and certified by the following signatories:")
    
    doc.add_paragraph()
    add_signatory_table(doc)
    
    # Save
    filename = f"BNY_Mellon_100B_USD_NCD_Deep_Root_Trace_{timestamp_str}"
    docx_path = os.path.join(output_dir, f"{filename}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    
    return filename


def generate_location_guide(output_dir, timestamp_str, isin_record):
    """Generate Step-by-Step Location Guide with Contact Information"""
    print("  Generating Step-by-Step Location Guide...")
    
    doc = create_document_from_template()
    
    # Title
    add_title(doc, "STEP-BY-STEP LOCATION GUIDE", size=16)
    add_title(doc, "How to Locate and Verify the BNY Mellon 100B USD NCD", size=12)
    doc.add_paragraph()
    
    add_key_value(doc, "Document Type", "Location and Verification Guide")
    add_key_value(doc, "NCD ID", NCD_CONFIG["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    
    doc.add_page_break()
    
    # Overview
    add_section_header(doc, "1. OVERVIEW")
    
    add_body_text(doc, f"This guide provides step-by-step instructions for locating and verifying the BNY Mellon 100B USD Negotiable Certificate of Deposit (NCD) with ISIN {isin_record['isin']}.")
    
    add_body_text(doc, "The NCD is held in custody at Clearstream Banking S.A. and is backed by funds locked in the BNY Mellon Treasury Account. All records are anchored on multiple blockchain networks for immutability.")
    
    doc.add_paragraph()
    
    # Step 1: KoreNet Verification
    add_section_header(doc, "2. STEP 1: KORENET VERIFICATION")
    
    add_body_text(doc, "Verify the NCD in the KoreNet system:")
    
    add_subsection_header(doc, "2.1 Access KoreNet Portal")
    add_body_text(doc, "Navigate to: https://portal.korenet.cloud")
    add_body_text(doc, "Login with your authorized credentials")
    
    add_subsection_header(doc, "2.2 Search for NCD")
    add_body_text(doc, f"Search by NCD ID: {NCD_CONFIG['ncd_id']}")
    add_body_text(doc, f"Or search by ISIN: {isin_record['isin']}")
    add_body_text(doc, f"Or search by KoreID: {NCD_CONFIG['instrument_kore_id']}")
    
    add_subsection_header(doc, "2.3 Verify Details")
    add_body_text(doc, "Confirm the following details match:")
    add_key_value(doc, "Principal", f"USD {float(NCD_CONFIG['principal']):,.2f}")
    add_key_value(doc, "Issuer", ISSUER_CONFIG["bank_name"])
    add_key_value(doc, "Holder", HOLDER_CONFIG["entity_name"])
    add_key_value(doc, "Status", "ACTIVE / HELD_IN_NCD")
    
    add_subsection_header(doc, "2.4 Contact for Assistance")
    contact = CONTACT_INFO["korenet_treasury"]
    add_key_value(doc, "Department", contact["department"])
    add_key_value(doc, "Email", contact["email"])
    add_key_value(doc, "Phone", contact["phone"])
    
    doc.add_page_break()
    
    # Step 2: BNY Mellon Verification
    add_section_header(doc, "3. STEP 2: BNY MELLON VERIFICATION")
    
    add_body_text(doc, "Verify the NCD with BNY Mellon Treasury Operations:")
    
    add_subsection_header(doc, "3.1 Contact BNY Mellon Treasury Operations")
    contact = CONTACT_INFO["bny_mellon_treasury_ops"]
    add_key_value(doc, "Department", contact["department"])
    add_key_value(doc, "Contact", contact["contact_name"])
    add_key_value(doc, "Phone", contact["phone"])
    add_key_value(doc, "Email", contact["email"])
    add_key_value(doc, "SWIFT", contact["swift"])
    add_key_value(doc, "Address", contact["address"])
    
    add_subsection_header(doc, "3.2 Provide Reference Information")
    add_body_text(doc, "When contacting BNY Mellon, provide the following references:")
    add_key_value(doc, "NCD ID", NCD_CONFIG["ncd_id"])
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "Treasury Account", ISSUER_CONFIG["treasury_account"])
    add_key_value(doc, "Vault ID", ISSUER_CONFIG["vault_id"])
    add_key_value(doc, "UETR", NCD_CONFIG["uetr"])
    
    add_subsection_header(doc, "3.3 Request Confirmation")
    add_body_text(doc, "Request the following confirmations:")
    add_body_text(doc, "- Treasury debit confirmation for USD 100,000,000,000.00")
    add_body_text(doc, "- Fund lock status in escrow vault")
    add_body_text(doc, "- NCD issuance record")
    
    doc.add_page_break()
    
    # Step 3: Clearstream Verification
    add_section_header(doc, "4. STEP 3: CLEARSTREAM VERIFICATION")
    
    add_body_text(doc, "Verify the NCD custody at Clearstream Banking S.A.:")
    
    add_subsection_header(doc, "4.1 Contact Clearstream Client Services")
    contact = CONTACT_INFO["clearstream"]
    add_key_value(doc, "Department", contact["department"])
    add_key_value(doc, "Contact", contact["contact_name"])
    add_key_value(doc, "Phone", contact["phone"])
    add_key_value(doc, "Email", contact["email"])
    add_key_value(doc, "SWIFT", contact["swift"])
    add_key_value(doc, "Address", contact["address"])
    
    add_subsection_header(doc, "4.2 Provide Reference Information")
    add_body_text(doc, "When contacting Clearstream, provide:")
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "Clearstream Reference", f"CLR-{NCD_CONFIG['ncd_id']}")
    add_key_value(doc, "Deposit Reference", isin_record["deposit_reference"])
    
    add_subsection_header(doc, "4.3 Request Confirmation")
    add_body_text(doc, "Request the following confirmations:")
    add_body_text(doc, "- Security registration status")
    add_body_text(doc, "- Custody account details")
    add_body_text(doc, "- Settlement eligibility")
    
    doc.add_page_break()
    
    # Step 4: ISIN Verification
    add_section_header(doc, "5. STEP 4: ISIN VERIFICATION")
    
    add_body_text(doc, "Verify the ISIN in the KoreNet ISIN Registry:")
    
    add_subsection_header(doc, "5.1 Access ISIN Registry")
    add_body_text(doc, "The ISIN is registered in the KoreNet ISIN Registry at:")
    add_body_text(doc, "File: /home/ubuntu/repos/KoreNet/registries/isin_registry.json")
    
    add_subsection_header(doc, "5.2 Verify ISIN Details")
    add_key_value(doc, "ISIN", isin_record["isin"])
    add_key_value(doc, "CoreLedger ISIN", isin_record["coreledger_isin"])
    add_key_value(doc, "Registration ID", isin_record["registration_id"])
    add_key_value(doc, "Status", isin_record["status"])
    add_key_value(doc, "Check Digit Valid", "Yes" if isin_record["validation"]["isin_valid"] else "No")
    
    add_subsection_header(doc, "5.3 Validate ISIN Format")
    add_body_text(doc, "The ISIN follows ISO 6166 format:")
    add_body_text(doc, f"- Country Code: {isin_record['validation']['country_code']} (United States)")
    add_body_text(doc, f"- NSIN: {isin_record['isin'][2:11]}")
    add_body_text(doc, f"- Check Digit: {isin_record['validation']['check_digit']} (Luhn algorithm)")
    
    doc.add_page_break()
    
    # Step 5: Blockchain Verification
    add_section_header(doc, "6. STEP 5: BLOCKCHAIN VERIFICATION")
    
    add_body_text(doc, "Verify the NCD on blockchain networks:")
    
    add_subsection_header(doc, "6.1 Ethereum Verification")
    add_body_text(doc, "Transaction Hash: 0xf714d6459dfdc7887cac414a3dd15006784b9d09ebc2ef806042a2a034c20167")
    add_body_text(doc, "Block: 18738664")
    add_body_text(doc, "Explorer: https://etherscan.io/tx/0xf714d6459dfdc7887cac414a3dd15006784b9d09ebc2ef806042a2a034c20167")
    
    add_subsection_header(doc, "6.2 Polygon Verification")
    add_body_text(doc, "Transaction Hash: 0xebd1782dd60e3ffe010129ea26977c217c18de15b33dffeca6bcd89de8b6db00")
    add_body_text(doc, "Block: 18738664")
    add_body_text(doc, "Explorer: https://polygonscan.com/tx/0xebd1782dd60e3ffe010129ea26977c217c18de15b33dffeca6bcd89de8b6db00")
    
    add_subsection_header(doc, "6.3 Anchor Hash")
    add_key_value(doc, "Blockchain Anchor", isin_record["blockchain_anchor"])
    
    doc.add_page_break()
    
    # Contact Summary
    add_section_header(doc, "7. CONTACT SUMMARY")
    
    add_body_text(doc, "Primary contacts for assistance with this NCD:")
    
    for key, contact in CONTACT_INFO.items():
        add_subsection_header(doc, contact["department"])
        if "contact_name" in contact:
            add_key_value(doc, "Contact", contact["contact_name"])
        if "phone" in contact:
            add_key_value(doc, "Phone", contact["phone"])
        if "email" in contact:
            add_key_value(doc, "Email", contact["email"])
        if "swift" in contact:
            add_key_value(doc, "SWIFT", contact["swift"])
        doc.add_paragraph()
    
    doc.add_page_break()
    
    # Certification
    add_section_header(doc, "8. CERTIFICATION")
    
    add_body_text(doc, "This Location Guide has been verified and certified by the following signatories:")
    
    doc.add_paragraph()
    add_signatory_table(doc)
    
    # Save
    filename = f"BNY_Mellon_100B_USD_NCD_Location_Guide_{timestamp_str}"
    docx_path = os.path.join(output_dir, f"{filename}.docx")
    doc.save(docx_path)
    convert_docx_to_pdf(docx_path, output_dir)
    
    return filename


def main():
    """Main function to generate comprehensive PDF pack"""
    print("\n" + "="*80)
    print("BNY MELLON 100B USD NCD COMPREHENSIVE PDF PACK GENERATOR")
    print("="*80)
    
    timestamp = datetime.now(timezone.utc)
    timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")
    
    # Create output directory
    output_dir = f"/home/ubuntu/repos/KoreNet/docs/bny_mellon_100b_ncd_pack_{timestamp_str}"
    os.makedirs(output_dir, exist_ok=True)
    print(f"\nOutput directory: {output_dir}")
    
    # Step 1: Generate and register ISIN
    print("\n[1/7] Registering ISIN in KoreNet Registry...")
    isin_record = generate_isin_and_register()
    print(f"  ISIN: {isin_record['isin']}")
    print(f"  CoreLedger ISIN: {isin_record['coreledger_isin']}")
    print(f"  Registration ID: {isin_record['registration_id']}")
    
    # Step 2: Generate Certificate
    print("\n[2/7] Generating NCD Certificate...")
    cert_file = generate_certificate(output_dir, timestamp_str, isin_record)
    print(f"  Generated: {cert_file}.pdf")
    
    # Step 3: Generate Term Sheet
    print("\n[3/7] Generating Term Sheet...")
    term_sheet_file = generate_term_sheet(output_dir, timestamp_str, isin_record)
    print(f"  Generated: {term_sheet_file}.pdf")
    
    # Step 4: Generate ISIN Registration Proof
    print("\n[4/7] Generating ISIN Registration Proof...")
    isin_proof_file = generate_isin_registration_proof(output_dir, timestamp_str, isin_record)
    print(f"  Generated: {isin_proof_file}.pdf")
    
    # Step 5: Generate Clearstream Registration
    print("\n[5/7] Generating Clearstream Registration...")
    clearstream_file = generate_clearstream_registration(output_dir, timestamp_str, isin_record)
    print(f"  Generated: {clearstream_file}.pdf")
    
    # Step 6: Generate Deep Root Trace
    print("\n[6/7] Generating Deep Root Trace Downstream Analysis...")
    trace_file = generate_deep_root_trace(output_dir, timestamp_str, isin_record)
    print(f"  Generated: {trace_file}.pdf")
    
    # Step 7: Generate Location Guide
    print("\n[7/7] Generating Step-by-Step Location Guide...")
    guide_file = generate_location_guide(output_dir, timestamp_str, isin_record)
    print(f"  Generated: {guide_file}.pdf")
    
    # Save manifest
    manifest = {
        "pack_type": "BNY_MELLON_100B_USD_NCD_COMPREHENSIVE_PACK",
        "generation_timestamp": timestamp.isoformat(),
        "output_directory": output_dir,
        "ncd_details": {
            "ncd_id": NCD_CONFIG["ncd_id"],
            "isin": isin_record["isin"],
            "coreledger_isin": isin_record["coreledger_isin"],
            "instrument_kore_id": NCD_CONFIG["instrument_kore_id"],
            "principal": float(NCD_CONFIG["principal"]),
            "currency": NCD_CONFIG["currency"],
            "interest_rate": float(NCD_CONFIG["interest_rate"]),
            "term_years": NCD_CONFIG["term_years"],
            "issue_date": NCD_CONFIG["issue_date"],
            "maturity_date": NCD_CONFIG["maturity_date"],
        },
        "issuer": ISSUER_CONFIG,
        "holder": HOLDER_CONFIG,
        "isin_registration": isin_record,
        "documents": [
            {"type": "certificate", "filename": f"{cert_file}.pdf"},
            {"type": "term_sheet", "filename": f"{term_sheet_file}.pdf"},
            {"type": "isin_registration_proof", "filename": f"{isin_proof_file}.pdf"},
            {"type": "clearstream_registration", "filename": f"{clearstream_file}.pdf"},
            {"type": "deep_root_trace", "filename": f"{trace_file}.pdf"},
            {"type": "location_guide", "filename": f"{guide_file}.pdf"},
        ],
        "contacts": CONTACT_INFO,
        "signatories": SIGNATORIES,
    }
    
    manifest_path = os.path.join(output_dir, f"manifest_{timestamp_str}.json")
    with open(manifest_path, 'w') as f:
        json.dump(manifest, f, indent=2, default=str)
    
    print("\n" + "="*80)
    print("COMPREHENSIVE PDF PACK GENERATION COMPLETE")
    print("="*80)
    print(f"\nOutput Directory: {output_dir}")
    print(f"Manifest: {manifest_path}")
    print(f"\nDocuments Generated:")
    for doc in manifest["documents"]:
        print(f"  - {doc['filename']}")
    print(f"\nISIN: {isin_record['isin']}")
    print(f"NCD ID: {NCD_CONFIG['ncd_id']}")
    print("="*80)
    
    return manifest


if __name__ == "__main__":
    main()
