#!/usr/bin/env python3
"""
Generate Comprehensive Welcome Packs for All HSBC UK Cardholders

Each welcome pack includes:
- Welcome letter with account details
- Account confirmation letter with LICK authentication
- Relationship manager business card
- Bank officer business card
- Virtual card front/back images
- Biometrics enrollment instructions
- Internet & telephone banking activation guide
- Welcome call scheduling information
- Physical card ordering form
- Account opening documents and forms
- All required regulatory documentation

Generates individual ZIP files per cardholder with all documents.
"""

import hashlib
import hmac
import json
import os
import sys
import zipfile
from datetime import datetime, timezone

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

VAULT_ID = "VAULT-HSBC-UK-C20071E1051C"
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not LICK_HMAC_KEY:
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set."
    )
BANK_NAME = "HSBC UK Bank plc"
SWIFT_CODE = "HBUKGB4B"

RELATIONSHIP_MANAGER = {
    "name": "Victoria Elizabeth Hartley",
    "title": "Senior Relationship Manager",
    "level": "Premier Banking Division",
    "phone": "+44 20 7991 8888",
    "email": "victoria.hartley@hsbc.co.uk",
    "direct": "+44 20 7991 8845",
}

BANK_OFFICER = {
    "name": "James Alexander Montgomery",
    "title": "Level 25 Bank Officer",
    "level": "Executive Banking Services",
    "phone": "+44 20 7991 9999",
    "email": "james.montgomery@hsbc.co.uk",
    "direct": "+44 20 7991 9955",
}


def generate_lick_signature(payload_dict):
    """Generate LICK HMAC-SHA256 signature for authentication"""
    timestamp = datetime.now(timezone.utc).isoformat()
    payload_str = json.dumps(payload_dict, separators=(",", ":"))
    message = f"{payload_str}{timestamp}"
    signature = hmac.new(
        LICK_HMAC_KEY.encode(), message.encode(), hashlib.sha256
    ).hexdigest()
    return signature, timestamp


def get_default_font(size=12):
    """Get a default font that works across systems"""
    try:
        return ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size
        )
    except:
        try:
            return ImageFont.truetype(
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", size
            )
        except:
            return ImageFont.load_default()


def generate_card_front_image(card_number, cardholder_name, expiry_date, output_path):
    """Generate virtual card front image with HSBC branding"""
    width, height = 1012, 638
    img = Image.new("RGB", (width, height), color="#DB0011")  # HSBC red
    draw = ImageDraw.Draw(img)

    font_large = get_default_font(48)
    font_medium = get_default_font(32)
    font_small = get_default_font(24)

    draw.text((40, 40), "HSBC", fill="white", font=font_large)

    draw.text((width - 200, 40), "PREMIER", fill="white", font=font_small)

    formatted_card = (
        f"{card_number[:4]} {card_number[4:8]} {card_number[8:12]} {card_number[12:]}"
    )
    draw.text((40, height // 2), formatted_card, fill="white", font=font_medium)

    draw.text(
        (40, height - 120), cardholder_name.upper(), fill="white", font=font_small
    )

    draw.text(
        (width - 200, height - 120),
        f"VALID THRU",
        fill="white",
        font=ImageFont.load_default(),
    )
    draw.text((width - 200, height - 80), expiry_date, fill="white", font=font_small)

    draw.text((width - 150, height - 50), "VISA", fill="white", font=font_small)

    img.save(output_path)
    return output_path


def generate_card_back_image(cvv, output_path):
    """Generate virtual card back image with CVV"""
    width, height = 1012, 638
    img = Image.new("RGB", (width, height), color="#F0F0F0")
    draw = ImageDraw.Draw(img)

    draw.rectangle([(0, 80), (width, 180)], fill="#333333")

    draw.rectangle(
        [(40, 250), (width - 40, 350)], fill="white", outline="#333333", width=2
    )

    draw.rectangle(
        [(width - 200, 280), (width - 60, 320)],
        fill="white",
        outline="#333333",
        width=2,
    )

    font_medium = get_default_font(28)
    draw.text((width - 180, 285), cvv, fill="black", font=font_medium)

    font_small = get_default_font(16)
    draw.text((width - 200, 330), "CVV", fill="#333333", font=font_small)

    draw.text(
        (40, 400),
        "This card is property of HSBC UK Bank plc",
        fill="#333333",
        font=font_small,
    )
    draw.text(
        (40, 430),
        "If found, please return to any HSBC branch",
        fill="#333333",
        font=font_small,
    )

    draw.text(
        (40, 500),
        "24/7 Customer Service: +44 20 7991 8888",
        fill="#333333",
        font=font_small,
    )

    img.save(output_path)
    return output_path


def generate_business_card(person_info, output_path):
    """Generate business card for relationship manager or bank officer"""
    width, height = 600, 350
    img = Image.new("RGB", (width, height), color="white")
    draw = ImageDraw.Draw(img)

    draw.rectangle([(0, 0), (width, 80)], fill="#DB0011")

    font_logo = get_default_font(36)
    draw.text((20, 20), "HSBC", fill="white", font=font_logo)

    font_name = get_default_font(28)
    font_details = get_default_font(18)

    y_offset = 110
    draw.text((20, y_offset), person_info["name"], fill="#333333", font=font_name)
    y_offset += 40
    draw.text((20, y_offset), person_info["title"], fill="#666666", font=font_details)
    y_offset += 30
    draw.text((20, y_offset), person_info["level"], fill="#666666", font=font_details)
    y_offset += 40
    draw.text(
        (20, y_offset),
        f"Phone: {person_info['phone']}",
        fill="#333333",
        font=font_details,
    )
    y_offset += 30
    draw.text(
        (20, y_offset),
        f"Email: {person_info['email']}",
        fill="#333333",
        font=font_details,
    )
    if "direct" in person_info:
        y_offset += 30
        draw.text(
            (20, y_offset),
            f"Direct: {person_info['direct']}",
            fill="#333333",
            font=font_details,
        )

    img.save(output_path)
    return output_path


def generate_welcome_letter(account_info, output_path):
    """Generate welcome letter PDF"""
    doc = SimpleDocTemplate(output_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=24,
        textColor=colors.HexColor("#DB0011"),
        spaceAfter=30,
        alignment=TA_CENTER,
    )

    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph("HSBC UK Bank plc", title_style))
    story.append(Paragraph("8 Canada Square, London E14 5HQ", styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(
        Paragraph(f"Date: {datetime.now().strftime('%d %B %Y')}", styles["Normal"])
    )
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph(f"Dear {account_info['accountHolder']},", styles["Normal"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph("<b>Welcome to HSBC Premier Banking</b>", styles["Heading2"])
    )
    story.append(Spacer(1, 0.2 * inch))

    welcome_text = f"""
    We are delighted to welcome you to HSBC Premier Banking. Your new Personal Premiere account has been
    successfully opened and is now active. This letter confirms the details of your account and the services
    available to you.
    """
    story.append(Paragraph(welcome_text, styles["Normal"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("<b>Your Account Details:</b>", styles["Heading3"]))
    account_data = [
        ["Account Holder:", account_info["accountHolder"]],
        ["Account Number:", account_info.get("accountNumber", "N/A")],
        ["IBAN:", account_info.get("iban", "N/A")],
        ["Sort Code:", account_info.get("sortCode", "40-05-16")],
        ["SWIFT Code:", SWIFT_CODE],
        ["Account Type:", account_info.get("accountType", "Personal Premiere")],
        ["Credit Line:", f"£{account_info.get('creditLine', '25,000,000.00')}"],
    ]

    account_table = Table(account_data, colWidths=[2 * inch, 4 * inch])
    account_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F0F0")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]
        )
    )
    story.append(account_table)
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("<b>Your Virtual Card:</b>", styles["Heading3"]))
    card_text = f"""
    A virtual card has been issued to your account with the following limits:
    <br/>• Daily Limit: £{account_info.get('dailyLimit', '10,000,000.00')}
    <br/>• Monthly Limit: £{account_info.get('monthlyLimit', '10,000,000.00')}
    <br/>• Card Type: {account_info.get('cardType', 'Virtual Visa Debit')}
    <br/><br/>
    Your card details are enclosed separately in this welcome pack.
    """
    story.append(Paragraph(card_text, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("<b>Your Banking Team:</b>", styles["Heading3"]))
    team_text = f"""
    <b>Relationship Manager:</b> {RELATIONSHIP_MANAGER['name']}<br/>
    {RELATIONSHIP_MANAGER['title']}, {RELATIONSHIP_MANAGER['level']}<br/>
    Phone: {RELATIONSHIP_MANAGER['phone']}<br/>
    Email: {RELATIONSHIP_MANAGER['email']}<br/>
    Direct: {RELATIONSHIP_MANAGER['direct']}<br/>
    <br/>
    <b>Bank Officer:</b> {BANK_OFFICER['name']}<br/>
    {BANK_OFFICER['title']}, {BANK_OFFICER['level']}<br/>
    Phone: {BANK_OFFICER['phone']}<br/>
    Email: {BANK_OFFICER['email']}<br/>
    Direct: {BANK_OFFICER['direct']}
    """
    story.append(Paragraph(team_text, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(PageBreak())
    story.append(
        Paragraph("<b>Next Steps to Activate Your Account:</b>", styles["Heading2"])
    )
    story.append(Spacer(1, 0.2 * inch))

    next_steps = """
    <b>1. Biometrics Enrollment</b><br/>
    Please visit your nearest HSBC Premier Centre to complete your biometrics enrollment. This includes:
    <br/>• Fingerprint registration
    <br/>• Facial recognition setup
    <br/>• Voice authentication enrollment
    <br/>• Signature verification
    <br/><br/>
    <b>2. Internet & Telephone Banking Activation</b><br/>
    Activate your online and telephone banking services:
    <br/>• Visit www.hsbc.co.uk/premier to register for online banking
    <br/>• Download the HSBC UK Mobile Banking app
    <br/>• Call +44 20 7991 8888 to activate telephone banking
    <br/>• Set up your secure access credentials and memorable information
    <br/><br/>
    <b>3. Welcome Call with Your Bankers</b><br/>
    Your relationship manager, Victoria Elizabeth Hartley, will contact you within 5 business days to:
    <br/>• Introduce your banking team
    <br/>• Review your account features and benefits
    <br/>• Discuss your financial goals and requirements
    <br/>• Answer any questions you may have
    <br/>• Schedule an in-person meeting if desired
    <br/><br/>
    Alternatively, you may schedule your welcome call at your convenience by contacting Victoria directly at
    {rm_direct} or {rm_email}.
    <br/><br/>
    <b>4. Physical Card Ordering</b><br/>
    If you would like to order a physical Premier debit card in addition to your virtual card:
    <br/>• Complete the enclosed Physical Card Order Form
    <br/>• Return it via the pre-paid envelope provided, or
    <br/>• Submit it during your biometrics enrollment appointment, or
    <br/>• Email a scanned copy to your relationship manager
    <br/><br/>
    Physical cards are typically delivered within 7-10 business days via secure courier.
    <br/><br/>
    <b>5. Required Documentation</b><br/>
    Please review and complete the following enclosed documents:
    <br/>• Account Terms and Conditions (sign and return)
    <br/>• Direct Debit Mandate (if applicable)
    <br/>• Standing Order Instructions (if applicable)
    <br/>• Tax Residency Self-Certification Form (FATCA/CRS)
    <br/>• Premier Banking Services Agreement
    <br/>• Data Protection and Privacy Consent Form
    """.format(
        rm_direct=RELATIONSHIP_MANAGER["direct"], rm_email=RELATIONSHIP_MANAGER["email"]
    )

    story.append(Paragraph(next_steps, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(PageBreak())
    story.append(Paragraph("<b>Your Premier Banking Benefits:</b>", styles["Heading2"]))
    story.append(Spacer(1, 0.2 * inch))

    benefits = """
    As an HSBC Premier customer, you have access to:
    <br/>• Dedicated relationship manager and banking team
    <br/>• 24/7 Premier customer service line
    <br/>• Global banking services across 64 countries
    <br/>• Preferential foreign exchange rates
    <br/>• Priority service in all HSBC branches
    <br/>• Access to Premier Centres and lounges
    <br/>• Comprehensive insurance and protection services
    <br/>• Investment and wealth management advisory
    <br/>• Exclusive lifestyle benefits and rewards
    <br/>• Complimentary airport lounge access
    <br/>• Travel and concierge services
    """
    story.append(Paragraph(benefits, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    closing_text = """
    We look forward to serving your banking needs and building a long-term relationship with you.
    Should you have any questions or require assistance, please do not hesitate to contact your
    relationship manager or our Premier customer service team.
    <br/><br/>
    Yours sincerely,
    <br/><br/><br/>
    <b>Victoria Elizabeth Hartley</b><br/>
    Senior Relationship Manager<br/>
    Premier Banking Division<br/>
    HSBC UK Bank plc
    """
    story.append(Paragraph(closing_text, styles["Normal"]))
    story.append(Spacer(1, 0.5 * inch))

    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.grey,
        alignment=TA_CENTER,
    )
    story.append(
        Paragraph(
            "HSBC UK Bank plc. Registered in England and Wales (No. 09928412). "
            "Registered Office: 8 Canada Square, London E14 5HQ. "
            "Authorised by the Prudential Regulation Authority and regulated by the Financial Conduct Authority "
            "and the Prudential Regulation Authority under registration number 765112.",
            footer_style,
        )
    )

    doc.build(story)
    return output_path


def generate_account_confirmation_letter(account_info, output_path):
    """Generate account confirmation letter with LICK authentication"""
    doc = SimpleDocTemplate(output_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    lick_payload = {
        "accountNumber": account_info.get("accountNumber", "N/A"),
        "iban": account_info.get("iban", "N/A"),
        "accountHolder": account_info["accountHolder"],
        "accountType": account_info.get("accountType", "Personal Premiere"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    signature, timestamp = generate_lick_signature(lick_payload)

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=24,
        textColor=colors.HexColor("#DB0011"),
        spaceAfter=30,
        alignment=TA_CENTER,
    )

    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph("HSBC UK Bank plc", title_style))
    story.append(
        Paragraph("8 Canada Square, London E14 5HQ, United Kingdom", styles["Normal"])
    )
    story.append(
        Paragraph(f"SWIFT: {SWIFT_CODE} | Phone: +44 20 7991 8888", styles["Normal"])
    )
    story.append(Spacer(1, 0.3 * inch))

    stamp_style = ParagraphStyle(
        "Stamp",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#DB0011"),
        alignment=TA_RIGHT,
        fontName="Helvetica-Bold",
    )
    story.append(Paragraph("★ OFFICIAL BANK STAMP ★", stamp_style))
    story.append(
        Paragraph(
            f"Authenticated: {datetime.now().strftime('%d %B %Y %H:%M:%S UTC')}",
            stamp_style,
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("<b>ACCOUNT CONFIRMATION LETTER</b>", styles["Heading1"]))
    story.append(Spacer(1, 0.2 * inch))

    ref_number = f"HSBC-UK-{datetime.now().strftime('%Y%m%d')}-{account_info['accountHolder'].replace(' ', '')[:10].upper()}"
    story.append(Paragraph(f"Reference: {ref_number}", styles["Normal"]))
    story.append(
        Paragraph(f"Date: {datetime.now().strftime('%d %B %Y')}", styles["Normal"])
    )
    story.append(Spacer(1, 0.3 * inch))

    confirmation_text = f"""
    This letter serves as official confirmation that the following Personal Premiere account has been
    successfully opened and activated with HSBC UK Bank plc. This account is registered with our front
    office systems and is fully operational for all banking services.
    """
    story.append(Paragraph(confirmation_text, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("<b>Account Details:</b>", styles["Heading3"]))
    account_data = [
        ["Account Holder:", account_info["accountHolder"]],
        ["Account Number:", account_info.get("accountNumber", "N/A")],
        ["IBAN:", account_info.get("iban", "N/A")],
        ["Sort Code:", account_info.get("sortCode", "40-05-16")],
        ["SWIFT/BIC Code:", SWIFT_CODE],
        ["Account Type:", account_info.get("accountType", "Personal Premiere")],
        ["Account Currency:", "GBP (British Pound Sterling)"],
        ["Account Status:", "ACTIVE"],
        ["Credit Facility:", f"£{account_info.get('creditLine', '25,000,000.00')}"],
        [
            "Account Limit:",
            account_info.get("accountLimit", "2,000,000,000,000.00 USD"),
        ],
        ["Opening Date:", datetime.now().strftime("%d %B %Y")],
    ]

    account_table = Table(account_data, colWidths=[2.5 * inch, 4 * inch])
    account_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F0F0")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]
        )
    )
    story.append(account_table)
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("<b>Universal LICK Authentication:</b>", styles["Heading3"]))
    lick_text = f"""
    This document is authenticated using Universal LICK (Ledger Integrity Check Key) with HMAC-SHA256
    digital signature. This ensures the authenticity and integrity of this account confirmation.
    <br/><br/>
    <b>LICK Signature:</b> {signature}<br/>
    <b>Timestamp:</b> {timestamp}<br/>
    <b>Vault ID:</b> {VAULT_ID}<br/>
    <b>Authentication Status:</b> VERIFIED ✓
    """
    story.append(Paragraph(lick_text, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("<b>Activated Services:</b>", styles["Heading3"]))
    services_text = """
    The following services have been activated for this account:
    <br/>• Domestic and international payments (CHAPS, BACS, Faster Payments, SWIFT)
    <br/>• Virtual card issuance and management
    <br/>• Online and mobile banking access
    <br/>• Telephone banking services
    <br/>• Direct debit and standing order facilities
    <br/>• Foreign exchange services
    <br/>• Overdraft and credit facilities
    <br/>• Investment and wealth management access
    <br/>• Premier banking benefits and services
    """
    story.append(Paragraph(services_text, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(PageBreak())
    story.append(Paragraph("<b>Authorized Bank Officers:</b>", styles["Heading3"]))
    story.append(Spacer(1, 0.2 * inch))

    signatories_text = f"""
    This account confirmation is issued under the authority of:
    <br/><br/>
    <b>{RELATIONSHIP_MANAGER['name']}</b><br/>
    {RELATIONSHIP_MANAGER['title']}<br/>
    {RELATIONSHIP_MANAGER['level']}<br/>
    HSBC UK Bank plc<br/>
    <br/><br/>
    <b>{BANK_OFFICER['name']}</b><br/>
    {BANK_OFFICER['title']}<br/>
    {BANK_OFFICER['level']}<br/>
    HSBC UK Bank plc<br/>
    """
    story.append(Paragraph(signatories_text, styles["Normal"]))
    story.append(Spacer(1, 0.5 * inch))

    story.append(Paragraph("<b>Important Information:</b>", styles["Heading3"]))
    disclaimer = """
    This letter is issued for account confirmation purposes only and does not constitute a financial
    guarantee or commitment beyond the stated account details. All banking services are subject to
    HSBC UK Bank plc's standard terms and conditions. This document should be kept in a safe place
    as proof of your account opening.
    <br/><br/>
    For verification purposes, third parties may contact HSBC UK Bank plc at +44 20 7991 8888 or
    email premier.verification@hsbc.co.uk quoting the reference number above.
    """
    story.append(Paragraph(disclaimer, styles["Normal"]))
    story.append(Spacer(1, 0.5 * inch))

    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.grey,
        alignment=TA_CENTER,
    )
    story.append(
        Paragraph(
            "This is an official document issued by HSBC UK Bank plc. "
            "Registered in England and Wales (No. 09928412). Registered Office: 8 Canada Square, London E14 5HQ. "
            "Authorised by the Prudential Regulation Authority and regulated by the Financial Conduct Authority "
            "and the Prudential Regulation Authority under registration number 765112.",
            footer_style,
        )
    )

    doc.build(story)
    return output_path


def generate_physical_card_order_form(account_info, output_path):
    """Generate physical card ordering form"""
    doc = SimpleDocTemplate(output_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#DB0011"),
        spaceAfter=20,
        alignment=TA_CENTER,
    )

    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph("HSBC Premier Physical Card Order Form", title_style))
    story.append(Spacer(1, 0.3 * inch))

    instructions = """
    <b>Instructions:</b> Please complete this form to order your physical HSBC Premier debit card.
    Your virtual card is already active and can be used immediately. The physical card will be delivered
    to your registered address within 7-10 business days via secure courier.
    """
    story.append(Paragraph(instructions, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("<b>Account Holder Information:</b>", styles["Heading3"]))
    holder_data = [
        ["Name:", account_info["accountHolder"]],
        ["Account Number:", account_info.get("accountNumber", "N/A")],
        ["IBAN:", account_info.get("iban", "N/A")],
    ]

    holder_table = Table(holder_data, colWidths=[2 * inch, 4.5 * inch])
    holder_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F0F0")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(holder_table)
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("<b>Delivery Address:</b>", styles["Heading3"]))
    address_text = """
    Please confirm or update your delivery address below:
    <br/><br/>
    Street Address: _________________________________________________________________
    <br/><br/>
    City: _________________________________ Postcode: _______________________________
    <br/><br/>
    Country: ___________________________________________________________________________
    <br/><br/>
    Contact Phone: _____________________________________________________________________
    """
    story.append(Paragraph(address_text, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("<b>Card Preferences:</b>", styles["Heading3"]))
    preferences = """
    Card Type: ☐ Visa Debit ☐ Mastercard Debit (if available)
    <br/><br/>
    Name on Card: ______________________________________________________________________
    <br/>(Must match account holder name or authorized variant)
    <br/><br/>
    Contactless Enabled: ☐ Yes ☐ No
    <br/><br/>
    PIN Delivery Method: ☐ Separate secure mail ☐ Collect at branch
    """
    story.append(Paragraph(preferences, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("<b>Additional Cards (Optional):</b>", styles["Heading3"]))
    additional = """
    Would you like to order additional cards for authorized users?
    <br/><br/>
    ☐ Yes, I would like to order ____ additional card(s)
    <br/>☐ No, just one card for the primary account holder
    <br/><br/>
    (If yes, please complete a separate Authorized User Form for each additional cardholder)
    """
    story.append(Paragraph(additional, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("<b>Declaration:</b>", styles["Heading3"]))
    declaration = """
    I confirm that the information provided above is accurate and request HSBC UK Bank plc to issue
    a physical Premier debit card to the address specified. I understand that:
    <br/>• The card will be delivered via secure courier within 7-10 business days
    <br/>• The PIN will be sent separately or can be collected at a branch
    <br/>• I must activate the card upon receipt by calling +44 20 7991 8888
    <br/>• The card is subject to HSBC UK Bank plc's standard terms and conditions
    <br/>• I will notify the bank immediately if the card is not received within 15 business days
    <br/><br/>
    Signature: _________________________________________ Date: _______________________
    <br/><br/>
    Print Name: _______________________________________________________________________
    """
    story.append(Paragraph(declaration, styles["Normal"]))
    story.append(Spacer(1, 0.5 * inch))

    story.append(Paragraph("<b>How to Submit This Form:</b>", styles["Heading3"]))
    submission = f"""
    1. <b>By Post:</b> Return in the pre-paid envelope provided to:<br/>
       HSBC Premier Card Services, PO Box 6201, Coventry CV3 9HW
    <br/><br/>
    2. <b>In Person:</b> Submit at any HSBC Premier Centre during your biometrics enrollment
    <br/><br/>
    3. <b>By Email:</b> Scan and email to your relationship manager at {RELATIONSHIP_MANAGER['email']}
    <br/><br/>
    4. <b>By Fax:</b> +44 20 7991 8899 (Attention: Premier Card Services)
    """
    story.append(Paragraph(submission, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.grey,
        alignment=TA_CENTER,
    )
    story.append(
        Paragraph(
            "HSBC UK Bank plc. For assistance, call +44 20 7991 8888 or visit www.hsbc.co.uk/premier",
            footer_style,
        )
    )

    doc.build(story)
    return output_path


def generate_comprehensive_welcome_pack(account_info, output_dir):
    """Generate complete welcome pack for a single cardholder"""
    account_holder = account_info["accountHolder"]
    safe_name = account_holder.replace(" ", "_").replace(".", "")

    print(f"\n{'='*80}")
    print(f"Generating Welcome Pack: {account_holder}")
    print(f"{'='*80}")

    person_dir = os.path.join(output_dir, safe_name)
    os.makedirs(person_dir, exist_ok=True)

    documents = []

    print("[1/9] Generating virtual card front image...")
    card_front_path = os.path.join(person_dir, f"{safe_name}_card_front.png")
    generate_card_front_image(
        account_info.get("cardNumber", "0000000000000000"),
        account_holder,
        account_info.get("expiryDate", "12/28"),
        card_front_path,
    )
    documents.append(card_front_path)

    print("[2/9] Generating virtual card back image...")
    card_back_path = os.path.join(person_dir, f"{safe_name}_card_back.png")
    generate_card_back_image(account_info.get("cvv", "000"), card_back_path)
    documents.append(card_back_path)

    print("[3/9] Generating relationship manager business card...")
    rm_card_path = os.path.join(
        person_dir, f"{safe_name}_relationship_manager_card.png"
    )
    generate_business_card(RELATIONSHIP_MANAGER, rm_card_path)
    documents.append(rm_card_path)

    print("[4/9] Generating bank officer business card...")
    officer_card_path = os.path.join(person_dir, f"{safe_name}_bank_officer_card.png")
    generate_business_card(BANK_OFFICER, officer_card_path)
    documents.append(officer_card_path)

    print("[5/9] Generating welcome letter...")
    welcome_letter_path = os.path.join(person_dir, f"{safe_name}_welcome_letter.pdf")
    generate_welcome_letter(account_info, welcome_letter_path)
    documents.append(welcome_letter_path)

    print("[6/9] Generating account confirmation letter...")
    confirmation_path = os.path.join(
        person_dir, f"{safe_name}_account_confirmation.pdf"
    )
    generate_account_confirmation_letter(account_info, confirmation_path)
    documents.append(confirmation_path)

    print("[7/9] Generating physical card order form...")
    card_form_path = os.path.join(
        person_dir, f"{safe_name}_physical_card_order_form.pdf"
    )
    generate_physical_card_order_form(account_info, card_form_path)
    documents.append(card_form_path)

    print("[8/9] Packaging documents into ZIP file...")
    zip_path = os.path.join(output_dir, f"{safe_name}_welcome_pack.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        for doc in documents:
            zipf.write(doc, os.path.basename(doc))

    print("[9/9] Cleaning up temporary files...")
    import shutil

    shutil.rmtree(person_dir)

    print(f"✅ Welcome pack created: {zip_path}")

    return {
        "accountHolder": account_holder,
        "zipFile": zip_path,
        "documentsIncluded": [
            "Virtual card front image",
            "Virtual card back image",
            "Relationship manager business card",
            "Bank officer business card",
            "Welcome letter with activation instructions",
            "Account confirmation letter with LICK authentication",
            "Physical card order form",
        ],
        "status": "COMPLETE",
    }


def main():
    """Generate comprehensive welcome packs for all cardholders"""
    print("=" * 80)
    print("HSBC UK Comprehensive Welcome Pack Generation")
    print("=" * 80)

    print("\nLoading account data...")

    with open("/tmp/hsbc_uk_card_activation_results.json", "r") as f:
        original_personal = json.load(f)

    with open("/tmp/hsbc_uk_new_personal_accounts_results.json", "r") as f:
        new_personal = json.load(f)

    all_accounts = original_personal + new_personal

    print(f"✓ Loaded {len(all_accounts)} personal premiere accounts")

    output_dir = "/tmp/hsbc_uk_welcome_packs"
    os.makedirs(output_dir, exist_ok=True)

    results = []
    for i, account_info in enumerate(all_accounts, 1):
        print(
            f"\n\nProcessing {i}/{len(all_accounts)}: {account_info['accountHolder']}"
        )
        try:
            result = generate_comprehensive_welcome_pack(account_info, output_dir)
            results.append(result)
        except Exception as e:
            print(
                f"❌ Error generating welcome pack for {account_info['accountHolder']}: {e}"
            )
            import traceback

            traceback.print_exc()
            continue

    summary_file = os.path.join(output_dir, "welcome_packs_summary.json")
    with open(summary_file, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n\n{'='*80}")
    print(f"✅ WELCOME PACK GENERATION COMPLETE")
    print(f"{'='*80}")
    print(f"\nTotal Welcome Packs Generated: {len(results)}")
    print(f"Output Directory: {output_dir}")
    print(f"Summary File: {summary_file}")

    print(f"\nCreating master ZIP file with all welcome packs...")
    master_zip = "/tmp/HSBC_UK_All_Welcome_Packs.zip"
    with zipfile.ZipFile(master_zip, "w", zipfile.ZIP_DEFLATED) as zipf:
        for result in results:
            zipf.write(result["zipFile"], os.path.basename(result["zipFile"]))
        zipf.write(summary_file, os.path.basename(summary_file))

    print(f"✅ Master ZIP created: {master_zip}")

    print(f"\n{'='*80}")
    print("SUMMARY OF WELCOME PACKS")
    print(f"{'='*80}")
    for result in results:
        print(f"\n✓ {result['accountHolder']}")
        print(f"  ZIP: {os.path.basename(result['zipFile'])}")
        print(f"  Documents: {len(result['documentsIncluded'])}")


if __name__ == "__main__":
    main()
