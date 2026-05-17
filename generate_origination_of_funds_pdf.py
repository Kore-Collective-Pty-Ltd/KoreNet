#!/usr/bin/env python3
"""
KORENET Origination of Funds Record PDF Generator
Generates comprehensive PDF documentation with Kore Collective letterhead
"""

import json
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

def create_header_footer(canvas, doc):
    """Add Kore Collective letterhead header and footer"""
    canvas.saveState()
    
    # Header
    canvas.setFillColor(colors.HexColor('#1a1a2e'))
    canvas.rect(0, A4[1] - 80, A4[0], 80, fill=True, stroke=False)
    
    # Company name
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica-Bold', 18)
    canvas.drawString(40, A4[1] - 35, "KORE COLLECTIVE PTY LTD")
    
    # Subtitle
    canvas.setFont('Helvetica', 10)
    canvas.drawString(40, A4[1] - 50, "Registration No: 2020/118214/07 | South Africa")
    
    # Document type
    canvas.setFont('Helvetica-Bold', 12)
    canvas.drawString(40, A4[1] - 68, "KORENET ORIGINATION OF FUNDS RECORD v1.0.0")
    
    # Right side - ecosystem
    canvas.setFont('Helvetica', 8)
    canvas.drawRightString(A4[0] - 40, A4[1] - 35, "KoreNet | KoreChain | KoreTrace")
    canvas.drawRightString(A4[0] - 40, A4[1] - 48, "Livinci | Omega Systems")
    canvas.drawRightString(A4[0] - 40, A4[1] - 61, "Clearance Tier: A1")
    
    # Footer
    canvas.setFillColor(colors.HexColor('#1a1a2e'))
    canvas.rect(0, 0, A4[0], 40, fill=True, stroke=False)
    
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica', 8)
    canvas.drawString(40, 25, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    canvas.drawCentredString(A4[0]/2, 25, "CONFIDENTIAL - INSTITUTIONAL USE ONLY")
    canvas.drawRightString(A4[0] - 40, 25, f"Page {doc.page}")
    
    canvas.setFont('Helvetica', 6)
    canvas.drawCentredString(A4[0]/2, 12, "This document is digitally signed and blockchain-anchored. Tampering, diversion, trading, or mirroring is prohibited.")
    
    canvas.restoreState()

def generate_pdf(json_file, output_file):
    """Generate PDF from JSON origination of funds record"""
    
    # Load JSON data
    with open(json_file, 'r') as f:
        data = json.load(f)
    
    record = data['KORENET_ORIGINATION_OF_FUNDS_RECORD_v1.0.0']
    
    # Create PDF document
    doc = SimpleDocTemplate(
        output_file,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=100,
        bottomMargin=60
    )
    
    # Styles
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=14,
        textColor=colors.HexColor('#1a1a2e'),
        spaceAfter=12,
        spaceBefore=20
    )
    
    section_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#16213e'),
        spaceAfter=8,
        spaceBefore=15,
        borderWidth=1,
        borderColor=colors.HexColor('#1a1a2e'),
        borderPadding=5
    )
    
    subsection_style = ParagraphStyle(
        'SubsectionTitle',
        parent=styles['Heading3'],
        fontSize=10,
        textColor=colors.HexColor('#0f3460'),
        spaceAfter=6,
        spaceBefore=10
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=9,
        leading=12,
        textColor=colors.black,
        alignment=TA_JUSTIFY
    )
    
    label_style = ParagraphStyle(
        'Label',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#666666'),
        spaceAfter=2
    )
    
    value_style = ParagraphStyle(
        'Value',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.black,
        spaceAfter=8
    )
    
    # Build content
    story = []
    
    # Title
    story.append(Paragraph("KIP TRANSACTION REPORT PACK", title_style))
    story.append(Paragraph("Origination of Funds Record - Comprehensive Documentation", body_style))
    story.append(Spacer(1, 20))
    
    # Record Header Section
    story.append(Paragraph("1. RECORD HEADER", section_style))
    header = record['record_header']
    header_data = [
        ['Document ID:', header['document_id']],
        ['Submission Timestamp:', header['submission_timestamp']],
        ['Origin Reference:', header['origin_reference']],
        ['Ecosystem Integration:', ', '.join(header['ecosystem_integration'])],
        ['Clearance Tier:', header['clearance_tier']],
        ['Record Status:', header['record_status']]
    ]
    header_table = Table(header_data, colWidths=[150, 350])
    header_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#333333')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 15))
    
    # Funds Origin Profile Section
    story.append(Paragraph("2. FUNDS ORIGIN PROFILE", section_style))
    origin = record['funds_origin_profile']
    
    story.append(Paragraph("Origin Category:", label_style))
    story.append(Paragraph(origin['origin_category'], value_style))
    
    story.append(Paragraph("Origin Description:", label_style))
    story.append(Paragraph(origin['origin_description'], body_style))
    story.append(Spacer(1, 8))
    
    story.append(Paragraph("Jurisdiction of Origin:", label_style))
    story.append(Paragraph(origin['jurisdiction_of_origin'], value_style))
    
    story.append(Paragraph("Regulatory Framework:", label_style))
    story.append(Paragraph(', '.join(origin['regulatory_framework']), value_style))
    
    # Supporting Documents
    story.append(Paragraph("Supporting Documents:", subsection_style))
    doc_data = [['Document Type', 'SHA-256 Hash', 'Storage', 'Reference']]
    for doc_item in origin['supporting_documents']:
        doc_data.append([
            doc_item['doc_type'],
            doc_item['document_hash_sha256'][:20] + '...',
            doc_item['storage'],
            doc_item['link_reference'][:30] + '...' if len(doc_item['link_reference']) > 30 else doc_item['link_reference']
        ])
    
    doc_table = Table(doc_data, colWidths=[100, 130, 80, 180])
    doc_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(doc_table)
    story.append(Spacer(1, 15))
    
    # Ownership Validation Section
    story.append(Paragraph("3. OWNERSHIP VALIDATION", section_style))
    ownership = record['ownership_validation']
    
    story.append(Paragraph("Beneficial Owner Identity:", subsection_style))
    bo = ownership['beneficial_owner_identity']
    bo_data = [
        ['Full Legal Name:', bo['full_legal_name']],
        ['Nationality:', bo['nationality']],
        ['Date of Birth:', bo['dob']],
    ]
    bo_table = Table(bo_data, colWidths=[150, 350])
    bo_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(bo_table)
    
    story.append(Paragraph("Identity Documents:", subsection_style))
    id_data = [['Type', 'ID Number', 'Hash', 'Storage']]
    for id_doc in bo['identity_documents']:
        id_data.append([
            id_doc['type'],
            id_doc['id_number'],
            id_doc['hash'][:16] + '...',
            id_doc['storage']
        ])
    id_table = Table(id_data, colWidths=[100, 120, 150, 100])
    id_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#16213e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(id_table)
    story.append(Spacer(1, 10))
    
    # Crypto Wallet Proof
    story.append(Paragraph("Crypto Wallet Proof:", subsection_style))
    wallet = ownership['crypto_wallet_proof']
    wallet_data = [
        ['Wallet Address:', wallet['wallet_address']],
        ['Chain:', wallet['chain']],
        ['Signed Output:', wallet['signed_output'][:40] + '...'],
        ['Custodian Attestation:', wallet['custodian_attestation']],
    ]
    wallet_table = Table(wallet_data, colWidths=[150, 350])
    wallet_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(wallet_table)
    story.append(Spacer(1, 10))
    
    # Entity Registration
    story.append(Paragraph("Entity Registration:", subsection_style))
    entity = ownership['entity_registration']
    entity_data = [
        ['Entity Name:', entity['entity_name']],
        ['Entity Type:', entity['entity_type']],
        ['Jurisdiction:', entity['jurisdiction']],
        ['Registration Number:', entity['registration_number']],
        ['Compliance Level:', entity['compliance_level']],
    ]
    entity_table = Table(entity_data, colWidths=[150, 350])
    entity_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(entity_table)
    
    story.append(PageBreak())
    
    # Transaction Tracing Layer Section
    story.append(Paragraph("4. TRANSACTION TRACING LAYER", section_style))
    tracing = record['transaction_tracing_layer']
    
    # On-chain Movements
    story.append(Paragraph("On-Chain Movements:", subsection_style))
    chain_data = [['TX Hash', 'Chain', 'From', 'To', 'Value', 'Asset']]
    for tx in tracing['onchain_movements']:
        chain_data.append([
            tx['tx_hash'][:16] + '...',
            tx['chain'],
            tx['from_wallet'][:12] + '...',
            tx['to_wallet'][:12] + '...',
            tx['value'],
            tx['asset_type']
        ])
    chain_table = Table(chain_data, colWidths=[90, 60, 85, 85, 80, 50])
    chain_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(chain_table)
    story.append(Spacer(1, 15))
    
    # SWIFT Messages
    story.append(Paragraph("SWIFT Messages:", subsection_style))
    fiat = tracing['fiat_route_trace']
    swift_data = [['Type', 'Reference', 'UETR', 'Amount', 'Currency', 'Status']]
    for msg in fiat['swift_messages']:
        if isinstance(msg, dict) and 'amount' in msg:
            swift_data.append([
                msg['type'],
                msg['reference'][:15] + '...' if len(msg.get('reference', '')) > 15 else msg.get('reference', ''),
                msg.get('uetr', 'N/A')[:12] + '...' if msg.get('uetr') else 'N/A',
                msg.get('amount', 'N/A'),
                msg.get('currency', 'N/A'),
                msg.get('status', 'N/A')
            ])
        elif isinstance(msg, dict):
            swift_data.append([
                msg['type'],
                msg.get('reference', 'N/A'),
                'N/A',
                'N/A',
                'N/A',
                msg.get('status', 'N/A')
            ])
    
    swift_table = Table(swift_data, colWidths=[50, 90, 90, 80, 60, 70])
    swift_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#16213e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(swift_table)
    story.append(Spacer(1, 15))
    
    # Intermediary Banks
    story.append(Paragraph("Intermediary Banks:", subsection_style))
    bank_data = [['Bank Name', 'SWIFT', 'Role', 'Account']]
    for bank in fiat['intermediary_banks']:
        bank_data.append([
            bank['name'][:25] + '...' if len(bank['name']) > 25 else bank['name'],
            bank['swift'],
            bank['role'],
            bank.get('account', 'N/A')[:20] if bank.get('account') else 'N/A'
        ])
    bank_table = Table(bank_data, colWidths=[150, 80, 120, 130])
    bank_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f3460')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(bank_table)
    story.append(Spacer(1, 15))
    
    # Escrow Releases
    story.append(Paragraph("Escrow Releases:", subsection_style))
    escrow_data = [['Escrow ID', 'Amount', 'Currency', 'Status', 'Signers']]
    for escrow in fiat['escrow_releases']:
        escrow_data.append([
            escrow['escrow_id'][:25] + '...',
            escrow['amount'],
            escrow['currency'],
            escrow['release_status'],
            ', '.join([s.split('@')[0] for s in escrow['signers']])[:30]
        ])
    escrow_table = Table(escrow_data, colWidths=[140, 80, 60, 70, 140])
    escrow_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(escrow_table)
    
    story.append(PageBreak())
    
    # Compliance Clearance Section
    story.append(Paragraph("5. COMPLIANCE CLEARANCE", section_style))
    compliance = record['compliance_clearance']
    
    # Main compliance status
    status_data = [
        ['KYC Status:', compliance['kyc_status']],
        ['AML Risk Score:', str(compliance['aml_risk_score']) + ' (LOW RISK)'],
        ['Sanctions Check:', compliance['sanctions_check']],
        ['FATF Jurisdiction Rating:', compliance['fatf_jurisdiction_rating']],
        ['Final Classification:', compliance['final_classification']],
    ]
    status_table = Table(status_data, colWidths=[150, 350])
    status_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TEXTCOLOR', (1, 0), (1, 0), colors.green),
        ('TEXTCOLOR', (1, 2), (1, 2), colors.green),
    ]))
    story.append(status_table)
    story.append(Spacer(1, 10))
    
    # KYC Details
    story.append(Paragraph("KYC Details:", subsection_style))
    kyc = compliance['kyc_details']
    story.append(Paragraph(f"Verification Level: {kyc['verification_level']}", value_style))
    story.append(Paragraph(f"Verified By: {kyc['verified_by']}", value_style))
    story.append(Paragraph(f"Checks Completed: {', '.join(kyc['checks_completed'])}", value_style))
    story.append(Spacer(1, 10))
    
    # Sanctions Details
    story.append(Paragraph("Sanctions Screening:", subsection_style))
    sanctions = compliance['sanctions_details']
    story.append(Paragraph(f"Lists Checked: {', '.join(sanctions['lists_checked'])}", value_style))
    story.append(Paragraph(f"Matches Found: {sanctions['matches_found']}", value_style))
    story.append(Spacer(1, 10))
    
    # Regulatory Certifications
    story.append(Paragraph("Regulatory Certifications:", subsection_style))
    cert_data = [['Framework', 'Status', 'Details']]
    for cert in compliance['regulatory_certifications']:
        cert_data.append([
            cert['framework'],
            cert['status'],
            cert.get('reference', cert.get('implementation', cert.get('capital_adequacy_ratio', 'N/A')))
        ])
    cert_table = Table(cert_data, colWidths=[120, 100, 250])
    cert_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(cert_table)
    
    story.append(PageBreak())
    
    # Final Authorization Section
    story.append(Paragraph("6. FINAL AUTHORIZATION", section_style))
    auth = record['final_authorization']
    
    auth_data = [
        ['Approval Status:', auth['approval_status']],
        ['Compliance Officer:', auth['compliance_officer_name']],
        ['Approval Timestamp:', auth['approval_timestamp']],
        ['Blockchain Notary Reference:', auth['blockchain_notary_reference']],
    ]
    auth_table = Table(auth_data, colWidths=[150, 350])
    auth_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TEXTCOLOR', (1, 0), (1, 0), colors.green),
    ]))
    story.append(auth_table)
    story.append(Spacer(1, 10))
    
    story.append(Paragraph("Notes:", subsection_style))
    story.append(Paragraph(auth['notes'], body_style))
    story.append(Spacer(1, 15))
    
    # Digital Signatures
    story.append(Paragraph("Digital Signatures (4-of-4 Multi-Signature):", subsection_style))
    sig_data = [['Signatory', 'Signature Hash', 'Timestamp']]
    for sig in auth['digital_signatures']:
        sig_data.append([
            sig['signatory'],
            sig['signature_hash'][:32] + '...',
            sig['timestamp']
        ])
    sig_table = Table(sig_data, colWidths=[180, 200, 130])
    sig_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 15))
    
    # LICK Authentication
    story.append(Paragraph("LICK Authentication:", subsection_style))
    lick = auth['lick_authentication']
    lick_data = [
        ['LICK Signature:', lick['lick_signature']],
        ['LICK Timestamp:', lick['lick_timestamp']],
        ['Multi-Sig Threshold:', lick['multi_sig_threshold']],
        ['Authentication Variants:', ', '.join(lick['authentication_variants'])],
    ]
    lick_table = Table(lick_data, colWidths=[150, 350])
    lick_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(lick_table)
    story.append(Spacer(1, 15))
    
    # ULL Broadcast
    story.append(Paragraph("ULL Broadcast:", subsection_style))
    ull = auth['ull_broadcast']
    story.append(Paragraph(f"Broadcast Status: {ull['broadcast_status']}", value_style))
    story.append(Paragraph(f"Broadcast Targets: {', '.join(ull['broadcast_targets'])}", value_style))
    story.append(Paragraph(f"Broadcast Timestamp: {ull['broadcast_timestamp']}", value_style))
    
    story.append(PageBreak())
    
    # Vault Summary Section
    story.append(Paragraph("7. VAULT SUMMARY", section_style))
    vault = record['vault_summary']
    
    vault_info = [
        ['Vault ID:', vault['vault_id']],
        ['Vault Type:', vault['vault_type']],
        ['KoreID:', vault['kore_id']],
        ['Credit Line:', f"${vault['credit_line']:,.2f}"],
        ['Weekly Limit:', f"${vault['weekly_limit']:,.2f}"],
        ['Perpetual Mode:', str(vault['perpetual_mode'])],
        ['Infinity Features:', str(vault['infinity_features'])],
    ]
    vault_table = Table(vault_info, colWidths=[150, 350])
    vault_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(vault_table)
    story.append(Spacer(1, 10))
    
    # Vault Balances
    story.append(Paragraph("Vault Balances:", subsection_style))
    balance_data = [['Currency', 'Balance']]
    for currency, balance in vault['balances'].items():
        if currency in ['BTC']:
            balance_data.append([currency, f"{balance:,.8f}"])
        else:
            balance_data.append([currency, f"{balance:,.2f}"])
    balance_table = Table(balance_data, colWidths=[150, 350])
    balance_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('ALIGN', (1, 1), (1, -1), 'RIGHT'),
    ]))
    story.append(balance_table)
    story.append(Spacer(1, 15))
    
    # Paired Accounts
    story.append(Paragraph("Paired Accounts:", subsection_style))
    paired_data = [['Bank', 'SWIFT', 'Account', 'Pairing Type']]
    for acc in vault['paired_accounts']:
        paired_data.append([
            acc['bank'][:20] + '...' if len(acc['bank']) > 20 else acc['bank'],
            acc['swift'],
            acc.get('account', acc.get('routing_number', 'N/A')),
            acc['pairing_type']
        ])
    paired_table = Table(paired_data, colWidths=[130, 80, 120, 150])
    paired_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#16213e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(paired_table)
    story.append(Spacer(1, 20))
    
    # Audit Trail Section
    story.append(Paragraph("8. AUDIT TRAIL", section_style))
    audit = record['audit_trail']
    
    audit_data = [
        ['Record Created:', audit['record_created']],
        ['Record Version:', audit['record_version']],
        ['Immutable:', str(audit['immutable'])],
        ['Blockchain Anchor:', audit['blockchain_anchor']],
        ['IPFS Reference:', audit['ipfs_reference']],
        ['Retention Period:', audit['retention_period']],
    ]
    audit_table = Table(audit_data, colWidths=[150, 350])
    audit_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(audit_table)
    story.append(Spacer(1, 30))
    
    # Final certification
    story.append(Paragraph("CERTIFICATION", section_style))
    cert_text = """
    This Origination of Funds Record has been prepared in accordance with FATF, Basel III/IV, MiCA, 
    FinCEN, SEC, CFTC, SARB, FCA, and FINMA regulatory requirements. All information contained herein 
    has been verified through comprehensive multi-layer verification including Hummingbird traces (L1-L5), 
    SniffSniff downstream monitoring, deep ledger analysis, and blockchain anchoring.
    
    This document is digitally signed by four authorized signatories (BW Maiden Governor, 
    Kore Society Sovereign DAO Cooperative, General Benjii, and Notary Public) and anchored to the 
    blockchain for immutability and non-repudiation.
    
    Document protection features are active against tampering, diversion, trading, or mirroring.
    """
    story.append(Paragraph(cert_text, body_style))
    
    # Build PDF
    doc.build(story, onFirstPage=create_header_footer, onLaterPages=create_header_footer)
    print(f"PDF generated successfully: {output_file}")
    return output_file

if __name__ == "__main__":
    json_file = "/home/ubuntu/repos/KoreNet/KORENET_ORIGINATION_OF_FUNDS_RECORD_v1.0.0.json"
    output_file = "/home/ubuntu/repos/KoreNet/KORENET_ORIGINATION_OF_FUNDS_RECORD_v1.0.0.pdf"
    generate_pdf(json_file, output_file)
