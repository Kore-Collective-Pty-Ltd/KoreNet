#!/usr/bin/env python3
"""
Entertainment NCD Certificate PDF Generator
============================================

Generates PDF certificates for entertainment company NCDs:
- Lionsgate Entertainment Corp.
- Paramount Global (Paramount Pictures)
- Warner Bros. Discovery, Inc.
- Marvel Entertainment, LLC
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

# Directories
CORPORATE_NCDS_DIR = Path(__file__).parent / "corporate_ncds"

# Entertainment NCD files
ENTERTAINMENT_NCD_FILES = [
    "lionsgate_entertainment_corp_ncd_usd_20260119.json",
    "paramount_global_ncd_usd_20260119.json",
    "warner_bros_discovery_ncd_usd_20260119.json",
    "marvel_entertainment_ncd_usd_20260119.json"
]


def generate_ncd_certificate(ncd_data: dict, output_path: str) -> str:
    """Generate a PDF certificate for an NCD."""
    # Fail-closed anti-fabrication gate: this certificate asserts Clearstream listing
    # (CEDELULLXXX) + ISIN registry entry. Refuse to render unless that registration is
    # independently attested via KORE_CUSTODY_CONFIRMATIONS.
    require_verified_custody_registration("CLEARSTREAM", ncd_data.get("isin", "N/A"))

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=0.75*inch,
        leftMargin=0.75*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch
    )
    
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CertTitle',
        parent=styles['Heading1'],
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=20,
        fontName='Helvetica-Bold'
    )
    
    subtitle_style = ParagraphStyle(
        'CertSubtitle',
        parent=styles['Heading2'],
        fontSize=12,
        alignment=TA_CENTER,
        spaceAfter=15
    )
    
    section_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Heading3'],
        fontSize=11,
        alignment=TA_LEFT,
        spaceAfter=8,
        spaceBefore=15,
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'BodyText',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_JUSTIFY,
        spaceAfter=8,
        leading=14
    )
    
    small_style = ParagraphStyle(
        'SmallText',
        parent=styles['Normal'],
        fontSize=9,
        alignment=TA_LEFT,
        spaceAfter=4
    )
    
    elements = []
    
    issuer = ncd_data.get('issuer', {})
    holder = ncd_data.get('holder', {})
    principal = ncd_data.get('principal', {})
    dates = ncd_data.get('dates', {})
    interest = ncd_data.get('interest', {})
    clearstream = ncd_data.get('clearstream', {})
    
    # Header
    elements.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", title_style))
    elements.append(Paragraph("(Immediately Callable - Bearer Form)", subtitle_style))
    elements.append(Paragraph(f"ISIN: {ncd_data.get('isin', 'N/A')}", subtitle_style))
    elements.append(Spacer(1, 0.3*inch))
    
    # Preamble
    preamble = """For Value Received, we hereby issue our Negotiable Certificate of Deposit 
    Payable to BEARER or Holder under the following terms and conditions:-"""
    elements.append(Paragraph(preamble, body_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Certificate Details Table
    elements.append(Paragraph("1. CERTIFICATE DETAILS", section_style))
    
    details_data = [
        ['Issuer:', issuer.get('legal_name', 'N/A')],
        ['NCD Number:', ncd_data.get('ncd_id', 'N/A')],
        ['ISIN:', ncd_data.get('isin', 'N/A')],
        ['CoreLedger ISIN:', ncd_data.get('coreledger_isin', 'N/A')],
        ['Holder:', holder.get('name', 'N/A')],
        ['Principal Amount:', f"{principal.get('currency', 'USD')} {principal.get('amount', 0):,.2f}"],
        ['Amount in Words:', principal.get('amount_in_words', 'N/A')],
        ['Issue Date:', dates.get('issue_date', 'N/A')],
        ['Maturity Date:', dates.get('maturity_date', 'N/A')],
        ['Term:', f"{dates.get('term_years', 1)} Year(s)"],
        ['Interest Rate:', f"{interest.get('rate', 0)}%"],
        ['Interest Type:', interest.get('type', 'ZERO_COUPON')],
        ['Day Count Convention:', interest.get('day_count_convention', 'ACT/365')],
    ]
    
    details_table = Table(details_data, colWidths=[2*inch, 4.5*inch])
    details_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    elements.append(details_table)
    elements.append(Spacer(1, 0.2*inch))
    
    # Note about negotiability
    note_text = """This Certificate of Deposit ("Certificate") is issued in negotiable form and may be 
    transferred by endorsement and delivery, subject to applicable law."""
    elements.append(Paragraph(note_text, body_style))
    elements.append(Spacer(1, 0.1*inch))
    
    # Holder's Immediate Call Right
    elements.append(Paragraph("2. HOLDER'S IMMEDIATE CALL RIGHT", section_style))
    call_text = """The Holder or Bearer may, at any time and at its sole discretion, demand immediate 
    repayment ("Call") of this Certificate. Upon receipt of a valid Call notice, the Issuer shall 
    promptly pay:
    
    (a) The full principal amount, and
    (b) Accrued but unpaid interest up to, but not including, the Call Date.
    
    Payment shall be made in immediately available funds to the Holder or its authorised agent 
    without delay."""
    elements.append(Paragraph(call_text, body_style))
    
    # Assignment, Transfer, and Drawing Rights
    elements.append(Paragraph("3. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS", section_style))
    
    elements.append(Paragraph("3.1 Right to Assign and Transfer", small_style))
    transfer_text = """The Holder may assign, transfer, endorse, or otherwise dispose of its entire 
    interest in this Certificate, including all rights to payment, all drawing rights, and the 
    Holder's immediate Call right, without the consent of the Issuer."""
    elements.append(Paragraph(transfer_text, body_style))
    
    elements.append(Paragraph("3.2 Effect of Transfer", small_style))
    effect_text = """Upon any valid transfer or assignment, the transferee shall automatically assume 
    all rights of the Holder under this Certificate, including the right to exercise an immediate 
    Call, and the Issuer shall recognise the transferee as the lawful holder upon receipt of 
    reasonable evidence of such transfer."""
    elements.append(Paragraph(effect_text, body_style))
    
    elements.append(Paragraph("3.3 No Restrictions by Issuer", small_style))
    restrict_text = """The Issuer shall not impose any restriction, condition, or delay on the 
    Holder's ability to assign or transfer its rights, except as required by applicable law."""
    elements.append(Paragraph(restrict_text, body_style))
    
    # Maturity
    elements.append(Paragraph("4. MATURITY", section_style))
    maturity_text = f"""If the Holder does not exercise its Call right, this Certificate shall remain 
    outstanding until the Maturity Date of {dates.get('maturity_date', 'N/A')}, at which time the 
    principal and all accrued interest shall become due and payable."""
    elements.append(Paragraph(maturity_text, body_style))
    
    # Governing Law
    elements.append(Paragraph("5. GOVERNING LAW", section_style))
    gov_text = """This Certificate of Deposit, and any noncontractual obligations arising out of or 
    in connection with it, shall be governed by and construed in accordance with the laws of 
    England and Wales."""
    elements.append(Paragraph(gov_text, body_style))
    
    # Notices
    elements.append(Paragraph("6. NOTICES", section_style))
    notices_text = f"""A Call notice or any other communication from the Holder shall be effective 
    upon delivery to the Issuer at the address or electronic contact information most recently 
    provided by the Issuer as follows:
    
    Bank Name: {issuer.get('legal_name', 'N/A')}
    Address: {issuer.get('address', 'N/A')}
    Department: Treasury Operations"""
    elements.append(Paragraph(notices_text, body_style))
    
    # No Security Interest
    elements.append(Paragraph("7. NO SECURITY INTEREST", section_style))
    security_text = """This Certificate is an unsecured obligation of the Issuer and is not protected 
    by any government deposit insurance scheme unless expressly stated by the Issuer."""
    elements.append(Paragraph(security_text, body_style))
    
    # Clearstream Registration
    elements.append(Paragraph("8. CLEARSTREAM LISTING", section_style))
    clear_text = f"""This Certificate is registered with {clearstream.get('depository', 'Clearstream Banking S.A.')} 
    (Depository Code: {clearstream.get('depository_code', 'CEDELULLXXX')}).
    Deposit Reference: {clearstream.get('deposit_reference', 'N/A')}"""
    elements.append(Paragraph(clear_text, body_style))
    
    # Blockchain Verification
    elements.append(Paragraph("9. BLOCKCHAIN VERIFICATION", section_style))
    blockchain_text = f"""This Certificate has been anchored to the blockchain for verification purposes.
    Blockchain Anchor: {ncd_data.get('blockchain_anchor', 'N/A')}"""
    elements.append(Paragraph(blockchain_text, body_style))
    
    elements.append(PageBreak())
    
    # Signature Page
    elements.append(Paragraph("SIGNATURE PAGE", title_style))
    elements.append(Spacer(1, 0.3*inch))
    
    sig_preamble = f"""IN WITNESS WHEREOF, the Issuer has executed this Negotiable Certificate of 
    Deposit as of the Issue Date stated above."""
    elements.append(Paragraph(sig_preamble, body_style))
    elements.append(Spacer(1, 0.3*inch))
    
    elements.append(Paragraph(f"Signed on behalf of {issuer.get('legal_name', 'N/A')}", body_style))
    elements.append(Spacer(1, 0.5*inch))
    
    # Four signatories as required
    sig_data = [
        ['_________________________', '_________________________'],
        ['BW Maiden', 'General Benjii'],
        ['Governor', 'Operations Director'],
        ['Kore Collective Pty Ltd', 'KoreNet Operations'],
        ['', ''],
        ['_________________________', '_________________________'],
        ['Kore Society Sovereign DAO', 'Notary Public'],
        ['Cooperative', 'Digital Notary'],
        ['Sovereign Authority', 'KoreNet Notary Services'],
    ]
    
    sig_table = Table(sig_data, colWidths=[3*inch, 3*inch])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
        ('FONTNAME', (0, 6), (-1, 6), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 4), (-1, 4), 30),
    ]))
    elements.append(sig_table)
    
    elements.append(Spacer(1, 0.5*inch))
    elements.append(Paragraph(f"Date: {datetime.now().strftime('%Y-%m-%d')}", body_style))
    elements.append(Spacer(1, 0.3*inch))
    
    # Footer
    footer_text = f"""
    Certificate Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}
    Registry: KoreNet ISIN Registry / CoreLedger Bank AG (CLBKCHZZ)
    Status: {ncd_data.get('status', 'ISSUED')}
    """
    elements.append(Paragraph(footer_text, small_style))
    
    # Build PDF
    doc.build(elements)
    print(f"Generated: {output_path}")
    return output_path


def main():
    """Main function to generate entertainment NCD certificates."""
    print("=" * 80)
    print("ENTERTAINMENT NCD CERTIFICATE PDF GENERATOR")
    print("=" * 80)
    print(f"Generated at: {datetime.now().isoformat()}")
    print()
    
    generated_pdfs = []
    
    for ncd_file in ENTERTAINMENT_NCD_FILES:
        filepath = CORPORATE_NCDS_DIR / ncd_file
        
        if not filepath.exists():
            print(f"WARNING: NCD file not found: {filepath}")
            continue
        
        with open(filepath, 'r') as f:
            ncd_data = json.load(f)
        
        # Generate output filename
        issuer_name = ncd_data.get('issuer', {}).get('legal_name', 'Unknown')
        issuer_slug = issuer_name.replace(' ', '_').replace('.', '').replace(',', '').replace('(', '').replace(')', '')
        output_path = str(CORPORATE_NCDS_DIR / f"{issuer_slug}_NCD_Certificate_{datetime.now().strftime('%Y%m%d')}.pdf")
        
        print(f"\nProcessing: {issuer_name}")
        print("-" * 60)
        
        generate_ncd_certificate(ncd_data, output_path)
        generated_pdfs.append(output_path)
        
        print(f"  ISIN: {ncd_data.get('isin', 'N/A')}")
        print(f"  Principal: {ncd_data.get('principal', {}).get('currency', 'USD')} {ncd_data.get('principal', {}).get('amount', 0):,}")
    
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"Total PDFs Generated: {len(generated_pdfs)}")
    
    for pdf in generated_pdfs:
        print(f"  - {pdf}")
    
    print("\n" + "=" * 80)
    print("ENTERTAINMENT NCD CERTIFICATES GENERATED SUCCESSFULLY")
    print("=" * 80)
    
    return generated_pdfs


if __name__ == "__main__":
    main()
