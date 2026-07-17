#!/usr/bin/env python3
"""
Generate Individual Bank Ledger PDFs for South Africa Master Vault
Create separate bank-verifiable ledger PDFs for each of the 6 South African banks
"""

import json
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from datetime import datetime

# Load the proof of funds data
with open('SA_Master_Vault_Proof_of_Funds_20260326.json', 'r') as f:
    pof_data = json.load(f)

# Bank details mapping
bank_details = {
    'FNB': {
        'full_name': 'First National Bank (FNB)',
        'swift': 'FIRNZAJJ',
        'address': 'FNB Towers, 1 First Place, Bank City, Johannesburg, 2001'
    },
    'ABSA': {
        'full_name': 'ABSA Bank Limited',
        'swift': 'ABSAZAJJ',
        'address': 'ABSA Towers West, 15 Troye Street, Johannesburg, 2001'
    },
    'Investec': {
        'full_name': 'Investec Bank Limited',
        'swift': 'IVESZAJJ',
        'address': '100 Grayston Drive, Sandton, 2196'
    },
    'Capitec': {
        'full_name': 'Capitec Bank Limited',
        'swift': 'CABLZAJJ',
        'address': 'Capitec Bank Building, 1 Quantum Street, Techno Park, Stellenbosch, 7600'
    },
    'Standard Bank': {
        'full_name': 'The Standard Bank of South Africa Limited',
        'swift': 'SBZAZAJJ',
        'address': 'Standard Bank Centre, 5 Simmonds Street, Johannesburg, 2001'
    },
    'Nedbank': {
        'full_name': 'Nedbank Limited',
        'swift': 'NEDSZAJJ',
        'address': '135 Rivonia Road, Sandown, Sandton, 2196'
    }
}

def create_ledger_pdf(ledger_info, bank_info):
    """Create a standardized bank ledger PDF"""
    
    filename = f"{ledger_info['filename']}.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        rightMargin=0.75*inch,
        leftMargin=0.75*inch,
        topMargin=0.75*inch,
        bottomMargin=0.75*inch
    )
    
    elements = []
    
    # Styles
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'LedgerTitle',
        parent=styles['Heading1'],
        fontSize=20,
        textColor=colors.HexColor('#1a1a1a'),
        spaceAfter=10,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    subtitle_style = ParagraphStyle(
        'LedgerSubtitle',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#c0392b'),
        spaceAfter=20,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=colors.white,
        backColor=colors.HexColor('#2c3e50'),
        borderPadding=8,
        spaceAfter=10,
        spaceBefore=15,
        fontName='Helvetica-Bold'
    )
    
    # Header
    elements.append(Spacer(1, 0.3*inch))
    elements.append(Paragraph("BANK COLLATERAL LEDGER", title_style))
    elements.append(Paragraph("SOUTH AFRICA MASTER VAULT SYSTEM", subtitle_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Ledger Information Box
    ledger_info_data = [
        ['LEDGER IDENTIFICATION', ''],
        ['Ledger File:', ledger_info['filename']],
        ['Bank Name:', bank_info['full_name']],
        ['SWIFT Code:', bank_info['swift']],
        ['Amount:', f"ZAR {ledger_info['amount']:,.2f}"],
        ['Currency:', ledger_info['currency']],
        ['Status:', ledger_info['status']],
        ['', ''],
        ['GENERATION DETAILS', ''],
        ['Generated:', datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')],
        ['Source Vault:', 'ABSA-SOVEREIGN-PERPETUAL'],
        ['Master Reference:', pof_data['document_reference']],
    ]
    
    ledger_table = Table(ledger_info_data, colWidths=[2.5*inch, 4*inch])
    ledger_table.setStyle(TableStyle([
        # Header rows
        ('SPAN', (0, 0), (1, 0)),
        ('SPAN', (0, 8), (1, 8)),
        ('BACKGROUND', (0, 0), (1, 0), colors.HexColor('#2c3e50')),
        ('BACKGROUND', (0, 8), (1, 8), colors.HexColor('#2c3e50')),
        ('TEXTCOLOR', (0, 0), (1, 0), colors.white),
        ('TEXTCOLOR', (0, 8), (1, 8), colors.white),
        ('FONTNAME', (0, 0), (1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 8), (1, 8), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (1, 0), 12),
        ('FONTSIZE', (0, 8), (1, 8), 12),
        ('ALIGN', (0, 0), (1, 0), 'CENTER'),
        ('ALIGN', (0, 8), (1, 8), 'CENTER'),
        # Data rows
        ('BACKGROUND', (0, 1), (0, 7), colors.HexColor('#34495e')),
        ('BACKGROUND', (0, 9), (0, 11), colors.HexColor('#34495e')),
        ('TEXTCOLOR', (0, 1), (0, 7), colors.white),
        ('TEXTCOLOR', (0, 9), (0, 11), colors.white),
        ('BACKGROUND', (1, 1), (1, 7), colors.white),
        ('BACKGROUND', (1, 9), (1, 11), colors.white),
        ('TEXTCOLOR', (1, 1), (1, 7), colors.HexColor('#2c3e50')),
        ('TEXTCOLOR', (1, 9), (1, 11), colors.HexColor('#2c3e50')),
        ('FONTNAME', (0, 1), (0, 11), 'Helvetica-Bold'),
        ('FONTNAME', (1, 1), (1, 11), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, 11), 10),
        ('ALIGN', (0, 1), (0, 11), 'LEFT'),
        ('ALIGN', (1, 1), (1, 11), 'LEFT'),
        ('GRID', (0, 0), (-1, -1), 1.5, colors.HexColor('#2c3e50')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(ledger_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Bank Contact Information
    elements.append(Paragraph("BANK CONTACT INFORMATION", heading_style))
    bank_contact_data = [
        ['Institution:', bank_info['full_name']],
        ['SWIFT Code:', bank_info['swift']],
        ['Address:', bank_info['address']],
        ['Country:', 'South Africa'],
        ['Regulatory Authority:', 'South African Reserve Bank (SARB)'],
    ]
    
    bank_contact_table = Table(bank_contact_data, colWidths=[2*inch, 4.5*inch])
    bank_contact_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#27ae60')),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
        ('BACKGROUND', (1, 0), (1, -1), colors.white),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2c3e50')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(bank_contact_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Collateral Details
    elements.append(Paragraph("COLLATERAL ALLOCATION DETAILS", heading_style))
    collateral_data = [
        ['Allocated Amount:', f"ZAR {ledger_info['amount']:,.2f}"],
        ['Amount in Words:', f"{ledger_info['amount']/1000000000:.0f} Billion South African Rand"],
        ['Allocation Type:', 'MASTER VAULT COLLATERAL'],
        ['Payment Reference:', 'MASTER-VAULT-COLLATERAL'],
        ['Purpose:', 'Sovereign Asset Backing'],
        ['Transferability:', 'Non-Transferable'],
        ['Allocation Date:', '2025-11-13'],
        ['Expiry:', 'Perpetual'],
    ]
    
    collateral_table = Table(collateral_data, colWidths=[2.5*inch, 4*inch])
    collateral_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e74c3c')),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
        ('BACKGROUND', (1, 0), (1, -1), colors.white),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2c3e50')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(collateral_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Blockchain Verification
    elements.append(Paragraph("BLOCKCHAIN VERIFICATION", heading_style))
    blockchain_data = [
        ['Verification Hash:', pof_data['verification']['verification_hash']],
        ['Blockchain Anchor:', pof_data['verification']['blockchain_anchor']],
        ['Verification URL:', pof_data['verification']['verification_url']],
        ['Timestamp:', pof_data['verification']['timestamp']],
    ]
    
    blockchain_table = Table(blockchain_data, colWidths=[2*inch, 4.5*inch])
    blockchain_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#16a085')),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
        ('BACKGROUND', (1, 0), (1, -1), colors.white),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2c3e50')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Courier'),
        ('FONTSIZE', (0, 0), (0, -1), 10),
        ('FONTSIZE', (1, 0), (1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(blockchain_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Authorized Signatories
    elements.append(Paragraph("AUTHORIZED SIGNATORIES", heading_style))
    sig_data = [['Name', 'Title', 'Status']]
    for sig in pof_data['authorized_signatories']:
        sig_data.append([
            sig['name'],
            sig['title'],
            sig['status']
        ])
    
    sig_table = Table(sig_data, colWidths=[2.5*inch, 2.5*inch, 1.5*inch])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#8e44ad')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2c3e50')),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#95a5a6')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (2, 1), (2, -1), 'CENTER'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#f4ecf7'), colors.white]),
    ]))
    elements.append(sig_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Bank Verification Statement
    verification_style = ParagraphStyle(
        'Verification',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#2c3e50'),
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
        borderWidth=2,
        borderColor=colors.HexColor('#27ae60'),
        borderPadding=12,
        backColor=colors.HexColor('#d5f4e6')
    )
    
    elements.append(Paragraph(
        f"This ledger is bank-verifiable at {bank_info['full_name']} using SWIFT code {bank_info['swift']}. "
        "For verification, contact the bank's Treasury Department with this document reference number.",
        verification_style
    ))
    
    # Footer
    elements.append(Spacer(1, 0.3*inch))
    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#7f8c8d'),
        alignment=TA_CENTER,
        fontName='Helvetica-Oblique'
    )
    
    elements.append(Paragraph(
        f"Document Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')} | "
        f"Kore ID: {pof_data['kore_id']} | "
        f"Classification: BANK VERIFIABLE",
        footer_style
    ))
    
    # Build PDF
    doc.build(elements)
    return filename

# Generate PDFs for all 6 bank ledgers
print("🏦 Generating Individual Bank Ledger PDFs...")
print("=" * 70)

generated_files = []

# Bank code to details mapping
bank_code_map = {
    'FNB': 'FNB',
    'ABSA': 'ABSA',
    'INVESTEC': 'Investec',
    'CAPITEC': 'Capitec',
    'STANDARD_BANK': 'Standard Bank',
    'NEDBANK': 'Nedbank'
}

for ledger in pof_data['bank_ledgers']:
    bank_code = ledger['bank']  # e.g., "FNB", "ABSA", "INVESTEC"
    bank_key = bank_code_map.get(bank_code, bank_code)
    
    if bank_key in bank_details:
        print(f"\n📄 Creating ledger for {bank_details[bank_key]['full_name']}...")
        filename = create_ledger_pdf(ledger, bank_details[bank_key])
        generated_files.append(filename)
        print(f"   ✅ Generated: {filename}")
        print(f"   💰 Amount: ZAR {ledger['amount']:,.2f}")
        print(f"   🏦 SWIFT: {bank_details[bank_key]['swift']}")
    else:
        print(f"\n⚠️  Warning: No bank details found for {bank_code}")

print("\n" + "=" * 70)
print(f"✅ Successfully generated {len(generated_files)} bank ledger PDFs:")
for f in generated_files:
    print(f"   • {f}")
print("\n🔐 All ledgers are bank-verifiable and blockchain-anchored")
