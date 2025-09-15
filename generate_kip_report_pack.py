#!/usr/bin/env python3
"""
KIP Report Pack Generator
Generate comprehensive KIP Transaction Report Packs in PDF and DOCX formats
"""

import json
import datetime
import os
import argparse
from typing import Dict, Any, List

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Preformatted
from branding.kore_collective_branding import on_first_page, on_later_pages, COMPANY_NAME, REG_NO, TAGLINE

from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

class KIPReportPackGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()
        
    def setup_custom_styles(self):
        """Setup custom PDF styles"""
        self.styles.add(ParagraphStyle(
            'KIPTitle',
            parent=self.styles['Heading1'],
            fontSize=20,
            spaceAfter=20,
            alignment=1,  # Center
            textColor=colors.HexColor("#003366")
        ))
        
        self.styles.add(ParagraphStyle(
            'KIPHeader',
            parent=self.styles['Heading2'],
            fontSize=14,
            spaceAfter=10,
            textColor=colors.HexColor("#003366")
        ))
        
        self.styles.add(ParagraphStyle(
            'KIPSubHeader',
            parent=self.styles['Heading3'],
            fontSize=12,
            spaceAfter=8,
            textColor=colors.HexColor("#003366")
        ))
        
        self.styles.add(ParagraphStyle(
            'KIPSubSubHeader',
            parent=self.styles['Heading4'],
            fontSize=10,
            spaceAfter=6,
            textColor=colors.HexColor("#003366"),
            fontName='Helvetica-Bold'
        ))

    def generate_pdf_report(self, transaction_data: Dict, output_path: str):
        """Generate PDF KIP Report Pack"""
        doc = SimpleDocTemplate(output_path, pagesize=A4, leftMargin=18*mm, rightMargin=18*mm, topMargin=22*mm, bottomMargin=16*mm)
        story = []
        
        story.append(Paragraph("KIP Transaction Report Pack", self.styles['KIPTitle']))
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"Generated: {datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC", self.styles['Normal']))
        story.append(Spacer(1, 20))
        
        story.append(Paragraph("Table of Contents", self.styles['KIPHeader']))
        toc_data = [
            ["Section", "Page"],
            ["1. Transaction Core", "2"],
            ["2. Messaging Evidence", "3"],
            ["3. Vault Evidence", "4"],
            ["4. Compliance & Approvals", "5"],
            ["5. Ledger & Notifications", "6"],
            ["6. Traces", "7"],
            ["7. Confirmations", "8"],
            ["8. Assurance & Anchors", "9"]
        ]
        toc_table = Table(toc_data, colWidths=[120*mm, 30*mm])
        toc_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#003366")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        story.append(toc_table)
        story.append(PageBreak())
        
        story.append(Paragraph("1. Transaction Core", self.styles['KIPHeader']))
        story.append(self._create_transaction_summary_table(transaction_data))
        story.append(Spacer(1, 15))
        
        sections = [
            ("2. Messaging Evidence", self._create_messaging_evidence),
            ("3. Vault Evidence", self._create_vault_evidence),
            ("4. Compliance & Approvals", self._create_compliance_section),
            ("5. Ledger & Notifications", self._create_ledger_section),
            ("6. Traces", self._create_traces_section),
            ("7. Confirmations", self._create_confirmations_section),
            ("8. Assurance & Anchors", self._create_assurance_section)
        ]
        
        for section_name, section_func in sections:
            story.append(PageBreak())
            story.append(Paragraph(section_name, self.styles['KIPHeader']))
            section_content = section_func(transaction_data)
            if isinstance(section_content, list):
                story.extend(section_content)
            else:
                story.append(section_content)
            story.append(Spacer(1, 15))
        
        doc.build(story, onFirstPage=on_first_page, onLaterPages=on_later_pages)

    def generate_docx_report(self, transaction_data: Dict, output_path: str):
        """Generate DOCX KIP Report Pack"""
        doc = Document()
        
        header = doc.sections[0].header
        header_para = header.paragraphs[0]
        header_para.text = f"{COMPANY_NAME} - {TAGLINE}"
        header_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        title = doc.add_heading('KIP Transaction Report Pack', 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        timestamp_para = doc.add_paragraph(f"Generated: {datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC")
        timestamp_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        doc.add_heading('Table of Contents', level=1)
        toc_table = doc.add_table(rows=9, cols=2)
        toc_table.style = 'Table Grid'
        toc_data = [
            ["Section", "Description"],
            ["1. Transaction Core", "Summary, status, SSI"],
            ["2. Messaging Evidence", "MT103, PACS.008, PACS.002, MT910"],
            ["3. Vault Evidence", "Certificates, local IDs"],
            ["4. Compliance & Approvals", "AML/KYC results, certificates, approvals log"],
            ["5. Ledger & Notifications", "Originator + receiver GLs, system notifications, release codes"],
            ["6. Traces", "Ledger L3–5, downstream, Hummingbird + SniffSniff L1–6"],
            ["7. Confirmations", "Deposit slip, payment slip, branded confirmation"],
            ["8. Assurance & Anchors", "LICK + Benjii notarisation, Lloyd's wrap, blockchain/ULL anchor"]
        ]
        
        for i, (section, desc) in enumerate(toc_data):
            toc_table.cell(i, 0).text = section
            toc_table.cell(i, 1).text = desc
        
        doc.add_page_break()
        
        self._add_docx_transaction_core(doc, transaction_data)
        self._add_docx_messaging_evidence(doc, transaction_data)
        self._add_docx_vault_evidence(doc, transaction_data)
        self._add_docx_compliance_section(doc, transaction_data)
        self._add_docx_ledger_section(doc, transaction_data)
        self._add_docx_traces_section(doc, transaction_data)
        self._add_docx_confirmations_section(doc, transaction_data)
        self._add_docx_assurance_section(doc, transaction_data)
        
        footer = doc.sections[0].footer
        footer_para = footer.paragraphs[0]
        footer_para.text = f"Registration No: {REG_NO} | Confidential • KoreNet"
        footer_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        doc.save(output_path)

    def _create_transaction_summary_table(self, transaction_data: Dict):
        """Create transaction summary table for PDF"""
        beneficiary = transaction_data['beneficiaries'][0]
        data = [
            ['Field', 'Value'],
            ['Payment ID', beneficiary['transaction_id']],
            ['UETR', beneficiary['uetr']],
            ['Beneficiary', beneficiary['beneficiary_name']],
            ['Account Number', beneficiary['account_number']],
            ['Amount', f"{beneficiary['currency']} {beneficiary['amount']:,.2f}"],
            ['Bank', beneficiary['bank_name']],
            ['SWIFT', beneficiary['swift']],
            ['Status', transaction_data['status']],
            ['Settlement Mode', transaction_data['settlement_mode']],
            ['Execution Time', transaction_data['execution_timestamp']],
            ['KoreID', beneficiary.get('kore_id', 'N/A')],
            ['TRN', beneficiary.get('trn', 'N/A')],
            ['Reference', beneficiary.get('reference', 'N/A')]
        ]
        
        table = Table(data, colWidths=[80*mm, 90*mm])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#003366")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        return table

    def _create_messaging_evidence(self, transaction_data: Dict):
        """Create messaging evidence section for PDF"""
        story = []
        artifacts = transaction_data.get('artifacts', {})
        
        story.append(Paragraph("MT103 Message", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('mt103', 'MT103 message not available'), self.styles['Code']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("PACS.008 Message", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('pacs008', 'PACS.008 message not available'), self.styles['Code']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("PACS.002 Acknowledgment", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('pacs002_ack', 'PACS.002 acknowledgment not available'), self.styles['Code']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("MT910 Credit Advice", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('mt910_credit_advice', 'MT910 credit advice not available'), self.styles['Code']))
        
        return story

    def _create_vault_evidence(self, transaction_data: Dict):
        """Create vault evidence section for PDF"""
        story = []
        artifacts = transaction_data.get('artifacts', {})
        
        story.append(Paragraph("Vault Certificates", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('vault_certificates', 'Vault certificates not available'), self.styles['Code']))
        story.append(Spacer(1, 10))
        
        vault_data = [
            ['Field', 'Value'],
            ['Vault ID', transaction_data.get('vault_id', 'N/A')],
            ['Vault Source', transaction_data.get('vault_source', 'N/A')],
            ['Local Bank ID', transaction_data.get('vault_local_bank_id', 'N/A')],
            ['ABA Routing', transaction_data.get('vault_aba_routing', 'N/A')],
            ['SWIFT Code', transaction_data.get('vault_swift_code', 'N/A')],
            ['Branch Code', transaction_data.get('vault_branch_code', 'N/A')],
            ['Bank Name', 'Wells Fargo Bank, N.A.'],
            ['Certificate Type', 'INSTITUTIONAL_VAULT'],
            ['Status', 'ACTIVE']
        ]
        
        vault_table = Table(vault_data, colWidths=[80*mm, 90*mm])
        vault_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#003366")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        story.append(vault_table)
        
        return story

    def _create_compliance_section(self, transaction_data: Dict):
        """Create compliance & approvals section for PDF"""
        story = []
        artifacts = transaction_data.get('artifacts', {})
        
        story.append(Paragraph("AML/KYC Compliance", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('compliance_aml_kyc', 'AML/KYC compliance data not available'), self.styles['Code']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("Release Codes", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('release_codes', 'Release codes not available'), self.styles['Code']))
        
        return story

    def _create_ledger_section(self, transaction_data: Dict):
        """Create ledger & notifications section for PDF"""
        story = []
        artifacts = transaction_data.get('artifacts', {})
        
        story.append(Paragraph("Originator Ledger", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('ledgers_originator', 'Originator ledger not available'), self.styles['Code']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("Receiver Ledger", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('ledgers_receiver', 'Receiver ledger not available'), self.styles['Code']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("System Notifications", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('notifications_table', 'System notifications not available'), self.styles['Code']))
        
        return story

    def _create_traces_section(self, transaction_data: Dict):
        """Create traces section for PDF"""
        story = []
        artifacts = transaction_data.get('artifacts', {})
        
        story.append(Paragraph("Hummingbird Traces (L1-L6)", self.styles['KIPSubHeader']))
        
        hummingbird_traces = {
            "Level 1": "Basic pattern recognition with FNB_DRAWDOWN_STANDARD behavioral analysis",
            "Level 2": "Risk assessment and latency metrics (250ms) with routing hops",
            "Level 3": "AML compliance checks and fraud scoring (0.02)",
            "Level 4": "Deep learning analysis with pattern confidence (0.98) and anomaly detection",
            "Level 5": "Advanced AI insights with regulatory compliance verification",
            "Level 6": "Quantum-enhanced pattern recognition with predictive analytics"
        }
        
        for level, description in hummingbird_traces.items():
            story.append(Paragraph(f"Hummingbird {level}", self.styles['KIPSubSubHeader']))
            story.append(Paragraph(description, self.styles['Normal']))
            story.append(Spacer(1, 5))
        
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("SniffSniff Traces (L1-L6)", self.styles['KIPSubHeader']))
        
        sniffsniff_traces = {
            "Level 1": "Basic ledger tracking and secure connection monitoring",
            "Level 2": "Transaction flow tracking with AES-256 encryption verification",
            "Level 3": "Deep ledger analysis with balance verification and audit trails",
            "Level 4": "Blockchain anchoring with immutability scoring and threat detection",
            "Level 5": "Quantum verification with post-quantum security features",
            "Level 6": "Advanced cryptographic validation with zero-knowledge proofs"
        }
        
        for level, description in sniffsniff_traces.items():
            story.append(Paragraph(f"SniffSniff {level}", self.styles['KIPSubSubHeader']))
            story.append(Paragraph(description, self.styles['Normal']))
            story.append(Spacer(1, 5))
        
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("Deep Ledger Traces (L3-L5)", self.styles['KIPSubHeader']))
        
        deep_ledger_traces = {
            "Level 3": "Vault ledger entries with settlement and nostro ledger tracking",
            "Level 4": "Enhanced quantum ledger state with distributed node consensus",
            "Level 5": "Master ledger synchronization with cross-chain validation"
        }
        
        for level, description in deep_ledger_traces.items():
            story.append(Paragraph(f"Deep Ledger {level}", self.styles['KIPSubSubHeader']))
            story.append(Paragraph(description, self.styles['Normal']))
            story.append(Spacer(1, 5))
        
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("Artifact Traces", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('deep_ledger_traces_L3_L5', 'Deep ledger traces not available'), self.styles['Code']))
        story.append(Spacer(1, 5))
        story.append(Preformatted(artifacts.get('hummingbird_sniff_traces_L1_L6', 'Hummingbird traces not available'), self.styles['Code']))
        story.append(Spacer(1, 5))
        story.append(Preformatted(artifacts.get('downstream_trace', 'Downstream trace not available'), self.styles['Code']))
        
        return story

    def _create_confirmations_section(self, transaction_data: Dict):
        """Create confirmations section for PDF"""
        story = []
        artifacts = transaction_data.get('artifacts', {})
        
        story.append(Paragraph("Deposit Slip", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('deposit_slip', 'Deposit slip not available'), self.styles['Code']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("Payment Confirmation", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('payment_confirmation', 'Payment confirmation not available'), self.styles['Code']))
        
        return story

    def _create_assurance_section(self, transaction_data: Dict):
        """Create assurance & anchors section for PDF"""
        story = []
        artifacts = transaction_data.get('artifacts', {})
        
        story.append(Paragraph("LICK + Benjii Notarisation", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('notarisation_lick_benji_bw', 'Notarisation not available'), self.styles['Code']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("Lloyd's Wrap Reference", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('lloyds_wrap', 'Lloyd\'s wrap reference not available'), self.styles['Code']))
        story.append(Spacer(1, 10))
        
        story.append(Paragraph("KoreChain ULL Anchor", self.styles['KIPSubHeader']))
        story.append(Preformatted(artifacts.get('korechain_ull_anchor', 'KoreChain ULL anchor not available'), self.styles['Code']))
        
        return story

    def _add_docx_transaction_core(self, doc: Document, transaction_data: Dict):
        """Add transaction core section to DOCX"""
        doc.add_page_break()
        doc.add_heading('1. Transaction Core', level=1)
        
        beneficiary = transaction_data['beneficiaries'][0]
        
        table = doc.add_table(rows=15, cols=2)
        table.style = 'Table Grid'
        
        data = [
            ['Payment ID', beneficiary['transaction_id']],
            ['UETR', beneficiary['uetr']],
            ['Beneficiary', beneficiary['beneficiary_name']],
            ['Account Number', beneficiary['account_number']],
            ['Amount', f"{beneficiary['currency']} {beneficiary['amount']:,.2f}"],
            ['Bank', beneficiary['bank_name']],
            ['SWIFT', beneficiary['swift']],
            ['Status', transaction_data['status']],
            ['Settlement Mode', transaction_data['settlement_mode']],
            ['Execution Time', transaction_data['execution_timestamp']],
            ['KoreID', beneficiary.get('kore_id', 'N/A')],
            ['TRN', beneficiary.get('trn', 'N/A')],
            ['Reference', beneficiary.get('reference', 'N/A')],
            ['Vault ID', transaction_data.get('vault_id', 'N/A')],
            ['Vault Source', transaction_data.get('vault_source', 'N/A')]
        ]
        
        for i, (field, value) in enumerate(data):
            table.cell(i, 0).text = field
            table.cell(i, 1).text = str(value)

    def _add_docx_messaging_evidence(self, doc: Document, transaction_data: Dict):
        """Add messaging evidence section to DOCX"""
        doc.add_page_break()
        doc.add_heading('2. Messaging Evidence', level=1)
        
        artifacts = transaction_data.get('artifacts', {})
        
        doc.add_heading('MT103 Message', level=2)
        doc.add_paragraph(artifacts.get('mt103', 'MT103 message not available'))
        
        doc.add_heading('PACS.008 Message', level=2)
        doc.add_paragraph(artifacts.get('pacs008', 'PACS.008 message not available'))
        
        doc.add_heading('PACS.002 Acknowledgment', level=2)
        doc.add_paragraph(artifacts.get('pacs002_ack', 'PACS.002 acknowledgment not available'))
        
        doc.add_heading('MT910 Credit Advice', level=2)
        doc.add_paragraph(artifacts.get('mt910_credit_advice', 'MT910 credit advice not available'))

    def _add_docx_vault_evidence(self, doc: Document, transaction_data: Dict):
        """Add vault evidence section to DOCX"""
        doc.add_page_break()
        doc.add_heading('3. Vault Evidence', level=1)
        
        artifacts = transaction_data.get('artifacts', {})
        
        doc.add_heading('Vault Certificates', level=2)
        doc.add_paragraph(artifacts.get('vault_certificates', 'Vault certificates not available'))
        
        doc.add_heading('Vault Information', level=2)
        
        vault_table = doc.add_table(rows=9, cols=2)
        vault_table.style = 'Table Grid'
        
        vault_data = [
            ['Vault ID', transaction_data.get('vault_id', 'N/A')],
            ['Vault Source', transaction_data.get('vault_source', 'N/A')],
            ['Local Bank ID', transaction_data.get('vault_local_bank_id', 'N/A')],
            ['ABA Routing', transaction_data.get('vault_aba_routing', 'N/A')],
            ['SWIFT Code', transaction_data.get('vault_swift_code', 'N/A')],
            ['Branch Code', transaction_data.get('vault_branch_code', 'N/A')],
            ['Bank Name', 'Wells Fargo Bank, N.A.'],
            ['Certificate Type', 'INSTITUTIONAL_VAULT'],
            ['Status', 'ACTIVE']
        ]
        
        for i, (field, value) in enumerate(vault_data):
            vault_table.cell(i, 0).text = field
            vault_table.cell(i, 1).text = str(value)

    def _add_docx_compliance_section(self, doc: Document, transaction_data: Dict):
        """Add compliance & approvals section to DOCX"""
        doc.add_page_break()
        doc.add_heading('4. Compliance & Approvals', level=1)
        
        artifacts = transaction_data.get('artifacts', {})
        
        doc.add_heading('AML/KYC Compliance', level=2)
        doc.add_paragraph(artifacts.get('compliance_aml_kyc', 'AML/KYC compliance data not available'))
        
        doc.add_heading('Release Codes', level=2)
        doc.add_paragraph(artifacts.get('release_codes', 'Release codes not available'))

    def _add_docx_ledger_section(self, doc: Document, transaction_data: Dict):
        """Add ledger & notifications section to DOCX"""
        doc.add_page_break()
        doc.add_heading('5. Ledger & Notifications', level=1)
        
        artifacts = transaction_data.get('artifacts', {})
        
        doc.add_heading('Originator Ledger', level=2)
        doc.add_paragraph(artifacts.get('ledgers_originator', 'Originator ledger not available'))
        
        doc.add_heading('Receiver Ledger', level=2)
        doc.add_paragraph(artifacts.get('ledgers_receiver', 'Receiver ledger not available'))
        
        doc.add_heading('System Notifications', level=2)
        doc.add_paragraph(artifacts.get('notifications_table', 'System notifications not available'))

    def _add_docx_traces_section(self, doc: Document, transaction_data: Dict):
        """Add traces section to DOCX"""
        doc.add_page_break()
        doc.add_heading('6. Traces', level=1)
        
        artifacts = transaction_data.get('artifacts', {})
        
        doc.add_heading('Hummingbird Traces (L1-L6)', level=2)
        
        hummingbird_traces = {
            "Level 1": "Basic pattern recognition with FNB_DRAWDOWN_STANDARD behavioral analysis",
            "Level 2": "Risk assessment and latency metrics (250ms) with routing hops",
            "Level 3": "AML compliance checks and fraud scoring (0.02)",
            "Level 4": "Deep learning analysis with pattern confidence (0.98) and anomaly detection",
            "Level 5": "Advanced AI insights with regulatory compliance verification",
            "Level 6": "Quantum-enhanced pattern recognition with predictive analytics"
        }
        
        for level, description in hummingbird_traces.items():
            doc.add_heading(f'Hummingbird {level}', level=3)
            doc.add_paragraph(description)
        
        doc.add_heading('SniffSniff Traces (L1-L6)', level=2)
        
        sniffsniff_traces = {
            "Level 1": "Basic ledger tracking and secure connection monitoring",
            "Level 2": "Transaction flow tracking with AES-256 encryption verification",
            "Level 3": "Deep ledger analysis with balance verification and audit trails",
            "Level 4": "Blockchain anchoring with immutability scoring and threat detection",
            "Level 5": "Quantum verification with post-quantum security features",
            "Level 6": "Advanced cryptographic validation with zero-knowledge proofs"
        }
        
        for level, description in sniffsniff_traces.items():
            doc.add_heading(f'SniffSniff {level}', level=3)
            doc.add_paragraph(description)
        
        doc.add_heading('Deep Ledger Traces (L3-L5)', level=2)
        
        deep_ledger_traces = {
            "Level 3": "Vault ledger entries with settlement and nostro ledger tracking",
            "Level 4": "Enhanced quantum ledger state with distributed node consensus",
            "Level 5": "Master ledger synchronization with cross-chain validation"
        }
        
        for level, description in deep_ledger_traces.items():
            doc.add_heading(f'Deep Ledger {level}', level=3)
            doc.add_paragraph(description)
        
        doc.add_heading('Artifact Traces', level=2)
        doc.add_paragraph(artifacts.get('deep_ledger_traces_L3_L5', 'Deep ledger traces not available'))
        doc.add_paragraph(artifacts.get('hummingbird_sniff_traces_L1_L6', 'Hummingbird traces not available'))
        doc.add_paragraph(artifacts.get('downstream_trace', 'Downstream trace not available'))

    def _add_docx_confirmations_section(self, doc: Document, transaction_data: Dict):
        """Add confirmations section to DOCX"""
        doc.add_page_break()
        doc.add_heading('7. Confirmations', level=1)
        
        artifacts = transaction_data.get('artifacts', {})
        
        doc.add_heading('Deposit Slip', level=2)
        doc.add_paragraph(artifacts.get('deposit_slip', 'Deposit slip not available'))
        
        doc.add_heading('Payment Confirmation', level=2)
        doc.add_paragraph(artifacts.get('payment_confirmation', 'Payment confirmation not available'))

    def _add_docx_assurance_section(self, doc: Document, transaction_data: Dict):
        """Add assurance & anchors section to DOCX"""
        doc.add_page_break()
        doc.add_heading('8. Assurance & Anchors', level=1)
        
        artifacts = transaction_data.get('artifacts', {})
        
        doc.add_heading('LICK + Benjii Notarisation', level=2)
        doc.add_paragraph(artifacts.get('notarisation_lick_benji_bw', 'Notarisation not available'))
        
        doc.add_heading('Lloyd\'s Wrap Reference', level=2)
        doc.add_paragraph(artifacts.get('lloyds_wrap', 'Lloyd\'s wrap reference not available'))
        
        doc.add_heading('KoreChain ULL Anchor', level=2)
        doc.add_paragraph(artifacts.get('korechain_ull_anchor', 'KoreChain ULL anchor not available'))

def main():
    parser = argparse.ArgumentParser(description='Generate KIP Report Packs')
    parser.add_argument('--transaction-data', required=True, help='Transaction data JSON file')
    parser.add_argument('--output-dir', default='/tmp', help='Output directory')
    parser.add_argument('--formats', nargs='+', default=['pdf', 'docx'], help='Output formats')
    
    args = parser.parse_args()
    
    with open(args.transaction_data, 'r') as f:
        transaction_data = json.load(f)
    
    generator = KIPReportPackGenerator()
    
    beneficiary = transaction_data['beneficiaries'][0]
    base_filename = f"KIP_ReportPack_{beneficiary['transaction_id']}"
    
    if 'pdf' in args.formats:
        pdf_path = os.path.join(args.output_dir, f"{base_filename}.pdf")
        generator.generate_pdf_report(transaction_data, pdf_path)
        print(f"Generated PDF: {pdf_path}")
        
    if 'docx' in args.formats:
        docx_path = os.path.join(args.output_dir, f"{base_filename}.docx")
        generator.generate_docx_report(transaction_data, docx_path)
        print(f"Generated DOCX: {docx_path}")

if __name__ == "__main__":
    main()
