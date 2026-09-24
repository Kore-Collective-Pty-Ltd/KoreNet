#!/usr/bin/env python3
"""
NCD Certificate Generator
Generates PDF certificates for Southern Sun, Netcare, and Mediclinic NCDs
"""

import json
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
import os as _cg_os  # noqa: E402
import sys as _cg_sys  # noqa: E402

_cg_sys.path.insert(
    0,
    _cg_os.path.join(
        _cg_os.path.dirname(_cg_os.path.abspath(__file__)), "services", "shared"
    ),
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

def generate_ncd_certificate(ncd_data, output_path):
    """Generate a PDF certificate for an NCD"""

    # Fail-closed: this certificate asserts Clearstream registration (section 7)
    # keyed on the NCD ISIN; refuse to render it without a verifiable EXTERNAL
    # confirmation (KORE_CUSTODY_CONFIRMATIONS). Internal state is NOT a confirmation.
    require_verified_custody_registration("CLEARSTREAM", ncd_data.get("isin"))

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
    
    # Header
    elements.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", title_style))
    elements.append(Paragraph(f"ISIN: {ncd_data.get('isin', 'N/A')}", subtitle_style))
    elements.append(Spacer(1, 0.3*inch))
    
    # Certificate Details Table
    elements.append(Paragraph("1. CERTIFICATE DETAILS", section_style))
    
    details_data = [
        ['Issuer:', issuer.get('legal_name', 'N/A')],
        ['NCD Number:', ncd_data.get('ncd_id', 'N/A')],
        ['ISIN:', ncd_data.get('isin', 'N/A')],
        ['CoreLedger ISIN:', ncd_data.get('coreledger_isin', 'N/A')],
        ['Holder:', holder.get('name', 'N/A')],
        ['Principal Amount:', f"{principal.get('currency', 'ZAR')} {principal.get('amount', 0):,.2f}"],
        ['Amount in Words:', principal.get('amount_in_words', 'N/A')],
        ['Issue Date:', dates.get('issue_date', 'N/A')],
        ['Maturity Date:', dates.get('maturity_date', 'N/A')],
        ['Term:', f"{dates.get('term_years', 5)} Years"],
        ['Interest Rate:', f"{interest.get('rate', 0)}% per annum"],
        ['Interest Type:', interest.get('type', 'N/A')],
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
    
    # Certificate Text
    elements.append(Paragraph("FOR VALUE RECEIVED", section_style))
    
    cert_text = f"""
    {issuer.get('legal_name', 'N/A')}, a company duly incorporated and existing under the laws of 
    the Republic of South Africa, with its registered office at {issuer.get('address', 'N/A')} 
    (the "Issuer"), hereby issues and promises to pay to {holder.get('name', 'N/A')} or to the 
    Bearer of this Negotiable Certificate of Deposit (the "Certificate" or "NCD") the Principal 
    Amount of {principal.get('currency', 'ZAR')} {principal.get('amount', 0):,.2f} 
    ({principal.get('amount_in_words', 'N/A')}), in lawful currency of the Republic of South Africa, 
    on the Maturity Date of {dates.get('maturity_date', 'N/A')}, subject to the terms and conditions 
    set forth herein.
    """
    elements.append(Paragraph(cert_text, body_style))
    
    if interest.get('rate', 0) > 0:
        interest_text = f"""
        The Issuer further covenants and agrees to pay interest on the outstanding Principal Amount 
        at the fixed rate of {interest.get('rate', 0)}% per annum, such interest to accrue from and 
        including the Issue Date and to be payable {interest.get('payment_frequency', 'annually').lower()} 
        in arrears on each Interest Payment Date, calculated on an {interest.get('day_count_convention', 'ACT/365')} 
        day count basis.
        """
        elements.append(Paragraph(interest_text, body_style))
    
    # Holder's Immediate Call Right
    elements.append(Paragraph("2. HOLDER'S IMMEDIATE CALL RIGHT", section_style))
    call_text = """
    The Holder of this Certificate shall have the right, at any time and from time to time, to demand 
    immediate repayment of the Principal Amount together with all accrued and unpaid interest thereon 
    (the "Call Right"). Upon exercise of the Call Right by the Holder, the Issuer shall pay to the 
    Holder the full Principal Amount and all accrued interest in immediately available funds within 
    two (2) Business Days of receipt of written notice from the Holder.
    """
    elements.append(Paragraph(call_text, body_style))
    
    # Assignment, Transfer, and Drawing Rights
    elements.append(Paragraph("3. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS", section_style))
    
    elements.append(Paragraph("3.1 Right to Assign and Transfer", small_style))
    transfer_text = """
    The Holder may freely assign, transfer, or otherwise dispose of this Certificate, in whole or in 
    part, to any person or entity without the prior consent of the Issuer. Any such assignment or 
    transfer shall be effective upon delivery of this Certificate to the transferee, together with 
    a duly executed instrument of transfer.
    """
    elements.append(Paragraph(transfer_text, body_style))
    
    elements.append(Paragraph("3.2 Effect of Transfer", small_style))
    effect_text = """
    Upon any valid transfer of this Certificate, the transferee shall assume all rights and benefits 
    of the Holder hereunder, including without limitation the Call Right, and shall be entitled to 
    enforce all obligations of the Issuer as if such transferee were the original Holder.
    """
    elements.append(Paragraph(effect_text, body_style))
    
    elements.append(Paragraph("3.3 No Restrictions by Issuer", small_style))
    restrict_text = """
    The Issuer shall not impose any restrictions on the transfer or assignment of this Certificate, 
    nor shall the Issuer require any notice of, or consent to, any such transfer or assignment.
    """
    elements.append(Paragraph(restrict_text, body_style))
    
    # Status of Obligations
    elements.append(Paragraph("4. STATUS OF OBLIGATIONS", section_style))
    status_text = """
    This Certificate constitutes a senior, unsecured, unsubordinated deposit obligation of the Issuer 
    and shall at all times rank pari passu with all other present and future unsecured and 
    unsubordinated obligations of the Issuer, save for such obligations as may be preferred by 
    provisions of law that are both mandatory and of general application.
    """
    elements.append(Paragraph(status_text, body_style))
    
    # Negotiability
    elements.append(Paragraph("5. NEGOTIABILITY", section_style))
    neg_text = """
    This Certificate is issued in negotiable form and may be transferred by endorsement and delivery, 
    subject to applicable law. The Issuer shall not be responsible for the validity of any transfer 
    effected by endorsement, delivery, or otherwise, nor shall the Issuer be required to register or 
    record any such transfer unless expressly provided in the terms governing this Certificate.
    """
    elements.append(Paragraph(neg_text, body_style))
    
    # Governing Law
    elements.append(Paragraph("6. GOVERNING LAW", section_style))
    gov_text = """
    This Negotiable Certificate of Deposit shall be governed by and construed in accordance with 
    the laws of England and Wales. Any disputes arising out of or in connection with this Certificate 
    shall be subject to the exclusive jurisdiction of the courts of England and Wales.
    """
    elements.append(Paragraph(gov_text, body_style))
    
    # Clearstream Registration
    elements.append(Paragraph("7. CLEARSTREAM LISTING", section_style))
    clearstream = ncd_data.get('clearstream', {})
    clear_text = f"""
    This Certificate is registered with {clearstream.get('depository', 'Clearstream Banking S.A.')} 
    (Depository Code: {clearstream.get('depository_code', 'CEDELULLXXX')}).
    Deposit Reference: {clearstream.get('deposit_reference', 'N/A')}
    """
    elements.append(Paragraph(clear_text, body_style))
    
    # No Security Interest
    elements.append(Paragraph("8. NO SECURITY INTEREST", section_style))
    security_text = """
    This Certificate represents an unsecured obligation of the Issuer and is not protected by any 
    government deposit insurance scheme. The Holder assumes the credit risk of the Issuer.
    """
    elements.append(Paragraph(security_text, body_style))
    
    # Blockchain Anchor
    elements.append(Paragraph("9. BLOCKCHAIN VERIFICATION", section_style))
    blockchain_text = f"""
    This Certificate has been anchored to the blockchain for verification purposes.
    Blockchain Anchor: {ncd_data.get('blockchain_anchor', 'N/A')}
    """
    elements.append(Paragraph(blockchain_text, body_style))
    
    elements.append(PageBreak())
    
    # Signature Page
    elements.append(Paragraph("SIGNATURE PAGE", title_style))
    elements.append(Spacer(1, 0.5*inch))
    
    elements.append(Paragraph(f"Signed on behalf of {issuer.get('legal_name', 'N/A')}", body_style))
    elements.append(Spacer(1, 0.3*inch))
    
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
    # NCD files to process
    ncd_files = [
        '/home/ubuntu/repos/KoreNet/corporate_ncds/southern_sun_hotels_ncd_zar_20251230.json',
        '/home/ubuntu/repos/KoreNet/corporate_ncds/netcare_limited_ncd_zar_20251230.json',
        '/home/ubuntu/repos/KoreNet/corporate_ncds/mediclinic_international_ncd_zar_20251230.json',
    ]
    
    output_dir = '/home/ubuntu/repos/KoreNet/corporate_ncds'
    
    for ncd_file in ncd_files:
        with open(ncd_file, 'r') as f:
            ncd_data = json.load(f)
        
        # Generate output filename
        issuer_name = ncd_data.get('issuer', {}).get('legal_name', 'Unknown').replace(' ', '_').replace('(', '').replace(')', '')
        output_path = f"{output_dir}/{issuer_name}_NCD_Certificate_20251230.pdf"
        
        generate_ncd_certificate(ncd_data, output_path)
    
    print("\nAll NCD certificates generated successfully!")

if __name__ == '__main__':
    main()
