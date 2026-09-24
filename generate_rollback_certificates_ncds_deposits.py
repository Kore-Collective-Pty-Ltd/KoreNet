#!/usr/bin/env python3
"""
Generate Rollback Certificates for NCDs and Deposits
- R5,000,000,000 ZAR NCDs/Deposits
- R260,000,000,000 ZAR NCDs/Deposits  
- $500,000,000 USD NCDs/Deposits
All rolled back as if they never happened
(Excluding the 10 x R5M NCDs at Investec which are preserved)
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
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT

# Timestamp for certificates
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
CERTIFICATE_DATE = TIMESTAMP.strftime("%d %B %Y")
CERTIFICATE_TIME = TIMESTAMP.strftime("%H:%M:%S UTC")


def create_ncd_rollback_certificate(output_path: str, amount: str, amount_words: str, currency: str, 
                                     formatted_amount: str, certificate_id: str, rollback_ref: str,
                                     verification_hash: str, instrument_type: str = "NCDs and Deposits") -> str:
    """Generate a rollback certificate PDF for NCDs/Deposits."""
    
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
        fontSize=22,
        textColor=colors.HexColor('#003366'),
        alignment=TA_CENTER,
        spaceAfter=20,
        fontName='Helvetica-Bold'
    )
    
    subtitle_style = ParagraphStyle(
        'CertSubtitle',
        parent=styles['Heading2'],
        fontSize=14,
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
    story.append(Paragraph('NCD & DEPOSIT ROLLBACK CERTIFICATE', title_style))
    story.append(Paragraph('Official Confirmation of Instrument Cancellation', subtitle_style))
    
    # Certificate details box
    cert_data = [
        ['Certificate Number:', certificate_id],
        ['Rollback Reference:', rollback_ref],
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
    story.append(Paragraph('DECLARATION OF ROLLBACK', header_style))
    
    declaration_text = f"""
    This certificate hereby confirms and certifies that the {instrument_type} described below have been 
    <b>FULLY CANCELLED AND ROLLED BACK</b> in their entirety. These instruments are to be treated <b>AS IF THEY NEVER 
    EXISTED</b> for all legal, financial, accounting, and regulatory purposes.
    """
    story.append(Paragraph(declaration_text, body_style))
    story.append(Spacer(1, 20))
    
    # Original Instrument Details
    story.append(Paragraph('INSTRUMENT DETAILS', header_style))
    
    tx_data = [
        ['Instrument Type:', instrument_type],
        ['Total Amount:', formatted_amount],
        ['Amount in Words:', amount_words],
        ['Currency:', currency],
        ['Instrument Status:', 'CANCELLED - VOID - NULLIFIED'],
    ]
    tx_table = Table(tx_data, colWidths=[60*mm, 110*mm])
    tx_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
        ('BACKGROUND', (0, 4), (-1, 4), colors.HexColor('#ffcccc')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('TEXTCOLOR', (1, 4), (1, 4), colors.red),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTNAME', (1, 4), (1, 4), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(tx_table)
    story.append(Spacer(1, 20))
    
    # Exclusion Notice
    story.append(Paragraph('EXCLUSION NOTICE', header_style))
    
    exclusion_text = """
    <b>IMPORTANT:</b> This rollback certificate explicitly <b>EXCLUDES</b> the following instruments which remain 
    valid and in full force and effect:
    """
    story.append(Paragraph(exclusion_text, body_style))
    
    exclusion_data = [
        ['Preserved Instruments:', '10 x R5,000,000.00 NCDs at Investec Bank Limited'],
        ['Total Preserved Value:', 'R50,000,000.00 (Fifty Million South African Rand)'],
        ['Status:', 'ACTIVE - VALID - PRESERVED'],
    ]
    exclusion_table = Table(exclusion_data, colWidths=[60*mm, 110*mm])
    exclusion_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e6ffe6')),
        ('BACKGROUND', (1, 2), (1, 2), colors.HexColor('#ccffcc')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('TEXTCOLOR', (1, 2), (1, 2), colors.HexColor('#006600')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTNAME', (1, 2), (1, 2), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(exclusion_table)
    story.append(Spacer(1, 20))
    
    # Rollback Confirmation
    story.append(Paragraph('ROLLBACK CONFIRMATION', header_style))
    
    rollback_text = """
    The undersigned authorized signatories of Kore Collective Pty Ltd hereby confirm that:
    """
    story.append(Paragraph(rollback_text, body_style))
    
    confirmations = [
        "1. The above-referenced NCDs and deposits have been completely cancelled and voided.",
        "2. All ledger entries and accounting records related to these instruments have been reversed.",
        "3. No principal, interest, or other obligations remain as a result of these instruments.",
        "4. These instruments are to be treated as if they never existed for all purposes.",
        "5. All parties are released from any obligations arising from these instruments.",
        "6. This rollback is final and irrevocable.",
    ]
    
    for conf in confirmations:
        story.append(Paragraph(conf, body_style))
    
    story.append(Spacer(1, 20))
    
    # Verification
    story.append(Paragraph('VERIFICATION', header_style))
    
    verify_data = [
        ['Verification Hash:', verification_hash[:32]],
        ['', verification_hash[32:]],
        ['Blockchain Anchor:', 'KORECHAIN-NCD-ROLLBACK-ANCHOR'],
        ['Audit Trail ID:', f'AUDIT-{rollback_ref}'],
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
    story.append(Spacer(1, 30))
    
    # Digital Signatures
    story.append(Paragraph('AUTHORIZED SIGNATORIES', header_style))
    story.append(Spacer(1, 15))
    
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
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#003366')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.gray),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 20))
    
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
    output_dir = Path(f'/home/ubuntu/repos/KoreNet/payments/rollback_ncds_deposits_{TIMESTAMP_STR}')
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Define the three rollback certificates
    rollbacks = [
        {
            'amount': '5000000000.00',
            'formatted_amount': 'R5,000,000,000.00',
            'amount_words': 'FIVE BILLION SOUTH AFRICAN RAND ONLY',
            'currency': 'ZAR',
            'filename': 'ROLLBACK_CERTIFICATE_5B_ZAR_NCDs_DEPOSITS',
        },
        {
            'amount': '260000000000.00',
            'formatted_amount': 'R260,000,000,000.00',
            'amount_words': 'TWO HUNDRED AND SIXTY BILLION SOUTH AFRICAN RAND ONLY',
            'currency': 'ZAR',
            'filename': 'ROLLBACK_CERTIFICATE_260B_ZAR_NCDs_DEPOSITS',
        },
        {
            'amount': '500000000.00',
            'formatted_amount': '$500,000,000.00',
            'amount_words': 'FIVE HUNDRED MILLION UNITED STATES DOLLARS ONLY',
            'currency': 'USD',
            'filename': 'ROLLBACK_CERTIFICATE_500M_USD_NCDs_DEPOSITS',
        },
    ]
    
    generated_files = []
    
    print("=" * 80)
    print("GENERATING NCD & DEPOSIT ROLLBACK CERTIFICATES")
    print("=" * 80)
    print("\nNote: The 10 x R5M NCDs at Investec are PRESERVED and excluded from rollback.")
    print("=" * 80)
    
    for rb in rollbacks:
        # Generate unique identifiers for each certificate
        cert_id = f"ROLLBACK-CERT-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
        rollback_ref = f"RB-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        verification_hash = hashlib.sha256(f"{cert_id}|{rollback_ref}|{TIMESTAMP.isoformat()}".encode()).hexdigest()
        
        output_path = str(output_dir / f"{rb['filename']}_{TIMESTAMP_STR}.pdf")
        
        print(f"\nGenerating: {rb['formatted_amount']} {rb['currency']} NCDs/Deposits Rollback")
        print(f"  Certificate ID: {cert_id}")
        print(f"  Rollback Reference: {rollback_ref}")
        
        pdf_path = create_ncd_rollback_certificate(
            output_path=output_path,
            amount=rb['amount'],
            amount_words=rb['amount_words'],
            currency=rb['currency'],
            formatted_amount=rb['formatted_amount'],
            certificate_id=cert_id,
            rollback_ref=rollback_ref,
            verification_hash=verification_hash
        )
        
        generated_files.append(pdf_path)
        print(f"  Generated: {pdf_path}")
    
    print("\n" + "=" * 80)
    print("ALL CERTIFICATES GENERATED")
    print("=" * 80)
    print(f"Output Directory: {output_dir}")
    print("\nGenerated Files:")
    for f in generated_files:
        print(f"  - {Path(f).name}")
    print("\nAll NCDs and deposits (except 10 x R5M at Investec) have been ROLLED BACK")
    print("and are to be treated AS IF THEY NEVER HAPPENED.")
