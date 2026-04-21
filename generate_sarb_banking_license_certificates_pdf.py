#!/usr/bin/env python3
"""
Generate professional SARB Prudential Authority Banking License Certificates
for Kore Collective, Royal Sikhomo Bank of Africa, and Morrison Bank.

Each certificate is styled to match the official SARB Prudential Authority
certificate format with gold borders, SARB branding, and official seal.
"""

import math
import os

from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


def draw_gold_border(c, page_width, page_height, margin=20 * mm):
    """Draw a decorative gold border around the certificate."""
    dark_gold = HexColor("#8B7635")
    gold = HexColor("#C5A44E")

    c.setStrokeColor(dark_gold)
    c.setLineWidth(3)
    c.rect(
        margin - 5,
        margin - 5,
        page_width - 2 * (margin - 5),
        page_height - 2 * (margin - 5),
    )

    c.setStrokeColor(gold)
    c.setLineWidth(1.5)
    c.rect(
        margin + 5,
        margin + 5,
        page_width - 2 * (margin + 5),
        page_height - 2 * (margin + 5),
    )

    c.setStrokeColor(dark_gold)
    c.setLineWidth(0.5)
    c.rect(
        margin + 8,
        margin + 8,
        page_width - 2 * (margin + 8),
        page_height - 2 * (margin + 8),
    )


def draw_sarb_logo(c, x, y):
    """Draw a simplified SARB logo."""
    dark_gold = HexColor("#8B7635")

    c.saveState()
    c.setFillColor(dark_gold)
    path = c.beginPath()
    path.moveTo(x, y)
    path.lineTo(x - 15, y - 40)
    path.lineTo(x + 15, y - 40)
    path.close()
    c.drawPath(path, fill=1, stroke=0)

    c.setStrokeColor(white)
    c.setLineWidth(1)
    c.line(x - 5, y - 5, x - 5, y - 38)
    c.line(x, y - 2, x, y - 38)
    c.line(x + 5, y - 5, x + 5, y - 38)

    c.setFillColor(dark_gold)
    c.rect(x - 18, y - 45, 36, 5, fill=1, stroke=0)
    c.restoreState()


def draw_seal(c, x, y, radius=30):
    """Draw a gold official seal."""
    gold = HexColor("#C5A44E")
    dark_gold = HexColor("#8B7635")

    c.saveState()

    num_teeth = 36
    for i in range(num_teeth):
        angle = (2 * math.pi * i) / num_teeth
        r = (radius + 4) if i % 2 == 0 else radius
        cx = x + r * math.cos(angle)
        cy = y + r * math.sin(angle)
        c.setFillColor(gold)
        c.circle(cx, cy, 3, fill=1, stroke=0)

    c.setFillColor(gold)
    c.circle(x, y, radius, fill=1, stroke=0)

    c.setStrokeColor(dark_gold)
    c.setLineWidth(1.5)
    c.circle(x, y, radius - 4, fill=0, stroke=1)
    c.circle(x, y, radius - 8, fill=0, stroke=1)

    c.setFillColor(dark_gold)
    c.setFont("Helvetica-Bold", 5)
    c.saveState()
    c.translate(x, y)
    text_top = "Prudential Authority"
    for i, ch in enumerate(text_top):
        angle = math.pi / 2 + (i - len(text_top) / 2) * 0.15
        tx = (radius - 12) * math.cos(angle)
        ty = (radius - 12) * math.sin(angle)
        c.saveState()
        c.translate(tx, ty)
        c.rotate(math.degrees(angle) - 90)
        c.drawCentredString(0, 0, ch)
        c.restoreState()
    c.restoreState()

    c.restoreState()


def generate_banking_license_certificate(entity_data, output_dir):
    """Generate a single SARB Banking License Certificate PDF."""
    entity_name = entity_data["entity_name"]
    legal_name = entity_data["entity_legal_name"]
    reg_number = entity_data["registration_number"]
    license_id = entity_data["license_id"]
    sarb_ref = entity_data["sarb_approval_reference"]
    address = entity_data["registered_address"]
    jurisdiction = entity_data["registration_jurisdiction"]
    entity_type = entity_data["entity_type"].replace("_", " ").title()

    safe_name = entity_name.replace(" ", "_")
    filename = f"SARB_Banking_License_{safe_name}.pdf"
    output_path = os.path.join(output_dir, filename)

    page_width, page_height = A4
    c = canvas.Canvas(output_path, pagesize=A4)
    c.setTitle(f"SARB Banking License Certificate - {entity_name}")
    c.setAuthor("South African Reserve Bank - Prudential Authority")
    c.setSubject(f"Banking License Certificate for {legal_name}")

    # Background
    c.setFillColor(white)
    c.rect(0, 0, page_width, page_height, fill=1, stroke=0)

    # CONFIDENTIAL header
    c.setFillColor(HexColor("#CC0000"))
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(page_width / 2, page_height - 15, "CONFIDENTIAL")

    # Page number
    c.setFillColor(HexColor("#666666"))
    c.setFont("Helvetica", 8)
    c.drawRightString(page_width - 20, page_height - 15, "1")

    # Gold border
    draw_gold_border(c, page_width, page_height, margin=25 * mm)

    content_x = 45 * mm
    center_x = page_width / 2

    # License Reference (top right)
    y_pos = page_height - 55 * mm
    c.setFillColor(black)
    c.setFont("Helvetica", 10)
    c.drawRightString(page_width - 45 * mm, y_pos, f"License Ref: {sarb_ref}")

    # SARB Logo
    y_pos -= 12 * mm
    draw_sarb_logo(c, center_x, y_pos)

    # SARB Name
    y_pos -= 55
    c.setFillColor(HexColor("#8B7635"))
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(center_x, y_pos, "SOUTH AFRICAN RESERVE BANK")

    y_pos -= 14
    c.setFillColor(HexColor("#999999"))
    c.setFont("Helvetica", 9)
    c.drawCentredString(center_x, y_pos, "Prudential Authority")

    # Title block
    y_pos -= 35
    c.setFillColor(black)
    c.setFont("Helvetica", 11)
    c.drawCentredString(center_x, y_pos, "Banks Act, 1990 (Act No. 94 of 1990)")

    y_pos -= 18
    c.setFont("Helvetica-Bold", 13)
    c.drawCentredString(center_x, y_pos, "BANKING LICENSE CERTIFICATE")

    y_pos -= 16
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(
        center_x, y_pos, "(Issued under Section 11 of the Banks Act, 1990)"
    )

    # Body text
    y_pos -= 35
    c.setFont("Helvetica", 11)
    c.drawString(content_x, y_pos, "The Prudential Authority hereby certifies that")

    y_pos -= 28
    c.setFont("Helvetica-Bold", 13)
    c.drawCentredString(center_x, y_pos, legal_name)

    y_pos -= 18
    c.setFont("Helvetica", 10)
    c.drawCentredString(center_x, y_pos, f"(Registration No. {reg_number})")

    y_pos -= 24
    c.setFont("Helvetica", 11)
    c.drawString(
        content_x,
        y_pos,
        "is duly registered and licensed as a",
    )

    y_pos -= 28
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(center_x, y_pos, entity_type)

    y_pos -= 22
    c.setFont("Helvetica", 11)
    c.drawString(
        content_x,
        y_pos,
        "to conduct banking business in the Republic of South Africa",
    )

    y_pos -= 16
    c.setFont("Helvetica", 11)
    c.drawString(
        content_x,
        y_pos,
        "in accordance with the provisions of the Banks Act, 1990.",
    )

    # License details section
    y_pos -= 30
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(HexColor("#8B7635"))
    c.drawString(content_x, y_pos, "License Details:")

    c.setFillColor(black)
    y_pos -= 16
    c.setFont("Helvetica", 9)
    c.drawString(content_x + 5, y_pos, f"License ID:  {license_id}")
    y_pos -= 13
    c.drawString(content_x + 5, y_pos, f"Jurisdiction:  {jurisdiction}")
    y_pos -= 13
    c.drawString(content_x + 5, y_pos, f"Registered Address:  {address}")

    # Conditions
    y_pos -= 22
    c.setFont("Helvetica", 10)
    c.drawString(
        content_x,
        y_pos,
        "This license is subject to the conditions prescribed by the",
    )
    y_pos -= 14
    c.drawString(
        content_x,
        y_pos,
        "Prudential Authority and the provisions of all applicable legislation.",
    )

    # Date
    y_pos -= 28
    c.setFont("Helvetica", 11)
    c.drawString(content_x, y_pos, "DONE at Pretoria this 1")
    base_x = content_x + c.stringWidth("DONE at Pretoria this 1", "Helvetica", 11)
    c.setFont("Helvetica", 7)
    c.drawString(base_x, y_pos + 4, "st")
    sup_width = c.stringWidth("st", "Helvetica", 7)
    c.setFont("Helvetica", 11)
    c.drawString(base_x + sup_width, y_pos, " day of July 2025")

    # Signature
    y_pos -= 55
    c.setFont("Times-BoldItalic", 22)
    c.setFillColor(HexColor("#1a1a4e"))
    c.drawCentredString(center_x + 20, y_pos, "Fundi Tshabalala")

    # Signature line
    y_pos -= 20
    c.setStrokeColor(HexColor("#666666"))
    c.setLineWidth(0.5)
    c.setDash(1, 2)
    c.line(center_x - 60, y_pos, center_x + 100, y_pos)
    c.setDash()

    # Title under signature
    y_pos -= 15
    c.setFillColor(black)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(center_x + 20, y_pos, "Chief Executive Officer")

    y_pos -= 14
    c.drawCentredString(center_x + 20, y_pos, "Prudential Authority")

    # Seal (bottom left)
    seal_x = content_x + 15
    seal_y = y_pos + 10
    draw_seal(c, seal_x, seal_y, radius=28)

    c.save()
    print(f"  PDF generated: {output_path}")
    return output_path


def main():
    """Generate SARB Banking License Certificates for all three entities."""
    output_dir = os.path.join(os.path.dirname(__file__), "docs", "certificates")
    os.makedirs(output_dir, exist_ok=True)

    entities = [
        {
            "entity_name": "Kore Collective",
            "entity_legal_name": "Kore Collective Pty Ltd",
            "registration_number": "2020/118214/07",
            "license_id": "BL-KORE-COLLECTIVE-BL-2026-002-6B0F4CE9",
            "sarb_approval_reference": "SARB/PA/BL/2026/F84CC6CA99C9",
            "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
            "registration_jurisdiction": "South Africa",
            "entity_type": "UNIVERSAL_BANKING_INSTITUTION",
        },
        {
            "entity_name": "Royal Sikhomo Bank of Africa",
            "entity_legal_name": "Royal Sikhomo Bank of Africa Limited",
            "registration_number": "2026/BL/RSBA/011",
            "license_id": "BL-ROYAL-SIKHOMO-BANK-BL-2026-011-80621757",
            "sarb_approval_reference": "SARB/PA/BL/2026/3F3CAD4B651D",
            "registered_address": "Sandton City, Johannesburg, Gauteng, 2196, South Africa",
            "registration_jurisdiction": "South Africa",
            "entity_type": "SOVEREIGN_COMMERCIAL_BANKING_INSTITUTION",
        },
        {
            "entity_name": "Morrison Bank",
            "entity_legal_name": "Morrison Bank Limited",
            "registration_number": "2026/BL/MORRISON/005",
            "license_id": "BL-MORRISON-BANK-BL-2026-005-8D42F9D5",
            "sarb_approval_reference": "SARB/PA/BL/2026/2C1A07635673",
            "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
            "registration_jurisdiction": "South Africa",
            "entity_type": "UNIVERSAL_BANKING_INSTITUTION",
        },
    ]

    generated = []
    for entity in entities:
        print(f"Generating SARB Banking License for: {entity['entity_name']}")
        path = generate_banking_license_certificate(entity, output_dir)
        generated.append(path)

    print(f"\nAll {len(generated)} certificates generated successfully.")
    return generated


if __name__ == "__main__":
    main()
