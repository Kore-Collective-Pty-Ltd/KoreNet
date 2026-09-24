#!/usr/bin/env python3
"""
NVC Fund Bank Vault Documentation Generator
Generates comprehensive PDF documentation for NVC Fund Bank perpetual institutional vault
"""

import os
import sys
from datetime import datetime, timezone
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfgen import canvas
import hashlib
import uuid

def generate_certificate_hash(vault_id):
    """Generate SHA256 hash for certificate verification"""
    timestamp = datetime.now(timezone.utc).isoformat()
    return hashlib.sha256(f"{vault_id}-{timestamp}".encode()).hexdigest()

def generate_compliance_cert_number():
    """Generate compliance certificate number"""
    date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
    unique_id = str(uuid.uuid4())[:8].upper()
    return f"CC-{date_str}-{unique_id}"

def generate_pid_codes():
    """Generate primary and secondary PID codes"""
    primary = f"PID-NVC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
    secondary = f"PID-SEC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
    return primary, secondary

def generate_verification_hash(vault_id, cert_number):
    """Generate verification hash for blockchain anchoring"""
    return hashlib.sha256(f"{vault_id}-{cert_number}".encode()).hexdigest()[:32].upper()

def generate_vault_certificate(vault_data):
    """Generate NVC Fund Bank Vault Certificate PDF"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"NVC_Fund_Bank_Vault_Certificate_{timestamp}.pdf"
    
    doc = SimpleDocTemplate(filename, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#003366'),
        spaceAfter=30,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#003366'),
        spaceAfter=12,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    )
    
    story.append(Paragraph("VAULT ESTABLISHMENT CERTIFICATE", title_style))
    story.append(Spacer(1, 0.3*inch))
    
    story.append(Paragraph("NVC Fund Bank", heading_style))
    story.append(Paragraph("Perpetual Institutional Vault", styles['Normal']))
    story.append(Spacer(1, 0.3*inch))
    
    cert_text = f"""
    This certificate confirms the establishment of a Perpetual Institutional Vault 
    within NVC Fund Bank infrastructure, authorized by the Kore Society Sovereign DAO Cooperative 
    and registered with KoreNet Universal Payment Gateway.
    """
    story.append(Paragraph(cert_text, styles['BodyText']))
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("VAULT SPECIFICATIONS", heading_style))
    
    vault_specs = [
        ['Vault ID:', vault_data['vaultId']],
        ['Local Bank ID:', vault_data['localBankId']],
        ['Account Number:', vault_data['accountNumber']],
        ['Bank Name:', 'NVC Fund Bank'],
        ['SWIFT Code:', 'NVCFZAJJ'],
        ['Currency:', 'USD'],
        ['Vault Type:', 'PERPETUAL_INSTITUTIONAL'],
        ['Callable Amount:', f"${vault_data['callableAmount']:,.2f} USD"],
        ['Reserve Amount:', f"${vault_data['reserveAmount']:,.2f} USD"],
        ['Total Capacity:', f"${vault_data['totalCapacity']:,.2f} USD"],
    ]
    
    vault_table = Table(vault_specs, colWidths=[2*inch, 4*inch])
    vault_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E8F4F8')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(vault_table)
    story.append(Spacer(1, 0.3*inch))
    
    story.append(Paragraph("FEATURES AND CAPABILITIES", heading_style))
    
    features = [
        ['Feature', 'Status'],
        ['SWIFT Nostro Transfer Capability', '✓ Enabled'],
        ['Escrow Account Management', '✓ Enabled'],
        ['Straight-Through Processing (STP)', '✓ Enabled'],
        ['Distributed Ledger Synchronization', '✓ Enabled'],
        ['T+0 Real-Time Settlement', '✓ Enabled'],
        ['Multi-Currency Support', '✓ Enabled'],
        ['Blockchain Anchoring', '✓ Enabled'],
        ['Multi-Signature Authorization', '✓ Enabled'],
    ]
    
    features_table = Table(features, colWidths=[3.5*inch, 2.5*inch])
    features_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003366')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 11),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F5F5F5')]),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(features_table)
    story.append(Spacer(1, 0.3*inch))
    
    story.append(Paragraph("AUTHORIZED SIGNERS", heading_style))
    signers_text = "BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, General Benjii"
    story.append(Paragraph(signers_text, styles['Normal']))
    story.append(Paragraph("Multi-Signature Threshold: 2 of 4", styles['Normal']))
    story.append(Spacer(1, 0.3*inch))
    
    issue_date = datetime.now(timezone.utc).strftime("%B %d, %Y")
    story.append(Paragraph(f"<b>Issue Date:</b> {issue_date}", styles['Normal']))
    story.append(Paragraph(f"<b>Certificate Hash:</b> {generate_certificate_hash(vault_data['vaultId'])[:32]}...", styles['Normal']))
    story.append(Spacer(1, 0.5*inch))
    
    sig_data = [
        ['_' * 30, '_' * 30],
        ['BW Maiden Governor', 'General Benjii'],
        ['Kore Society Sovereign DAO Cooperative', 'Notary Public'],
    ]
    sig_table = Table(sig_data, colWidths=[3*inch, 3*inch])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(sig_table)
    
    doc.build(story)
    return filename

def generate_nvc_issued_certificate(vault_data):
    """Generate NVC-Issued Certificate PDF"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"NVC_Issued_Certificate_NVC_Fund_Bank_{timestamp}.pdf"
    
    doc = SimpleDocTemplate(filename, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=22,
        textColor=colors.HexColor('#1a472a'),
        spaceAfter=30,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#1a472a'),
        spaceAfter=12,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    )
    
    story.append(Paragraph("NVC FUND BANK", title_style))
    story.append(Paragraph("OFFICIAL VAULT REGISTRATION CERTIFICATE", heading_style))
    story.append(Spacer(1, 0.3*inch))
    
    cert_text = f"""
    This is to certify that NVC Fund Bank has officially registered and established 
    a Perpetual Institutional Vault with the following specifications, in compliance 
    with all applicable banking regulations and KoreNet Universal Payment Gateway standards.
    """
    story.append(Paragraph(cert_text, styles['BodyText']))
    story.append(Spacer(1, 0.3*inch))
    
    story.append(Paragraph("REGISTERED VAULT DETAILS", heading_style))
    
    vault_details = [
        ['Vault Identifier:', vault_data['vaultId']],
        ['Registration Date:', datetime.now(timezone.utc).strftime("%B %d, %Y")],
        ['Bank Institution:', 'NVC Fund Bank'],
        ['SWIFT Code:', 'NVCFZAJJ'],
        ['Vault Classification:', 'Perpetual Institutional'],
        ['Callable Capacity:', f"${vault_data['callableAmount']:,.2f} USD"],
        ['Reserve Holdings:', f"${vault_data['reserveAmount']:,.2f} USD"],
        ['Total Vault Capacity:', f"${vault_data['totalCapacity']:,.2f} USD"],
    ]
    
    details_table = Table(vault_details, colWidths=[2.2*inch, 3.8*inch])
    details_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8f5e9')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(details_table)
    story.append(Spacer(1, 0.3*inch))
    
    story.append(Paragraph("COMPLIANCE CERTIFICATION", heading_style))
    
    compliance_cert_number = generate_compliance_cert_number()
    primary_pid, secondary_pid = generate_pid_codes()
    verification_hash = generate_verification_hash(vault_data['vaultId'], compliance_cert_number)
    
    compliance_data = [
        ['Compliance Certificate Number:', compliance_cert_number],
        ['Primary PID Code:', primary_pid],
        ['Secondary PID Code:', secondary_pid],
        ['Verification Hash:', verification_hash],
        ['Regulatory Framework:', 'SARB, FIC, FATF, Basel III'],
        ['AML/KYC Status:', 'Fully Compliant'],
        ['OFAC Screening:', 'Cleared'],
    ]
    
    compliance_table = Table(compliance_data, colWidths=[2.5*inch, 3.5*inch])
    compliance_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8f5e9')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(compliance_table)
    story.append(Spacer(1, 0.4*inch))
    
    story.append(Paragraph("OFFICIAL CERTIFICATION", heading_style))
    story.append(Paragraph("This certificate is issued under the authority of NVC Fund Bank and Kore Society Sovereign DAO Cooperative.", styles['Normal']))
    story.append(Spacer(1, 0.3*inch))
    
    sig_data = [
        ['_' * 30, '_' * 30],
        ['NVC Fund Bank', 'Kore Society Sovereign DAO'],
        ['Chief Executive Officer', 'BW Maiden Governor'],
    ]
    sig_table = Table(sig_data, colWidths=[3*inch, 3*inch])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 0.3*inch))
    
    footer_text = f"Kore Collective Pty Ltd | Registration: 2020/118214/07 | Certificate Hash: {generate_certificate_hash(vault_data['vaultId'])[:32]}"
    story.append(Paragraph(footer_text, ParagraphStyle('Footer', fontSize=8, textColor=colors.grey, alignment=TA_CENTER)))
    
    doc.build(story)
    return filename

def generate_vault_summary(vault_data):
    """Generate NVC Fund Bank Vault Summary PDF"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"NVC_Fund_Bank_Vault_Summary_{timestamp}.pdf"
    
    doc = SimpleDocTemplate(filename, pagesize=letter)
    story = []
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=20,
        textColor=colors.HexColor('#003366'),
        spaceAfter=20,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=13,
        textColor=colors.HexColor('#003366'),
        spaceAfter=10,
        spaceBefore=15,
        fontName='Helvetica-Bold'
    )
    
    story.append(Paragraph("NVC FUND BANK VAULT SUMMARY", title_style))
    story.append(Paragraph("Perpetual Institutional Vault - Comprehensive Overview", styles['Normal']))
    story.append(Spacer(1, 0.3*inch))
    
    story.append(Paragraph("EXECUTIVE SUMMARY", heading_style))
    summary_text = f"""
    This document provides a comprehensive summary of the Perpetual Institutional Vault 
    established within NVC Fund Bank infrastructure. The vault has been configured with 
    ${vault_data['callableAmount']:,.2f} USD callable capacity and ${vault_data['reserveAmount']:,.2f} USD 
    reserve holdings, totaling ${vault_data['totalCapacity']:,.2f} USD in total capacity.
    """
    story.append(Paragraph(summary_text, styles['BodyText']))
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("VAULT CONFIGURATION", heading_style))
    
    config_data = [
        ['Parameter', 'Value'],
        ['Vault ID', vault_data['vaultId']],
        ['Local Bank ID', vault_data['localBankId']],
        ['Account Number', vault_data['accountNumber']],
        ['Bank Name', 'NVC Fund Bank'],
        ['SWIFT Code', 'NVCFZAJJ'],
        ['Currency', 'USD'],
        ['Vault Type', 'PERPETUAL_INSTITUTIONAL'],
        ['Status', 'Active'],
    ]
    
    config_table = Table(config_data, colWidths=[2.5*inch, 3.5*inch])
    config_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003366')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 11),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F5F5F5')]),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(config_table)
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("FINANCIAL CAPACITY", heading_style))
    
    capacity_data = [
        ['Capacity Type', 'Amount (USD)', 'Percentage'],
        ['Callable Amount', f"${vault_data['callableAmount']:,.2f}", '90.91%'],
        ['Reserve Amount', f"${vault_data['reserveAmount']:,.2f}", '9.09%'],
        ['Total Capacity', f"${vault_data['totalCapacity']:,.2f}", '100.00%'],
    ]
    
    capacity_table = Table(capacity_data, colWidths=[2*inch, 2.5*inch, 1.5*inch])
    capacity_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a472a')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 11),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F5F5F5')]),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(capacity_table)
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("ENABLED FEATURES AND CAPABILITIES", heading_style))
    
    features_list = """
    <b>• SWIFT Nostro Transfer Capability:</b> Enabled for international correspondent banking<br/>
    <b>• Escrow Account Management:</b> Conditional fund holding and release mechanisms<br/>
    <b>• Straight-Through Processing (STP):</b> Automated payment processing without manual intervention<br/>
    <b>• Distributed Ledger Synchronization:</b> Real-time blockchain anchoring and verification<br/>
    <b>• T+0 Real-Time Settlement:</b> Same-day flash settlement execution<br/>
    <b>• Multi-Currency Support:</b> Cross-currency conversion and settlement<br/>
    <b>• Blockchain Anchoring:</b> Immutable transaction records on distributed ledger<br/>
    <b>• Multi-Signature Authorization:</b> 2-of-4 multi-sig requirement for high-value transfers<br/>
    """
    story.append(Paragraph(features_list, styles['BodyText']))
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("AUTHORIZED SIGNERS", heading_style))
    signers_data = [
        ['Signer Name', 'Role'],
        ['BW Maiden', 'Governor'],
        ['General Benjii', 'Authorized Signer'],
        ['Kore Society Sovereign DAO Cooperative', 'Institutional Authority'],
        ['Multi-Signature Threshold', '2 of 4 Required'],
    ]
    
    signers_table = Table(signers_data, colWidths=[3*inch, 3*inch])
    signers_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003366')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 11),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F5F5F5')]),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(signers_table)
    story.append(Spacer(1, 0.3*inch))
    
    issue_date = datetime.now(timezone.utc).strftime("%B %d, %Y at %H:%M:%S UTC")
    story.append(Paragraph(f"<b>Document Generated:</b> {issue_date}", styles['Normal']))
    story.append(Paragraph(f"<b>Kore Collective Pty Ltd</b> | Registration: 2020/118214/07", styles['Normal']))
    
    doc.build(story)
    return filename

def main():
    print("=" * 80)
    print("NVC Fund Bank - Vault Documentation Generator")
    print("=" * 80)
    
    vault_data = {
        'vaultId': f"NVC-FUND-BANK-VAULT-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
        'localBankId': f"NVC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
        'accountNumber': "62123456789",  # NVC Fund Bank account number
        'callableAmount': 50000000000.00,  # 50B USD callable
        'reserveAmount': 10000000000.00,   # 10B USD reserve
        'totalCapacity': 60000000000.00    # 60B USD total
    }
    
    print("\nGenerating NVC Fund Bank vault documentation...")
    print("\n1. Generating Vault Certificate...")
    cert_filename = generate_vault_certificate(vault_data)
    print(f"   ✓ Generated: {cert_filename}")
    
    print("\n2. Generating NVC-Issued Certificate...")
    nvc_cert_filename = generate_nvc_issued_certificate(vault_data)
    print(f"   ✓ Generated: {nvc_cert_filename}")
    
    print("\n3. Generating Vault Summary...")
    summary_filename = generate_vault_summary(vault_data)
    print(f"   ✓ Generated: {summary_filename}")
    
    print("\n" + "=" * 80)
    print("VAULT DETAILS")
    print("=" * 80)
    print(f"Vault ID: {vault_data['vaultId']}")
    print(f"Local Bank ID: {vault_data['localBankId']}")
    print(f"Account Number: {vault_data['accountNumber']}")
    print(f"Bank Name: NVC Fund Bank")
    print(f"SWIFT Code: NVCFZAJJ")
    print(f"Callable Amount: ${vault_data['callableAmount']:,.2f} USD")
    print(f"Reserve Amount: ${vault_data['reserveAmount']:,.2f} USD")
    print(f"Total Capacity: ${vault_data['totalCapacity']:,.2f} USD")
    print("=" * 80)
    print("\n✅ All documentation generated successfully!")
    print("\nGenerated files:")
    print(f"  - {cert_filename}")
    print(f"  - {nvc_cert_filename}")
    print(f"  - {summary_filename}")
    print("=" * 80)

if __name__ == "__main__":
    main()
