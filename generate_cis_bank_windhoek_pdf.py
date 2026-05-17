#!/usr/bin/env python3
"""
Generate Corporate Information Sheet (CIS) PDF for Kore Collective Pty Ltd
with Bank Windhoek Treasury Account, Proof of Funds, and Origin of Funds documentation.

Includes:
- Corporate particulars and registration details
- Board of Directors and beneficial ownership
- Board Resolution authorizing Bryan Wayne Maiden for trade
- Bank Windhoek Treasury Account details
- Proof of Funds documentation
- Origin of Funds verification
- Compliance certifications
- Digital signatures and blockchain anchoring
"""

import json
from datetime import datetime, timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY


def create_header_footer(canvas, doc):
    """Add Kore Collective letterhead header and footer to each page"""
    canvas.saveState()
    
    # Header background
    canvas.setFillColor(colors.HexColor('#1a1a2e'))
    canvas.rect(0, A4[1] - 80, A4[0], 80, fill=True, stroke=False)
    
    # Header text
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica-Bold', 18)
    canvas.drawString(40, A4[1] - 35, "KORE COLLECTIVE PTY LTD")
    
    canvas.setFont('Helvetica', 10)
    canvas.drawString(40, A4[1] - 50, "Registration Number: 2020/118214/07 | South Africa")
    canvas.drawString(40, A4[1] - 65, "CORPORATE INFORMATION SHEET (CIS) - BANK WINDHOEK TREASURY")
    
    # Document classification
    canvas.setFillColor(colors.HexColor('#ff6b6b'))
    canvas.setFont('Helvetica-Bold', 9)
    canvas.drawRightString(A4[0] - 40, A4[1] - 35, "CONFIDENTIAL")
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica', 9)
    canvas.drawRightString(A4[0] - 40, A4[1] - 50, "Trade KYC / Banking Compliance")
    canvas.drawRightString(A4[0] - 40, A4[1] - 65, f"Page {doc.page}")
    
    # Footer
    canvas.setFillColor(colors.HexColor('#1a1a2e'))
    canvas.rect(0, 0, A4[0], 50, fill=True, stroke=False)
    
    canvas.setFillColor(colors.white)
    canvas.setFont('Helvetica', 8)
    canvas.drawString(40, 35, "Kore Collective Pty Ltd | 70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa")
    canvas.drawString(40, 22, "This document is confidential and intended for banking and regulatory compliance purposes only.")
    canvas.drawString(40, 10, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')} | Blockchain Anchored | KoreNet Verified")
    
    canvas.restoreState()


def generate_cis_pdf(json_path, output_path):
    """Generate comprehensive CIS PDF from JSON data"""
    
    # Load JSON data
    with open(json_path, 'r') as f:
        data = json.load(f)
    
    cis = data['CORPORATE_INFORMATION_SHEET']
    
    # Create PDF document
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=100,
        bottomMargin=70
    )
    
    # Styles
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#1a1a2e'),
        spaceAfter=12,
        alignment=TA_CENTER
    )
    
    section_style = ParagraphStyle(
        'SectionHeader',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#1a1a2e'),
        spaceBefore=16,
        spaceAfter=8,
        borderPadding=4,
        backColor=colors.HexColor('#e8e8e8')
    )
    
    subsection_style = ParagraphStyle(
        'SubsectionHeader',
        parent=styles['Heading3'],
        fontSize=10,
        textColor=colors.HexColor('#2d3436'),
        spaceBefore=10,
        spaceAfter=6
    )
    
    body_style = ParagraphStyle(
        'BodyText',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#2d3436'),
        spaceAfter=6,
        alignment=TA_JUSTIFY
    )
    
    label_style = ParagraphStyle(
        'Label',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#636e72'),
        spaceAfter=2
    )
    
    value_style = ParagraphStyle(
        'Value',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#2d3436'),
        spaceAfter=4
    )
    
    # Build document content
    story = []
    
    # Title
    story.append(Paragraph("CORPORATE INFORMATION SHEET (CIS)", title_style))
    story.append(Paragraph("Trade KYC / Banking Compliance / AML Verification", body_style))
    story.append(Spacer(1, 12))
    
    # Document Metadata
    story.append(Paragraph("DOCUMENT INFORMATION", section_style))
    meta = cis['document_metadata']
    meta_data = [
        ['Document ID:', meta['document_id']],
        ['Document Type:', meta['document_type']],
        ['Version:', meta['version']],
        ['Generation Date:', meta['generation_timestamp']],
        ['Classification:', meta['classification']],
        ['Purpose:', meta['regulatory_purpose']]
    ]
    meta_table = Table(meta_data, colWidths=[120, 380])
    meta_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#636e72')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2d3436')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 12))
    
    # Corporate Particulars
    story.append(Paragraph("1. CORPORATE PARTICULARS", section_style))
    corp = cis['corporate_particulars']
    corp_data = [
        ['Corporation Name:', corp['corporation_name']],
        ['Trading Name:', corp['trading_name']],
        ['Registration Number:', corp['registration_number']],
        ['Entity Type:', corp['entity_type']],
        ['Date of Incorporation:', corp['date_of_incorporation']],
        ['Jurisdiction:', f"{corp['jurisdiction_of_incorporation']['city']}, {corp['jurisdiction_of_incorporation']['province']}, {corp['jurisdiction_of_incorporation']['country']}"],
        ['Registrar:', corp['jurisdiction_of_incorporation']['registrar']],
        ['Legal Status:', corp['legal_status']],
        ['Annual Turnover:', corp['annual_turnover_category']],
        ['Employee Count:', corp['employee_count_range']]
    ]
    corp_table = Table(corp_data, colWidths=[120, 380])
    corp_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#636e72')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2d3436')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(corp_table)
    story.append(Spacer(1, 12))
    
    # Registered Address
    story.append(Paragraph("2. REGISTERED ADDRESS", section_style))
    addr = cis['registered_address']
    addr_text = f"{addr['street_address']}, {addr['city']}, {addr['province']}, {addr['country']}, {addr['postal_code']}"
    story.append(Paragraph(addr_text, body_style))
    story.append(Spacer(1, 12))
    
    # Board of Directors
    story.append(Paragraph("3. BOARD OF DIRECTORS", section_style))
    directors_header = [['Name', 'Title', 'Nationality', 'Signatory Authority', 'Status']]
    directors_data = []
    for director in cis['board_of_directors']:
        directors_data.append([
            director['full_name'],
            director['title'],
            director['nationality'],
            'Full Authority' if director['is_authorized_signatory'] else 'Limited',
            f"PEP: {director['pep_status']} | Sanctions: {director['sanctions_status']}"
        ])
    
    directors_table = Table(directors_header + directors_data, colWidths=[100, 120, 70, 80, 130])
    directors_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dfe6e9')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(directors_table)
    story.append(Spacer(1, 12))
    
    # Beneficial Ownership
    story.append(Paragraph("4. BENEFICIAL OWNERSHIP", section_style))
    ubo = cis['beneficial_ownership']['ultimate_beneficial_owner']
    ubo_data = [
        ['Ultimate Beneficial Owner:', ubo['full_name']],
        ['Ownership Percentage:', ubo['ownership_percentage']],
        ['Nationality:', ubo['nationality']],
        ['Verification Status:', ubo['verification_status']],
        ['PEP Screening:', ubo['pep_screening']],
        ['Sanctions Screening:', ubo['sanctions_screening']],
        ['Source of Wealth:', ubo['source_of_wealth']]
    ]
    ubo_table = Table(ubo_data, colWidths=[150, 350])
    ubo_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#636e72')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2d3436')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(ubo_table)
    story.append(Spacer(1, 12))
    
    # Board Resolution - Important for Trade KYC
    story.append(PageBreak())
    story.append(Paragraph("5. BOARD RESOLUTION - AUTHORIZATION FOR TRADE", section_style))
    resolution = cis['board_resolution']
    
    story.append(Paragraph(f"<b>Resolution Number:</b> {resolution['resolution_number']}", body_style))
    story.append(Paragraph(f"<b>Resolution Date:</b> {resolution['resolution_date']}", body_style))
    story.append(Paragraph(f"<b>Resolution Type:</b> {resolution['resolution_type']}", body_style))
    story.append(Spacer(1, 8))
    
    # Resolution text in a bordered box
    resolution_text = resolution['resolution_text']
    story.append(Paragraph("<b>RESOLUTION TEXT:</b>", subsection_style))
    
    resolution_table = Table([[Paragraph(resolution_text, body_style)]], colWidths=[500])
    resolution_table.setStyle(TableStyle([
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a1a2e')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8f9fa')),
        ('PADDING', (0, 0), (-1, -1), 12),
    ]))
    story.append(resolution_table)
    story.append(Spacer(1, 12))
    
    res_details = [
        ['Authorized Signatory:', resolution['authorized_signatory']],
        ['Title:', resolution['authorized_signatory_title']],
        ['Witness 1:', resolution['witness_1']],
        ['Witness 2:', resolution['witness_2']],
        ['Corporate Seal:', resolution['corporate_seal']],
        ['Notarization Status:', resolution['notarization_status']],
        ['Notarization Reference:', resolution['notarization_reference']]
    ]
    res_table = Table(res_details, colWidths=[150, 350])
    res_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#636e72')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2d3436')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(res_table)
    story.append(Spacer(1, 12))
    
    # Bank Windhoek Treasury Account
    story.append(Paragraph("6. TREASURY ACCOUNT - BANK WINDHOEK", section_style))
    treasury = cis['treasury_account_bank_windhoek']
    
    treasury_data = [
        ['Bank Name:', treasury['bank_name']],
        ['Bank Address:', treasury['bank_address']],
        ['SWIFT Code:', treasury['swift_code']],
        ['Account Type:', treasury['account_type']],
        ['Account Name:', treasury['account_name']],
        ['Account Number:', treasury['account_number']],
        ['Branch Code:', treasury['branch_code']],
        ['Branch Name:', treasury['branch_name']],
        ['Primary Currency:', treasury['currency']],
        ['Multi-Currency:', 'Enabled' if treasury['multi_currency_enabled'] else 'Disabled'],
        ['Supported Currencies:', ', '.join(treasury['supported_currencies'])],
        ['Account Status:', treasury['account_status']],
        ['Account Purpose:', treasury['account_purpose']]
    ]
    treasury_table = Table(treasury_data, colWidths=[150, 350])
    treasury_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#636e72')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2d3436')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('BACKGROUND', (1, 5), (1, 5), colors.HexColor('#e8f5e9')),  # Highlight account number
    ]))
    story.append(treasury_table)
    story.append(Spacer(1, 8))
    
    # Correspondent Bank
    story.append(Paragraph("Correspondent Bank:", subsection_style))
    corr = treasury['correspondent_bank']
    story.append(Paragraph(f"{corr['name']} | SWIFT: {corr['swift']} | {corr['location']}", body_style))
    story.append(Spacer(1, 8))
    
    # Account Limits
    story.append(Paragraph("Account Limits:", subsection_style))
    limits = treasury['account_limits']
    limits_data = [
        ['Daily Limit:', limits['daily_limit']],
        ['Transaction Limit:', limits['transaction_limit']],
        ['Weekly Limit:', limits['weekly_limit']]
    ]
    limits_table = Table(limits_data, colWidths=[150, 350])
    limits_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#636e72')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#27ae60')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(limits_table)
    story.append(Spacer(1, 12))
    
    # Proof of Funds
    story.append(PageBreak())
    story.append(Paragraph("7. PROOF OF FUNDS", section_style))
    pof = cis['proof_of_funds']
    
    pof_header = [
        ['Verification Date:', pof['verification_date']],
        ['Verification Officer:', pof['verification_officer']],
        ['Verification Status:', pof['verification_status']]
    ]
    pof_table = Table(pof_header, colWidths=[150, 350])
    pof_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#636e72')),
        ('TEXTCOLOR', (1, 2), (1, 2), colors.HexColor('#27ae60')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(pof_table)
    story.append(Spacer(1, 8))
    
    # Vault Holdings
    story.append(Paragraph("Vault Holdings:", subsection_style))
    vault = pof['vault_holdings']
    story.append(Paragraph(f"<b>Vault ID:</b> {vault['vault_id']}", body_style))
    story.append(Paragraph(f"<b>Vault Type:</b> {vault['vault_type']}", body_style))
    
    holdings_header = [['Currency', 'Balance']]
    holdings_data = [[k, v] for k, v in vault['total_holdings'].items()]
    holdings_table = Table(holdings_header + holdings_data, colWidths=[150, 350])
    holdings_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (1, 1), (1, -1), 'RIGHT'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dfe6e9')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(holdings_table)
    story.append(Spacer(1, 12))
    
    # Supporting Documents
    story.append(Paragraph("Supporting Documents:", subsection_style))
    docs_header = [['Document Type', 'Reference/Issuer', 'Status']]
    docs_data = []
    for support_doc in pof['supporting_documents']:
        ref = support_doc.get('reference', support_doc.get('issuing_bank', support_doc.get('auditor', 'N/A')))
        docs_data.append([support_doc['document_type'], ref, support_doc['verification_status']])
    
    docs_table = Table(docs_header + docs_data, colWidths=[150, 250, 100])
    docs_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (2, 1), (2, -1), colors.HexColor('#27ae60')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dfe6e9')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(docs_table)
    story.append(Spacer(1, 12))
    
    # Linked Origination of Funds Record
    story.append(Paragraph("Linked Origination of Funds Record:", subsection_style))
    linked = pof['linked_origination_of_funds_record']
    linked_data = [
        ['Document ID:', linked['document_id']],
        ['Document Reference:', linked['document_reference']],
        ['Clearance Tier:', linked['clearance_tier']],
        ['Record Status:', linked['record_status']],
        ['Compliance Classification:', linked['compliance_classification']]
    ]
    linked_table = Table(linked_data, colWidths=[150, 350])
    linked_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#636e72')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2d3436')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(linked_table)
    story.append(Spacer(1, 12))
    
    # Origin of Funds
    story.append(Paragraph("8. ORIGIN OF FUNDS", section_style))
    oof = cis['origin_of_funds']
    
    story.append(Paragraph(f"<b>Origin Category:</b> {oof['origin_category']}", body_style))
    story.append(Paragraph(f"<b>Jurisdiction:</b> {oof['jurisdiction_of_origin']}", body_style))
    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>Origin Description:</b>", body_style))
    story.append(Paragraph(oof['origin_description'], body_style))
    story.append(Spacer(1, 8))
    
    story.append(Paragraph(f"<b>Regulatory Framework:</b> {', '.join(oof['regulatory_framework'])}", body_style))
    story.append(Spacer(1, 8))
    
    # Verification Trail
    story.append(Paragraph("Verification Trail:", subsection_style))
    trail = oof['verification_trail']
    trail_data = [
        ['KYC Status:', trail['kyc_status']],
        ['AML Risk Score:', str(trail['aml_risk_score'])],
        ['AML Classification:', trail['aml_classification']],
        ['Sanctions Check:', trail['sanctions_check']],
        ['PEP Screening:', trail['pep_screening']],
        ['Adverse Media:', trail['adverse_media']],
        ['FATF Rating:', trail['fatf_jurisdiction_rating']]
    ]
    trail_table = Table(trail_data, colWidths=[150, 350])
    trail_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#636e72')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#27ae60')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(trail_table)
    story.append(Spacer(1, 12))
    
    # Sample Transactions
    story.append(Paragraph("Sample Transaction History:", subsection_style))
    tx_header = [['Reference', 'Type', 'Amount', 'Counterparty', 'Status']]
    tx_data = []
    for tx in oof['transaction_history']['sample_transactions']:
        tx_data.append([tx['reference'], tx['type'], tx['amount'], tx['counterparty'], tx['status']])
    
    tx_table = Table(tx_header + tx_data, colWidths=[120, 60, 100, 120, 100])
    tx_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (4, 1), (4, -1), colors.HexColor('#27ae60')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dfe6e9')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(tx_table)
    story.append(Spacer(1, 12))
    
    # Compliance Certifications
    story.append(PageBreak())
    story.append(Paragraph("9. COMPLIANCE CERTIFICATIONS", section_style))
    compliance = cis['compliance_certifications']
    
    # KYC Verification
    story.append(Paragraph("KYC Verification:", subsection_style))
    kyc = compliance['kyc_verification']
    story.append(Paragraph(f"<b>Status:</b> {kyc['status']} | <b>Level:</b> {kyc['verification_level']} | <b>Date:</b> {kyc['verification_date']}", body_style))
    story.append(Paragraph(f"<b>Checks Completed:</b> {', '.join(kyc['checks_completed'])}", body_style))
    story.append(Spacer(1, 8))
    
    # AML Screening
    story.append(Paragraph("AML Screening:", subsection_style))
    aml = compliance['aml_screening']
    story.append(Paragraph(f"<b>Status:</b> {aml['status']} | <b>Risk Level:</b> {aml['risk_level']} | <b>Date:</b> {aml['screening_date']}", body_style))
    story.append(Paragraph(f"<b>Lists Checked:</b> {', '.join(aml['lists_checked'])}", body_style))
    story.append(Paragraph(f"<b>Matches Found:</b> {aml['matches_found']} | <b>SARs:</b> {aml['suspicious_activity_reports']}", body_style))
    story.append(Spacer(1, 8))
    
    # Regulatory Compliance
    story.append(Paragraph("Regulatory Compliance:", subsection_style))
    reg_header = [['Framework', 'Status', 'Reference']]
    reg_data = []
    for reg in compliance['regulatory_compliance']:
        ref = reg.get('reference', reg.get('capital_adequacy', reg.get('implementation', 'N/A')))
        reg_data.append([reg['framework'], reg['status'], ref])
    
    reg_table = Table(reg_header + reg_data, colWidths=[150, 150, 200])
    reg_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (1, 1), (1, -1), colors.HexColor('#27ae60')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dfe6e9')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(reg_table)
    story.append(Spacer(1, 12))
    
    # Digital Signatures
    story.append(Paragraph("10. DIGITAL SIGNATURES AND CERTIFICATION", section_style))
    sigs = cis['digital_signatures']
    
    # Certification Statement
    cert_table = Table([[Paragraph(f"<i>{sigs['certification_statement']}</i>", body_style)]], colWidths=[500])
    cert_table.setStyle(TableStyle([
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#1a1a2e')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fff3cd')),
        ('PADDING', (0, 0), (-1, -1), 12),
    ]))
    story.append(cert_table)
    story.append(Spacer(1, 12))
    
    # Certifying Officer
    story.append(Paragraph("Certifying Officer:", subsection_style))
    cert_officer = sigs['certifying_officer']
    story.append(Paragraph(f"<b>{cert_officer['name']}</b> - {cert_officer['title']}", body_style))
    story.append(Paragraph(f"Signature Date: {cert_officer['signature_date']}", body_style))
    story.append(Paragraph(f"Signature Hash: {cert_officer['signature_hash']}", label_style))
    story.append(Spacer(1, 8))
    
    # Witness Signatures
    story.append(Paragraph("Witness Signatures:", subsection_style))
    for witness in sigs['witness_signatures']:
        story.append(Paragraph(f"<b>{witness['name']}</b> - {witness['title']}", body_style))
        story.append(Paragraph(f"Signature Hash: {witness['signature_hash']}", label_style))
    story.append(Spacer(1, 8))
    
    # Notary Public
    story.append(Paragraph("Notary Public:", subsection_style))
    notary = sigs['notary_public']
    story.append(Paragraph(f"Notarization Date: {notary['notarization_date']}", body_style))
    story.append(Paragraph(f"Notary Reference: {notary['notary_reference']}", body_style))
    story.append(Paragraph(f"Signature Hash: {notary['signature_hash']}", label_style))
    story.append(Spacer(1, 8))
    
    # Blockchain Anchoring
    story.append(Paragraph("Blockchain Anchoring:", subsection_style))
    anchor = sigs['blockchain_anchoring']
    story.append(Paragraph(f"Chain: {anchor['chain']} | Timestamp: {anchor['timestamp']}", body_style))
    story.append(Paragraph(f"Anchor Hash: {anchor['anchor_hash']}", label_style))
    story.append(Spacer(1, 12))
    
    # Document Validity
    story.append(Paragraph("11. DOCUMENT VALIDITY", section_style))
    validity = cis['document_validity']
    validity_data = [
        ['Issue Date:', validity['issue_date']],
        ['Expiry Date:', validity['expiry_date']],
        ['Document Status:', validity['document_status']],
        ['Renewal Required:', 'Yes' if validity['renewal_required'] else 'No']
    ]
    validity_table = Table(validity_data, colWidths=[150, 350])
    validity_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#636e72')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2d3436')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(validity_table)
    
    # Build PDF
    doc.build(story, onFirstPage=create_header_footer, onLaterPages=create_header_footer)
    print(f"CIS PDF generated successfully: {output_path}")


if __name__ == "__main__":
    json_path = "/home/ubuntu/repos/KoreNet/KORE_COLLECTIVE_CIS_BANK_WINDHOEK_TREASURY.json"
    output_path = "/home/ubuntu/repos/KoreNet/KORE_COLLECTIVE_CIS_BANK_WINDHOEK_TREASURY.pdf"
    generate_cis_pdf(json_path, output_path)
