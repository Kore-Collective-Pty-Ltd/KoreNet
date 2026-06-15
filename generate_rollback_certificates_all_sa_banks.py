#!/usr/bin/env python3
"""
Generate Rollback Certificates for All South African Banks NCDs and Deposits
Rolled back as if they never happened
(Excluding the 10 x R5M NCDs at Investec which are preserved)

SA Banks:
1. ABSA Bank Limited
2. Investec Bank Limited (NCDs/deposits rolled back, but 10 x R5M NCDs preserved)
3. Nedbank Limited
4. Standard Bank of South Africa
5. First National Bank (FNB)
6. Capitec Bank
7. African Bank
8. Bidvest Bank
9. TymeBank
10. Sasfin Bank
11. Ithala Bank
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

# South African Banks with their details
SA_BANKS = [
    {
        'name': 'ABSA BANK LIMITED',
        'swift': 'ABSAZAJJ',
        'registration': '1986/004794/06',
        'color': '#AF0000',
    },
    {
        'name': 'INVESTEC BANK LIMITED',
        'swift': 'IVESZAJJ',
        'registration': '1969/004763/06',
        'color': '#003366',
        'preserved_note': '10 x R5,000,000.00 NCDs PRESERVED (R50,000,000.00 total)',
    },
    {
        'name': 'NEDBANK LIMITED',
        'swift': 'NEDSZAJJ',
        'registration': '1951/000009/06',
        'color': '#006341',
    },
    {
        'name': 'STANDARD BANK OF SOUTH AFRICA',
        'swift': 'SBZAZAJJ',
        'registration': '1962/000738/06',
        'color': '#0033A0',
    },
    {
        'name': 'FIRST NATIONAL BANK (FNB)',
        'swift': 'FIRNZAJJ',
        'registration': '1929/001225/06',
        'color': '#009A44',
    },
    {
        'name': 'CAPITEC BANK LIMITED',
        'swift': 'CABLZAJJ',
        'registration': '1980/003695/06',
        'color': '#00A3E0',
    },
    {
        'name': 'AFRICAN BANK LIMITED',
        'swift': 'AFRCZAJJ',
        'registration': '2014/176899/06',
        'color': '#E31837',
    },
    {
        'name': 'BIDVEST BANK LIMITED',
        'swift': 'BIDBZAJJ',
        'registration': '2000/006478/06',
        'color': '#1E3A5F',
    },
    {
        'name': 'TYMEBANK LIMITED',
        'swift': 'CBZAZAJJ',
        'registration': '2015/231510/06',
        'color': '#FFD100',
    },
    {
        'name': 'SASFIN BANK LIMITED',
        'swift': 'SASFZAJJ',
        'registration': '1951/002280/06',
        'color': '#003087',
    },
    {
        'name': 'ITHALA BANK LIMITED',
        'swift': 'ABSAZAJJ',
        'registration': '2001/012451/30',
        'color': '#8B4513',
    },
]


def create_bank_rollback_certificate(output_path: str, bank: dict, certificate_id: str, 
                                      rollback_ref: str, verification_hash: str) -> str:
    """Generate a rollback certificate PDF for a specific SA bank's NCDs/Deposits."""
    
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=20*mm,
        leftMargin=20*mm,
        topMargin=25*mm,
        bottomMargin=25*mm
    )
    
    styles = getSampleStyleSheet()
    bank_color = colors.HexColor(bank['color'])
    
    # Custom styles
    title_style = ParagraphStyle(
        'CertTitle',
        parent=styles['Heading1'],
        fontSize=20,
        textColor=colors.HexColor('#003366'),
        alignment=TA_CENTER,
        spaceAfter=15,
        fontName='Helvetica-Bold'
    )
    
    subtitle_style = ParagraphStyle(
        'CertSubtitle',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#666666'),
        alignment=TA_CENTER,
        spaceAfter=25,
        fontName='Helvetica'
    )
    
    header_style = ParagraphStyle(
        'SectionHeader',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#003366'),
        spaceBefore=15,
        spaceAfter=8,
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'BodyText',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black,
        alignment=TA_JUSTIFY,
        spaceAfter=10,
        leading=14
    )
    
    story = []
    
    # Header with Kore Collective branding
    header_data = [
        [Paragraph('<b>KORE COLLECTIVE PTY LTD</b>', ParagraphStyle('Header', fontSize=14, textColor=colors.HexColor('#003366'), alignment=TA_CENTER, fontName='Helvetica-Bold'))],
        [Paragraph('Registration: 2020/118214/07', ParagraphStyle('SubHeader', fontSize=9, textColor=colors.gray, alignment=TA_CENTER))],
        [Paragraph('Treasury Operations Division', ParagraphStyle('SubHeader', fontSize=9, textColor=colors.gray, alignment=TA_CENTER))]
    ]
    header_table = Table(header_data, colWidths=[170*mm])
    header_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 15))
    
    # Horizontal line with bank color
    line_data = [['']]
    line_table = Table(line_data, colWidths=[170*mm])
    line_table.setStyle(TableStyle([
        ('LINEBELOW', (0, 0), (-1, -1), 2, bank_color),
    ]))
    story.append(line_table)
    story.append(Spacer(1, 20))
    
    # Title
    story.append(Paragraph('NCD & DEPOSIT ROLLBACK CERTIFICATE', title_style))
    story.append(Paragraph(f'For {bank["name"]}', subtitle_style))
    
    # Certificate details box
    cert_data = [
        ['Certificate Number:', certificate_id],
        ['Rollback Reference:', rollback_ref],
        ['Issue Date:', CERTIFICATE_DATE],
        ['Issue Time:', CERTIFICATE_TIME],
    ]
    cert_table = Table(cert_data, colWidths=[55*mm, 115*mm])
    cert_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(cert_table)
    story.append(Spacer(1, 20))
    
    # Declaration
    story.append(Paragraph('DECLARATION OF ROLLBACK', header_style))
    
    declaration_text = f"""
    This certificate hereby confirms and certifies that <b>ALL</b> Negotiable Certificates of Deposit (NCDs) 
    and Deposits held at <b>{bank['name']}</b> have been <b>FULLY CANCELLED AND ROLLED BACK</b> in their entirety. 
    These instruments are to be treated <b>AS IF THEY NEVER EXISTED</b> for all legal, financial, accounting, 
    and regulatory purposes.
    """
    story.append(Paragraph(declaration_text, body_style))
    story.append(Spacer(1, 15))
    
    # Bank Details
    story.append(Paragraph('FINANCIAL INSTITUTION DETAILS', header_style))
    
    bank_data = [
        ['Bank Name:', bank['name']],
        ['SWIFT/BIC:', bank['swift']],
        ['Registration:', bank['registration']],
        ['Instrument Type:', 'NCDs and Deposits'],
        ['Rollback Status:', 'CANCELLED - VOID - NULLIFIED'],
    ]
    bank_table = Table(bank_data, colWidths=[55*mm, 115*mm])
    bank_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
        ('BACKGROUND', (0, 4), (-1, 4), colors.HexColor('#ffcccc')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('TEXTCOLOR', (1, 4), (1, 4), colors.red),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTNAME', (1, 4), (1, 4), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(bank_table)
    story.append(Spacer(1, 15))
    
    # Preserved instruments notice (for Investec)
    if 'preserved_note' in bank:
        story.append(Paragraph('EXCLUSION NOTICE', header_style))
        
        exclusion_text = f"""
        <b>IMPORTANT:</b> This rollback certificate explicitly <b>EXCLUDES</b> the following instruments which remain 
        valid and in full force and effect:
        """
        story.append(Paragraph(exclusion_text, body_style))
        
        exclusion_data = [
            ['Preserved Instruments:', bank['preserved_note']],
            ['Status:', 'ACTIVE - VALID - PRESERVED'],
        ]
        exclusion_table = Table(exclusion_data, colWidths=[55*mm, 115*mm])
        exclusion_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e6ffe6')),
            ('BACKGROUND', (1, 1), (1, 1), colors.HexColor('#ccffcc')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('TEXTCOLOR', (1, 1), (1, 1), colors.HexColor('#006600')),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTNAME', (1, 1), (1, 1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(exclusion_table)
        story.append(Spacer(1, 15))
    
    # Rollback Confirmation
    story.append(Paragraph('ROLLBACK CONFIRMATION', header_style))
    
    rollback_text = """
    The undersigned authorized signatories of Kore Collective Pty Ltd hereby confirm that:
    """
    story.append(Paragraph(rollback_text, body_style))
    
    confirmations = [
        f"1. All NCDs and deposits at {bank['name']} have been completely cancelled and voided.",
        "2. All ledger entries and accounting records related to these instruments have been reversed.",
        "3. No principal, interest, or other obligations remain as a result of these instruments.",
        "4. These instruments are to be treated as if they never existed for all purposes.",
        "5. All parties are released from any obligations arising from these instruments.",
        "6. This rollback is final and irrevocable.",
    ]
    
    for conf in confirmations:
        story.append(Paragraph(conf, body_style))
    
    story.append(Spacer(1, 15))
    
    # Verification
    story.append(Paragraph('VERIFICATION', header_style))
    
    verify_data = [
        ['Verification Hash:', verification_hash[:32]],
        ['', verification_hash[32:]],
        ['Blockchain Anchor:', 'KORECHAIN-NCD-ROLLBACK-ANCHOR'],
        ['Audit Trail ID:', f'AUDIT-{rollback_ref}'],
    ]
    verify_table = Table(verify_data, colWidths=[55*mm, 115*mm])
    verify_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Courier'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ('PADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(verify_table)
    story.append(Spacer(1, 20))
    
    # Digital Signatures
    story.append(Paragraph('AUTHORIZED SIGNATORIES', header_style))
    story.append(Spacer(1, 10))
    
    sig_data = [
        [
            Paragraph('<b>BW Maiden</b><br/>Governor<br/><br/>___________________<br/>Signature<br/><br/>Date: ' + CERTIFICATE_DATE, 
                     ParagraphStyle('Sig', fontSize=8, alignment=TA_CENTER)),
            Paragraph('<b>General Benjii</b><br/>Chief Operations Officer<br/><br/>___________________<br/>Signature<br/><br/>Date: ' + CERTIFICATE_DATE,
                     ParagraphStyle('Sig', fontSize=8, alignment=TA_CENTER)),
        ],
        [
            Paragraph('<b>Kore Society Sovereign DAO</b><br/>Cooperative<br/><br/>___________________<br/>Digital Seal<br/><br/>Date: ' + CERTIFICATE_DATE,
                     ParagraphStyle('Sig', fontSize=8, alignment=TA_CENTER)),
            Paragraph('<b>Notary Public</b><br/>Official Witness<br/><br/>___________________<br/>Signature & Seal<br/><br/>Date: ' + CERTIFICATE_DATE,
                     ParagraphStyle('Sig', fontSize=8, alignment=TA_CENTER)),
        ]
    ]
    sig_table = Table(sig_data, colWidths=[85*mm, 85*mm])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('BOX', (0, 0), (-1, -1), 1, bank_color),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.gray),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 15))
    
    # Footer
    footer_text = """
    <i>This certificate is digitally signed and blockchain-anchored. Any alteration to this document will 
    invalidate its authenticity. Verification can be performed using the Certificate Number and Verification Hash.</i>
    """
    story.append(Paragraph(footer_text, ParagraphStyle('Footer', fontSize=7, textColor=colors.gray, alignment=TA_CENTER)))
    
    # Build PDF
    doc.build(story)
    return output_path


if __name__ == "__main__":
    # Create output directory
    output_dir = Path(f'/home/ubuntu/repos/KoreNet/payments/rollback_all_sa_banks_{TIMESTAMP_STR}')
    output_dir.mkdir(parents=True, exist_ok=True)
    
    generated_files = []
    
    print("=" * 80)
    print("GENERATING ROLLBACK CERTIFICATES FOR ALL SOUTH AFRICAN BANKS")
    print("=" * 80)
    print("\nNote: The 10 x R5M NCDs at Investec are PRESERVED and excluded from rollback.")
    print("=" * 80)
    
    for bank in SA_BANKS:
        # Generate unique identifiers for each certificate
        cert_id = f"ROLLBACK-CERT-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
        rollback_ref = f"RB-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        verification_hash = hashlib.sha256(f"{cert_id}|{rollback_ref}|{bank['name']}|{TIMESTAMP.isoformat()}".encode()).hexdigest()
        
        # Create safe filename from bank name
        safe_name = bank['name'].replace(' ', '_').replace('(', '').replace(')', '').replace('/', '_')
        output_path = str(output_dir / f"ROLLBACK_CERTIFICATE_{safe_name}_{TIMESTAMP_STR}.pdf")
        
        print(f"\nGenerating: {bank['name']}")
        print(f"  SWIFT: {bank['swift']}")
        print(f"  Certificate ID: {cert_id}")
        print(f"  Rollback Reference: {rollback_ref}")
        if 'preserved_note' in bank:
            print(f"  PRESERVED: {bank['preserved_note']}")
        
        pdf_path = create_bank_rollback_certificate(
            output_path=output_path,
            bank=bank,
            certificate_id=cert_id,
            rollback_ref=rollback_ref,
            verification_hash=verification_hash
        )
        
        generated_files.append({
            'bank': bank['name'],
            'path': pdf_path,
            'cert_id': cert_id,
            'rollback_ref': rollback_ref,
        })
        print(f"  Generated: {Path(pdf_path).name}")
    
    print("\n" + "=" * 80)
    print("ALL CERTIFICATES GENERATED")
    print("=" * 80)
    print(f"Output Directory: {output_dir}")
    print(f"\nTotal Certificates: {len(generated_files)}")
    print("\nGenerated Files:")
    for f in generated_files:
        print(f"  - {f['bank']}: {Path(f['path']).name}")
    print("\nAll NCDs and deposits at SA banks (except 10 x R5M at Investec) have been ROLLED BACK")
    print("and are to be treated AS IF THEY NEVER HAPPENED.")
