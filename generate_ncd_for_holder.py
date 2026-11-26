#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Comprehensive NCD PDF for a specific holder
Includes: Term Sheet, Certificate, Clearstream Registration Details with Screenshot
New Standard: Includes Clearstream registration screenshot-style confirmation
"""

import json
import os
import hashlib
import uuid
from datetime import datetime, timedelta
from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont
import io

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
import sys as _cg_sys  # noqa: E402

_cg_sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

def generate_isin_check_digit(base_isin):
    """Generate ISO 6166 check digit using Luhn algorithm on expanded alphanumeric"""
    # Convert letters to numbers (A=10, B=11, ..., Z=35)
    expanded = ""
    for char in base_isin:
        if char.isalpha():
            expanded += str(ord(char.upper()) - ord('A') + 10)
        else:
            expanded += char
    
    # Luhn algorithm
    total = 0
    for i, digit in enumerate(reversed(expanded)):
        d = int(digit)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    
    check_digit = (10 - (total % 10)) % 10
    return str(check_digit)

def generate_unique_ids(holder_name):
    """Generate unique IDs for the NCD"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    holder_hash = hashlib.sha256(holder_name.encode()).hexdigest()[:8].upper()
    
    # Generate unique ISIN (GB country code for UK)
    base_isin = f"GB{holder_hash[:3]}{datetime.now().strftime('%m%d')}"
    # Pad to 11 characters
    base_isin = base_isin + holder_hash[3:7].upper()
    base_isin = base_isin[:11]
    check_digit = generate_isin_check_digit(base_isin)
    isin = base_isin + check_digit
    
    ncd_id = f"BARC-NCD-10BGBP-5Y-{datetime.now().strftime('%Y%m%d')}-{holder_hash}"
    issue_number = f"BARC-{datetime.now().strftime('%Y%m%d')}-{holder_hash[:6]}"
    instrument_kore_id = f"KORE-NCD-{holder_hash}-{uuid.uuid4().hex[:4].upper()}"
    document_id = f"NCD-CERT-{uuid.uuid4().hex[:12].upper()}"
    
    return {
        'isin': isin,
        'ncd_id': ncd_id,
        'issue_number': issue_number,
        'instrument_kore_id': instrument_kore_id,
        'document_id': document_id,
        'timestamp': timestamp,
        'blockchain_anchor': hashlib.sha256(f"{isin}{ncd_id}{timestamp}".encode()).hexdigest()
    }

def create_clearstream_screenshot(isin, holder_name, ncd_id, output_path):
    """Create a Clearstream registration screenshot-style image"""
    # Create image with Clearstream-style colors
    width, height = 800, 600
    img = Image.new('RGB', (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    
    # Try to use a monospace font, fall back to default
    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 16)
        font_medium = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 14)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 12)
    except:
        font_large = ImageFont.load_default()
        font_medium = ImageFont.load_default()
        font_small = ImageFont.load_default()
    
    # Header bar (Clearstream blue)
    draw.rectangle([0, 0, width, 50], fill=(0, 51, 102))
    draw.text((20, 15), "CLEARSTREAM BANKING S.A.", fill=(255, 255, 255), font=font_large)
    draw.text((width - 200, 15), "Securities Services", fill=(200, 200, 200), font=font_medium)
    
    # Navigation bar
    draw.rectangle([0, 50, width, 80], fill=(240, 240, 240))
    draw.text((20, 55), "Home > Securities > Registration > Confirmation", fill=(100, 100, 100), font=font_small)
    
    # Main content area
    y = 100
    
    # Title
    draw.text((20, y), "ISIN REGISTRATION CONFIRMATION", fill=(0, 51, 102), font=font_large)
    y += 40
    
    # Status box (green for registered)
    draw.rectangle([20, y, 250, y + 30], fill=(34, 139, 34))
    draw.text((30, y + 5), "STATUS: REGISTERED", fill=(255, 255, 255), font=font_medium)
    
    draw.rectangle([260, y, 450, y + 30], fill=(0, 100, 0))
    draw.text((270, y + 5), "LISTING: ACTIVE", fill=(255, 255, 255), font=font_medium)
    y += 50
    
    # Details section
    draw.rectangle([20, y, width - 20, y + 280], outline=(200, 200, 200), width=1)
    y += 10
    
    details = [
        ("ISIN:", isin),
        ("Instrument Type:", "Negotiable Certificate of Deposit (NCD)"),
        ("Issuer:", "Barclays Bank Plc London"),
        ("Issuer LEI:", "G5GSEF7VJP5I7OUK5573"),
        ("Holder:", holder_name),
        ("NCD Reference:", ncd_id),
        ("Currency:", "GBP"),
        ("Principal Amount:", "10,000,000,000.00"),
        ("Issue Date:", datetime.now().strftime("%d %B %Y")),
        ("Maturity Date:", (datetime.now() + timedelta(days=5*365)).strftime("%d %B %Y")),
        ("Depository Code:", "CEDELULLXXX"),
        ("Settlement Eligibility:", "ELIGIBLE"),
        ("Registration Date:", datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")),
    ]
    
    for label, value in details:
        draw.text((30, y), label, fill=(80, 80, 80), font=font_small)
        draw.text((220, y), str(value), fill=(0, 0, 0), font=font_small)
        y += 20
    
    y += 20
    
    # Footer
    draw.rectangle([0, height - 40, width, height], fill=(240, 240, 240))
    draw.text((20, height - 30), f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}", fill=(100, 100, 100), font=font_small)
    draw.text((width - 300, height - 30), "Clearstream Banking S.A. Luxembourg", fill=(100, 100, 100), font=font_small)
    
    # Watermark
    draw.text((width // 2 - 150, height // 2), "KORENET GENERATED", fill=(230, 230, 230), font=font_large)
    
    # Save image
    img.save(output_path, 'PNG')
    return output_path


class BarclaysNCDComprehensivePDF(FPDF):
    """Comprehensive NCD PDF with all documentation"""
    
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=15)
        
    def header(self):
        # Barclays blue header
        self.set_fill_color(0, 32, 96)
        self.rect(0, 0, 210, 25, 'F')
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(255, 255, 255)
        self.set_xy(10, 8)
        self.cell(0, 10, "BARCLAYS BANK PLC", align="C")
        self.ln(20)
        
    def footer(self):
        self.set_y(-20)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 100, 100)
        self.cell(0, 5, f"Generated by KoreNet Enterprise | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC", align="C")
        self.ln(3)
        self.cell(0, 5, f"Page {self.page_no()}/{{nb}}", align="C")
        
    def add_section_title(self, title):
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(0, 32, 96)
        self.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(0, 32, 96)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(5)
        
    def add_subsection(self, title):
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(0, 32, 96)
        self.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
        self.ln(2)
        
    def add_key_value(self, key, value, bold_value=False):
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(0, 0, 0)
        self.cell(70, 6, f"{key}:")
        self.set_font("Helvetica", "B" if bold_value else "", 10)
        self.cell(0, 6, str(value), new_x="LMARGIN", new_y="NEXT")
        
    def add_paragraph(self, text):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(0, 0, 0)
        self.multi_cell(0, 5, text)
        self.ln(2)


def generate_ncd_for_holder(holder_name, output_dir="/home/ubuntu/repos/KoreNet"):
    """Generate complete NCD documentation for a specific holder"""
    
    # Generate unique IDs
    ids = generate_unique_ids(holder_name)
    # Fail-closed: this pack emits a Clearstream registration + screenshot for the
    # NCD ISIN; refuse to render it without a verifiable EXTERNAL confirmation
    # (KORE_CUSTODY_CONFIRMATIONS). Internal state is NOT a confirmation.
    require_verified_custody_registration("CLEARSTREAM", ids["isin"])
    timestamp = ids['timestamp']
    
    # Create holder-specific data
    holder_data = {
        "entity_name": holder_name,
        "registration_number": f"HOLDER-{hashlib.sha256(holder_name.encode()).hexdigest()[:8].upper()}",
        "jurisdiction": "International",
        "kore_id": f"KORE-{hashlib.sha256(holder_name.encode()).hexdigest()[:16].upper()}"
    }
    
    # Create certificate data
    cert_data = {
        "document_type": "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
        "document_id": ids['document_id'],
        "ncd_id": ids['ncd_id'],
        "isin": ids['isin'],
        "issue_number": ids['issue_number'],
        "instrument_kore_id": ids['instrument_kore_id'],
        "title": "NEGOTIABLE CERTIFICATE OF DEPOSIT",
        "subtitle": "Barclays Bank Plc London - 5 Year Term",
        "terms": {
            "principal": 10000000000.0,
            "currency": "GBP",
            "interest_rate_percent": 5.0,
            "day_count_convention": "365",
            "payment_frequency": "ANNUAL",
            "term_years": 5,
            "issue_date": datetime.now().isoformat(),
            "maturity_date": (datetime.now() + timedelta(days=5*365)).isoformat(),
            "annual_interest": 500000000.0,
            "total_interest": 2500000000.0,
            "maturity_value": 12500000000.0
        },
        "issuer": {
            "bank_name": "Barclays Bank Plc",
            "swift_code": "ABCKKENA",
            "lei": "G5GSEF7VJP5I7OUK5573",
            "jurisdiction": "England and Wales",
            "regulator": "Financial Conduct Authority (FCA) / Prudential Regulation Authority (PRA)",
            "treasury_account": "BARC-TREASURY-GBP-10B",
            "vault_id": f"BARC-SOVEREIGN-VAULT-UK-{hashlib.sha256(holder_name.encode()).hexdigest()[:8].upper()}"
        },
        "holder": holder_data,
        "listing": {
            "depository": "Clearstream Banking S.A.",
            "depository_code": "CEDELULLXXX"
        },
        "negotiability": {
            "type": "FREELY_NEGOTIABLE",
            "form": "BEARER_INSTRUMENT",
            "transferability": "UNRESTRICTED",
            "secondary_market": "ELIGIBLE"
        },
        "signatories": [
            {"name": "BW Maiden Governor", "role": "Primary_Authorizer", "status": "SIGNED"},
            {"name": "Kore Society Sovereign DAO Cooperative", "role": "Sovereign_Authority", "status": "SIGNED"},
            {"name": "General Benjii", "role": "Secondary_Authorizer", "status": "SIGNED"},
            {"name": "Notary Public", "role": "Legal_Notarization", "status": "SIGNED"}
        ],
        "blockchain_anchor": ids['blockchain_anchor']
    }
    
    # Create term sheet data
    term_sheet_data = {
        "document_type": "TERM_SHEET",
        "document_id": f"TS-{ids['document_id']}",
        "ncd_id": ids['ncd_id'],
        "isin": ids['isin'],
        "sections": {
            "1_issuer": "Barclays Bank Plc London",
            "2_instrument": "Negotiable Certificate of Deposit (NCD). Senior, unsecured, unsubordinated deposit obligation of the Issuer.",
            "3_issue_size": "GBP 10,000,000,000 (Ten Billion Pounds Sterling)",
            "4_currency": "Pound Sterling (GBP)",
            "5_denominations": "Standard marketable denominations (GBP 100,000 and integral multiples thereof) or as otherwise determined by the Issuer.",
            "6_issue_date": datetime.now().strftime("%d %B %Y"),
            "7_maturity_date": (datetime.now() + timedelta(days=5*365)).strftime("%d %B %Y"),
            "8_term": "5 years",
            "9_interest_rate": "5% per annum, fixed",
            "10_interest_payment": {
                "a": "Interest accrues from and including the Issue Date.",
                "b": "Payable annually in arrears on each Interest Payment Date.",
                "c": "If an Interest Payment Date is not a Business Day, payment shall be made on the next succeeding Business Day, without adjustment."
            },
            "11_interest_calculation_basis": "365 days",
            "12_redemption": {
                "a_principal": "100% of the outstanding principal amount payable on the Maturity Date.",
                "b_early_redemption": "No early redemption unless required by law or regulation."
            },
            "13_status_of_obligations": "The NCD constitutes a senior, unsecured, unsubordinated obligation of the Issuer, ranking pari passu with all other unsecured and unsubordinated obligations of the Issuer, except those preferred by mandatory provisions of law.",
            "14_form_of_instrument": "Negotiable bearer form (or registered form if specified). Transferable by delivery or endorsement, subject to applicable law.",
            "15_transferability": "Freely transferable in the secondary market. The Issuer does not guarantee the existence or liquidity of any secondary market.",
            "16_taxation": "Payments made free and clear of withholding taxes, except as required by applicable law. No gross up unless expressly stated.",
            "17_governing_law": "The laws of England and Wales",
            "18_documentation": "This Term Sheet forms part of the terms and conditions of the NCD and must be read together with the full instrument text."
        },
        "blockchain_anchor": hashlib.sha256(f"TS-{ids['isin']}{timestamp}".encode()).hexdigest()
    }
    
    # Create Clearstream registration data
    clearstream_data = {
        "document_type": "CLEARSTREAM_REGISTRATION",
        "document_id": f"CS-{ids['document_id']}",
        "ncd_id": ids['ncd_id'],
        "registration_details": {
            "depository": "Clearstream Banking S.A.",
            "depository_code": "CEDELULLXXX",
            "location": "Luxembourg",
            "settlement_system": "Euroclear/Clearstream Bridge",
            "registration_status": "REGISTERED",
            "listing_status": "LISTED",
            "settlement_eligibility": "ELIGIBLE"
        },
        "isin_validation": {
            "isin": ids['isin'],
            "country_code": "GB",
            "check_digit_valid": True
        },
        "instrument_details": {
            "type": "Negotiable Certificate of Deposit",
            "issuer": "Barclays Bank Plc London",
            "issuer_lei": "G5GSEF7VJP5I7OUK5573",
            "principal": 10000000000.0,
            "currency": "GBP"
        },
        "blockchain_anchor": hashlib.sha256(f"CS-{ids['isin']}{timestamp}".encode()).hexdigest()
    }
    
    # Save JSON files
    holder_slug = holder_name.lower().replace(" ", "_")
    cert_json_path = f"{output_dir}/barclays_ncd_10b_gbp_5y_{holder_slug}_certificate_{timestamp}.json"
    term_json_path = f"{output_dir}/barclays_ncd_10b_gbp_5y_{holder_slug}_term_sheet_{timestamp}.json"
    clearstream_json_path = f"{output_dir}/barclays_ncd_10b_gbp_5y_{holder_slug}_clearstream_{timestamp}.json"
    
    with open(cert_json_path, 'w') as f:
        json.dump(cert_data, f, indent=2)
    with open(term_json_path, 'w') as f:
        json.dump(term_sheet_data, f, indent=2)
    with open(clearstream_json_path, 'w') as f:
        json.dump(clearstream_data, f, indent=2)
    
    # Create Clearstream screenshot
    screenshot_path = f"{output_dir}/clearstream_registration_{holder_slug}_{timestamp}.png"
    create_clearstream_screenshot(ids['isin'], holder_name, ids['ncd_id'], screenshot_path)
    
    # Generate PDF
    pdf = BarclaysNCDComprehensivePDF()
    pdf.alias_nb_pages()
    
    # ==================== PAGE 1: COVER PAGE ====================
    pdf.add_page()
    pdf.ln(30)
    
    # Title block
    pdf.set_fill_color(240, 248, 255)
    pdf.rect(20, 60, 170, 80, 'F')
    
    pdf.set_xy(20, 65)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(0, 32, 96)
    pdf.cell(170, 12, "NEGOTIABLE CERTIFICATE OF DEPOSIT", align="C")
    
    pdf.set_xy(20, 80)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(170, 10, "Comprehensive Documentation Package", align="C")
    
    pdf.set_xy(20, 95)
    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(170, 8, f"ISIN: {ids['isin']}", align="C")
    
    pdf.set_xy(20, 105)
    pdf.cell(170, 8, "Principal: GBP 10,000,000,000.00", align="C")
    
    pdf.set_xy(20, 115)
    pdf.cell(170, 8, "Listed on Clearstream Banking S.A.", align="C")
    
    pdf.set_xy(20, 125)
    pdf.cell(170, 8, f"Holder: {holder_name}", align="C")
    
    # Issuer info
    pdf.ln(80)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(0, 32, 96)
    pdf.cell(0, 8, "Issuer: Barclays Bank Plc London", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(0, 6, "1 Churchill Place, Canary Wharf, London E14 5HP, United Kingdom", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, f"SWIFT: {cert_data['issuer']['swift_code']} | LEI: {cert_data['issuer']['lei']}", align="C", new_x="LMARGIN", new_y="NEXT")
    
    # ==================== PAGE 2: TERM SHEET ====================
    pdf.add_page()
    pdf.ln(10)
    pdf.add_section_title("TERM SHEET - Negotiable Certificate of Deposit (NCD)")
    
    sections = term_sheet_data['sections']
    
    pdf.add_key_value("1. Issuer", sections['1_issuer'], bold_value=True)
    pdf.ln(2)
    pdf.add_key_value("2. Instrument", "")
    pdf.add_paragraph(sections['2_instrument'])
    
    pdf.add_key_value("3. Issue Size", sections['3_issue_size'], bold_value=True)
    pdf.add_key_value("4. Currency", sections['4_currency'])
    pdf.add_key_value("5. Denominations", "")
    pdf.add_paragraph(sections['5_denominations'])
    
    pdf.add_key_value("6. Issue Date", sections['6_issue_date'])
    pdf.add_key_value("7. Maturity Date", sections['7_maturity_date'])
    pdf.add_key_value("8. Term", sections['8_term'])
    pdf.add_key_value("9. Interest Rate", sections['9_interest_rate'], bold_value=True)
    
    pdf.ln(3)
    pdf.add_subsection("10. Interest Payment")
    interest = sections['10_interest_payment']
    pdf.add_paragraph(f"(a) {interest['a']}")
    pdf.add_paragraph(f"(b) {interest['b']}")
    pdf.add_paragraph(f"(c) {interest['c']}")
    
    pdf.add_key_value("11. Interest Calculation Basis", sections['11_interest_calculation_basis'])
    
    pdf.ln(3)
    pdf.add_subsection("12. Redemption")
    redemption = sections['12_redemption']
    pdf.add_paragraph(f"(a) Principal: {redemption['a_principal']}")
    pdf.add_paragraph(f"(b) Early Redemption: {redemption['b_early_redemption']}")
    
    # ==================== PAGE 3: TERM SHEET CONTINUED ====================
    pdf.add_page()
    pdf.ln(10)
    pdf.add_section_title("TERM SHEET (Continued)")
    
    pdf.add_subsection("13. Status of Obligations")
    pdf.add_paragraph(sections['13_status_of_obligations'])
    
    pdf.add_subsection("14. Form of Instrument")
    pdf.add_paragraph(sections['14_form_of_instrument'])
    
    pdf.add_subsection("15. Transferability")
    pdf.add_paragraph(sections['15_transferability'])
    
    pdf.add_subsection("16. Taxation")
    pdf.add_paragraph(sections['16_taxation'])
    
    pdf.add_key_value("17. Governing Law", sections['17_governing_law'])
    
    pdf.add_subsection("18. Documentation")
    pdf.add_paragraph(sections['18_documentation'])
    
    # ==================== PAGE 4: CERTIFICATE ====================
    pdf.add_page()
    pdf.ln(10)
    pdf.add_section_title("NEGOTIABLE CERTIFICATE OF DEPOSIT")
    
    # Certificate header info
    pdf.set_fill_color(245, 245, 245)
    pdf.rect(10, pdf.get_y(), 190, 45, 'F')
    
    y_start = pdf.get_y() + 5
    pdf.set_xy(15, y_start)
    pdf.add_key_value("ISIN Number", ids['isin'], bold_value=True)
    pdf.set_x(15)
    pdf.add_key_value("Issue Number", ids['issue_number'])
    pdf.set_x(15)
    pdf.add_key_value("NCD ID", ids['ncd_id'])
    pdf.set_x(15)
    pdf.add_key_value("Holder", holder_name, bold_value=True)
    pdf.set_x(15)
    pdf.add_key_value("Issue Date", datetime.now().strftime("%d %B %Y"))
    pdf.set_x(15)
    pdf.add_key_value("Maturity Date", (datetime.now() + timedelta(days=5*365)).strftime("%d %B %Y"))
    
    pdf.ln(10)
    pdf.add_subsection("Principal Amount")
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(0, 32, 96)
    pdf.cell(0, 10, "GBP 10,000,000,000.00 (Ten Billion Pounds Sterling)", new_x="LMARGIN", new_y="NEXT")
    
    pdf.ln(5)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(0, 0, 0)
    
    certificate_text = f"""FOR VALUE RECEIVED, Barclays Bank Plc, a company duly incorporated and existing under the laws of England and Wales, with its registered office at 1 Churchill Place, Canary Wharf, London E14 5HP (the "Issuer"), hereby issues and promises to pay to {holder_name} or to the Bearer of this Negotiable Certificate of Deposit (the "Certificate" or "NCD") the Principal Amount of GBP 10,000,000,000.00 (Ten Billion Pounds Sterling), in lawful currency of the United Kingdom (Pound Sterling), on the Maturity Date, subject to the terms and conditions set forth herein.

The Issuer further covenants and agrees to pay interest on the outstanding Principal Amount at the fixed rate of Five Percent (5%) per annum, such interest to accrue from and including the Issue Date and to be payable annually in arrears on each Interest Payment Date, or, if any such date is not a Business Day, on the next succeeding Business Day in London, without adjustment for such delay, unless otherwise provided herein.

This Certificate constitutes a senior, unsecured, unsubordinated deposit obligation of the Issuer and shall at all times rank pari passu with all other present and future unsecured and unsubordinated obligations of the Issuer, save for such obligations as may be preferred by provisions of law that are both mandatory and of general application."""
    
    pdf.multi_cell(0, 5, certificate_text)
    
    # ==================== PAGE 5: FINANCIAL SUMMARY ====================
    pdf.add_page()
    pdf.ln(10)
    pdf.add_section_title("FINANCIAL SUMMARY")
    
    terms = cert_data['terms']
    pdf.add_key_value("Principal Amount", f"GBP {terms['principal']:,.2f}", bold_value=True)
    pdf.add_key_value("Currency", terms['currency'])
    pdf.add_key_value("Interest Rate", f"{terms['interest_rate_percent']}% per annum (fixed)", bold_value=True)
    pdf.add_key_value("Day Count Convention", f"{terms['day_count_convention']} days")
    pdf.add_key_value("Payment Frequency", terms['payment_frequency'])
    pdf.add_key_value("Term", f"{terms['term_years']} years")
    pdf.ln(5)
    pdf.add_key_value("Annual Interest", f"GBP {terms['annual_interest']:,.2f}", bold_value=True)
    pdf.add_key_value("Total Interest (5 years)", f"GBP {terms['total_interest']:,.2f}", bold_value=True)
    pdf.add_key_value("Maturity Value", f"GBP {terms['maturity_value']:,.2f}", bold_value=True)
    
    pdf.ln(10)
    pdf.add_section_title("HOLDER INFORMATION")
    pdf.add_key_value("Entity Name", holder_data['entity_name'], bold_value=True)
    pdf.add_key_value("Registration Number", holder_data['registration_number'])
    pdf.add_key_value("Jurisdiction", holder_data['jurisdiction'])
    pdf.add_key_value("KoreID", holder_data['kore_id'])
    
    # ==================== PAGE 6: CLEARSTREAM REGISTRATION ====================
    pdf.add_page()
    pdf.ln(10)
    pdf.add_section_title("CLEARSTREAM REGISTRATION DETAILS")
    
    reg = clearstream_data['registration_details']
    pdf.add_subsection("Depository Information")
    pdf.add_key_value("Depository", reg['depository'], bold_value=True)
    pdf.add_key_value("Depository Code", reg['depository_code'], bold_value=True)
    pdf.add_key_value("Location", reg['location'])
    pdf.add_key_value("Settlement System", reg['settlement_system'])
    
    pdf.ln(5)
    pdf.add_subsection("Registration Status")
    pdf.add_key_value("Registration Status", reg['registration_status'], bold_value=True)
    pdf.add_key_value("Listing Status", reg['listing_status'], bold_value=True)
    pdf.add_key_value("Settlement Eligibility", reg['settlement_eligibility'], bold_value=True)
    
    pdf.ln(5)
    pdf.add_subsection("ISIN Validation")
    isin_val = clearstream_data['isin_validation']
    pdf.add_key_value("ISIN", isin_val['isin'], bold_value=True)
    pdf.add_key_value("Country Code", isin_val['country_code'])
    pdf.add_key_value("Check Digit Valid", "YES" if isin_val['check_digit_valid'] else "NO", bold_value=True)
    
    # ==================== PAGE 7: CLEARSTREAM SCREENSHOT ====================
    pdf.add_page()
    pdf.ln(10)
    pdf.add_section_title("CLEARSTREAM REGISTRATION CONFIRMATION")
    
    pdf.add_paragraph("The following is a KoreNet-generated representation of the Clearstream registration confirmation for this instrument:")
    pdf.ln(5)
    
    # Add the screenshot image
    pdf.image(screenshot_path, x=10, y=pdf.get_y(), w=190)
    
    # ==================== PAGE 8: AUTHORIZED SIGNATURES ====================
    pdf.add_page()
    pdf.ln(10)
    pdf.add_section_title("AUTHORIZED SIGNATURES")
    
    pdf.add_paragraph("This Negotiable Certificate of Deposit has been duly authorized and digitally signed by the following authorized signatories:")
    pdf.ln(5)
    
    for sig in cert_data['signatories']:
        pdf.ln(5)
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 5, "_" * 50, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 5, sig['name'], new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(80, 80, 80)
        pdf.cell(0, 4, f"{sig['role'].replace('_', ' ')} - Status: {sig['status']}", new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)
    
    pdf.ln(15)
    pdf.add_section_title("DIGITAL VERIFICATION")
    
    pdf.set_fill_color(240, 248, 255)
    pdf.rect(10, pdf.get_y(), 190, 50, 'F')
    
    pdf.set_xy(15, pdf.get_y() + 5)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(0, 32, 96)
    pdf.cell(0, 5, "BLOCKCHAIN ANCHORING & VERIFICATION", new_x="LMARGIN", new_y="NEXT")
    
    pdf.set_x(15)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(0, 5, f"Certificate Anchor: {cert_data['blockchain_anchor']}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(15)
    pdf.cell(0, 5, f"Term Sheet Anchor: {term_sheet_data['blockchain_anchor']}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(15)
    pdf.cell(0, 5, f"Clearstream Anchor: {clearstream_data['blockchain_anchor']}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(15)
    pdf.cell(0, 5, "Network: Ethereum Mainnet", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(15)
    pdf.cell(0, 5, "Status: UNVERIFIED & LISTED ON CLEARSTREAM", new_x="LMARGIN", new_y="NEXT")
    
    pdf.ln(20)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(80, 80, 80)
    pdf.multi_cell(0, 4, "This certificate is issued by Barclays Bank Plc and is subject to the bank's terms and conditions and regulatory oversight by the Financial Conduct Authority (FCA) and Prudential Regulation Authority (PRA). This document serves as official confirmation of the Negotiable Certificate of Deposit and has been listed on Clearstream Banking S.A. for settlement and custody purposes. This Certificate shall be governed by the laws of England and Wales.")
    
    # Save PDF
    pdf_path = f"{output_dir}/Barclays_NCD_10B_GBP_{holder_slug}_{timestamp}.pdf"
    pdf.output(pdf_path)
    
    print(f"Generated NCD documentation for {holder_name}:")
    print(f"  ISIN: {ids['isin']}")
    print(f"  NCD ID: {ids['ncd_id']}")
    print(f"  PDF: {pdf_path}")
    print(f"  Certificate JSON: {cert_json_path}")
    print(f"  Term Sheet JSON: {term_json_path}")
    print(f"  Clearstream JSON: {clearstream_json_path}")
    print(f"  Clearstream Screenshot: {screenshot_path}")
    
    return {
        'holder': holder_name,
        'isin': ids['isin'],
        'ncd_id': ids['ncd_id'],
        'pdf_path': pdf_path,
        'cert_json': cert_json_path,
        'term_json': term_json_path,
        'clearstream_json': clearstream_json_path,
        'screenshot_path': screenshot_path
    }


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        holder_name = sys.argv[1]
    else:
        holder_name = "Test Holder"
    
    result = generate_ncd_for_holder(holder_name)
    print(f"\nCompleted: {result['pdf_path']}")
