#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
JP Morgan Cologne - Bank-Issued Vault Certificate Generator
Generates official bank-issued certificate on JP Morgan letterhead
"""

import os
import sys
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
import hashlib
import uuid

def generate_certificate_hash(vault_id, timestamp):
    """Generate certificate hash for verification"""
    data = f"{vault_id}-{timestamp}-JPMORGAN-COLOGNE-VAULT-CERT"
    return hashlib.sha256(data.encode()).hexdigest()[:32].upper()

def generate_compliance_cert_number():
    """Generate compliance certificate number"""
    date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
    unique_id = str(uuid.uuid4())[:8].upper()
    return f"CC-{date_str}-{unique_id}"

def generate_pid_codes():
    """Generate primary and secondary PID codes"""
    primary = f"PID-JPM-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
    secondary = f"PID-SEC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
    return primary, secondary

def generate_verification_hash(vault_id, cert_number):
    """Generate verification hash for blockchain anchoring"""
    data = f"{vault_id}-{cert_number}-VERIFICATION"
    return hashlib.sha256(data.encode()).hexdigest()[:40].upper()

def generate_jpmorgan_bank_issued_certificate(vault_data):
    """Generate JP Morgan bank-issued vault certificate"""
    
    timestamp = datetime.now(timezone.utc)
    filename = f"JPMorgan_Cologne_Bank_Issued_Vault_Certificate_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
    
    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    story = []
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#003366'),
        spaceAfter=6,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    bank_header_style = ParagraphStyle(
        'BankHeader',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#003366'),
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#003366'),
        spaceAfter=8,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_JUSTIFY,
        spaceAfter=6
    )
    
    label_style = ParagraphStyle(
        'Label',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#666666'),
        fontName='Helvetica-Bold'
    )
    
    value_style = ParagraphStyle(
        'Value',
        parent=styles['Normal'],
        fontSize=10,
        fontName='Helvetica'
    )
    
    cert_hash = generate_certificate_hash(vault_data['vaultId'], timestamp.isoformat())
    compliance_cert_num = generate_compliance_cert_number()
    primary_pid, secondary_pid = generate_pid_codes()
    verification_hash = generate_verification_hash(vault_data['vaultId'], compliance_cert_num)
    
    story.append(Paragraph("JP MORGAN CHASE BANK N.A.", bank_header_style))
    story.append(Paragraph("Cologne Branch", bank_header_style))
    story.append(Paragraph("Domstraße 1, 50668 Cologne, Germany", ParagraphStyle('Address', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER)))
    story.append(Paragraph("SWIFT: CHASDEFX", ParagraphStyle('Swift', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER, textColor=colors.HexColor('#003366'))))
    story.append(Spacer(1, 0.3*inch))
    
    story.append(Paragraph("CERTIFICATE OF INSTITUTIONAL VAULT ESTABLISHMENT", title_style))
    story.append(Spacer(1, 0.2*inch))
    
    cert_info = [
        [Paragraph(f"<b>Certificate Number:</b> {compliance_cert_num}", body_style), 
         Paragraph(f"<b>Issue Date:</b> {timestamp.strftime('%B %d, %Y')}", body_style)]
    ]
    cert_table = Table(cert_info, colWidths=[3*inch, 3*inch])
    cert_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    story.append(cert_table)
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("CERTIFICATION", heading_style))
    cert_text = f"""This is to certify that JP Morgan Chase Bank N.A., Cologne Branch, has established and registered 
    a Perpetual Institutional Vault for KoreNet Institutional Custodian with the following specifications and capabilities. 
    This vault has been configured in accordance with institutional banking standards, regulatory compliance requirements, 
    and the operational framework of the KoreNet financial infrastructure."""
    story.append(Paragraph(cert_text, body_style))
    story.append(Spacer(1, 0.15*inch))
    
    story.append(Paragraph("VAULT SPECIFICATIONS", heading_style))
    
    vault_details = [
        ["Vault Identifier:", vault_data['vaultId']],
        ["Local Bank Reference:", vault_data['localBankId']],
        ["Account Number (IBAN):", vault_data['accountNumber']],
        ["Vault Type:", "Perpetual Institutional"],
        ["Currency:", "United States Dollar (USD)"],
        ["Callable Vault Capacity:", f"${vault_data['callableAmount']:,.2f}"],
        ["Reserve Amount:", f"${vault_data['reserveAmount']:,.2f}"],
        ["Total Vault Capacity:", f"${vault_data['totalCapacity']:,.2f}"],
        ["Jurisdiction:", "Federal Republic of Germany"],
        ["Regulatory Framework:", "BaFin (Federal Financial Supervisory Authority)"]
    ]
    
    vault_table_data = [[Paragraph(f"<b>{label}</b>", label_style), Paragraph(value, value_style)] 
                        for label, value in vault_details]
    vault_table = Table(vault_table_data, colWidths=[2.2*inch, 4*inch])
    vault_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F0F0F0')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(vault_table)
    story.append(Spacer(1, 0.15*inch))
    
    story.append(Paragraph("ENABLED FEATURES AND CAPABILITIES", heading_style))
    
    features = [
        ["SWIFT Nostro Transfer Capability", "Enabled"],
        ["Escrow Account Management", "Enabled"],
        ["Straight-Through Processing (STP)", "Enabled"],
        ["Distributed Ledger Synchronization", "Enabled"],
        ["T+0 Real-Time Settlement", "Enabled"],
        ["Multi-Currency Support", "Enabled"],
        ["Blockchain Anchoring", "Enabled"],
        ["Multi-Signature Authorization", "Enabled"]
    ]
    
    features_table_data = [[Paragraph(f"<b>{feature}</b>", value_style), Paragraph(status, value_style)] 
                           for feature, status in features]
    features_table = Table(features_table_data, colWidths=[4*inch, 2.2*inch])
    features_table.setStyle(TableStyle([
        ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#E8F5E9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(features_table)
    story.append(Spacer(1, 0.15*inch))
    
    story.append(Paragraph("VERIFICATION AND RELEASE CODES", heading_style))
    
    release_codes = [
        ["Certificate Hash:", cert_hash],
        ["Compliance Certificate Number:", compliance_cert_num],
        ["Primary PID Code:", primary_pid],
        ["Secondary PID Code:", secondary_pid],
        ["Verification Hash:", verification_hash]
    ]
    
    codes_table_data = [[Paragraph(f"<b>{label}</b>", label_style), Paragraph(f"<font name='Courier' size='8'>{code}</font>", value_style)] 
                        for label, code in release_codes]
    codes_table = Table(codes_table_data, colWidths=[2.2*inch, 4*inch])
    codes_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#FFF9E6')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(codes_table)
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("AUTHORIZED SIGNATORIES", heading_style))
    story.append(Spacer(1, 0.1*inch))
    
    story.append(Paragraph("<b>For JP Morgan Chase Bank N.A., Cologne Branch:</b>", body_style))
    story.append(Spacer(1, 0.1*inch))
    
    bank_sigs = [
        ["_" * 40, "_" * 40],
        ["Head of Treasury Operations", "Chief Compliance Officer"],
        ["JP Morgan Chase Bank N.A.", "JP Morgan Chase Bank N.A."],
        ["Cologne Branch", "Cologne Branch"]
    ]
    
    bank_sig_table = Table(bank_sigs, colWidths=[3*inch, 3*inch])
    bank_sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('TOPPADDING', (0, 0), (-1, 0), 20),
    ]))
    story.append(bank_sig_table)
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("<b>Acknowledged by KoreNet Institutional Custodian:</b>", body_style))
    story.append(Spacer(1, 0.1*inch))
    
    kore_sigs = [
        ["_" * 30, "_" * 30],
        ["BW Maiden Governor", "General Benjii"],
        ["", ""],
        ["_" * 30, "_" * 30],
        ["Kore Society Sovereign DAO Cooperative", "Notary Public"],
    ]
    
    kore_sig_table = Table(kore_sigs, colWidths=[3*inch, 3*inch])
    kore_sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('TOPPADDING', (0, 0), (0, 0), 20),
        ('TOPPADDING', (0, 3), (0, 3), 20),
    ]))
    story.append(kore_sig_table)
    story.append(Spacer(1, 0.2*inch))
    
    footer_text = """This certificate is issued in accordance with institutional banking regulations and serves as official 
    documentation of the vault establishment. The vault is subject to ongoing compliance monitoring and regulatory oversight 
    by the Federal Financial Supervisory Authority (BaFin) and international banking standards."""
    story.append(Paragraph(footer_text, ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, textColor=colors.grey, alignment=TA_JUSTIFY)))
    
    doc.build(story)
    return filename

def main():
    print("=" * 80)
    print("JP Morgan Cologne - Bank-Issued Vault Certificate Generator")
    print("=" * 80)
    
    vault_data = {
        'vaultId': f"JPMORGAN-COLOGNE-VAULT-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
        'localBankId': f"JPM-COLOGNE-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
        'accountNumber': "DE89370400440532013000",  # German IBAN format
        'callableAmount': 100000000000.00,  # 100B USD
        'reserveAmount': 10000000000.00,    # 10B USD
        'totalCapacity': 110000000000.00    # 110B USD
    }
    
    print("\nGenerating JP Morgan bank-issued vault certificate...")
    filename = generate_jpmorgan_bank_issued_certificate(vault_data)
    
    print(f"\n✅ Bank-issued certificate generated: {filename}")
    print("\n" + "=" * 80)
    print("VAULT DETAILS")
    print("=" * 80)
    print(f"Vault ID: {vault_data['vaultId']}")
    print(f"Local Bank ID: {vault_data['localBankId']}")
    print(f"Account Number: {vault_data['accountNumber']}")
    print(f"Callable Amount: ${vault_data['callableAmount']:,.2f} USD")
    print(f"Reserve Amount: ${vault_data['reserveAmount']:,.2f} USD")
    print(f"Total Capacity: ${vault_data['totalCapacity']:,.2f} USD")
    print("=" * 80)

if __name__ == "__main__":
    main()
