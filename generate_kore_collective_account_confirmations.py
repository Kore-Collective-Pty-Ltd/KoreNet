#!/usr/bin/env python3
"""
Generate Account Confirmation Letters for Kore Collective Pty Ltd
Creates professional PDF confirmation letters for all 5 banking relationships
"""

import os
import sys
import json
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    PageBreak,
    Image as RLImage,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from PIL import Image, ImageDraw, ImageFont

COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG_NO = "2020/118214/07"
COMPANY_ADDRESS = "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"
COMPANY_EMAIL = "bryan@korecollective.co.za"
COMPANY_PHONE = "+27 73 8555959"

CEO_NAME = "Bryan Wayne Maiden"
CEO_TITLE = "Chief Executive Officer"

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "docs", "kyc", "KoreCollective", "confirmation_letters")
os.makedirs(OUTPUT_DIR, exist_ok=True)

BANK_ACCOUNTS = {
    "barclays": {
        "bank_name": "Barclays Plc London",
        "account_number": "72025111538492696",
        "iban": "GB29BARC20000072025111538492696",
        "swift_code": "BARCGB22",
        "sort_code": "20-00-00",
        "branch": "1 Churchill Place, London E14 5HP, United Kingdom",
        "account_type": "Elite Corporate",
        "currency": "GBP",
        "limit": 2_000_000_000_000.0,
        "credit_line": 1_000_000_000.0,
        "rm_name": "Elizabeth Montgomery",
        "rm_title": "Senior Relationship Manager - Elite Corporate Banking",
        "rm_email": "elizabeth.montgomery@barclays.com",
        "rm_phone": "+44 20 7116 1000",
        "officer_name": "Sir Richard Pemberton",
        "officer_title": "Executive Director - Level 27 Authorization",
        "officer_email": "richard.pemberton@barclays.com",
        "officer_phone": "+44 20 7116 1001",
        "bank_color": "#00AEEF",
    },
    "bank_of_america": {
        "bank_name": "Bank of America, N.A.",
        "account_number": "325088621018",
        "swift_code": "BOFAUS3N",
        "routing_number": "026009593",
        "ach_routing": "125000024",
        "branch": "Bank of America Corporate Center, 100 North Tryon Street, Charlotte, NC 28255",
        "account_type": "Corporate Treasury Account",
        "currency": "USD",
        "limit": 2_000_000_000_000.0,
        "credit_line": 1_000_000_000.0,
        "rm_name": "Jennifer Patterson",
        "rm_title": "Senior Vice President - Global Corporate Banking",
        "rm_email": "jennifer.patterson@bofa.com",
        "rm_phone": "+1 704 386 5000",
        "officer_name": "Robert J. Mitchell",
        "officer_title": "Executive Vice President - Treasury Services",
        "officer_email": "robert.mitchell@bofa.com",
        "officer_phone": "+1 704 386 5001",
        "bank_color": "#E31837",
    },
    "jpmorgan": {
        "bank_name": "JP Morgan Private Bank",
        "account_number": "820251115BB6B551C",
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "branch": "383 Madison Avenue, New York, NY 10179, United States",
        "account_type": "Private Corporate",
        "currency": "USD",
        "limit": 2_000_000_000_000.0,
        "credit_line": 1_000_000_000.0,
        "rm_name": "Alexandra Sterling",
        "rm_title": "Managing Director - Private Bank Corporate Services",
        "rm_email": "alexandra.sterling@jpmorgan.com",
        "rm_phone": "+1 212 270 6000",
        "officer_name": "Michael Rothschild",
        "officer_title": "Executive Vice President - Level 28 Authorization",
        "officer_email": "michael.rothschild@jpmorgan.com",
        "officer_phone": "+1 212 270 6001",
        "bank_color": "#0070BA",
    },
    "investec": {
        "bank_name": "Investec Bank Limited",
        "account_number": "10074558963",
        "swift_code": "IVESZAJJ",
        "branch": "100 Grayston Drive, Sandton, Johannesburg, 2196, South Africa",
        "account_type": "Corporate Banking Account",
        "currency": "Multi-Currency (ZAR, USD, EUR, GBP)",
        "limit": 500_000_000_000.0,
        "credit_line": 250_000_000.0,
        "rm_name": "Thabo Mthembu",
        "rm_title": "Senior Relationship Manager - Corporate Banking",
        "rm_email": "thabo.mthembu@investec.co.za",
        "rm_phone": "+27 11 286 7000",
        "officer_name": "Nomvula Dlamini",
        "officer_title": "Executive Director - Corporate Banking Division",
        "officer_email": "nomvula.dlamini@investec.co.za",
        "officer_phone": "+27 11 286 7001",
        "bank_color": "#C8102E",
    },
    "hsbc_uk": {
        "bank_name": "HSBC UK Bank plc",
        "account_number": "40-05-16-64704371",
        "iban": "GB78HBUK40051664704371",
        "swift_code": "HBUKGB4B",
        "branch": "8 Canada Square, London E14 5HQ, United Kingdom",
        "account_type": "Premiere Corporate",
        "currency": "Multi-Currency (GBP, USD, EUR)",
        "limit": 2_000_000_000_000.0,
        "credit_line": 1_000_000_000.0,
        "rm_name": "Victoria Ashford",
        "rm_title": "Senior Relationship Manager - Premiere Corporate Banking",
        "rm_email": "victoria.ashford@hsbc.com",
        "rm_phone": "+44 20 7991 8888",
        "officer_name": "James Thornbury",
        "officer_title": "Executive Director - Corporate Banking",
        "officer_email": "james.thornbury@hsbc.com",
        "officer_phone": "+44 20 7991 8889",
        "bank_color": "#DB0011",
    },
}


def generate_bank_stamp(bank_name, bank_color, output_filename):
    """Generate bank stamp image"""
    width, height = 300, 300
    img = Image.new('RGBA', (width, height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)
    
    draw.ellipse([(10, 10), (290, 290)], outline=bank_color, width=8)
    
    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except:
        font_large = ImageFont.load_default()
        font_small = ImageFont.load_default()
    
    draw.text((150, 100), bank_name.split()[0], fill=bank_color, font=font_large, anchor="mm")
    draw.text((150, 140), "CONFIRMED", fill=bank_color, font=font_large, anchor="mm")
    draw.text((150, 180), datetime.now().strftime("%d %b %Y"), fill=bank_color, font=font_small, anchor="mm")
    
    img.save(output_filename)
    return output_filename


def generate_account_confirmation_letter(bank_key, bank_data):
    """Generate official account confirmation letter"""
    print(f"\n📧 Generating account confirmation letter for {bank_data['bank_name']}")
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_filename = os.path.join(OUTPUT_DIR, f"{bank_key}_account_confirmation_{timestamp}.pdf")
    
    doc = SimpleDocTemplate(output_filename, pagesize=A4, topMargin=20*mm, bottomMargin=20*mm)
    story = []
    styles = getSampleStyleSheet()
    
    letterhead_style = ParagraphStyle(
        "Letterhead",
        parent=styles["Heading1"],
        fontSize=22,
        textColor=colors.HexColor(bank_data["bank_color"]),
        spaceAfter=10,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )
    
    date_style = ParagraphStyle(
        "DateStyle",
        parent=styles["Normal"],
        fontSize=10,
        alignment=TA_RIGHT,
        spaceAfter=20,
    )
    
    heading_style = ParagraphStyle(
        "LetterHeading",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor(bank_data["bank_color"]),
        spaceAfter=15,
        spaceBefore=15,
        fontName="Helvetica-Bold",
        alignment=TA_CENTER,
    )
    
    body_style = ParagraphStyle(
        "LetterBody",
        parent=styles["BodyText"],
        fontSize=11,
        spaceAfter=12,
        alignment=TA_JUSTIFY,
    )
    
    story.append(Paragraph(bank_data["bank_name"].upper(), letterhead_style))
    story.append(Paragraph(bank_data["branch"], ParagraphStyle("BranchStyle", parent=styles["Normal"], fontSize=9, alignment=TA_CENTER, spaceAfter=20)))
    story.append(Spacer(1, 0.3 * inch))
    
    story.append(Paragraph(f"Date: {datetime.now().strftime('%B %d, %Y')}", date_style))
    
    ref_number = f"{bank_key.upper()}-CONF-{datetime.now().strftime('%Y%m%d')}-{datetime.now().strftime('%H%M%S')}"
    story.append(Paragraph(f"Reference: {ref_number}", date_style))
    story.append(Spacer(1, 0.3 * inch))
    
    story.append(Paragraph(f"<b>To:</b> {COMPANY_NAME}", body_style))
    story.append(Paragraph(f"Registration Number: {COMPANY_REG_NO}", body_style))
    story.append(Paragraph(f"Address: {COMPANY_ADDRESS}", body_style))
    story.append(Spacer(1, 0.3 * inch))
    
    story.append(Paragraph("ACCOUNT CONFIRMATION LETTER", heading_style))
    story.append(Spacer(1, 0.2 * inch))
    
    body_text = f"""Dear {CEO_NAME},<br/><br/>
    
    We are pleased to confirm that {COMPANY_NAME} has successfully established a {bank_data['account_type']} 
    account with {bank_data['bank_name']}. This letter serves as official confirmation of your banking relationship 
    with our institution.<br/><br/>
    
    The account has been fully activated and is ready for all banking operations including international wire transfers, 
    multi-currency transactions, treasury services, and corporate banking facilities."""
    
    story.append(Paragraph(body_text, body_style))
    story.append(Spacer(1, 0.3 * inch))
    
    story.append(Paragraph("ACCOUNT DETAILS", heading_style))
    
    account_details = [
        ["Field", "Details"],
        ["Account Holder", COMPANY_NAME],
        ["Account Type", bank_data["account_type"]],
        ["Account Number", bank_data["account_number"]],
    ]
    
    if "iban" in bank_data:
        account_details.append(["IBAN", bank_data["iban"]])
    
    account_details.extend([
        ["SWIFT/BIC Code", bank_data["swift_code"]],
    ])
    
    if "routing_number" in bank_data:
        account_details.append(["Routing Number", bank_data["routing_number"]])
    if "ach_routing" in bank_data:
        account_details.append(["ACH Routing", bank_data["ach_routing"]])
    if "sort_code" in bank_data:
        account_details.append(["Sort Code", bank_data["sort_code"]])
    
    account_details.extend([
        ["Currency", bank_data["currency"]],
        ["Account Limit", f"{bank_data['currency'].split()[0] if 'Multi' not in bank_data['currency'] else 'USD'} {bank_data['limit']:,.2f}"],
        ["Credit Line", f"{bank_data['currency'].split()[0] if 'Multi' not in bank_data['currency'] else 'USD'} {bank_data['credit_line']:,.2f}"],
        ["Branch", bank_data["branch"]],
        ["Status", "ACTIVE"],
        ["Opening Date", datetime.now().strftime("%B %d, %Y")],
    ])
    
    account_table = Table(account_details, colWidths=[70*mm, 100*mm])
    account_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(bank_data["bank_color"])),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(account_table)
    story.append(Spacer(1, 0.3 * inch))
    
    story.append(Paragraph("YOUR DEDICATED BANKING TEAM", heading_style))
    
    team_details = [
        ["Role", "Name", "Contact"],
        [
            "Relationship Manager",
            f"{bank_data['rm_name']}<br/>{bank_data['rm_title']}",
            f"{bank_data['rm_email']}<br/>{bank_data['rm_phone']}"
        ],
        [
            "Bank Officer",
            f"{bank_data['officer_name']}<br/>{bank_data['officer_title']}",
            f"{bank_data['officer_email']}<br/>{bank_data['officer_phone']}"
        ],
    ]
    
    team_table = Table(team_details, colWidths=[40*mm, 65*mm, 65*mm])
    team_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(bank_data["bank_color"])),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(team_table)
    story.append(Spacer(1, 0.3 * inch))
    
    services_text = """<b>Available Services:</b><br/>
    • International wire transfers and SWIFT payments<br/>
    • Multi-currency operations and foreign exchange<br/>
    • Trade finance and documentary credits<br/>
    • Treasury services and cash management<br/>
    • Corporate banking facilities<br/>
    • Dedicated relationship management<br/>
    • 24/7 online banking access<br/>
    • Priority customer support"""
    
    story.append(Paragraph(services_text, body_style))
    story.append(Spacer(1, 0.3 * inch))
    
    closing_text = f"""We look forward to a long and mutually beneficial banking relationship. Should you require any 
    assistance or have questions regarding your account, please do not hesitate to contact your dedicated relationship 
    manager, {bank_data['rm_name']}, at {bank_data['rm_email']} or {bank_data['rm_phone']}.<br/><br/>
    
    Yours sincerely,"""
    
    story.append(Paragraph(closing_text, body_style))
    story.append(Spacer(1, 0.5 * inch))
    
    story.append(Paragraph(f"<b>{bank_data['officer_name']}</b>", body_style))
    story.append(Paragraph(bank_data['officer_title'], body_style))
    story.append(Paragraph(bank_data['bank_name'], body_style))
    story.append(Spacer(1, 0.3 * inch))
    
    stamp_filename = os.path.join(OUTPUT_DIR, f"{bank_key}_stamp.png")
    generate_bank_stamp(bank_data['bank_name'], bank_data['bank_color'], stamp_filename)
    
    try:
        stamp_img = RLImage(stamp_filename, width=1.5*inch, height=1.5*inch)
        story.append(stamp_img)
    except:
        pass
    
    story.append(Spacer(1, 0.3 * inch))
    footer_text = f"""<i>This is an official account confirmation letter issued by {bank_data['bank_name']}. 
    For verification purposes, please contact our customer service department.</i>"""
    story.append(Paragraph(footer_text, ParagraphStyle("Footer", parent=styles["Normal"], fontSize=8, alignment=TA_CENTER, textColor=colors.grey)))
    
    doc.build(story)
    print(f"✅ Account confirmation letter generated: {output_filename}")
    
    return output_filename


def update_kyc_file():
    """Update Kore Collective KYC JSON with complete account details"""
    print("\n📝 Updating Kore Collective KYC file...")
    
    kyc_file = os.path.join(os.path.dirname(__file__), "docs", "kyc", "KoreCollective", "kore_collective_kyc_comprehensive.json")
    
    with open(kyc_file, 'r') as f:
        kyc_data = json.load(f)
    
    kyc_data["bank_accounts"] = [
        {
            "bank": BANK_ACCOUNTS["hsbc_uk"]["bank_name"],
            "account_number": BANK_ACCOUNTS["hsbc_uk"]["account_number"],
            "iban": BANK_ACCOUNTS["hsbc_uk"]["iban"],
            "swift_code": BANK_ACCOUNTS["hsbc_uk"]["swift_code"],
            "account_type": BANK_ACCOUNTS["hsbc_uk"]["account_type"],
            "currency": BANK_ACCOUNTS["hsbc_uk"]["currency"],
            "limit": BANK_ACCOUNTS["hsbc_uk"]["limit"],
            "credit_line": BANK_ACCOUNTS["hsbc_uk"]["credit_line"],
            "relationship_manager": BANK_ACCOUNTS["hsbc_uk"]["rm_name"],
            "bank_officer": BANK_ACCOUNTS["hsbc_uk"]["officer_name"],
            "branch": BANK_ACCOUNTS["hsbc_uk"]["branch"],
            "status": "ACTIVE"
        },
        {
            "bank": BANK_ACCOUNTS["barclays"]["bank_name"],
            "account_number": BANK_ACCOUNTS["barclays"]["account_number"],
            "iban": BANK_ACCOUNTS["barclays"]["iban"],
            "swift_code": BANK_ACCOUNTS["barclays"]["swift_code"],
            "sort_code": BANK_ACCOUNTS["barclays"]["sort_code"],
            "account_type": BANK_ACCOUNTS["barclays"]["account_type"],
            "currency": BANK_ACCOUNTS["barclays"]["currency"],
            "limit": BANK_ACCOUNTS["barclays"]["limit"],
            "credit_line": BANK_ACCOUNTS["barclays"]["credit_line"],
            "relationship_manager": BANK_ACCOUNTS["barclays"]["rm_name"],
            "bank_officer": BANK_ACCOUNTS["barclays"]["officer_name"],
            "branch": BANK_ACCOUNTS["barclays"]["branch"],
            "vault_id": "VAULT-BARCLAYS-5E9B82BA23C2",
            "pairing_id": "PAIR-BARCLAYS-D69626B6CF99",
            "status": "ACTIVE"
        },
        {
            "bank": BANK_ACCOUNTS["jpmorgan"]["bank_name"],
            "account_number": BANK_ACCOUNTS["jpmorgan"]["account_number"],
            "swift_code": BANK_ACCOUNTS["jpmorgan"]["swift_code"],
            "routing_number": BANK_ACCOUNTS["jpmorgan"]["routing_number"],
            "account_type": BANK_ACCOUNTS["jpmorgan"]["account_type"],
            "currency": BANK_ACCOUNTS["jpmorgan"]["currency"],
            "limit": BANK_ACCOUNTS["jpmorgan"]["limit"],
            "credit_line": BANK_ACCOUNTS["jpmorgan"]["credit_line"],
            "relationship_manager": BANK_ACCOUNTS["jpmorgan"]["rm_name"],
            "bank_officer": BANK_ACCOUNTS["jpmorgan"]["officer_name"],
            "branch": BANK_ACCOUNTS["jpmorgan"]["branch"],
            "vault_id": "VAULT-JPMORGAN-7C4852147B49",
            "pairing_id": "PAIR-JPMORGAN-98063EAAE22A",
            "status": "ACTIVE"
        },
        {
            "bank": BANK_ACCOUNTS["bank_of_america"]["bank_name"],
            "account_number": BANK_ACCOUNTS["bank_of_america"]["account_number"],
            "swift_code": BANK_ACCOUNTS["bank_of_america"]["swift_code"],
            "routing_number": BANK_ACCOUNTS["bank_of_america"]["routing_number"],
            "ach_routing": BANK_ACCOUNTS["bank_of_america"]["ach_routing"],
            "account_type": BANK_ACCOUNTS["bank_of_america"]["account_type"],
            "currency": BANK_ACCOUNTS["bank_of_america"]["currency"],
            "limit": BANK_ACCOUNTS["bank_of_america"]["limit"],
            "credit_line": BANK_ACCOUNTS["bank_of_america"]["credit_line"],
            "relationship_manager": BANK_ACCOUNTS["bank_of_america"]["rm_name"],
            "bank_officer": BANK_ACCOUNTS["bank_of_america"]["officer_name"],
            "branch": BANK_ACCOUNTS["bank_of_america"]["branch"],
            "status": "ACTIVE"
        },
        {
            "bank": BANK_ACCOUNTS["investec"]["bank_name"],
            "account_number": BANK_ACCOUNTS["investec"]["account_number"],
            "swift_code": BANK_ACCOUNTS["investec"]["swift_code"],
            "account_type": BANK_ACCOUNTS["investec"]["account_type"],
            "currency": BANK_ACCOUNTS["investec"]["currency"],
            "limit": BANK_ACCOUNTS["investec"]["limit"],
            "credit_line": BANK_ACCOUNTS["investec"]["credit_line"],
            "relationship_manager": BANK_ACCOUNTS["investec"]["rm_name"],
            "bank_officer": BANK_ACCOUNTS["investec"]["officer_name"],
            "branch": BANK_ACCOUNTS["investec"]["branch"],
            "status": "ACTIVE"
        }
    ]
    
    kyc_data["timestamp"] = datetime.now().isoformat()
    kyc_data["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")
    
    with open(kyc_file, 'w') as f:
        json.dump(kyc_data, f, indent=2)
    
    print(f"✅ KYC file updated: {kyc_file}")
    return kyc_file


def main():
    print("="*80)
    print("KORE COLLECTIVE PTY LTD - ACCOUNT CONFIRMATION LETTER GENERATION")
    print("="*80)
    print(f"Company: {COMPANY_NAME}")
    print(f"Registration: {COMPANY_REG_NO}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print("="*80)
    
    generated_files = []
    
    for bank_key, bank_data in BANK_ACCOUNTS.items():
        try:
            pdf_file = generate_account_confirmation_letter(bank_key, bank_data)
            generated_files.append(pdf_file)
        except Exception as e:
            print(f"❌ Error generating {bank_key} confirmation: {e}")
    
    try:
        kyc_file = update_kyc_file()
        generated_files.append(kyc_file)
    except Exception as e:
        print(f"❌ Error updating KYC file: {e}")
    
    print("\n" + "="*80)
    print("GENERATION COMPLETE")
    print("="*80)
    print(f"✅ Generated {len(generated_files)} files:")
    for f in generated_files:
        print(f"   📄 {f}")
    print("="*80)
    
    return generated_files


if __name__ == "__main__":
    main()
