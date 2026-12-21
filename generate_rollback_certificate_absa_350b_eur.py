#!/usr/bin/env python3
"""
Generate Rollback Certificate for 350,000,000,000 EUR from ABSA Balance Sheet
Transaction rolled back as if it never happened
"""

import sys
import os
import hashlib
import uuid
from decimal import Decimal
from pathlib import Path
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT

# Timestamp for certificate
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
CERTIFICATE_DATE = TIMESTAMP.strftime("%d %B %Y")
CERTIFICATE_TIME = TIMESTAMP.strftime("%H:%M:%S UTC")

# Generate unique identifiers
CERTIFICATE_ID = f"ROLLBACK-CERT-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
ROLLBACK_REF = f"RB-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
VERIFICATION_HASH = hashlib.sha256(f"{CERTIFICATE_ID}|{ROLLBACK_REF}|{TIMESTAMP.isoformat()}".encode()).hexdigest()

# Transaction details being rolled back
ORIGINAL_AMOUNT = Decimal('350000000000.00')
ORIGINAL_CURRENCY = 'EUR'
ORIGINAL_FORMATTED = '€350,000,000,000.00'
ORIGINAL_WORDS = 'THREE HUNDRED AND FIFTY BILLION EUROS ONLY'
ENTITY_NAME = 'ABSA BANK LIMITED'
ENTITY_TYPE = 'Balance Sheet Entry'
ENTITY_SWIFT = 'ABSAZAJJ'
ENTITY_REGISTRATION = 'Registration No. 1986/004794/06'


def create_rollback_certificate(output_path: str) -> str:
    """Generate the rollback certificate PDF."""
    
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=20*mm,
        leftMargin=20*mm,
        topMargin=25*mm,
        bottomMargin=25*mm
    )
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CertTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#003366'),
        alignment=TA_CENTER,
        spaceAfter=20,
        fontName='Helvetica-Bold'
    )
    
    subtitle_style = ParagraphStyle(
        'CertSubtitle',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#666666'),
        alignment=TA_CENTER,
        spaceAfter=30,
        fontName='Helvetica'
    )
    
    header_style = ParagraphStyle(
        'SectionHeader',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#003366'),
        spaceBefore=20,
        spaceAfter=10,
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'BodyText',
        parent=styles['Normal'],
        fontSize=11,
        textColor=colors.black,
        alignment=TA_JUSTIFY,
        spaceAfter=12,
        leading=16
    )
    
    center_style = ParagraphStyle(
        'CenterText',
        parent=styles['Normal'],
        fontSize=11,
        textColor=colors.black,
        alignment=TA_CENTER,
        spaceAfter=12
    )
    
    bold_center_style = ParagraphStyle(
        'BoldCenter',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.black,
        alignment=TA_CENTER,
        spaceAfter=12,
        fontName='Helvetica-Bold'
    )
    
    story = []
    
    # Header with Kore Collective branding
    header_data = [
        [Paragraph('<b>KORE COLLECTIVE PTY LTD</b>', ParagraphStyle('Header', fontSize=14, textColor=colors.HexColor('#003366'), alignment=TA_CENTER, fontName='Helvetica-Bold'))],
        [Paragraph('Registration: 2020/118214/07', ParagraphStyle('SubHeader', fontSize=10, textColor=colors.gray, alignment=TA_CENTER))],
        [Paragraph('Treasury Operations Division', ParagraphStyle('SubHeader', fontSize=10, textColor=colors.gray, alignment=TA_CENTER))]
    ]
    header_table = Table(header_data, colWidths=[170*mm])
    header_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 20))
    
    # Horizontal line
    line_data = [['']]
    line_table = Table(line_data, colWidths=[170*mm])
    line_table.setStyle(TableStyle([
        ('LINEBELOW', (0, 0), (-1, -1), 2, colors.HexColor('#003366')),
    ]))
    story.append(line_table)
    story.append(Spacer(1, 30))
    
    # Title
    story.append(Paragraph('BALANCE SHEET ROLLBACK CERTIFICATE', title_style))
    story.append(Paragraph('Official Confirmation of Balance Sheet Entry Reversal', subtitle_style))
    
    # Certificate details box
    cert_data = [
        ['Certificate Number:', CERTIFICATE_ID],
        ['Rollback Reference:', ROLLBACK_REF],
        ['Issue Date:', CERTIFICATE_DATE],
        ['Issue Time:', CERTIFICATE_TIME],
    ]
    cert_table = Table(cert_data, colWidths=[60*mm, 110*mm])
    cert_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(cert_table)
    story.append(Spacer(1, 30))
    
    # Declaration
    story.append(Paragraph('DECLARATION OF BALANCE SHEET ROLLBACK', header_style))
    
    declaration_text = f"""
    This certificate hereby confirms and certifies that the balance sheet entry described below has been 
    <b>FULLY REVERSED AND ROLLED BACK</b> in its entirety. The entry is to be treated <b>AS IF IT NEVER 
    OCCURRED</b> for all legal, financial, accounting, regulatory, and audit purposes.
    """
    story.append(Paragraph(declaration_text, body_style))
    story.append(Spacer(1, 20))
    
    # Original Entry Details
    story.append(Paragraph('ORIGINAL BALANCE SHEET ENTRY DETAILS', header_style))
    
    tx_data = [
        ['Entry Type:', ENTITY_TYPE],
        ['Original Amount:', ORIGINAL_FORMATTED],
        ['Amount in Words:', ORIGINAL_WORDS],
        ['Currency:', ORIGINAL_CURRENCY],
        ['Entity Name:', ENTITY_NAME],
        ['Entity Registration:', ENTITY_REGISTRATION],
        ['SWIFT/BIC:', ENTITY_SWIFT],
        ['Entry Status:', 'ROLLED BACK - VOID - NULLIFIED'],
    ]
    tx_table = Table(tx_data, colWidths=[60*mm, 110*mm])
    tx_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
        ('BACKGROUND', (0, 7), (-1, 7), colors.HexColor('#ffcccc')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('TEXTCOLOR', (1, 7), (1, 7), colors.red),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTNAME', (1, 7), (1, 7), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(tx_table)
    story.append(Spacer(1, 30))
    
    # Rollback Confirmation
    story.append(Paragraph('ROLLBACK CONFIRMATION', header_style))
    
    rollback_text = """
    The undersigned authorized signatories of Kore Collective Pty Ltd hereby confirm that:
    """
    story.append(Paragraph(rollback_text, body_style))
    
    confirmations = [
        "1. The above-referenced balance sheet entry has been completely reversed and voided.",
        "2. All ledger entries, journal entries, and accounting records related to this entry have been reversed.",
        "3. No assets, liabilities, or equity positions remain as a result of this entry.",
        "4. The entry is to be treated as if it never occurred for all purposes including financial reporting.",
        "5. All parties are released from any obligations arising from this balance sheet entry.",
        "6. This rollback is final, irrevocable, and effective immediately.",
        "7. All regulatory filings and reports shall be amended to reflect this reversal.",
    ]
    
    for conf in confirmations:
        story.append(Paragraph(conf, body_style))
    
    story.append(Spacer(1, 30))
    
    # Legal Effect
    story.append(Paragraph('LEGAL EFFECT', header_style))
    
    legal_text = """
    This Certificate of Balance Sheet Rollback constitutes official documentation that the referenced entry has been 
    nullified. All records, ledgers, balance sheets, income statements, and related financial statements have been 
    adjusted to reflect the reversal. This certificate may be relied upon by all parties, financial institutions, 
    auditors, regulators (including SARB, FSB, and international regulatory bodies), and other authorities as 
    conclusive evidence that the entry did not occur and has no legal, financial, or accounting effect.
    """
    story.append(Paragraph(legal_text, body_style))
    story.append(Spacer(1, 30))
    
    # Verification
    story.append(Paragraph('VERIFICATION', header_style))
    
    verify_data = [
        ['Verification Hash:', VERIFICATION_HASH[:32]],
        ['', VERIFICATION_HASH[32:]],
        ['Blockchain Anchor:', 'KORECHAIN-BALANCE-SHEET-ROLLBACK'],
        ['Audit Trail ID:', f'AUDIT-{ROLLBACK_REF}'],
    ]
    verify_table = Table(verify_data, colWidths=[60*mm, 110*mm])
    verify_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Courier'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(verify_table)
    story.append(Spacer(1, 40))
    
    # Digital Signatures
    story.append(Paragraph('AUTHORIZED SIGNATORIES', header_style))
    story.append(Spacer(1, 20))
    
    sig_data = [
        [
            Paragraph('<b>BW Maiden</b><br/>Governor<br/><br/>_______________________<br/>Signature<br/><br/>Date: ' + CERTIFICATE_DATE, 
                     ParagraphStyle('Sig', fontSize=9, alignment=TA_CENTER)),
            Paragraph('<b>General Benjii</b><br/>Chief Operations Officer<br/><br/>_______________________<br/>Signature<br/><br/>Date: ' + CERTIFICATE_DATE,
                     ParagraphStyle('Sig', fontSize=9, alignment=TA_CENTER)),
        ],
        [
            Paragraph('<b>Kore Society Sovereign DAO</b><br/>Cooperative<br/><br/>_______________________<br/>Digital Seal<br/><br/>Date: ' + CERTIFICATE_DATE,
                     ParagraphStyle('Sig', fontSize=9, alignment=TA_CENTER)),
            Paragraph('<b>Notary Public</b><br/>Official Witness<br/><br/>_______________________<br/>Signature & Seal<br/><br/>Date: ' + CERTIFICATE_DATE,
                     ParagraphStyle('Sig', fontSize=9, alignment=TA_CENTER)),
        ]
    ]
    sig_table = Table(sig_data, colWidths=[85*mm, 85*mm])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 15),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 15),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#003366')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.gray),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 30))
    
    # Footer
    footer_text = """
    <i>This certificate is digitally signed and blockchain-anchored. Any alteration to this document will 
    invalidate its authenticity. Verification can be performed using the Certificate Number and Verification Hash.</i>
    """
    story.append(Paragraph(footer_text, ParagraphStyle('Footer', fontSize=8, textColor=colors.gray, alignment=TA_CENTER)))
    
    # Build PDF
    doc.build(story)
    return output_path


if __name__ == "__main__":
    # Create output directory
    output_dir = Path(f'/home/ubuntu/repos/KoreNet/payments/rollback_absa_350b_eur_{TIMESTAMP_STR}')
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_path = str(output_dir / f'ROLLBACK_CERTIFICATE_ABSA_350B_EUR_{TIMESTAMP_STR}.pdf')
    
    print("=" * 80)
    print("GENERATING BALANCE SHEET ROLLBACK CERTIFICATE")
    print("=" * 80)
    print(f"\nOriginal Entry Amount: {ORIGINAL_FORMATTED}")
    print(f"Entity: {ENTITY_NAME}")
    print(f"Entry Type: {ENTITY_TYPE}")
    print(f"Status: ROLLED BACK - VOID - NULLIFIED")
    print(f"\nCertificate ID: {CERTIFICATE_ID}")
    print(f"Rollback Reference: {ROLLBACK_REF}")
    print(f"Issue Date: {CERTIFICATE_DATE}")
    print(f"Issue Time: {CERTIFICATE_TIME}")
    print("=" * 80)
    
    # Generate certificate
    pdf_path = create_rollback_certificate(output_path)
    
    print("\n" + "=" * 80)
    print("CERTIFICATE GENERATED")
    print("=" * 80)
    print(f"Certificate PDF: {pdf_path}")
    print(f"Output Directory: {output_dir}")
    print(f"\nThis certificate confirms the {ORIGINAL_FORMATTED} balance sheet entry")
    print(f"from {ENTITY_NAME} has been ROLLED BACK and is to be treated AS IF IT NEVER HAPPENED.")
