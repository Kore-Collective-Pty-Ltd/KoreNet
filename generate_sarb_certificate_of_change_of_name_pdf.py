#!/usr/bin/env python3
"""
Generate a professional PDF reproduction of the SARB Prudential Authority
Certificate of Change of Name (Certificate No. MB0034).

Certifies that YWBN Mutual Bank changed its name to eNL Mutual Bank
under Section 35 of the Mutual Banks Act 124 of 1993.
"""

import os
from datetime import datetime, timezone

from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


def draw_gold_border(c, page_width, page_height, margin=20 * mm):
    """Draw a decorative gold border around the certificate."""
    gold = HexColor("#C5A44E")
    dark_gold = HexColor("#8B7635")

    # Outer border
    c.setStrokeColor(dark_gold)
    c.setLineWidth(3)
    c.rect(
        margin - 5,
        margin - 5,
        page_width - 2 * (margin - 5),
        page_height - 2 * (margin - 5),
    )

    # Inner border
    c.setStrokeColor(gold)
    c.setLineWidth(1.5)
    c.rect(
        margin + 5,
        margin + 5,
        page_width - 2 * (margin + 5),
        page_height - 2 * (margin + 5),
    )

    # Second inner border
    c.setStrokeColor(dark_gold)
    c.setLineWidth(0.5)
    c.rect(
        margin + 8,
        margin + 8,
        page_width - 2 * (margin + 8),
        page_height - 2 * (margin + 8),
    )


def draw_sarb_logo_placeholder(c, x, y):
    """Draw a simplified SARB logo placeholder."""
    gold = HexColor("#C5A44E")
    dark_gold = HexColor("#8B7635")

    # Draw a stylised emblem shape
    c.saveState()
    c.setFillColor(dark_gold)
    # Simple triangular/architectural shape representing the SARB logo
    path = c.beginPath()
    path.moveTo(x, y)
    path.lineTo(x - 15, y - 40)
    path.lineTo(x + 15, y - 40)
    path.close()
    c.drawPath(path, fill=1, stroke=0)

    # Vertical lines inside
    c.setStrokeColor(white)
    c.setLineWidth(1)
    c.line(x - 5, y - 5, x - 5, y - 38)
    c.line(x, y - 2, x, y - 38)
    c.line(x + 5, y - 5, x + 5, y - 38)

    # Base
    c.setFillColor(dark_gold)
    c.rect(x - 18, y - 45, 36, 5, fill=1, stroke=0)
    c.restoreState()


def draw_seal(c, x, y, radius=30):
    """Draw a gold official seal."""
    gold = HexColor("#C5A44E")
    dark_gold = HexColor("#8B7635")

    c.saveState()

    # Outer serrated edge
    import math

    c.setFillColor(gold)
    num_teeth = 36
    for i in range(num_teeth):
        angle = (2 * math.pi * i) / num_teeth
        outer_r = radius + 4
        inner_r = radius
        r = outer_r if i % 2 == 0 else inner_r
        cx = x + r * math.cos(angle)
        cy = y + r * math.sin(angle)
        c.circle(cx, cy, 3, fill=1, stroke=0)

    # Main circle
    c.setFillColor(gold)
    c.circle(x, y, radius, fill=1, stroke=0)

    # Inner circle
    c.setStrokeColor(dark_gold)
    c.setLineWidth(1.5)
    c.circle(x, y, radius - 4, fill=0, stroke=1)
    c.circle(x, y, radius - 8, fill=0, stroke=1)

    # Text around the seal
    c.setFillColor(dark_gold)
    c.setFont("Helvetica-Bold", 5)
    # Top arc text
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


def generate_sarb_certificate_of_change_of_name():
    """Generate the SARB Certificate of Change of Name PDF."""
    output_dir = os.path.join(os.path.dirname(__file__), "docs", "certificates")
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(
        output_dir, "SARB_Certificate_of_Change_of_Name_MB0034.pdf"
    )

    page_width, page_height = A4
    c = canvas.Canvas(output_path, pagesize=A4)
    c.setTitle("SARB Certificate of Change of Name - MB0034")
    c.setAuthor("South African Reserve Bank - Prudential Authority")
    c.setSubject("Certificate of Change of Name - YWBN Mutual Bank to eNL Mutual Bank")

    # -- Page background --
    c.setFillColor(white)
    c.rect(0, 0, page_width, page_height, fill=1, stroke=0)

    # -- CONFIDENTIAL header --
    c.setFillColor(HexColor("#CC0000"))
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(page_width / 2, page_height - 15, "CONFIDENTIAL")

    # -- Page number --
    c.setFillColor(HexColor("#666666"))
    c.setFont("Helvetica", 8)
    c.drawRightString(page_width - 20, page_height - 15, "1")

    # -- Gold decorative border --
    draw_gold_border(c, page_width, page_height, margin=25 * mm)

    # -- Content area --
    content_x = 45 * mm
    center_x = page_width / 2

    # Certificate Number (top right)
    y_pos = page_height - 55 * mm
    c.setFillColor(black)
    c.setFont("Helvetica", 11)
    c.drawRightString(page_width - 45 * mm, y_pos, "Certificate No. MB0034")

    # SARB Logo area
    y_pos -= 15 * mm
    draw_sarb_logo_placeholder(c, center_x, y_pos)

    # SARB Name
    y_pos -= 55
    c.setFillColor(HexColor("#8B7635"))
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(center_x, y_pos, "SOUTH AFRICAN RESERVE BANK")

    y_pos -= 14
    c.setFillColor(HexColor("#999999"))
    c.setFont("Helvetica", 9)
    c.drawCentredString(center_x, y_pos, "Prudential Authority")

    # Main title block
    y_pos -= 40
    c.setFillColor(black)
    c.setFont("Helvetica", 11)
    c.drawCentredString(center_x, y_pos, "Mutual Banks Act 124 of 1993")

    y_pos -= 18
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(center_x, y_pos, "CERTIFICATE OF CHANGE OF NAME")

    y_pos -= 16
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(
        center_x, y_pos, "(Section 35 of the Mutual Banks Act 124 of 1993)"
    )

    # Body text
    y_pos -= 55
    c.setFont("Helvetica", 11)
    c.drawString(content_x, y_pos, "The Prudential Authority hereby certifies that")

    y_pos -= 30
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(center_x, y_pos, "YWBN Mutual Bank")

    y_pos -= 22
    c.setFont("Helvetica", 11)
    text_line = "has, in terms of section 35 of the Mutual Banks Act 124 of 1993, changed its name to"
    c.drawString(content_x, y_pos, text_line)

    y_pos -= 30
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(center_x, y_pos, "eNL Mutual Bank")

    y_pos -= 22
    c.setFont("Helvetica", 11)
    c.drawString(
        content_x,
        y_pos,
        "and that the new name has been entered in the register of mutual banks.",
    )

    # Date
    y_pos -= 35
    c.setFont("Helvetica", 11)
    # Superscript "st" for 1st
    c.drawString(content_x, y_pos, "DONE at Pretoria this 1")
    # Approximate position for superscript
    base_x = content_x + c.stringWidth("DONE at Pretoria this 1", "Helvetica", 11)
    c.setFont("Helvetica", 7)
    c.drawString(base_x, y_pos + 4, "st")
    sup_width = c.stringWidth("st", "Helvetica", 7)
    c.setFont("Helvetica", 11)
    c.drawString(base_x + sup_width, y_pos, " day of July 2025")

    # Signature
    y_pos -= 70
    c.setFont("Times-BoldItalic", 22)
    c.setFillColor(HexColor("#1a1a4e"))
    c.drawCentredString(center_x + 20, y_pos, "Fundi Tshabalala")

    # Signature line
    y_pos -= 20
    c.setStrokeColor(HexColor("#666666"))
    c.setLineWidth(0.5)
    line_start = center_x - 60
    line_end = center_x + 100
    # Dotted line
    c.setDash(1, 2)
    c.line(line_start, y_pos, line_end, y_pos)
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

    # Save
    c.save()
    print(f"PDF generated: {output_path}")
    return output_path


if __name__ == "__main__":
    output = generate_sarb_certificate_of_change_of_name()
    print(f"Certificate saved to: {output}")
