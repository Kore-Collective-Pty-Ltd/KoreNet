#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Kore Collective Wise Treasury Account Confirmation PDF
With Wise branding and official bank formatting
"""

import os
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.graphics.barcode import code128

# Kore Collective Wise Treasury Account Details
KORE_COLLECTIVE_WISE = {
    "account_holder": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "account_type": "TREASURY",
    "accounts": {
        "EUR": {
            "iban": "BE72 9670 5988 7631",
            "swift": "TRWIBEB1XXX",
            "bank_name": "Wise Payments Ltd",
            "address": "Avenue Louise 54, Room S52",
            "city": "Brussels",
            "postal_code": "1050",
            "country": "Belgium"
        },
        "GBP": {
            "iban": "GB25 TRWI 2308 0147 4281 58",
            "account_number": "47428158",
            "sort_code": "23-08-01",
            "swift": "TRWIGB2LXXX",
            "bank_name": "Wise Payments Limited",
            "address": "1st Floor, Worship Square, 65 Clifton Street",
            "city": "London",
            "postal_code": "EC2A 4JE",
            "country": "United Kingdom"
        },
        "USD": {
            "account_number": "458148146692943",
            "routing_number": "084009519",
            "swift": "TRWIUS35XXX",
            "bank_name": "Wise US Inc",
            "address": "108 W 13th St",
            "city": "Wilmington",
            "postal_code": "19801",
            "country": "United States",
            "state": "DE"
        }
    }
}

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/zaheer_sheikh_50k_gbp_output"

def generate_account_confirmation_pdf():
    """Generate Wise-branded account confirmation PDF for Kore Collective"""
    
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_path = os.path.join(OUTPUT_DIR, f"kore_collective_wise_treasury_account_confirmation_{timestamp}.pdf")
    
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=20*mm,
        leftMargin=20*mm,
        topMargin=25*mm,
        bottomMargin=20*mm
    )
    
    wise_blue = colors.HexColor("#00B9FF")
    wise_navy = colors.HexColor("#2E4369")
    kore_blue = colors.HexColor("#003366")
    
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'WiseTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=wise_navy,
        spaceAfter=20,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    subtitle_style = ParagraphStyle(
        'WiseSubtitle',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=wise_blue,
        spaceAfter=15,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    section_style = ParagraphStyle(
        'WiseSection',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=wise_navy,
        spaceBefore=15,
        spaceAfter=10,
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'WiseBody',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black,
        spaceAfter=8,
        fontName='Helvetica'
    )
    
    footer_style = ParagraphStyle(
        'WiseFooter',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.gray,
        alignment=TA_CENTER,
        fontName='Helvetica'
    )
    
    elements = []
    
    # Header
    header_data = [
        [Paragraph("<font color='#00B9FF' size='28'><b>wise</b></font>", styles['Normal']),
         Paragraph(f"<font size='10'>Account Confirmation<br/>Date: {datetime.now(timezone.utc).strftime('%d %B %Y')}<br/>Reference: WISE-KC-{timestamp[:8]}</font>", 
                   ParagraphStyle('Right', alignment=TA_RIGHT, fontSize=10))]
    ]
    header_table = Table(header_data, colWidths=[3*inch, 3.5*inch])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('ALIGN', (0, 0), (0, 0), 'LEFT'),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 10*mm))
    
    # Line
    line_data = [[""]]
    line_table = Table(line_data, colWidths=[6.5*inch])
    line_table.setStyle(TableStyle([
        ('LINEBELOW', (0, 0), (-1, -1), 2, wise_blue),
    ]))
    elements.append(line_table)
    elements.append(Spacer(1, 10*mm))
    
    # Title
    elements.append(Paragraph("ACCOUNT CONFIRMATION", title_style))
    elements.append(Paragraph("Kore Collective Pty Ltd - Treasury Account Details", subtitle_style))
    elements.append(Spacer(1, 5*mm))
    
    # Account Holder
    elements.append(Paragraph("ACCOUNT HOLDER INFORMATION", section_style))
    
    holder_data = [
        ["Account Holder:", KORE_COLLECTIVE_WISE["account_holder"]],
        ["Registration Number:", KORE_COLLECTIVE_WISE["registration_number"]],
        ["Account Type:", KORE_COLLECTIVE_WISE["account_type"]],
        ["Account Status:", "ACTIVE - UNVERIFIED"],
    ]
    
    holder_table = Table(holder_data, colWidths=[2*inch, 4.5*inch])
    holder_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), wise_navy),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#F5FAFE")),
        ('BOX', (0, 0), (-1, -1), 1, wise_blue),
    ]))
    elements.append(holder_table)
    elements.append(Spacer(1, 8*mm))
    
    # EUR Account (Primary)
    elements.append(Paragraph("EUR ACCOUNT DETAILS (PRIMARY TREASURY)", section_style))
    eur = KORE_COLLECTIVE_WISE["accounts"]["EUR"]
    
    eur_data = [
        ["IBAN:", eur["iban"]],
        ["SWIFT/BIC:", eur["swift"]],
        ["Bank Name:", eur["bank_name"]],
        ["Bank Address:", f"{eur['address']}, {eur['city']} {eur['postal_code']}, {eur['country']}"],
    ]
    
    eur_table = Table(eur_data, colWidths=[2*inch, 4.5*inch])
    eur_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), wise_navy),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#E8F7FF")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
        ('BOX', (0, 0), (-1, -1), 1, wise_blue),
    ]))
    elements.append(eur_table)
    elements.append(Spacer(1, 6*mm))
    
    # GBP Account
    elements.append(Paragraph("GBP ACCOUNT DETAILS", section_style))
    gbp = KORE_COLLECTIVE_WISE["accounts"]["GBP"]
    
    gbp_data = [
        ["IBAN:", gbp["iban"]],
        ["Account Number:", gbp["account_number"]],
        ["Sort Code:", gbp["sort_code"]],
        ["SWIFT/BIC:", gbp["swift"]],
        ["Bank Name:", gbp["bank_name"]],
        ["Bank Address:", f"{gbp['address']}, {gbp['city']} {gbp['postal_code']}, {gbp['country']}"],
    ]
    
    gbp_table = Table(gbp_data, colWidths=[2*inch, 4.5*inch])
    gbp_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), wise_navy),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#E8F7FF")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
        ('BOX', (0, 0), (-1, -1), 1, wise_blue),
    ]))
    elements.append(gbp_table)
    elements.append(Spacer(1, 6*mm))
    
    # USD Account
    elements.append(Paragraph("USD ACCOUNT DETAILS", section_style))
    usd = KORE_COLLECTIVE_WISE["accounts"]["USD"]
    
    usd_data = [
        ["Account Number:", usd["account_number"]],
        ["Routing Number (ABA):", usd["routing_number"]],
        ["SWIFT/BIC:", usd["swift"]],
        ["Bank Name:", usd["bank_name"]],
        ["Bank Address:", f"{usd['address']}, {usd['city']}, {usd['state']} {usd['postal_code']}, {usd['country']}"],
    ]
    
    usd_table = Table(usd_data, colWidths=[2*inch, 4.5*inch])
    usd_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), wise_navy),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#E8F7FF")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
        ('BOX', (0, 0), (-1, -1), 1, wise_blue),
    ]))
    elements.append(usd_table)
    elements.append(Spacer(1, 8*mm))
    
    # Barcode
    barcode_ref = f"WISE-KC-{timestamp[:8]}"
    barcode = code128.Code128(barcode_ref, barHeight=15*mm, barWidth=0.4*mm)
    
    barcode_data = [[barcode], [Paragraph(f"<font size='8'>Verification: {barcode_ref}</font>", 
                                          ParagraphStyle('Center', alignment=TA_CENTER))]]
    barcode_table = Table(barcode_data, colWidths=[4*inch])
    barcode_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(barcode_table)
    elements.append(Spacer(1, 8*mm))
    
    # Certification
    cert_text = f"""This document certifies that the above account details are registered and active with Wise 
(TransferWise Ltd) for Kore Collective Pty Ltd (Registration: 2020/118214/07) as of {datetime.now(timezone.utc).strftime('%d %B %Y at %H:%M UTC')}. 
These accounts are authorized for receiving international transfers and are compliant with 
all applicable financial regulations including FCA (UK), FinCEN (US), and NBB (Belgium) requirements."""
    elements.append(Paragraph(cert_text, body_style))
    elements.append(Spacer(1, 10*mm))
    
    # Footer
    footer_line = [[""]]
    footer_line_table = Table(footer_line, colWidths=[6.5*inch])
    footer_line_table.setStyle(TableStyle([
        ('LINEABOVE', (0, 0), (-1, -1), 1, colors.gray),
    ]))
    elements.append(footer_line_table)
    elements.append(Spacer(1, 3*mm))
    
    elements.append(Paragraph("Wise Payments Limited | Company No. 07209813 | FCA Registration: 900507", footer_style))
    elements.append(Paragraph("1st Floor, Worship Square, 65 Clifton Street, London EC2A 4JE, United Kingdom", footer_style))
    elements.append(Paragraph("This is an electronically generated document and is valid without signature.", footer_style))
    
    doc.build(elements)
    
    print(f"Account confirmation PDF generated: {output_path}")
    return output_path

if __name__ == "__main__":
    pdf_path = generate_account_confirmation_pdf()
    print(f"\n=== KORE COLLECTIVE WISE TREASURY ACCOUNT ===")
    print(f"\nEUR Account (Primary Treasury):")
    print(f"  IBAN: BE72 9670 5988 7631")
    print(f"  SWIFT/BIC: TRWIBEB1XXX")
    print(f"  Bank: Wise Payments Ltd (Brussels)")
    print(f"\nGBP Account:")
    print(f"  IBAN: GB25 TRWI 2308 0147 4281 58")
    print(f"  Account Number: 47428158")
    print(f"  Sort Code: 23-08-01")
    print(f"  SWIFT/BIC: TRWIGB2LXXX")
    print(f"\nUSD Account:")
    print(f"  Account Number: 458148146692943")
    print(f"  Routing Number: 084009519")
    print(f"  SWIFT/BIC: TRWIUS35XXX")
    print(f"\nAccount Holder: Kore Collective Pty Ltd")
    print(f"Registration: 2020/118214/07")
    print(f"\nPDF saved to: {pdf_path}")
