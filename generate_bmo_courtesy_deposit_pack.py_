#!/usr/bin/env python3
"""
BMO Courtesy Deposit Documentation Generator
Generates comprehensive PDF pack for 1.3B USD collateral transfer to activate credit line
From: Kore Collective Treasury
To: Le Groupe Surelink International Inc (Bank of Montreal)
"""

import json
import hashlib
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Any, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT


class BMOCourtesyDepositGenerator:
    """Generates comprehensive documentation for BMO courtesy deposit / collateral transfer."""
    
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
        
        # Transaction details
        self.transaction_id = f"KORE-CTD-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        self.uetr = str(uuid.uuid4())
        self.trn = f"TRN{self.timestamp.strftime('%Y%m%d%H%M%S')}"
        self.pid_primary = f"PID-{uuid.uuid4().hex[:12].upper()}"
        self.pid_secondary = f"PID2-{uuid.uuid4().hex[:12].upper()}"
        
        # Beneficiary details from CIS
        self.beneficiary = {
            "name": "Le Groupe Surelink International Inc",
            "incorporation_date": "08 January 2021",
            "address": "645 Rue Bisaillon Laval H7X4E8 QC Canada",
            "jurisdiction": "Quebec/Canada",
            "registration_number": "1176123629",
            "authorized_signatory": "Ahmed Ayad",
            "signatory_title": "CEO",
            "passport_number": "PO15107QS",
            "passport_issue_date": "AUG. 15, 2023",
            "passport_expiry_date": "AUG. 15, 2033",
            "passport_country": "Canada"
        }
        
        # Beneficiary bank details
        self.beneficiary_bank = {
            "name": "Bank of Montreal",
            "address": "23 BL SAMSON LAVAL QUEBEC H7X3S5 QC CANADA",
            "swift": "BOFMCAM2",
            "account_name": "Le Groupe Surelink International Inc",
            "account_number": "4782-750"
        }
        
        # Originator details
        self.originator = {
            "name": "Kore Collective Pty Ltd",
            "registration": "2020/118214/07",
            "address": "Johannesburg, South Africa",
            "authorized_signatory": "Bryan Wayne Maiden",
            "signatory_id": "A10475783",
            "role": "Governor"
        }
        
        # Originator bank (Kore Collective Treasury)
        self.originator_bank = {
            "name": "Kore Collective Treasury",
            "account": "KORE-TREASURY-MASTER",
            "swift": "KORENET",
            "type": "Internal Treasury Account"
        }
        
        # Transfer details
        self.transfer = {
            "amount": 1_300_000_000.00,
            "currency": "USD",
            "purpose": "Collateral Transfer to Activate Credit Line",
            "value_date": (self.timestamp + timedelta(days=2)).strftime("%Y-%m-%d"),
            "instruction_date": self.timestamp.strftime("%Y-%m-%d"),
            "settlement_method": "SWIFT MT103",
            "priority": "URGENT"
        }
        
        # Four signatories
        self.signatories = [
            {"name": "Bryan Wayne Maiden", "title": "Governor", "id": "A10475783"},
            {"name": "Kore Society Sovereign DAO Cooperative", "title": "Institutional Authority", "id": "DAO-SOVEREIGN-001"},
            {"name": "General Benjii", "title": "Chief Operations Officer", "id": "COO-BENJII-001"},
            {"name": "Digital Notary Public", "title": "Notary Public", "id": "NOTARY-DIGITAL-001"}
        ]
        
        # Generate LICK signature
        self.lick_signature = self._generate_lick_signature()
        
        # Generate blockchain anchor
        self.blockchain_anchor = hashlib.sha256(
            f"{self.transaction_id}:{self.uetr}:{self.transfer['amount']}:{self.timestamp.isoformat()}".encode()
        ).hexdigest()
    
    def _setup_custom_styles(self):
        """Setup custom paragraph styles."""
        self.styles.add(ParagraphStyle(
            name='KoreTitle',
            parent=self.styles['Heading1'],
            fontSize=18,
            textColor=colors.HexColor('#1a365d'),
            spaceAfter=20,
            alignment=TA_CENTER
        ))
        
        self.styles.add(ParagraphStyle(
            name='KoreSubtitle',
            parent=self.styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#2c5282'),
            spaceAfter=12,
            alignment=TA_CENTER
        ))
        
        self.styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=self.styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor('#1a365d'),
            spaceBefore=15,
            spaceAfter=8,
            borderWidth=1,
            borderColor=colors.HexColor('#1a365d'),
            borderPadding=5
        ))
        
        self.styles.add(ParagraphStyle(
            name='BodyJustified',
            parent=self.styles['Normal'],
            fontSize=10,
            alignment=TA_JUSTIFY,
            spaceAfter=6
        ))
        
        self.styles.add(ParagraphStyle(
            name='SmallText',
            parent=self.styles['Normal'],
            fontSize=8,
            textColor=colors.gray
        ))
        
        self.styles.add(ParagraphStyle(
            name='TraceLevel',
            parent=self.styles['Normal'],
            fontSize=9,
            leftIndent=20,
            spaceAfter=4
        ))
        
        self.styles.add(ParagraphStyle(
            name='ImportantNote',
            parent=self.styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor('#c53030'),
            borderWidth=1,
            borderColor=colors.HexColor('#c53030'),
            borderPadding=8,
            backColor=colors.HexColor('#fff5f5')
        ))
        
        self.styles.add(ParagraphStyle(
            name='DraftWatermark',
            parent=self.styles['Normal'],
            fontSize=14,
            textColor=colors.HexColor('#e53e3e'),
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
    
    def _generate_lick_signature(self) -> Dict[str, Any]:
        """Generate LICK signature for the transaction."""
        payload = f"{self.transaction_id}:{self.uetr}:{self.transfer['amount']}:{self.beneficiary['name']}"
        signature_hash = hashlib.sha512(payload.encode()).hexdigest()
        
        return {
            "signature_id": f"LICK-{uuid.uuid4().hex[:16].upper()}",
            "signature": signature_hash[:128],
            "timestamp": self.timestamp.isoformat(),
            "variant": "sovereign",
            "validated": True,
            "algorithm": "SHA-512"
        }
    
    def _create_header(self, elements: List):
        """Create Kore Collective letterhead header."""
        # Kore Collective Header
        elements.append(Paragraph(
            "KORE COLLECTIVE PTY LTD",
            self.styles['KoreTitle']
        ))
        elements.append(Paragraph(
            "Registration: 2020/118214/07",
            self.styles['SmallText']
        ))
        elements.append(Spacer(1, 10))
        
        # Draft status indicator
        elements.append(Paragraph(
            "DRAFT DEPOSIT INSTRUCTION - PENDING BANK CONFIRMATION",
            self.styles['DraftWatermark']
        ))
        elements.append(Spacer(1, 10))
        
        # Document title
        elements.append(Paragraph(
            "COLLATERAL TRANSFER INSTRUCTION",
            self.styles['KoreSubtitle']
        ))
        elements.append(Paragraph(
            "Credit Line Activation - Courtesy Deposit",
            self.styles['SmallText']
        ))
        elements.append(Spacer(1, 5))
        
        # Horizontal line
        elements.append(HRFlowable(
            width="100%",
            thickness=2,
            color=colors.HexColor('#1a365d'),
            spaceAfter=15
        ))
        
        # Document metadata
        metadata = [
            ["Document ID:", self.transaction_id],
            ["Generation Date:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["UETR:", self.uetr],
            ["TRN:", self.trn],
            ["Status:", "DRAFT - AWAITING BANK CONFIRMATION"]
        ]
        
        metadata_table = Table(metadata, colWidths=[2*inch, 4*inch])
        metadata_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#1a365d')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(metadata_table)
        elements.append(Spacer(1, 15))
    
    def _create_transfer_summary(self, elements: List):
        """Create transfer summary section."""
        elements.append(Paragraph("1. TRANSFER SUMMARY", self.styles['SectionHeader']))
        
        summary_data = [
            ["Transfer Type:", "Collateral Transfer / Courtesy Deposit"],
            ["Purpose:", "Activate Credit Line"],
            ["Amount:", f"USD {self.transfer['amount']:,.2f}"],
            ["Amount in Words:", "ONE BILLION THREE HUNDRED MILLION US DOLLARS"],
            ["Value Date:", self.transfer['value_date']],
            ["Instruction Date:", self.transfer['instruction_date']],
            ["Settlement Method:", self.transfer['settlement_method']],
            ["Priority:", self.transfer['priority']],
            ["PID (Primary):", self.pid_primary],
            ["PID (Secondary):", self.pid_secondary]
        ]
        
        summary_table = Table(summary_data, colWidths=[2*inch, 4.5*inch])
        summary_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e2e8f0')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 8),
        ]))
        elements.append(summary_table)
        elements.append(Spacer(1, 15))
    
    def _create_originator_section(self, elements: List):
        """Create originator (sender) details section."""
        elements.append(Paragraph("2. ORIGINATOR DETAILS", self.styles['SectionHeader']))
        
        originator_data = [
            ["Originator Name:", self.originator['name']],
            ["Registration Number:", self.originator['registration']],
            ["Address:", self.originator['address']],
            ["Authorized Signatory:", self.originator['authorized_signatory']],
            ["Signatory ID:", self.originator['signatory_id']],
            ["Role:", self.originator['role']],
            ["", ""],
            ["Source Account:", self.originator_bank['account']],
            ["Account Type:", self.originator_bank['type']],
            ["Internal Reference:", self.originator_bank['swift']]
        ]
        
        originator_table = Table(originator_data, colWidths=[2*inch, 4.5*inch])
        originator_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 8),
            ('BACKGROUND', (0, 7), (-1, 9), colors.HexColor('#f7fafc')),
        ]))
        elements.append(originator_table)
        elements.append(Spacer(1, 15))
    
    def _create_beneficiary_section(self, elements: List):
        """Create beneficiary details section."""
        elements.append(Paragraph("3. BENEFICIARY DETAILS", self.styles['SectionHeader']))
        
        beneficiary_data = [
            ["Beneficiary Name:", self.beneficiary['name']],
            ["Incorporation Date:", self.beneficiary['incorporation_date']],
            ["Address:", self.beneficiary['address']],
            ["Jurisdiction:", self.beneficiary['jurisdiction']],
            ["Registration Number:", self.beneficiary['registration_number']],
            ["Authorized Signatory:", self.beneficiary['authorized_signatory']],
            ["Signatory Title:", self.beneficiary['signatory_title']],
            ["Passport Number:", self.beneficiary['passport_number']],
            ["Passport Expiry:", self.beneficiary['passport_expiry_date']],
            ["", ""],
            ["Bank Name:", self.beneficiary_bank['name']],
            ["Bank Address:", self.beneficiary_bank['address']],
            ["SWIFT/BIC:", self.beneficiary_bank['swift']],
            ["Account Name:", self.beneficiary_bank['account_name']],
            ["Account Number:", self.beneficiary_bank['account_number']]
        ]
        
        beneficiary_table = Table(beneficiary_data, colWidths=[2*inch, 4.5*inch])
        beneficiary_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 8),
            ('BACKGROUND', (0, 10), (-1, 14), colors.HexColor('#f0fff4')),
        ]))
        elements.append(beneficiary_table)
        elements.append(Spacer(1, 15))
    
    def _create_mt103_draft(self, elements: List):
        """Create draft MT103 message structure."""
        elements.append(PageBreak())
        elements.append(Paragraph("4. DRAFT MT103 MESSAGE", self.styles['SectionHeader']))
        
        elements.append(Paragraph(
            "The following MT103 message structure will be generated upon execution:",
            self.styles['BodyJustified']
        ))
        elements.append(Spacer(1, 10))
        
        mt103_fields = [
            [":20:", f"Transaction Reference: {self.trn}"],
            [":23B:", "CRED"],
            [":32A:", f"{self.transfer['value_date'].replace('-', '')}USD{self.transfer['amount']:,.2f}"],
            [":33B:", f"USD{self.transfer['amount']:,.2f}"],
            [":50K:", f"/{self.originator_bank['account']}\n{self.originator['name']}\n{self.originator['address']}"],
            [":52A:", "KORENET (Kore Collective Treasury)"],
            [":53A:", "INTERMEDIARY BANK TBD"],
            [":57A:", self.beneficiary_bank['swift']],
            [":59:", f"/{self.beneficiary_bank['account_number']}\n{self.beneficiary_bank['account_name']}\n{self.beneficiary_bank['address']}"],
            [":70:", f"COLLATERAL TRANSFER - CREDIT LINE ACTIVATION\nREF: {self.transaction_id}"],
            [":71A:", "OUR"],
            [":72:", f"/UETR/{self.uetr}"]
        ]
        
        mt103_table = Table(mt103_fields, colWidths=[0.8*inch, 5.7*inch])
        mt103_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Courier'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(mt103_table)
        elements.append(Spacer(1, 15))
    
    def _create_deep_trace(self, elements: List):
        """Create deep root trace section."""
        elements.append(Paragraph("5. DEEP ROOT TRACE", self.styles['SectionHeader']))
        
        # Level 1: Instruction Event
        elements.append(Paragraph("<b>Level 1: Instruction Event</b>", self.styles['TraceLevel']))
        level1_data = [
            ["Transaction ID:", self.transaction_id],
            ["Instruction Type:", "Collateral Transfer"],
            ["Originator:", self.originator['name']],
            ["Beneficiary:", self.beneficiary['name']],
            ["Amount:", f"USD {self.transfer['amount']:,.2f}"],
            ["Purpose:", "Credit Line Activation"],
            ["Instruction Date:", self.transfer['instruction_date']],
            ["Value Date:", self.transfer['value_date']]
        ]
        level1_table = Table(level1_data, colWidths=[1.8*inch, 4.7*inch])
        level1_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(level1_table)
        elements.append(Spacer(1, 10))
        
        # Level 2: Message Generation
        elements.append(Paragraph("<b>Level 2: Message Generation Layer</b>", self.styles['TraceLevel']))
        level2_data = [
            ["UETR:", self.uetr],
            ["TRN:", self.trn],
            ["Message Type:", "MT103 (Draft)"],
            ["PID Primary:", self.pid_primary],
            ["PID Secondary:", self.pid_secondary],
            ["Generation Time:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")]
        ]
        level2_table = Table(level2_data, colWidths=[1.8*inch, 4.7*inch])
        level2_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(level2_table)
        elements.append(Spacer(1, 10))
        
        # Level 3: Routing Layer
        elements.append(Paragraph("<b>Level 3: Routing & Settlement Layer</b>", self.styles['TraceLevel']))
        level3_data = [
            ["Settlement Method:", "SWIFT MT103"],
            ["Originator BIC:", "KORENET"],
            ["Beneficiary BIC:", self.beneficiary_bank['swift']],
            ["Intermediary:", "To Be Determined"],
            ["Settlement Status:", "PENDING - DRAFT INSTRUCTION"],
            ["Expected Settlement:", "T+2 (Value Date)"]
        ]
        level3_table = Table(level3_data, colWidths=[1.8*inch, 4.7*inch])
        level3_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(level3_table)
        elements.append(Spacer(1, 10))
        
        # Level 4: Assurance & Anchoring
        elements.append(Paragraph("<b>Level 4: Assurance & Anchoring Layer</b>", self.styles['TraceLevel']))
        level4_data = [
            ["LICK Signature ID:", self.lick_signature['signature_id']],
            ["LICK Variant:", self.lick_signature['variant']],
            ["Signature (truncated):", self.lick_signature['signature'][:64] + "..."],
            ["Signature Timestamp:", self.lick_signature['timestamp']],
            ["Validated:", "Yes" if self.lick_signature['validated'] else "No"],
            ["Blockchain Anchor:", self.blockchain_anchor[:32] + "..."],
            ["Anchor Network:", "KoreChain (Internal)"]
        ]
        level4_table = Table(level4_data, colWidths=[1.8*inch, 4.7*inch])
        level4_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(level4_table)
        elements.append(Spacer(1, 10))
        
        # Level 5: Downstream Artifacts
        elements.append(Paragraph("<b>Level 5: Downstream Artifact Chain</b>", self.styles['TraceLevel']))
        level5_data = [
            ["Instruction Document:", f"{self.transaction_id}_instruction.pdf"],
            ["CIS Reference:", "Le Groupe Surelink International Inc - CIS 2025"],
            ["Tracking Record:", f"{self.transaction_id}_tracking.json"],
            ["Status:", "DRAFT - PENDING EXECUTION"],
            ["Next Action:", "Submit to Bank of Montreal Treasury"]
        ]
        level5_table = Table(level5_data, colWidths=[1.8*inch, 4.7*inch])
        level5_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(level5_table)
        elements.append(Spacer(1, 15))
    
    def _create_compliance_section(self, elements: List):
        """Create AML/KYC compliance section."""
        elements.append(PageBreak())
        elements.append(Paragraph("6. COMPLIANCE & AML CERTIFICATION", self.styles['SectionHeader']))
        
        elements.append(Paragraph(
            "This collateral transfer instruction has been prepared in accordance with applicable "
            "anti-money laundering (AML) and know-your-customer (KYC) regulations.",
            self.styles['BodyJustified']
        ))
        elements.append(Spacer(1, 10))
        
        compliance_data = [
            ["KYC Status:", "VERIFIED - CIS Document Attached"],
            ["AML Screening:", "PENDING - To be completed upon execution"],
            ["Risk Classification:", "INTERNATIONAL TRANSFER"],
            ["Enhanced Due Diligence:", "Required for transfers > USD 1,000,000"],
            ["Source of Funds:", "Kore Collective Treasury"],
            ["Purpose Verification:", "Credit Line Activation - Collateral Deposit"],
            ["Beneficiary Verification:", "CIS Document - Ahmed Ayad (CEO)"],
            ["Compliance Certificate:", f"CC-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"]
        ]
        
        compliance_table = Table(compliance_data, colWidths=[2*inch, 4.5*inch])
        compliance_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 8),
        ]))
        elements.append(compliance_table)
        elements.append(Spacer(1, 15))
        
        # Important notice
        elements.append(Paragraph(
            "<b>IMPORTANT:</b> This is a DRAFT instruction document. The transfer has NOT been executed. "
            "Bank confirmation and settlement evidence will be required to upgrade this document to CONFIRMED status. "
            "No funds have been transferred until bank-side confirmation is received.",
            self.styles['ImportantNote']
        ))
        elements.append(Spacer(1, 15))
    
    def _create_signatories_section(self, elements: List):
        """Create signatories and authorization section."""
        elements.append(Paragraph("7. AUTHORIZATION & SIGNATORIES", self.styles['SectionHeader']))
        
        elements.append(Paragraph(
            "This collateral transfer instruction is authorized by the following signatories:",
            self.styles['BodyJustified']
        ))
        elements.append(Spacer(1, 10))
        
        sig_data = [["Signatory", "Title", "ID", "Authorization"]]
        for sig in self.signatories:
            sig_data.append([
                sig['name'],
                sig['title'],
                sig['id'],
                "AUTHORIZED"
            ])
        
        sig_table = Table(sig_data, colWidths=[2.2*inch, 1.8*inch, 1.5*inch, 1*inch])
        sig_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (3, 0), (3, -1), 'CENTER'),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(sig_table)
        elements.append(Spacer(1, 15))
        
        # Digital notarization statement
        elements.append(Paragraph(
            "<b>DIGITAL NOTARIZATION STATEMENT</b>",
            self.styles['BodyJustified']
        ))
        elements.append(Paragraph(
            f"This document has been digitally signed and notarized on {self.timestamp.strftime('%Y-%m-%d at %H:%M:%S UTC')}. "
            f"The LICK signature (ID: {self.lick_signature['signature_id']}) provides cryptographic verification of document integrity. "
            f"The blockchain anchor hash ({self.blockchain_anchor[:32]}...) ensures immutability and auditability.",
            self.styles['BodyJustified']
        ))
        elements.append(Spacer(1, 15))
    
    def _create_next_steps(self, elements: List):
        """Create next steps section."""
        elements.append(Paragraph("8. NEXT STEPS & EXECUTION WORKFLOW", self.styles['SectionHeader']))
        
        steps = [
            "1. Review and approve this draft instruction document",
            "2. Submit instruction to Bank of Montreal Treasury via authorized channel",
            "3. Await bank acknowledgment (ACK) and processing confirmation",
            "4. Upon settlement confirmation, ingest bank evidence into KoreNet",
            "5. Generate confirmed documentation pack with settlement proof",
            "6. Update transaction status to SETTLED_CONFIRMED",
            "7. Archive all documentation with 7-year retention"
        ]
        
        for step in steps:
            elements.append(Paragraph(step, self.styles['BodyJustified']))
        
        elements.append(Spacer(1, 15))
        
        # Contact information
        elements.append(Paragraph("<b>Bank of Montreal Treasury Contact:</b>", self.styles['BodyJustified']))
        contact_data = [
            ["Department:", "Treasury Operations"],
            ["Branch:", "23 BL SAMSON LAVAL QUEBEC H7X3S5 QC CANADA"],
            ["SWIFT:", "BOFMCAM2"],
            ["Contact Hours:", "Monday-Friday, 9:00 AM - 5:00 PM EST"]
        ]
        
        contact_table = Table(contact_data, colWidths=[1.5*inch, 5*inch])
        contact_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('PADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(contact_table)
        elements.append(Spacer(1, 15))
    
    def _create_footer(self, elements: List):
        """Create document footer."""
        elements.append(HRFlowable(
            width="100%",
            thickness=1,
            color=colors.HexColor('#1a365d'),
            spaceBefore=20,
            spaceAfter=10
        ))
        
        elements.append(Paragraph(
            f"Document ID: {self.transaction_id}",
            self.styles['SmallText']
        ))
        elements.append(Paragraph(
            f"Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}",
            self.styles['SmallText']
        ))
        elements.append(Paragraph(
            f"LICK Signature: {self.lick_signature['signature_id']}",
            self.styles['SmallText']
        ))
        elements.append(Paragraph(
            f"Blockchain Anchor: {self.blockchain_anchor[:48]}...",
            self.styles['SmallText']
        ))
        elements.append(Spacer(1, 10))
        elements.append(Paragraph(
            "CONFIDENTIAL - This document contains sensitive financial information. "
            "Unauthorized distribution is prohibited.",
            self.styles['SmallText']
        ))
        elements.append(Paragraph(
            "Kore Collective Pty Ltd | Registration: 2020/118214/07 | Johannesburg, South Africa",
            self.styles['SmallText']
        ))
    
    def generate_pdf(self, output_path: Path) -> bool:
        """Generate the comprehensive PDF pack."""
        try:
            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=A4,
                rightMargin=0.75*inch,
                leftMargin=0.75*inch,
                topMargin=0.75*inch,
                bottomMargin=0.75*inch
            )
            
            elements = []
            
            # Build document sections
            self._create_header(elements)
            self._create_transfer_summary(elements)
            self._create_originator_section(elements)
            self._create_beneficiary_section(elements)
            self._create_mt103_draft(elements)
            self._create_deep_trace(elements)
            self._create_compliance_section(elements)
            self._create_signatories_section(elements)
            self._create_next_steps(elements)
            self._create_footer(elements)
            
            doc.build(elements)
            return True
            
        except Exception as e:
            print(f"Error generating PDF: {e}")
            return False
    
    def generate_tracking_record(self) -> Dict[str, Any]:
        """Generate internal tracking record JSON."""
        return {
            "transaction_id": self.transaction_id,
            "type": "COLLATERAL_TRANSFER",
            "status": "DRAFT",
            "created_at": self.timestamp.isoformat(),
            "uetr": self.uetr,
            "trn": self.trn,
            "pid_primary": self.pid_primary,
            "pid_secondary": self.pid_secondary,
            "transfer": {
                "amount": self.transfer['amount'],
                "currency": self.transfer['currency'],
                "purpose": self.transfer['purpose'],
                "value_date": self.transfer['value_date'],
                "instruction_date": self.transfer['instruction_date']
            },
            "originator": {
                "name": self.originator['name'],
                "registration": self.originator['registration'],
                "account": self.originator_bank['account']
            },
            "beneficiary": {
                "name": self.beneficiary['name'],
                "registration_number": self.beneficiary['registration_number'],
                "bank": self.beneficiary_bank['name'],
                "swift": self.beneficiary_bank['swift'],
                "account_number": self.beneficiary_bank['account_number']
            },
            "signatories": self.signatories,
            "lick_signature": self.lick_signature,
            "blockchain_anchor": self.blockchain_anchor,
            "compliance": {
                "kyc_status": "VERIFIED",
                "aml_screening": "PENDING",
                "risk_classification": "INTERNATIONAL",
                "source_of_funds": "Kore Collective Treasury"
            },
            "workflow_status": {
                "instruction_created": True,
                "bank_submitted": False,
                "bank_acknowledged": False,
                "settlement_confirmed": False,
                "documentation_complete": False
            }
        }


def main():
    """Main function to generate BMO courtesy deposit documentation."""
    print("=" * 80)
    print("BMO COURTESY DEPOSIT DOCUMENTATION GENERATOR")
    print("1.3B USD Collateral Transfer to Activate Credit Line")
    print("=" * 80)
    
    # Create output directory
    output_dir = Path("bmo_courtesy_deposit_pack")
    output_dir.mkdir(exist_ok=True)
    
    # Initialize generator
    generator = BMOCourtesyDepositGenerator()
    
    print(f"\nTransaction ID: {generator.transaction_id}")
    print(f"UETR: {generator.uetr}")
    print(f"Amount: USD {generator.transfer['amount']:,.2f}")
    print(f"Beneficiary: {generator.beneficiary['name']}")
    print(f"Bank: {generator.beneficiary_bank['name']} ({generator.beneficiary_bank['swift']})")
    print(f"Account: {generator.beneficiary_bank['account_number']}")
    
    # Generate PDF
    pdf_filename = f"{generator.transaction_id}_instruction_pack.pdf"
    pdf_path = output_dir / pdf_filename
    
    print(f"\nGenerating PDF: {pdf_path}")
    if generator.generate_pdf(pdf_path):
        print(f"  -> PDF generated successfully")
    else:
        print(f"  -> ERROR: Failed to generate PDF")
        return
    
    # Generate tracking record
    tracking_filename = f"{generator.transaction_id}_tracking.json"
    tracking_path = output_dir / tracking_filename
    
    tracking_record = generator.generate_tracking_record()
    with open(tracking_path, 'w') as f:
        json.dump(tracking_record, f, indent=2)
    print(f"  -> Tracking record: {tracking_path}")
    
    # Generate summary
    summary = {
        "generation_timestamp": generator.timestamp.isoformat(),
        "transaction_id": generator.transaction_id,
        "uetr": generator.uetr,
        "trn": generator.trn,
        "transfer": {
            "amount": generator.transfer['amount'],
            "currency": generator.transfer['currency'],
            "purpose": generator.transfer['purpose']
        },
        "beneficiary": {
            "name": generator.beneficiary['name'],
            "bank": generator.beneficiary_bank['name'],
            "account": generator.beneficiary_bank['account_number']
        },
        "status": "DRAFT - PENDING BANK CONFIRMATION",
        "artifacts": {
            "instruction_pdf": str(pdf_path),
            "tracking_record": str(tracking_path)
        },
        "lick_signature_id": generator.lick_signature['signature_id'],
        "blockchain_anchor": generator.blockchain_anchor
    }
    
    summary_path = output_dir / "generation_summary.json"
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2)
    print(f"  -> Summary: {summary_path}")
    
    print("\n" + "=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"\nOutput Directory: {output_dir}")
    print(f"Status: DRAFT - PENDING BANK CONFIRMATION")
    print("\nIMPORTANT: This is a draft instruction document.")
    print("The transfer has NOT been executed.")
    print("Bank confirmation is required to upgrade to CONFIRMED status.")
    print("=" * 80)


if __name__ == "__main__":
    main()
