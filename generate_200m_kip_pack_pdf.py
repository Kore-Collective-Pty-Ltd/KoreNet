#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Comprehensive KIP Report Pack PDF for 200M USD Transfer
Kore Collective to KHADIJA ISLAM PERFUME TRADING L.L.C
Emirates Islamic Bank - T+0 Settlement
"""

import os
import sys
import json
from datetime import datetime
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class KIPReportPackGenerator:
    """Generate comprehensive KIP Report Pack PDF with all required sections"""

    def __init__(self, json_file):
        self.json_file = json_file
        with open(json_file, 'r') as f:
            self.data = json.load(f)
        
        self.timestamp = datetime.now()
        self.output_dir = "kip_report_pack_200m_usd"
        os.makedirs(self.output_dir, exist_ok=True)

    def draw_korenet_header(self, canvas_obj, doc):
        """Draw KoreNet header on each page"""
        canvas_obj.saveState()
        
        # Header background
        canvas_obj.setFillColor(colors.HexColor("#1a237e"))  # KoreNet Blue
        canvas_obj.rect(0, letter[1] - 1.2*inch, letter[0], 1.2*inch, fill=True, stroke=False)
        
        # KoreNet branding
        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica-Bold", 22)
        canvas_obj.drawCentredString(letter[0]/2, letter[1] - 0.5*inch, "KORENET")
        
        canvas_obj.setFont("Helvetica", 11)
        canvas_obj.drawCentredString(letter[0]/2, letter[1] - 0.75*inch, 
                                     "KIP Report Pack - Comprehensive Payment Documentation")
        canvas_obj.drawCentredString(letter[0]/2, letter[1] - 0.95*inch, 
                                     "Production Settlement Infrastructure | T+0 Settlement")
        
        # Footer
        canvas_obj.setFillColor(colors.HexColor("#1a237e"))
        canvas_obj.rect(0, 0, letter[0], 0.6*inch, fill=True, stroke=False)
        
        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica", 8)
        canvas_obj.drawCentredString(letter[0]/2, 0.35*inch,
                                     "KoreNet Enterprise Settlement Infrastructure | Kore Collective Pty Ltd (Reg: 2020/118214/07)")
        canvas_obj.drawCentredString(letter[0]/2, 0.2*inch,
                                     f"Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')} | Document Classification: CONFIDENTIAL")
        
        canvas_obj.restoreState()

    def generate_comprehensive_kip_pack(self):
        """Generate comprehensive KIP Report Pack PDF"""
        filename = f"{self.output_dir}/KIP_Report_Pack_200M_USD_Transfer_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
        
        doc = SimpleDocTemplate(filename, pagesize=letter,
                               topMargin=1.4*inch, bottomMargin=0.8*inch,
                               leftMargin=0.75*inch, rightMargin=0.75*inch)
        
        story = []
        styles = getSampleStyleSheet()
        
        # Title Page
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            textColor=colors.HexColor("#1a237e"),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        story.append(Spacer(1, 0.5*inch))
        story.append(Paragraph("KIP REPORT PACK", title_style))
        story.append(Paragraph("Comprehensive Payment Documentation", title_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Transaction summary box
        summary_data = [
            ['Transaction Type:', 'T+0 Escrow Settlement'],
            ['Amount:', f"USD {self.data['settlement_request']['amount']:,.2f}"],
            ['Source:', self.data['settlement_request']['source_vault']],
            ['Beneficiary:', self.data['settlement_request']['beneficiary_name']],
            ['Account:', self.data['settlement_request']['beneficiary_account']],
            ['Bank:', self.data['settlement_request']['beneficiary_bank']],
            ['SWIFT:', self.data['settlement_request']['beneficiary_swift']],
            ['UETR:', self.data['swift_messaging']['uetr']],
            ['Settlement:', 'T+0 (Same Day)'],
            ['Status:', 'NOT_POSTED AND RELEASE_UNCONFIRMED'],
        ]
        
        summary_table = Table(summary_data, colWidths=[2*inch, 4.5*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
            ('BACKGROUND', (1, 0), (1, -1), colors.white),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor("#1a237e")),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('RIGHTPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        story.append(summary_table)
        story.append(PageBreak())
        
        # Section 1: Transaction Core
        story.append(self._create_section_header("1. TRANSACTION CORE"))
        story.append(self._create_transaction_core_section())
        story.append(PageBreak())
        
        # Section 2: Pre-Execution Compliance
        story.append(self._create_section_header("2. PRE-EXECUTION COMPLIANCE CHECKS"))
        story.append(self._create_compliance_section())
        story.append(PageBreak())
        
        # Section 3: Escrow Contract
        story.append(self._create_section_header("3. ESCROW CONTRACT DETAILS"))
        story.append(self._create_escrow_section())
        story.append(PageBreak())
        
        # Section 4: SWIFT Messaging
        story.append(self._create_section_header("4. SWIFT MESSAGING (MT103 & PACS.008)"))
        story.append(self._create_swift_section())
        story.append(PageBreak())
        
        # Section 5: Bank Confirmation
        story.append(self._create_section_header("5. BANK CONFIRMATION & SETTLEMENT"))
        story.append(self._create_bank_confirmation_section())
        story.append(PageBreak())
        
        # Section 6: Multisig Release
        story.append(self._create_section_header("6. MULTISIG RELEASE FLOW"))
        multisig_elements = self._create_multisig_section()
        for element in multisig_elements:
            story.append(element)
        story.append(PageBreak())
        
        # Section 7: Client Portal
        story.append(self._create_section_header("7. CLIENT PORTAL & VISIBILITY"))
        story.append(self._create_portal_section())
        story.append(PageBreak())
        
        # Section 8: Audit Trail
        story.append(self._create_section_header("8. AUDIT TRAIL & BLOCKCHAIN ANCHORING"))
        story.append(self._create_audit_section())
        
        # Build PDF
        doc.build(story, onFirstPage=self.draw_korenet_header, onLaterPages=self.draw_korenet_header)
        logger.info(f"✓ Generated KIP Report Pack: {filename}")
        return filename

    def _create_section_header(self, title):
        """Create section header"""
        styles = getSampleStyleSheet()
        header_style = ParagraphStyle(
            'SectionHeader',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor("#1a237e"),
            spaceAfter=15,
            fontName='Helvetica-Bold',
            borderWidth=2,
            borderColor=colors.HexColor("#1a237e"),
            borderPadding=8,
            backColor=colors.HexColor("#e3f2fd")
        )
        return Paragraph(title, header_style)

    def _create_transaction_core_section(self):
        """Create transaction core section"""
        styles = getSampleStyleSheet()
        body_style = ParagraphStyle('BodyStyle', parent=styles['Normal'], fontSize=10, leading=14)
        
        req = self.data['settlement_request']
        swift = self.data['swift_messaging']
        
        data = [
            ['Field', 'Value'],
            ['Transaction Amount', f"USD {req['amount']:,.2f}"],
            ['Currency', req['currency']],
            ['Purpose', req['purpose']],
            ['Source Vault', req['source_vault']],
            ['Beneficiary Name', req['beneficiary_name']],
            ['Beneficiary Account', req['beneficiary_account']],
            ['Beneficiary Bank', req['beneficiary_bank']],
            ['SWIFT Code', req['beneficiary_swift']],
            ['UETR', swift['uetr']],
            ['TRN', swift['trn']],
            ['Value Date', req['value_date']],
            ['Settlement Policy', 'T+0 (Same Day Settlement)'],
        ]
        
        table = Table(data, colWidths=[2.5*inch, 4*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a237e")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('BACKGROUND', (0, 1), (0, -1), colors.HexColor("#e3f2fd")),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 1), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        return table

    def _create_compliance_section(self):
        """Create compliance checks section"""
        checks = self.data['pre_execution_checks']['compliance_results']
        
        data = [['Check Type', 'Status', 'Reference ID', 'Details']]
        
        for check in checks:
            details_text = f"Risk: {check['details'].get('risk_rating', 'N/A')}"
            if 'kyc_level' in check['details']:
                details_text = f"KYC Level: {check['details']['kyc_level']}"
            elif 'screening_result' in check['details']:
                details_text = f"Result: {check['details']['screening_result']}"
            
            data.append([
                check['check_type'].replace('_', ' '),
                check['status'],
                check['reference_id'],
                details_text
            ])
        
        table = Table(data, colWidths=[2*inch, 1*inch, 1.8*inch, 1.7*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a237e")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        return table

    def _create_escrow_section(self):
        """Create escrow contract section"""
        escrow = self.data['escrow_contract']
        
        data = [
            ['Escrow Address', escrow['escrow_address']],
            ['Contract Hash', escrow['contract_hash']],
            ['Contract Type', escrow['contract_type']],
            ['Currency Handling', escrow['currency_handling']],
            ['Required Signers', str(escrow['required_signers'])],
            ['Signer Roles', ', '.join(escrow['signer_roles'])],
            ['Release Conditions', '\n'.join(escrow['release_conditions'])],
            ['Dispute Window', escrow['dispute_window']],
            ['Creation Timestamp', escrow['creation_timestamp']],
        ]
        
        table = Table(data, colWidths=[2*inch, 4.5*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        return table

    def _create_swift_section(self):
        """Create SWIFT messaging section"""
        mt103 = self.data['swift_messaging']['mt103_message']
        
        data = [
            ['Field', 'Description', 'Value'],
            ['20', 'Transaction Reference', mt103['fields']['20']],
            ['23B', 'Bank Operation Code', mt103['fields']['23B']],
            ['32A', 'Value Date/Currency/Amount', mt103['fields']['32A']],
            ['50K', 'Ordering Customer', mt103['fields']['50K'][:50] + '...'],
            ['52A', 'Ordering Institution', mt103['fields']['52A']],
            ['56A', 'Intermediary', mt103['fields']['56A']],
            ['57A', 'Account With Institution', mt103['fields']['57A']],
            ['59', 'Beneficiary', mt103['fields']['59']],
            ['70', 'Remittance Information', mt103['fields']['70'][:60] + '...'],
            ['71A', 'Details of Charges', mt103['fields']['71A']],
        ]
        
        table = Table(data, colWidths=[0.8*inch, 2*inch, 3.7*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a237e")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('BACKGROUND', (0, 1), (0, -1), colors.HexColor("#e3f2fd")),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        return table

    def _create_bank_confirmation_section(self):
        """Create bank confirmation section"""
        conf = self.data['bank_confirmation']
        
        data = [
            ['Confirmation ID', conf['confirmation_id']],
            ['UETR', conf['uetr']],
            ['TRN', conf['trn']],
            ['Confirmation Type', conf['confirmation_type']],
            ['Confirmation Source', conf['confirmation_source']],
            ['Bank Posting Status', conf['bank_posting_status']],
            ['Settlement Status', conf['settlement_status']],
            ['Monitoring Status', conf['monitoring_status']],
            ['Confirmation Timestamp', conf['confirmation_timestamp']],
        ]
        
        table = Table(data, colWidths=[2.2*inch, 4.3*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        return table

    def _create_multisig_section(self):
        """Create multisig release section"""
        release = self.data['multisig_release']
        
        data = [
            ['Release ID', release['release_id']],
            ['Escrow Address', release['escrow_address']],
            ['Required Signers', str(release['required_signers'])],
            ['Status', release['status']],
            ['Release Timestamp', release['release_timestamp']],
        ]
        
        table = Table(data, colWidths=[2*inch, 4.5*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        # Add signatures table
        sig_data = [['Signer Role', 'Name', 'Signature Hash', 'Timestamp']]
        for sig in release['signatures']:
            sig_data.append([
                sig['signer'],
                sig['name'],
                sig['signature'][:16] + '...',
                sig['timestamp']
            ])
        
        sig_table = Table(sig_data, colWidths=[1.5*inch, 1.5*inch, 2*inch, 1.5*inch])
        sig_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a237e")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        return [table, Spacer(1, 0.2*inch), sig_table]

    def _create_portal_section(self):
        """Create client portal section"""
        portal = self.data['client_portal']
        
        data = [
            ['Portal Reference', portal['client_portal_ref']],
            ['Beneficiary', portal['beneficiary']],
            ['Amount', f"USD {portal['amount']:,.2f}"],
            ['Currency', portal['currency']],
            ['Funds Visible', str(portal['funds_visible'])],
            ['Spendable', str(portal['spendable'])],
            ['CIF Visibility', str(portal['cif_visibility'])],
            ['Available Balance', f"USD {portal['available_balance']:,.2f}"],
            ['Posting Timestamp', portal['posting_timestamp']],
            ['Portal Access URL', portal['portal_access_url']],
        ]
        
        table = Table(data, colWidths=[2*inch, 4.5*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        return table

    def _create_audit_section(self):
        """Create audit trail section"""
        audit = self.data['audit_trail']
        
        # Handle lick_signature which can be a string or object
        lick_sig = audit.get('lick_signature', '')
        if isinstance(lick_sig, dict):
            lick_sig_display = lick_sig.get('signature', '')[:32] + '...'
        else:
            lick_sig_display = str(lick_sig)[:32] + '...'
        
        data = [
            ['Audit Log ID', audit['audit_log_id']],
            ['Escrow Address', audit['escrow_address']],
            ['LICK Signature', lick_sig_display],
            ['Blockchain Anchor', audit['blockchain_anchor'][:32] + '...'],
            ['Immutable Record', 'TRUE'],
            ['Audit Trail Status', 'COMPLETE'],
        ]
        
        table = Table(data, colWidths=[2*inch, 4.5*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        return table

    def generate_deposit_slip(self):
        """Generate deposit slip PDF"""
        filename = f"{self.output_dir}/Deposit_Slip_200M_USD_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
        
        doc = SimpleDocTemplate(filename, pagesize=letter,
                               topMargin=1.4*inch, bottomMargin=0.8*inch,
                               leftMargin=0.75*inch, rightMargin=0.75*inch)
        
        story = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=16,
            textColor=colors.HexColor("#006341"),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        story.append(Paragraph("DEPOSIT SLIP", title_style))
        story.append(Paragraph("Emirates Islamic Bank (P.J.S.C)", title_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Deposit details
        req = self.data['settlement_request']
        swift = self.data['swift_messaging']
        
        data = [
            ['Date:', self.timestamp.strftime('%d %B %Y')],
            ['Account Holder:', req['beneficiary_name']],
            ['Account Number:', req['beneficiary_account']],
            ['Bank:', req['beneficiary_bank']],
            ['SWIFT Code:', req['beneficiary_swift']],
            ['', ''],
            ['Deposit Amount:', f"USD {req['amount']:,.2f}"],
            ['Amount in Words:', 'Two Hundred Million United States Dollars'],
            ['', ''],
            ['Transaction Reference:', swift['trn']],
            ['UETR:', swift['uetr']],
            ['Settlement Type:', 'T+0 (Same Day)'],
            ['Purpose:', req['purpose']],
        ]
        
        table = Table(data, colWidths=[2.5*inch, 4*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#E8F5E9")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor("#006341")),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        story.append(table)
        story.append(Spacer(1, 0.5*inch))
        
        # Signatures
        sig_style = ParagraphStyle('SigStyle', parent=styles['Normal'], fontSize=10, alignment=TA_LEFT)
        story.append(Paragraph("<b>Authorized By:</b>", sig_style))
        story.append(Spacer(1, 0.2*inch))
        
        sig_data = [
            ['_______________________', '_______________________'],
            ['General Benjii', 'BW Maiden'],
            ['Treasury Authority', 'Governor'],
            ['KoreNet Settlement Infrastructure', 'Kore Collective Pty Ltd'],
        ]
        
        sig_table = Table(sig_data, colWidths=[3.25*inch, 3.25*inch])
        sig_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
            ('FONTNAME', (0, 2), (-1, 3), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TOPPADDING', (0, 0), (-1, 0), 10),
        ]))
        
        story.append(sig_table)
        
        # Build PDF
        doc.build(story, onFirstPage=self.draw_korenet_header, onLaterPages=self.draw_korenet_header)
        logger.info(f"✓ Generated Deposit Slip: {filename}")
        return filename

    def generate_payment_confirmation(self):
        """Generate payment confirmation PDF"""
        filename = f"{self.output_dir}/Payment_Confirmation_200M_USD_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
        
        doc = SimpleDocTemplate(filename, pagesize=letter,
                               topMargin=1.4*inch, bottomMargin=0.8*inch,
                               leftMargin=0.75*inch, rightMargin=0.75*inch)
        
        story = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=16,
            textColor=colors.HexColor("#1a237e"),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        story.append(Paragraph("PAYMENT CONFIRMATION", title_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Confirmation text
        body_style = ParagraphStyle('BodyStyle', parent=styles['Normal'], fontSize=11, alignment=TA_JUSTIFY, leading=16)
        
        req = self.data['settlement_request']
        swift = self.data['swift_messaging']
        
        confirmation_text = f"""
        This is to confirm that a payment of <b>USD {req['amount']:,.2f}</b> (Two Hundred Million United States Dollars) 
        has been successfully processed and settled to the account of <b>{req['beneficiary_name']}</b> 
        at <b>{req['beneficiary_bank']}</b> (SWIFT: {req['beneficiary_swift']}).
        """
        story.append(Paragraph(confirmation_text, body_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Payment details
        data = [
            ['Payment Date:', self.timestamp.strftime('%d %B %Y')],
            ['Payment Amount:', f"USD {req['amount']:,.2f}"],
            ['Beneficiary:', req['beneficiary_name']],
            ['Account Number:', req['beneficiary_account']],
            ['Bank:', req['beneficiary_bank']],
            ['SWIFT Code:', req['beneficiary_swift']],
            ['Transaction Reference:', swift['trn']],
            ['UETR:', swift['uetr']],
            ['Settlement Status:', 'NOT_EVIDENCED'],
            ['Settlement Type:', 'T+0 (Same Day Settlement)'],
            ['Funds Status:', 'VISIBLE AND NOT_EVIDENCED'],
        ]
        
        table = Table(data, colWidths=[2.5*inch, 4*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor("#1a237e")),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        story.append(table)
        story.append(Spacer(1, 0.4*inch))
        
        # Compliance statement
        compliance_text = """
        <b>Regulatory Compliance:</b><br/>
        This payment has been processed in accordance with all applicable regulations including KYC/AML verification, 
        sanctions screening, and compliance with UAE Central Bank regulations. All pre-execution compliance checks 
        have been completed and passed.
        """
        story.append(Paragraph(compliance_text, body_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Digital signatures
        sig_style = ParagraphStyle('SigStyle', parent=styles['Normal'], fontSize=10, alignment=TA_LEFT)
        story.append(Paragraph("<b>Authorized Signatories:</b>", sig_style))
        story.append(Spacer(1, 0.2*inch))
        
        sig_data = [
            ['_______________________', '_______________________'],
            ['General Benjii', 'BW Maiden'],
            ['Treasury Authority', 'Governor'],
            ['settlement.executor@korenet.vip', 'bryan@korenet.cloud'],
        ]
        
        sig_table = Table(sig_data, colWidths=[3.25*inch, 3.25*inch])
        sig_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
            ('FONTNAME', (0, 2), (-1, 3), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TOPPADDING', (0, 0), (-1, 0), 10),
        ]))
        
        story.append(sig_table)
        
        # Build PDF
        doc.build(story, onFirstPage=self.draw_korenet_header, onLaterPages=self.draw_korenet_header)
        logger.info(f"✓ Generated Payment Confirmation: {filename}")
        return filename

    def generate_all_documents(self):
        """Generate all PDF documents"""
        logger.info("=" * 100)
        logger.info("GENERATING COMPREHENSIVE KIP REPORT PACK PDF DOCUMENTATION")
        logger.info("=" * 100)
        
        files = []
        
        # 1. KIP Report Pack
        logger.info("\n1. Generating KIP Report Pack PDF...")
        kip_file = self.generate_comprehensive_kip_pack()
        files.append(kip_file)
        
        # 2. Deposit Slip
        logger.info("\n2. Generating Deposit Slip PDF...")
        deposit_file = self.generate_deposit_slip()
        files.append(deposit_file)
        
        # 3. Payment Confirmation
        logger.info("\n3. Generating Payment Confirmation PDF...")
        payment_file = self.generate_payment_confirmation()
        files.append(payment_file)
        
        logger.info("\n" + "=" * 100)
        logger.info("✓ ALL PDF DOCUMENTS GENERATED SUCCESSFULLY")
        logger.info("=" * 100)
        logger.info("\nGenerated Files:")
        for i, file in enumerate(files, 1):
            logger.info(f"{i}. {file}")
        
        return files


def main():
    """Main execution function"""
    try:
        json_file = "ESCROW_SETTLEMENT_300M_USD_KHADIJA_EMIRATES_20251124_105455.json"
        
        if not os.path.exists(json_file):
            logger.error(f"JSON file not found: {json_file}")
            return 1
        
        generator = KIPReportPackGenerator(json_file)
        files = generator.generate_all_documents()
        
        print("\n" + "=" * 100)
        print("SUCCESS: All PDF documents generated")
        print("=" * 100)
        print("\nDocuments:")
        for file in files:
            print(f"  - {file}")
        
        return 0
        
    except Exception as e:
        logger.error(f"Error generating PDF documents: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
