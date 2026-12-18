#!/usr/bin/env python3
"""
Generate Account Confirmation Letters for Jukruti Logistics Pty Ltd
Creates professional PDF confirmation letters for:
1. Treasury Account (ABSA Bank)
2. Operational Account (ABSA Bank — linked to Treasury)
Includes World Elite card details, banking barcodes for verification.
"""

import os
import sys
import json
import uuid
import hashlib
import barcode
from barcode.writer import ImageWriter
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    BaseDocTemplate,
    PageTemplate,
    Frame,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    PageBreak,
    Image as RLImage,
    KeepTogether,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from PIL import Image, ImageDraw, ImageFont

# ─── Company Details ───
COMPANY_NAME = "Jukruti Logistics Pty Ltd"
COMPANY_REG_NO = "2014/215965/07"
COMPANY_ADDRESS = "9 Houtkapper Str, Olifantshoek, 8450, Northern Cape, South Africa"
COMPANY_EMAIL = "Jukrutidumba@gmail.com"
COMPANY_PHONE = "060-7289532 / 078-9550649"
SIGNATORY_NAME = "Mr JJ Dumba"
SIGNATORY_TITLE = "Director / Account Signatory"

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "docs", "jukruti_logistics", "confirmation_letters")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ─── Account Definitions ───
ACCOUNTS = {
    "absa_treasury": {
        "label": "TREASURY ACCOUNT",
        "bank_name": "ABSA Bank Limited",
        "bank_reg": "Reg No 1986/004794/06 | Authorised Financial Services Provider",
        "account_number": "4110362532",
        "account_type": "Business Account (Treasury)",
        "branch_code": "632005",
        "swift_code": "ABSAZAJJ",
        "branch_address": "25 Van Riebeeck St, Olifantshoek, 8450",
        "currency": "ZAR",
        "bank_color": "#AF0032",
        "bank_dark": "#1A1A1A",
        "rm_name": "ABSA Corporate Banking",
        "rm_title": "Relationship Management - Business Banking",
        "rm_email": "businessbanking@absa.co.za",
        "rm_phone": "+27 860 040 302",
        "officer_name": "Branch Manager",
        "officer_title": "ABSA Business Banking - Olifantshoek Branch",
        "officer_email": "businessbanking@absa.co.za",
        "officer_phone": "+27 860 040 302",
        "services": [
            "Business current account operations",
            "EFT credits and debits",
            "Debit order facilities",
            "Inter-account transfers",
            "SWIFT international payments",
            "Online business banking (ABSA Access)",
            "Cash deposit and withdrawal facilities",
            "Fleet and supplier payment management",
        ],
    },
    "absa_operational": {
        "label": "OPERATIONAL ACCOUNT",
        "bank_name": "ABSA Bank Limited",
        "bank_reg": "Reg No 1986/004794/06 | Authorised Financial Services Provider",
        "account_number": "4110362532",
        "account_type": "Business Account (Operational)",
        "branch_code": "632005",
        "swift_code": "ABSAZAJJ",
        "branch_address": "25 Van Riebeeck St, Olifantshoek, 8450",
        "currency": "ZAR",
        "bank_color": "#AF0032",
        "bank_dark": "#1A1A1A",
        "linked_treasury_account": "4110362532",
        "rm_name": "ABSA Corporate Banking",
        "rm_title": "Relationship Management - Business Banking",
        "rm_email": "businessbanking@absa.co.za",
        "rm_phone": "+27 860 040 302",
        "officer_name": "Branch Manager",
        "officer_title": "ABSA Business Banking - Olifantshoek Branch",
        "officer_email": "businessbanking@absa.co.za",
        "officer_phone": "+27 860 040 302",
        "world_elite_card": {
            "card_type": "Mastercard World Elite",
            "card_holder": "MR JJ DUMBA",
            "card_status": "ACTIVE",
            "linked_account": "4110362532",
            "features": [
                "Unlimited airport lounge access (LoungeKey)",
                "Comprehensive travel insurance",
                "Concierge services 24/7",
                "Purchase protection and extended warranty",
                "Priority Pass membership",
                "Global emergency assistance",
                "Contactless and chip-enabled payments",
                "International acceptance at 40M+ merchants",
            ],
        },
        "services": [
            "Operational payment processing",
            "Supplier and vendor payments",
            "Payroll disbursements",
            "EFT credits and debits",
            "Online business banking (ABSA Access)",
            "World Elite card transactions",
            "Cash deposit and withdrawal facilities",
            "Day-to-day business operations",
        ],
    },
}


def generate_barcode_image(reference_text, output_path):
    """Generate a Code128 barcode image encoding the reference text."""
    code128 = barcode.get("code128", reference_text, writer=ImageWriter())
    saved = code128.save(
        output_path.replace(".png", ""),
        options={
            "module_width": 0.3,
            "module_height": 8.0,
            "font_size": 8,
            "text_distance": 3.0,
            "quiet_zone": 4.0,
        },
    )
    return saved


def generate_bank_stamp(bank_name, bank_color_hex, output_filename):
    """Generate a circular bank confirmation stamp image."""
    width, height = 300, 300
    img = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)

    # Parse hex colour
    r = int(bank_color_hex[1:3], 16)
    g = int(bank_color_hex[3:5], 16)
    b = int(bank_color_hex[5:7], 16)
    stamp_color = (r, g, b, 255)

    # Outer and inner circles
    draw.ellipse([(10, 10), (290, 290)], outline=stamp_color, width=8)
    draw.ellipse([(30, 30), (270, 270)], outline=stamp_color, width=3)

    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
        font_med = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    except Exception:
        font_large = ImageFont.load_default()
        font_med = ImageFont.load_default()
        font_small = ImageFont.load_default()

    short_name = bank_name.split()[0].upper()
    draw.text((150, 90), short_name, fill=stamp_color, font=font_large, anchor="mm")
    draw.text((150, 125), "BANK", fill=stamp_color, font=font_small, anchor="mm")
    draw.text((150, 155), "CONFIRMED", fill=stamp_color, font=font_med, anchor="mm")
    draw.text((150, 185), datetime.now().strftime("%d %b %Y"), fill=stamp_color, font=font_small, anchor="mm")
    draw.text((150, 210), "OFFICIAL", fill=stamp_color, font=font_small, anchor="mm")

    img.save(output_filename)
    return output_filename


def generate_confirmation_letter(account_key, account_data):
    """Generate a professional account confirmation letter PDF."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    label_tag = account_key.replace("_", "-")
    output_filename = os.path.join(OUTPUT_DIR, f"Jukruti_Logistics_{label_tag}_confirmation_{timestamp}.pdf")

    bank_color = colors.HexColor(account_data["bank_color"])

    line_height = 14
    top_padding_two_lines = 2 * line_height

    doc = BaseDocTemplate(
        output_filename,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, topPadding=top_padding_two_lines)
    doc.addPageTemplates([PageTemplate(id="normal", frames=[frame])])

    story = []
    styles = getSampleStyleSheet()

    # ── Styles ──
    letterhead_style = ParagraphStyle(
        "Letterhead",
        parent=styles["Heading1"],
        fontSize=22,
        textColor=bank_color,
        spaceAfter=6,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )
    sub_letterhead = ParagraphStyle(
        "SubLetterhead",
        parent=styles["Normal"],
        fontSize=8,
        alignment=TA_CENTER,
        spaceAfter=4,
        textColor=colors.grey,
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
        textColor=bank_color,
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
    contact_style = ParagraphStyle(
        "ContactStyle",
        parent=styles["BodyText"],
        fontSize=11,
        leading=14,
        spaceAfter=12,
        splitLongWords=True,
        wordWrap="LTR",
    )
    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=8,
        alignment=TA_CENTER,
        textColor=colors.grey,
    )

    # ── Letterhead ──
    story.append(Paragraph(account_data["bank_name"].upper(), letterhead_style))
    story.append(Paragraph(account_data["bank_reg"], sub_letterhead))
    story.append(Paragraph(account_data["branch_address"], sub_letterhead))

    # Colour divider line
    divider_data = [[""]]
    divider_table = Table(divider_data, colWidths=[doc.width])
    divider_table.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 2, bank_color),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, bank_color),
            ]
        )
    )
    story.append(Spacer(1, 0.15 * inch))
    story.append(divider_table)
    story.append(Spacer(1, 0.25 * inch))

    # ── Date and Reference ──
    story.append(Paragraph(f"Date: {datetime.now().strftime('%d %B %Y')}", date_style))
    ref_number = f"CONF-{account_key.upper()}-{datetime.now().strftime('%Y%m%d')}-{datetime.now().strftime('%H%M%S')}"
    story.append(Paragraph(f"Reference: {ref_number}", date_style))
    story.append(Spacer(1, 0.2 * inch))

    # ── Addressee ──
    story.append(Paragraph(f"<b>To:</b> {COMPANY_NAME}", body_style))
    story.append(Paragraph(f"Registration Number: {COMPANY_REG_NO}", body_style))
    story.append(Paragraph(f"Address: {COMPANY_ADDRESS}", body_style))
    story.append(Paragraph(f"Account Signatory: {SIGNATORY_NAME}", body_style))
    story.append(Spacer(1, 0.25 * inch))

    # ── Title ──
    story.append(
        Paragraph(
            f"ACCOUNT CONFIRMATION LETTER — {account_data['label']}",
            heading_style,
        )
    )
    story.append(Spacer(1, 0.15 * inch))

    # ── Body ──
    body_text = (
        f"Dear {SIGNATORY_NAME},<br/><br/>"
        f"We are pleased to confirm that <b>{COMPANY_NAME}</b> (Registration No. {COMPANY_REG_NO}) "
        f"maintains an active <b>{account_data['account_type']}</b> with <b>{account_data['bank_name']}</b>. "
        f"This letter serves as official confirmation of the banking relationship and the account details "
        f"set out below.<br/><br/>"
        f"The account is fully operational and available for all standard banking services including "
        f"electronic fund transfers, supplier payments, debit orders, and all related business banking "
        f"operations."
    )
    story.append(Paragraph(body_text, body_style))
    story.append(Spacer(1, 0.2 * inch))

    # ── Account Details Table ──
    story.append(Paragraph("ACCOUNT DETAILS", heading_style))

    detail_rows = [
        ["Field", "Details"],
        ["Account Holder", COMPANY_NAME],
        ["Company Registration", COMPANY_REG_NO],
        ["Account Type", account_data["account_type"]],
        ["Account Number", account_data["account_number"]],
        ["Branch Code", account_data["branch_code"]],
        ["SWIFT/BIC Code", account_data["swift_code"]],
        ["Currency", f"{account_data['currency']} (South African Rand)"],
        ["Branch", account_data["branch_address"]],
        ["Account Signatory", SIGNATORY_NAME],
        ["Contact Phone", COMPANY_PHONE],
        ["Contact Email", COMPANY_EMAIL],
        ["Status", "ACTIVE"],
        ["Confirmation Date", datetime.now().strftime("%d %B %Y")],
    ]

    if account_data.get("linked_treasury_account"):
        detail_rows.insert(-2, ["Linked Treasury Account", account_data["linked_treasury_account"]])

    detail_table = Table(detail_rows, colWidths=[55 * mm, 115 * mm])
    detail_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), bank_color),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 0.8, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ]
        )
    )
    story.append(detail_table)
    story.append(Spacer(1, 0.3 * inch))

    # ── World Elite Card (if present) ──
    if account_data.get("world_elite_card"):
        card = account_data["world_elite_card"]
        story.append(Paragraph("WORLD ELITE CARD DETAILS", heading_style))

        card_rows = [
            ["Field", "Details"],
            ["Card Type", card["card_type"]],
            ["Card Holder", card["card_holder"]],
            ["Linked Account", card["linked_account"]],
            ["Card Status", card["card_status"]],
        ]

        card_table = Table(card_rows, colWidths=[55 * mm, 115 * mm])
        card_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), bank_color),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 0.8, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
                ]
            )
        )
        story.append(card_table)
        story.append(Spacer(1, 0.15 * inch))

        story.append(Paragraph("<b>Card Features &amp; Benefits:</b>", body_style))
        features_list = "<br/>".join([f"\u2022 {f}" for f in card["features"]])
        story.append(Paragraph(features_list, body_style))
        story.append(Spacer(1, 0.3 * inch))

    # ── Available Services ──
    story.append(Paragraph("AVAILABLE SERVICES", heading_style))
    services_list = "<br/>".join([f"\u2022 {s}" for s in account_data["services"]])
    story.append(Paragraph(services_list, body_style))
    story.append(Spacer(1, 0.3 * inch))

    # ── Banking Team ──
    story.append(Paragraph("BANKING CONTACT", heading_style))
    story.append(Spacer(1, 0.1 * inch))

    rm_text = (
        f"<b>Relationship Manager:</b><br/>"
        f"<b>Name:</b> {account_data['rm_name']}<br/>"
        f"<b>Title:</b> {account_data['rm_title']}<br/>"
        f"<b>Email:</b> {account_data['rm_email']}<br/>"
        f"<b>Phone:</b> {account_data['rm_phone']}"
    )
    story.append(KeepTogether([Paragraph(rm_text, contact_style)]))
    story.append(Spacer(1, 0.3 * inch))

    # ── Closing ──
    closing_text = (
        f"We confirm that the above account is in good standing and available for use. Should you require "
        f"any further information or verification, please do not hesitate to contact us at "
        f"{account_data['rm_phone']}.<br/><br/>"
        f"Yours faithfully,"
    )
    story.append(Paragraph(closing_text, body_style))
    story.append(Spacer(1, 0.4 * inch))

    story.append(Paragraph(f"<b>{account_data['officer_name']}</b>", body_style))
    story.append(Paragraph(account_data["officer_title"], body_style))
    story.append(Paragraph(account_data["bank_name"], body_style))
    story.append(Spacer(1, 0.3 * inch))

    # ── Bank Stamp ──
    stamp_path = os.path.join(OUTPUT_DIR, f"{account_key}_stamp.png")
    generate_bank_stamp(account_data["bank_name"], account_data["bank_color"], stamp_path)
    try:
        stamp_img = RLImage(stamp_path, width=1.4 * inch, height=1.4 * inch)
        story.append(stamp_img)
    except Exception:
        pass

    story.append(Spacer(1, 0.25 * inch))

    # ── Barcode ──
    barcode_ref = f"{ref_number}"
    barcode_path = os.path.join(OUTPUT_DIR, f"{account_key}_barcode.png")
    try:
        barcode_file = generate_barcode_image(barcode_ref, barcode_path)
        barcode_img = RLImage(barcode_file, width=3.5 * inch, height=0.7 * inch)
        story.append(barcode_img)
        story.append(Spacer(1, 0.1 * inch))
        story.append(
            Paragraph(
                f"<i>Verification Barcode — Ref: {barcode_ref}</i>",
                ParagraphStyle("BarcodeCaption", parent=styles["Normal"], fontSize=7, alignment=TA_CENTER, textColor=colors.grey),
            )
        )
    except Exception as e:
        print(f"  Warning: barcode generation failed: {e}")

    story.append(Spacer(1, 0.25 * inch))

    # ── Footer ──
    footer_text = (
        f"<i>This is an official account confirmation letter issued by {account_data['bank_name']}. "
        f"For verification purposes, please contact the bank directly at {account_data['rm_phone']}.</i>"
    )
    story.append(Paragraph(footer_text, footer_style))

    doc.build(story)
    print(f"  PDF generated: {output_filename}")
    return output_filename


def main():
    print("=" * 80)
    print("JUKRUTI LOGISTICS PTY LTD — ACCOUNT CONFIRMATION LETTER GENERATION")
    print("=" * 80)
    print(f"Company: {COMPANY_NAME}")
    print(f"Registration: {COMPANY_REG_NO}")
    print(f"Signatory: {SIGNATORY_NAME}")
    print(f"Output: {OUTPUT_DIR}")
    print("=" * 80)

    generated = []
    for key, data in ACCOUNTS.items():
        print(f"\nGenerating {data['label']} confirmation ({data['bank_name']})...")
        try:
            pdf = generate_confirmation_letter(key, data)
            generated.append(pdf)
        except Exception as e:
            print(f"  ERROR: {e}")
            import traceback
            traceback.print_exc()

    print("\n" + "=" * 80)
    print(f"COMPLETE — {len(generated)} confirmation letter(s) generated:")
    for f in generated:
        print(f"  {f}")
    print("=" * 80)
    return generated


if __name__ == "__main__":
    main()
