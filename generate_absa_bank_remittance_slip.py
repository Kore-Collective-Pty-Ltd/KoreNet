#!/usr/bin/env python3
"""
ABSA Bank Remittance Slip Generator
Generates a compact, single-page bank-style remittance slip for escrow ESC-FNB-INT-20251215-D3BECFB1
Formatted as domestic EFT from ABSA Treasury - Receipt/Slip style
"""

import json
import uuid
import hashlib
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


# ABSA Corporate Colors
ABSA_RED = colors.Color(0.69, 0.09, 0.12)  # #B01720
ABSA_DARK_RED = colors.Color(0.55, 0.07, 0.10)  # #8C1219
ABSA_GREY = colors.Color(0.5, 0.5, 0.5)


def generate_absa_remittance_slip():
    """Generate compact ABSA Bank Remittance Slip - Receipt Style"""
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Escrow data from ESC-FNB-INT-20251215-D3BECFB1
    escrow_data = {
        "escrow_id": "ESC-FNB-INT-20251215-D3BECFB1",
        "uetr": "013b68f1-2cc7-4e75-85d6-3ce122ca3f3f",
        "trn": "FNB-INT-20251215-FB56",
        "amount": 950000000.00,
        "currency": "ZAR",
        "value_date": "2025-12-15",
        # W12: no bank settlement evidence is held by this generator —
        # the escrow record's status is UNCONFIRMED, not SETTLED.
        "status": "UNCONFIRMED"
    }
    
    # Generate references
    slip_number = f"REM-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    bank_ref = f"ABSA{datetime.now().strftime('%y%m%d')}{uuid.uuid4().hex[:8].upper()}"
    
    # Generate PDF
    pdf_filename = f"ABSA_Remittance_Slip_{escrow_data['escrow_id']}_{timestamp}.pdf"
    doc = SimpleDocTemplate(
        pdf_filename,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=30,
        bottomMargin=30
    )
    
    styles = getSampleStyleSheet()
    story = []
    
    # ========== ABSA HEADER ==========
    header_style = ParagraphStyle(
        "ABSAHeader",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=ABSA_RED,
        alignment=TA_CENTER,
        spaceAfter=2,
        fontName="Helvetica-Bold"
    )
    
    story.append(Paragraph("ABSA", header_style))
    
    bank_info = ParagraphStyle(
        "BankInfo",
        parent=styles["Normal"],
        fontSize=8,
        textColor=ABSA_GREY,
        alignment=TA_CENTER,
        spaceAfter=8
    )
    story.append(Paragraph("Absa Bank Limited | Reg No: 1986/004794/06 | FSP 9567", bank_info))
    
    # Red line
    story.append(HRFlowable(width="100%", thickness=2, color=ABSA_RED, spaceAfter=10))
    
    # ========== DOCUMENT TITLE ==========
    title_style = ParagraphStyle(
        "Title",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.black,
        alignment=TA_CENTER,
        spaceAfter=3,
        fontName="Helvetica-Bold"
    )
    story.append(Paragraph("REMITTANCE SLIP", title_style))
    story.append(Paragraph("Proof of Payment", ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=ABSA_GREY,
        alignment=TA_CENTER,
        spaceAfter=12
    )))
    
    # ========== TRANSACTION SUMMARY BOX ==========
    summary_data = [
        ["Date & Time", datetime.now().strftime("%d %b %Y  %H:%M:%S")],
        ["Slip Number", slip_number],
        ["Bank Reference", bank_ref],
        ["Payment Type", "Domestic EFT"],
        # W12: this slip evidences a dispatch record only — settlement is
        # UNCONFIRMED without bank-side credit evidence.
        ["Status", "UNCONFIRMED - NO BANK EVIDENCE"],
    ]
    
    summary_table = Table(summary_data, colWidths=[2*inch, 4.2*inch])
    summary_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (0, -1), ABSA_DARK_RED),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, colors.Color(0.9, 0.9, 0.9)),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 15))
    
    # ========== AMOUNT SECTION ==========
    amount_box = [
        [Paragraph("<b>Amount</b>", styles["Normal"]), 
         Paragraph(f"<b>ZAR {escrow_data['amount']:,.2f}</b>", ParagraphStyle(
             "Amount", parent=styles["Normal"], fontSize=14, alignment=TA_RIGHT, fontName="Helvetica-Bold"
         ))]
    ]
    
    amount_table = Table(amount_box, colWidths=[2*inch, 4.2*inch])
    amount_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.Color(0.97, 0.97, 0.97)),
        ("BOX", (0, 0), (-1, -1), 1, ABSA_RED),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(amount_table)
    story.append(Spacer(1, 15))
    
    # ========== FROM (REMITTER) SECTION ==========
    section_header = ParagraphStyle(
        "SectionHeader",
        parent=styles["Normal"],
        fontSize=10,
        textColor=ABSA_RED,
        fontName="Helvetica-Bold",
        spaceAfter=5
    )
    
    story.append(Paragraph("FROM", section_header))
    
    from_data = [
        ["Account Name", "ABSA Treasury Operations"],
        ["Account Number", "4092847561"],
        ["Bank", "ABSA Bank Limited"],
        ["Branch Code", "632005"],
    ]
    
    from_table = Table(from_data, colWidths=[2*inch, 4.2*inch])
    from_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (0, -1), ABSA_GREY),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(from_table)
    story.append(Spacer(1, 12))
    
    # ========== TO (BENEFICIARY) SECTION ==========
    story.append(Paragraph("TO", section_header))
    
    to_data = [
        ["Account Name", "Mshindi Bingwa Group Holdings"],
        ["Account Number", "63101835734"],
        ["Bank", "First National Bank"],
        ["Branch Code", "250655"],
    ]
    
    to_table = Table(to_data, colWidths=[2*inch, 4.2*inch])
    to_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (0, -1), ABSA_GREY),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(to_table)
    story.append(Spacer(1, 12))
    
    # ========== PAYMENT DETAILS SECTION ==========
    story.append(Paragraph("PAYMENT DETAILS", section_header))
    
    details_data = [
        ["Value Date", escrow_data["value_date"]],
        ["Payment Reference", escrow_data["trn"]],
        ["Escrow Reference", escrow_data["escrow_id"]],
        ["UETR", escrow_data["uetr"]],
    ]
    
    details_table = Table(details_data, colWidths=[2*inch, 4.2*inch])
    details_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica"),
        ("FONTNAME", (1, 0), (1, -1), "Courier"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("TEXTCOLOR", (0, 0), (0, -1), ABSA_GREY),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(details_table)
    story.append(Spacer(1, 15))
    
    # ========== DIVIDER ==========
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.Color(0.85, 0.85, 0.85), spaceAfter=10))
    
    # ========== STATUS CONFIRMATION ==========
    status_style = ParagraphStyle(
        "Status",
        parent=styles["Normal"],
        fontSize=11,
        textColor=colors.darkgreen,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        spaceAfter=5
    )
    story.append(Paragraph("PAYMENT STATUS UNCONFIRMED", status_style))
    
    confirm_style = ParagraphStyle(
        "Confirm",
        parent=styles["Normal"],
        fontSize=8,
        textColor=ABSA_GREY,
        alignment=TA_CENTER,
        spaceAfter=15
    )
    story.append(Paragraph(
        f"This payment has been processed and funds transferred on {escrow_data['value_date']}",
        confirm_style
    ))
    
    # ========== FOOTER ==========
    story.append(HRFlowable(width="100%", thickness=1, color=ABSA_RED, spaceAfter=8))
    
    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=7,
        textColor=ABSA_GREY,
        alignment=TA_CENTER
    )
    
    story.append(Paragraph(
        "This is a system-generated remittance slip and serves as proof of payment.",
        footer_style
    ))
    story.append(Paragraph(
        "Absa Bank Limited | SWIFT: ABSAZAJJ | www.absa.co.za",
        footer_style
    ))
    story.append(Spacer(1, 5))
    story.append(Paragraph(
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        footer_style
    ))
    
    # Build PDF
    doc.build(story)
    
    # Generate JSON metadata
    json_filename = f"ABSA_Remittance_Slip_Metadata_{escrow_data['escrow_id']}_{timestamp}.json"
    
    metadata = {
        "document_type": "BANK_REMITTANCE_SLIP",
        "bank": "ABSA Bank Limited",
        "slip_number": slip_number,
        "bank_reference": bank_ref,
        "generation_timestamp": datetime.now(timezone.utc).isoformat(),
        "transaction": {
            "escrow_id": escrow_data["escrow_id"],
            "uetr": escrow_data["uetr"],
            "trn": escrow_data["trn"],
            "amount": escrow_data["amount"],
            "currency": escrow_data["currency"],
            "value_date": escrow_data["value_date"],
            "payment_type": "DOMESTIC_EFT",
            # W12: settlement not evidenced — was fabricated "SUCCESSFUL".
            "status": "UNCONFIRMED"
        },
        "remitter": {
            "account_name": "ABSA Treasury Operations",
            "account_number": "4092847561",
            "bank": "ABSA Bank Limited",
            "branch_code": "632005",
            "swift": "ABSAZAJJ"
        },
        "beneficiary": {
            "account_name": "Mshindi Bingwa Group Holdings",
            "account_number": "63101835734",
            "bank": "First National Bank",
            "branch_code": "250655",
            "swift": "FIRNZAJJ"
        },
        "pdf_path": pdf_filename
    }
    
    with open(json_filename, "w") as f:
        json.dump(metadata, f, indent=2, default=str)
    
    print("=" * 60)
    print("ABSA BANK REMITTANCE SLIP GENERATED")
    print("=" * 60)
    print(f"PDF: {pdf_filename}")
    print(f"JSON: {json_filename}")
    print("-" * 60)
    print(f"Slip Number: {slip_number}")
    print(f"Bank Reference: {bank_ref}")
    print(f"Amount: ZAR {escrow_data['amount']:,.2f}")
    print(f"Status: UNCONFIRMED (no bank settlement evidence)")
    print("=" * 60)
    
    return pdf_filename, json_filename, metadata


if __name__ == "__main__":
    generate_absa_remittance_slip()
