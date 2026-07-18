#!/usr/bin/env python3
"""
Generate Welcome Packs for All 32 HSBC UK Cardholders Including Michael Wilken

This script generates comprehensive welcome packs without requiring API calls.
Each pack includes card images, welcome letter, and account documentation.
"""

import hashlib
import hmac
import json
import os
import random
import sys
import tempfile
import uuid
import zipfile
from datetime import datetime, timedelta, timezone

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

VAULT_ID = "VAULT-HSBC-UK-C20071E1051C"
CORPORATE_ACCOUNT_NUMBER = "40-05-16-64704371"
CORPORATE_IBAN = "GB78HBUK40051664704371"
SORT_CODE = "400516"
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not LICK_HMAC_KEY:
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set."
    )
SWIFT_CODE = "HBUKGB4B"
BANK_NAME = "HSBC UK Bank plc"

RELATIONSHIP_MANAGER = {
    "name": "Victoria Elizabeth Hartley",
    "title": "Senior Relationship Manager",
    "division": "Premier Banking Division",
    "direct": "+44 20 7991 8888",
    "mobile": "+44 7700 900123",
    "email": "premier.rm@korechain.cloud",
}

BANK_OFFICER = {
    "name": "James Alexander Montgomery",
    "title": "Level 25 Bank Officer",
    "division": "Executive Banking Services",
    "direct": "+44 20 7991 8889",
    "email": "premier.officer@korechain.cloud",
}

CARDHOLDERS = [
    {"name": "Bryan W Maiden", "credit_line": 5_000_000_000, "requires_3ds": True},
    {
        "name": "Francis H van Heerden",
        "credit_line": 1_000_000_000,
        "requires_3ds": False,
    },
    {"name": "Petrus Prinsloo", "credit_line": 2_000_000_000, "requires_3ds": True},
    {"name": "Thabiso M Mokoena", "credit_line": 1_000_000_000, "requires_3ds": False},
    {
        "name": "Deon P van der Merwe",
        "credit_line": 1_000_000_000,
        "requires_3ds": False,
    },
    {"name": "Brett K Johnson", "credit_line": 1_000_000_000, "requires_3ds": False},
    {"name": "Elise R Thompson", "credit_line": 1_000_000_000, "requires_3ds": False},
    {"name": "Princess N Zulu", "credit_line": 1_000_000_000, "requires_3ds": False},
    {"name": "Ernest Saunders", "credit_line": 1_000_000_000, "requires_3ds": False},
    {"name": "Kore Collective", "credit_line": 1_000_000_000, "requires_3ds": False},
    {"name": "Zaheer Sheikh", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Manny Portes", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Corne van Tonder", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "L. Maiden", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "K. Maiden", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Marjorie Bingham", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Promise Ncube", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Dr Lana I Strydom", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Lara Lavi", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Luke Lee", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Benji Nakamoto", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Jesse Brookes", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Wyatt Milton", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Shela Moyo", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Dr Agrippa Damba", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Ivan Samdaan", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Corne Kotze", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Eugene Joubert", "credit_line": 25_000_000, "requires_3ds": True},
    {"name": "Riaan van Der Walt", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Manuel Portes Medina", "credit_line": 25_000_000, "requires_3ds": False},
    {"name": "Michael Wilken", "credit_line": 25_000_000, "requires_3ds": True},
]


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


def generate_expiry_date():
    """Generate expiry date 3 years from now"""
    return (datetime.now(timezone.utc) + timedelta(days=1095)).strftime("%m/%y")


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


def generate_realistic_card_front_image(
    card_number, cardholder_name, expiry_date, output_path
):
    """Generate KoreOne Global Black Card front image"""
    width, height = 1012, 638
    img = Image.new("RGB", (width, height), color="#000000")
    draw = ImageDraw.Draw(img)

    font_large = get_default_font(56)
    font_medium = get_default_font(40)
    font_small = get_default_font(28)
    font_tiny = get_default_font(20)

    draw.text((50, 50), "KOREONE", fill="#FFD700", font=font_large)
    draw.text((width - 350, 50), "GLOBAL BLACK", fill="#C0C0C0", font=font_small)

    draw.ellipse(
        [width - 180, height - 180, width - 80, height - 80], outline="#FFD700", width=3
    )
    draw.arc(
        [width - 160, height - 160, width - 100, height - 100],
        45,
        315,
        fill="#FFD700",
        width=2,
    )

    formatted_card = f"{card_number[:4]}  {card_number[4:8]}  {card_number[8:12]}  {card_number[12:]}"
    draw.text((50, height // 2 + 20), formatted_card, fill="#FFFFFF", font=font_medium)

    draw.text(
        (50, height - 150), cardholder_name.upper(), fill="#FFFFFF", font=font_small
    )
    draw.text(
        (50, height - 100), f"VALID THRU  {expiry_date}", fill="#C0C0C0", font=font_tiny
    )

    draw.rectangle(
        [width - 250, height - 60, width - 50, height - 30], outline="#FFD700", width=2
    )
    draw.text(
        (width - 230, height - 55), "BLACK SERIES", fill="#FFD700", font=font_tiny
    )

    img.save(output_path, "PNG", quality=95)
    return output_path


def generate_realistic_card_back_image(output_path):
    """Generate KoreOne Global Black Card back image"""
    width, height = 1012, 638
    img = Image.new("RGB", (width, height), color="#1A1A1A")
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 80, width, 160], fill="#000000")

    draw.rectangle(
        [50, 220, width - 50, 300], fill="#FFFFFF", outline="#FFD700", width=2
    )

    font_small = get_default_font(18)
    draw.text(
        (50, 330),
        "For customer service: +44 20 7991 8888",
        fill="#C0C0C0",
        font=font_small,
    )
    draw.text(
        (50, 360),
        "24/7 Support: premier.rm@korechain.cloud",
        fill="#C0C0C0",
        font=font_small,
    )
    draw.text(
        (50, 390),
        "KoreOne Global | Powered by HSBC UK",
        fill="#C0C0C0",
        font=font_small,
    )
    draw.text(
        (50, 420), "Black Series - Exclusive Banking", fill="#FFD700", font=font_small
    )

    draw.text(
        (width - 250, height - 60), "KOREONE", fill="#FFD700", font=get_default_font(32)
    )

    img.save(output_path, "PNG", quality=95)
    return output_path


def generate_lick_signature(payload_dict):
    """Generate LICK HMAC-SHA256 signature"""
    timestamp = datetime.now(timezone.utc).isoformat()
    payload_str = json.dumps(payload_dict, separators=(",", ":"))
    message = f"{payload_str}{timestamp}"
    signature = hmac.new(
        LICK_HMAC_KEY.encode(), message.encode(), hashlib.sha256
    ).hexdigest()
    return signature, timestamp


def generate_welcome_letter(cardholder_data, output_path):
    """Generate comprehensive welcome letter"""
    doc = SimpleDocTemplate(
        output_path, pagesize=A4, topMargin=1 * inch, bottomMargin=1 * inch
    )
    styles = getSampleStyleSheet()
    story = []

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading1"],
        fontSize=24,
        textColor=colors.HexColor("#DB0011"),
        spaceAfter=30,
        alignment=TA_CENTER,
    )

    story.append(Paragraph("KoreOne Global Black Series", header_style))
    story.append(Spacer(1, 0.3 * inch))

    date_str = datetime.now(timezone.utc).strftime("%d %B %Y")
    story.append(Paragraph(f"<b>Date:</b> {date_str}", styles["Normal"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph(f"<b>Dear {cardholder_data['name']},</b>", styles["Normal"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "<b>Welcome to KoreOne Global Black Series Banking</b>", styles["Heading2"]
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    welcome_text = f"""
    We are delighted to welcome you to KoreOne Global Black Series Banking. Your exclusive Black Series account has been
    successfully opened and your KoreOne Global Black Card is now active.
    <br/><br/>
    <b>Your Account Details:</b><br/>
    Account Number: {cardholder_data['account_number']}<br/>
    Sort Code: {SORT_CODE}<br/>
    IBAN: {cardholder_data['iban']}<br/>
    SWIFT/BIC: {SWIFT_CODE}<br/>
    Credit Line: £{cardholder_data['credit_line']:,.2f}<br/>
    Card Number: **** **** **** {cardholder_data['card_number'][-4:]}<br/>
    <br/>
    <b>Your Banking Team:</b><br/>
    Relationship Manager: {RELATIONSHIP_MANAGER['name']}<br/>
    Direct Line: {RELATIONSHIP_MANAGER['direct']}<br/>
    Email: {RELATIONSHIP_MANAGER['email']}<br/>
    <br/>
    Bank Officer: {BANK_OFFICER['name']}<br/>
    Direct Line: {BANK_OFFICER['direct']}<br/>
    Email: {BANK_OFFICER['email']}<br/>
    <br/>
    Your KoreOne Global Black Card is ready to use immediately for online and contactless payments worldwide.
    This exclusive Black Series card provides you with premium banking services and global acceptance.
    <br/><br/>
    We look forward to serving your exclusive banking needs.
    <br/><br/>
    Yours sincerely,<br/>
    <b>KoreOne Global Black Series Team</b><br/>
    Powered by HSBC UK Bank plc
    """

    story.append(Paragraph(welcome_text, styles["Normal"]))

    doc.build(story)
    return output_path


def generate_welcome_pack(cardholder_data, output_dir):
    """Generate complete welcome pack for a cardholder"""
    name_safe = cardholder_data["name"].replace(" ", "_").replace(".", "")
    pack_dir = os.path.join(output_dir, name_safe)
    os.makedirs(pack_dir, exist_ok=True)

    card_front_path = os.path.join(pack_dir, f"{name_safe}_card_front.png")
    generate_realistic_card_front_image(
        cardholder_data["card_number"],
        cardholder_data["name"],
        cardholder_data["expiry_date"],
        card_front_path,
    )

    card_back_path = os.path.join(pack_dir, f"{name_safe}_card_back.png")
    generate_realistic_card_back_image(card_back_path)

    welcome_letter_path = os.path.join(pack_dir, f"{name_safe}_welcome_letter.pdf")
    generate_welcome_letter(cardholder_data, welcome_letter_path)

    zip_path = os.path.join(output_dir, f"{name_safe}_welcome_pack.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(card_front_path, os.path.basename(card_front_path))
        zipf.write(card_back_path, os.path.basename(card_back_path))
        zipf.write(welcome_letter_path, os.path.basename(welcome_letter_path))

    return zip_path


def generate_uk_account_number():
    """Generate valid UK account number"""
    return "".join([str(random.randint(0, 9)) for _ in range(8)])


def calculate_iban_check_digits(sort_code, account_number):
    """Calculate IBAN check digits using MOD97"""
    bank_code = "HBUK"
    iban_string = bank_code + sort_code + account_number + "GB00"
    iban_numeric = ""
    for char in iban_string:
        if char.isdigit():
            iban_numeric += char
        else:
            iban_numeric += str(ord(char) - ord("A") + 10)

    check_digits = 98 - (int(iban_numeric) % 97)
    return f"{check_digits:02d}"


def main():
    """Generate welcome packs for all cardholders"""
    print("=" * 80)
    print("KOREONE GLOBAL BLACK SERIES - WELCOME PACK GENERATION")
    print("=" * 80)
    print(f"\nTotal cardholders: {len(CARDHOLDERS)}")
    print(f"Card Type: KoreOne Global Black Card (Black Series)")
    print(f"Vault ID: {VAULT_ID}")
    print("\n" + "=" * 80 + "\n")

    output_dir = "/tmp/hsbc_welcome_packs_32"
    os.makedirs(output_dir, exist_ok=True)

    all_packs = []

    for i, cardholder in enumerate(CARDHOLDERS, 1):
        print(
            f"\n[{i}/{len(CARDHOLDERS)}] Generating welcome pack for: {cardholder['name']}"
        )

        account_number = generate_uk_account_number()
        check_digits = calculate_iban_check_digits(SORT_CODE, account_number)
        iban = f"GB{check_digits}HBUK{SORT_CODE}{account_number}"

        cardholder_data = {
            "name": cardholder["name"],
            "card_number": generate_virtual_card_number(),
            "expiry_date": generate_expiry_date(),
            "credit_line": cardholder["credit_line"],
            "account_number": account_number,
            "iban": iban,
            "requires_3ds": cardholder["requires_3ds"],
        }

        try:
            zip_path = generate_welcome_pack(cardholder_data, output_dir)
            all_packs.append(zip_path)
            print(f"✓ Welcome pack generated: {os.path.basename(zip_path)}")
        except Exception as e:
            print(f"✗ Error generating pack for {cardholder['name']}: {e}")
            import traceback

            traceback.print_exc()
            continue

    master_zip = (
        "/home/ubuntu/repos/KoreNet/KoreOne_Global_Black_Series_31_Cardholders.zip"
    )
    print(f"\n\nCreating master ZIP file with all {len(all_packs)} welcome packs...")
    with zipfile.ZipFile(master_zip, "w", zipfile.ZIP_DEFLATED) as zipf:
        for pack_path in all_packs:
            zipf.write(pack_path, os.path.basename(pack_path))

    print(f"\n{'='*80}")
    print(f"✅ WELCOME PACK GENERATION COMPLETE")
    print(f"{'='*80}")
    print(f"\nTotal Welcome Packs Generated: {len(all_packs)}")
    print(f"Master ZIP File: {master_zip}")
    print(f"Size: {os.path.getsize(master_zip) / (1024*1024):.1f} MB")
    print(f"\n{'='*80}\n")


if __name__ == "__main__":
    main()
