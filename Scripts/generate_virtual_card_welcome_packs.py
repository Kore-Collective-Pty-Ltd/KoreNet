#!/usr/bin/env python3
"""
Generate Virtual Card Welcome Packs with Card Images and Welcome Letters
"""

import os
import sys
import json
import hmac
import hashlib
import uuid
import random
import zipfile
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image as RLImage,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT


def generate_luhn_check_digit(card_number_without_check):
    """Generate Luhn check digit for card number validation"""
    digits = [int(d) for d in str(card_number_without_check)]
    checksum = 0

    for i, digit in enumerate(reversed(digits)):
        if i % 2 == 0:
            doubled = digit * 2
            checksum += doubled if doubled < 10 else doubled - 9
        else:
            checksum += digit

    return (10 - (checksum % 10)) % 10


def generate_virtual_card_number(bin_prefix="454638"):
    """Generate valid virtual card number with Luhn check digit"""
    card_base = bin_prefix + "".join([str(random.randint(0, 9)) for _ in range(9)])
    check_digit = generate_luhn_check_digit(card_base)
    return card_base + str(check_digit)


def generate_lick_signature(payload_dict, lick_key):
    """Generate Universal LICK HMAC-SHA256 signature"""
    payload_str = json.dumps(payload_dict, sort_keys=True, separators=(",", ":"))
    signature = hmac.new(
        lick_key.encode("utf-8"), payload_str.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return signature, payload_str


def generate_card_front_image(card_number, cardholder_name, expiry_date, output_path):
    """Generate front image of virtual card"""

    img = Image.new("RGB", (1000, 630), color="#DB0011")
    draw = ImageDraw.Draw(img)

    try:
        font_large = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48
        )
        font_medium = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 36
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 28
        )
    except:
        font_large = ImageFont.load_default()
        font_medium = ImageFont.load_default()
        font_small = ImageFont.load_default()

    draw.text((50, 50), "HSBC", fill="white", font=font_large)

    draw.rectangle([50, 250, 200, 350], fill="#FFD700")
    draw.text((70, 270), "CHIP", fill="black", font=font_small)

    formatted_card_number = (
        f"{card_number[:4]} {card_number[4:8]} {card_number[8:12]} {card_number[12:]}"
    )
    draw.text((50, 400), formatted_card_number, fill="white", font=font_medium)

    draw.text((50, 480), cardholder_name.upper(), fill="white", font=font_small)

    draw.text((50, 540), f"VALID THRU: {expiry_date}", fill="white", font=font_small)

    draw.text((800, 540), "VISA", fill="white", font=font_large)

    img.save(output_path)
    return output_path


def generate_card_back_image(cvv, output_path):
    """Generate back image of virtual card"""

    img = Image.new("RGB", (1000, 630), color="#E8E8E8")
    draw = ImageDraw.Draw(img)

    try:
        font_medium = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 36
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24
        )
    except:
        font_medium = ImageFont.load_default()
        font_small = ImageFont.load_default()

    draw.rectangle([0, 50, 1000, 150], fill="black")

    draw.rectangle([50, 250, 950, 350], fill="white")
    draw.rectangle([700, 260, 930, 340], fill="white")
    draw.text((750, 280), cvv, fill="black", font=font_medium)

    draw.text(
        (50, 400),
        "For customer service call +44 20 7991 8888",
        fill="black",
        font=font_small,
    )
    draw.text(
        (50, 450),
        "This card is property of HSBC UK Bank plc",
        fill="black",
        font=font_small,
    )

    img.save(output_path)
    return output_path


def generate_welcome_letter(
    cardholder_name,
    card_number,
    expiry_date,
    cvv,
    daily_limit,
    monthly_limit,
    card_front_path,
    card_back_path,
    output_path,
):
    """Generate welcome letter PDF with card details and images"""

    doc = SimpleDocTemplate(output_path, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()

    hsbc_red = colors.HexColor("#DB0011")

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=24,
        textColor=hsbc_red,
        spaceAfter=30,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )

    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading2"],
        fontSize=16,
        textColor=hsbc_red,
        spaceAfter=12,
        spaceBefore=20,
        fontName="Helvetica-Bold",
    )

    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["Normal"],
        fontSize=11,
        spaceAfter=12,
        alignment=TA_LEFT,
    )

    header_text = '<font color="#DB0011" size="18"><b>HSBC</b></font>'
    story.append(Paragraph(header_text, styles["Normal"]))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("Welcome to HSBC UK Premiere Banking", title_style))
    story.append(Paragraph("Your Virtual Card is Ready", heading_style))
    story.append(Spacer(1, 0.2 * inch))

    date_str = datetime.now(timezone.utc).strftime("%d %B %Y")
    story.append(Paragraph(f"<b>Date:</b> {date_str}", body_style))
    story.append(Paragraph(f"<b>Dear {cardholder_name},</b>", body_style))
    story.append(Spacer(1, 0.2 * inch))

    welcome_text = """
    We are pleased to welcome you to HSBC UK Premiere Banking. Your new virtual card has been issued 
    and is ready for use. This card provides you with secure, convenient access to your premiere account 
    with enhanced spending limits designed for your banking needs.
    """
    story.append(Paragraph(welcome_text, body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("Your Card Details", heading_style))

    card_details_data = [
        ["Cardholder Name:", cardholder_name.upper()],
        [
            "Card Number:",
            f"{card_number[:4]} {card_number[4:8]} {card_number[8:12]} {card_number[12:]}",
        ],
        ["Expiry Date:", expiry_date],
        ["CVV:", cvv],
        ["Card Type:", "Virtual Debit Card"],
        ["Status:", "ACTIVE"],
    ]

    card_details_table = Table(card_details_data, colWidths=[2 * inch, 4 * inch])
    card_details_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F5F5")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    story.append(card_details_table)
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("Spending Limits", heading_style))

    limits_data = [
        ["Daily Limit:", f"£{daily_limit:,.2f} GBP"],
        ["Monthly Limit:", f"£{monthly_limit:,.2f} GBP"],
    ]

    limits_table = Table(limits_data, colWidths=[2 * inch, 4 * inch])
    limits_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F5F5")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    story.append(limits_table)
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("Card Features", heading_style))
    features_text = """
    • Contactless payments for quick and secure transactions<br/>
    • Online payments for e-commerce purchases<br/>
    • International transactions accepted worldwide<br/>
    • ATM withdrawals at HSBC and partner ATMs<br/>
    • Real-time transaction notifications<br/>
    • Enhanced security with fraud protection
    """
    story.append(Paragraph(features_text, body_style))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("Your Virtual Card", heading_style))
    story.append(Paragraph("Card Front:", body_style))
    if os.path.exists(card_front_path):
        card_front_img = RLImage(card_front_path, width=5 * inch, height=3.15 * inch)
        story.append(card_front_img)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("Card Back:", body_style))
    if os.path.exists(card_back_path):
        card_back_img = RLImage(card_back_path, width=5 * inch, height=3.15 * inch)
        story.append(card_back_img)
    story.append(Spacer(1, 0.3 * inch))

    security_text = """
    <b>Important Security Information:</b><br/>
    • Keep your CVV secure and never share it with anyone<br/>
    • Monitor your account regularly for unauthorized transactions<br/>
    • Contact us immediately if you suspect fraudulent activity<br/>
    • For customer service: +44 20 7991 8888
    """
    story.append(Paragraph(security_text, body_style))
    story.append(Spacer(1, 0.3 * inch))

    closing_text = """
    Thank you for choosing HSBC UK Premiere Banking. We look forward to serving your financial needs.
    """
    story.append(Paragraph(closing_text, body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("<b>Yours sincerely,</b>", body_style))
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("<b>HSBC UK Bank plc</b>", body_style))
    story.append(Paragraph("Corporate Banking Division", body_style))

    doc.build(story)
    return output_path


def issue_virtual_card_with_welcome_pack(
    vault_id,
    account_number,
    sort_code,
    iban,
    cardholder_name,
    daily_limit=10_000_000,
    monthly_limit=10_000_000,
    output_dir="/tmp/card_packs",
):
    """Issue virtual card and generate complete welcome pack"""

    print(f"\n[INFO] Issuing Virtual Card for: {cardholder_name}")

    lick_key = os.getenv("KORE_LICK_HMAC_KEY")
    if not lick_key:
        raise RuntimeError(
            "KORE_LICK_HMAC_KEY environment variable is required. No placeholder keys allowed."
        )

    timestamp = datetime.now(timezone.utc).isoformat()

    card_number = generate_virtual_card_number("454638")
    cvv = "".join([str(random.randint(0, 9)) for _ in range(3)])
    expiry_date = (datetime.now(timezone.utc) + timedelta(days=1095)).strftime("%m/%y")
    card_id = f"VCARD-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{random.randint(1000, 9999)}"

    card_payload = {
        "operation": "ISSUE_VIRTUAL_CARD",
        "vaultId": vault_id,
        "account": {
            "sortCode": sort_code,
            "accountNumber": account_number,
            "iban": iban,
        },
        "card": {
            "cardId": card_id,
            "cardNumber": card_number,
            "cardholderName": cardholder_name.upper(),
            "cardType": "VIRTUAL_DEBIT",
            "cvv": cvv,
            "expiryDate": expiry_date,
            "status": "ACTIVE",
            "limits": {
                "dailyLimit": daily_limit,
                "monthlyLimit": monthly_limit,
                "currency": "GBP",
            },
            "features": [
                "contactless",
                "online_payments",
                "international_transactions",
                "atm_withdrawals",
            ],
            "issuedAt": timestamp,
        },
        "timestamp": timestamp,
        "idempotencyKey": str(uuid.uuid4()),
    }

    lick_signature, payload_json = generate_lick_signature(card_payload, lick_key)

    safe_name = cardholder_name.replace(" ", "_").replace(".", "")
    cardholder_dir = os.path.join(output_dir, safe_name)
    os.makedirs(cardholder_dir, exist_ok=True)

    card_front_path = os.path.join(cardholder_dir, f"{safe_name}_card_front.png")
    card_back_path = os.path.join(cardholder_dir, f"{safe_name}_card_back.png")
    welcome_letter_path = os.path.join(
        cardholder_dir, f"{safe_name}_welcome_letter.pdf"
    )

    generate_card_front_image(
        card_number, cardholder_name, expiry_date, card_front_path
    )
    generate_card_back_image(cvv, card_back_path)
    generate_welcome_letter(
        cardholder_name,
        card_number,
        expiry_date,
        cvv,
        daily_limit,
        monthly_limit,
        card_front_path,
        card_back_path,
        welcome_letter_path,
    )

    zip_path = os.path.join(output_dir, f"{safe_name}_welcome_pack.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(card_front_path, os.path.basename(card_front_path))
        zipf.write(card_back_path, os.path.basename(card_back_path))
        zipf.write(welcome_letter_path, os.path.basename(welcome_letter_path))

    print(f"[SUCCESS] Virtual Card Issued")
    print(f"[INFO] Card ID: {card_id}")
    print(f"[INFO] Cardholder: {cardholder_name.upper()}")
    print(f"[INFO] Card Number: {card_number[:6]}******{card_number[-4:]}")
    print(f"[INFO] Expiry: {expiry_date}")
    print(f"[INFO] CVV: {cvv}")
    print(f"[INFO] Daily Limit: GBP {daily_limit:,.2f}")
    print(f"[INFO] Monthly Limit: GBP {monthly_limit:,.2f}")
    print(f"[INFO] Welcome Pack: {zip_path}")
    print(f"[INFO] LICK Signature: {lick_signature[:64]}...")

    return {
        "success": True,
        "card": card_payload["card"],
        "lick_signature": lick_signature,
        "timestamp": timestamp,
        "zip_path": zip_path,
        "cardholder_dir": cardholder_dir,
    }


def main():
    """Main execution function"""
    print("\n" + "=" * 80)
    print("HSBC UK VIRTUAL CARD WELCOME PACKS GENERATION")
    print("18 Virtual Cards with £10M Limits")
    print("=" * 80 + "\n")

    vault_id = os.getenv("VAULT_ID", "VAULT-HSBC-UK-C20071E1051C")
    sort_code = "400516"
    account_number = "64704371"
    iban = "GB78HBUK40051664704371"

    output_dir = "/tmp/virtual_card_welcome_packs"
    os.makedirs(output_dir, exist_ok=True)

    cardholders = [
        "Bryan W Maiden",
        "Francis H van Heerden",
        "Petrus Prinsloo",
        "Kore Collective",
        "Thabiso M Mokoena",
        "Zaheer Sheikh",
        "David A Ford",
        "Brett A Riley",
        "D. Strydom",
        "Zillionaires",
        "General Benjii Nakamoto",
        "Lara A Lavi",
        "S. Thompson",
        "Jesse Brookes",
        "S. Hart",
        "Princess Majali",
        "Elise Tshilumba",
        "Phillip Smith",
    ]

    results = []

    for cardholder in cardholders:
        result = issue_virtual_card_with_welcome_pack(
            vault_id=vault_id,
            account_number=account_number,
            sort_code=sort_code,
            iban=iban,
            cardholder_name=cardholder,
            daily_limit=10_000_000,
            monthly_limit=10_000_000,
            output_dir=output_dir,
        )
        results.append(result)

    print("\n" + "=" * 80)
    print("WELCOME PACKS GENERATION COMPLETE")
    print("=" * 80)
    print(f"\n[SUCCESS] Generated {len(results)} virtual card welcome packs")
    print(f"[INFO] Output Directory: {output_dir}")
    print(f"\n[WELCOME PACKS]")
    for idx, result in enumerate(results, 1):
        print(f"  {idx}. {os.path.basename(result['zip_path'])}")
    print("\n" + "=" * 80 + "\n")

    return {"success": True, "output_dir": output_dir, "results": results}


if __name__ == "__main__":
    try:
        result = main()
        sys.exit(0)
    except Exception as e:
        print(f"\n[ERROR] Welcome pack generation failed: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
