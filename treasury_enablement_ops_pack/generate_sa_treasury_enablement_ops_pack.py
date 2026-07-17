#!/usr/bin/env python3
"""
South Africa Universal Treasury Enablement Orchestrator
========================================================

Generates complete Ops Pack for Treasury Account Enablement at ANY South African Bank.

Features:
- Phase 1: Document Generation (Treasury Setup Letter, Sole Signatory Declaration, 
           Make Funds Usable Annex, Bank Execution Checklist)
- Phase 2: Ops Routing (Copy-paste ready email, Ticketing task description)
- Phase 3: KRPT/Sentinel Tracking Triggers
- Phase 4: Escalation Logic
- Phase 5: Human Gate Send Summary

Author: Devin AI / KoreNet Treasury Office
Date: 2025-12-29
"""

import os
import sys
import uuid
import json
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch, cm
    from reportlab.platypus import (
        Image,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
        PageBreak,
        ListFlowable,
        ListItem,
        KeepTogether,
    )
    from reportlab.pdfgen import canvas
except ImportError:
    print("Required: pip install reportlab")
    sys.exit(1)

# =============================================================================
# CONFIGURATION - ENTITY DETAILS
# =============================================================================

ENTITY_CONFIG = {
    "legalEntityName": "Kore Collective Pty Ltd",
    "registrationNumber": "2020/118214/07",
    "soleSignatory": {
        "fullName": "Bryan Wayne Maiden",
        "title": "Governor",
        "idNumber": "On file with bank",
        "email": "bryan@korecollective.co.za",
        "phone": "+27 73 855 5959",
    },
    "country": "South Africa",
    "countryCode": "ZA",
    "currencies": ["ZAR", "USD", "EUR", "GBP"],
    "fundClassification": "Sovereign Funds",
    "opsRoutingPreference": "Email",
    "physicalAddress": "169 Truchards Street, Parkrand, Boksburg, 1459, South Africa",
    "postalAddress": "PO Box 12345, Boksburg, 1459, South Africa",
}

# =============================================================================
# BANK CONFIGURATION - INVESTEC
# =============================================================================

BANK_CONFIG = {
    "bankName": "Investec Bank Limited",
    "bankShortName": "Investec",
    "swiftCode": "IVESZAJJ",
    "branchCode": "580105",
    "bankAddress": "100 Grayston Drive, Sandown, Sandton, 2196, South Africa",
    "treasuryOpsEmail": "treasury.ops@investec.co.za",
    "treasuryOpsPhone": "+27 11 286 7000",
    "headOfOpsEmail": "head.treasury@investec.co.za",
    "treasuryDirectorEmail": "treasury.director@investec.co.za",
    "relationshipManager": {
        "name": "Jarret Geldenhuys",
        "email": "jarrett.geldenhuys@investec.com",
        "phone": "+27 11 286 9481",
        "title": "Vice President - Business Banking Central District",
    },
    "existingAccount": {
        "accountNumber": "7778979940",
        "accountType": "Treasury",
        "koreId": "KORE-ENT-058F062B-0E5A",
    },
}

# =============================================================================
# CARD CONFIGURATION
# =============================================================================

CARD_CONFIG = {
    "cards": [
        {
            "cardType": "Investec Business Debit Card",
            "cardNetwork": "VISA",
            "cardholderName": "BRYAN WAYNE MAIDEN",
            "features": ["POS", "Online", "Contactless"],
            "atmEnabled": False,
            "atmNote": "ATM disabled unless expressly approved",
        },
        {
            "cardType": "KoreOne Global Black Works Elite",
            "cardNetwork": "Mastercard World Elite",
            "cardholderName": "BRYAN WAYNE MAIDEN",
            "features": ["Global POS", "Online", "Contactless", "Lounge Access", "Concierge"],
            "atmEnabled": True,
            "spendLimit": "Unlimited (subject to available balance)",
        },
    ],
    "cardRequired": True,
}

# =============================================================================
# KRPT TRIGGER DEFINITIONS
# =============================================================================

KRPT_TRIGGERS = [
    {
        "triggerId": "KRPT_TREASURY_ENABLEMENT_REQUESTED",
        "name": "Treasury Enablement Requested",
        "owner": "Bank Ops",
        "evidenceRequired": "Ops Pack received confirmation",
        "slaHours": 4,
        "escalationRule": "If no ACK within 4 hours, escalate to Head of Ops",
    },
    {
        "triggerId": "KRPT_OPS_ACK_RECEIVED",
        "name": "Ops Acknowledgement Received",
        "owner": "Bank Ops",
        "evidenceRequired": "Written acknowledgement from Ops team",
        "slaHours": 24,
        "escalationRule": "If no progress within 24 hours, escalate to Treasury Director",
    },
    {
        "triggerId": "KRPT_FUNDS_RECLASSIFIED",
        "name": "Funds Reclassified",
        "owner": "Bank Ops / Treasury",
        "evidenceRequired": "Statement showing correct classification, value date confirmation",
        "slaHours": 48,
        "escalationRule": "If funds not reclassified within 48 hours, escalate with operational impact notice",
    },
    {
        "triggerId": "KRPT_DIGITAL_BANKING_ENABLED",
        "name": "Digital Banking Enabled",
        "owner": "Digital Banking / IT",
        "evidenceRequired": "Login credentials issued, admin access confirmed",
        "slaHours": 24,
        "escalationRule": "If not enabled within 24 hours, escalate to Digital Banking Head",
    },
    {
        "triggerId": "KRPT_CARD_ISSUED",
        "name": "Card Issued",
        "owner": "Card Operations",
        "evidenceRequired": "Virtual card details provided, physical card dispatch confirmation",
        "slaHours": 48,
        "escalationRule": "If virtual card not issued within 48 hours, escalate to Card Ops Manager",
    },
    {
        "triggerId": "KRPT_TREASURY_OPERATIONAL",
        "name": "Treasury Operational",
        "owner": "Bank Ops",
        "evidenceRequired": "Written confirmation of full operational status, test transaction completed",
        "slaHours": 72,
        "escalationRule": "Final confirmation required within 72 hours of initial request",
    },
]

# =============================================================================
# DOCUMENT GENERATION
# =============================================================================

class SATreasuryEnablementOrchestrator:
    """
    South Africa Universal Treasury Enablement Orchestrator
    Generates complete Ops Pack for any South African bank.
    """

    def __init__(self):
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.reference_number = f"TREAS-EN-{BANK_CONFIG['bankShortName'].upper()}-{self.session_id}"
        self.output_dir = os.path.dirname(os.path.abspath(__file__))
        self.documents_generated = []
        self.ops_pack_status = "PREPARED"

    def get_styles(self):
        """Get document styles"""
        styles = getSampleStyleSheet()
        
        styles.add(ParagraphStyle(
            name='KoreTitle',
            parent=styles['Heading1'],
            fontSize=18,
            spaceAfter=20,
            alignment=TA_CENTER,
            textColor=colors.HexColor('#1a1a2e'),
            fontName='Helvetica-Bold',
        ))
        
        styles.add(ParagraphStyle(
            name='KoreSubtitle',
            parent=styles['Heading2'],
            fontSize=14,
            spaceAfter=12,
            alignment=TA_CENTER,
            textColor=colors.HexColor('#16213e'),
        ))
        
        styles.add(ParagraphStyle(
            name='KoreHeading',
            parent=styles['Heading2'],
            fontSize=12,
            spaceBefore=15,
            spaceAfter=8,
            textColor=colors.HexColor('#0f3460'),
            fontName='Helvetica-Bold',
        ))
        
        styles.add(ParagraphStyle(
            name='KoreBody',
            parent=styles['Normal'],
            fontSize=10,
            spaceAfter=8,
            alignment=TA_JUSTIFY,
            leading=14,
        ))
        
        styles.add(ParagraphStyle(
            name='KoreBodyBold',
            parent=styles['Normal'],
            fontSize=10,
            spaceAfter=8,
            fontName='Helvetica-Bold',
        ))
        
        styles.add(ParagraphStyle(
            name='KoreFooter',
            parent=styles['Normal'],
            fontSize=8,
            textColor=colors.gray,
            alignment=TA_CENTER,
        ))
        
        styles.add(ParagraphStyle(
            name='KoreConfidential',
            parent=styles['Normal'],
            fontSize=8,
            textColor=colors.red,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
        ))
        
        return styles

    def create_letterhead(self, story, styles, title: str):
        """Create Kore Collective letterhead"""
        # Header
        header_data = [
            [
                Paragraph("<b>KORE COLLECTIVE PTY LTD</b>", styles['KoreTitle']),
            ],
            [
                Paragraph("Registration: 2020/118214/07 | South Africa", styles['KoreFooter']),
            ],
        ]
        header_table = Table(header_data, colWidths=[6.5*inch])
        header_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 0.1*inch))
        
        # Line separator
        line_data = [['']]
        line_table = Table(line_data, colWidths=[6.5*inch])
        line_table.setStyle(TableStyle([
            ('LINEBELOW', (0, 0), (-1, -1), 2, colors.HexColor('#1a1a2e')),
        ]))
        story.append(line_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Document title
        story.append(Paragraph(title, styles['KoreSubtitle']))
        story.append(Spacer(1, 0.1*inch))
        
        # Reference and date
        ref_data = [
            [f"Reference: {self.reference_number}", f"Date: {datetime.now().strftime('%d %B %Y')}"],
        ]
        ref_table = Table(ref_data, colWidths=[3.25*inch, 3.25*inch])
        ref_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (0, 0), 'LEFT'),
            ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
        ]))
        story.append(ref_table)
        story.append(Spacer(1, 0.2*inch))

    def create_footer(self, story, styles):
        """Create document footer"""
        story.append(Spacer(1, 0.3*inch))
        
        # Confidentiality notice
        story.append(Paragraph(
            "CONFIDENTIAL - FOR BANK OPERATIONS USE ONLY",
            styles['KoreConfidential']
        ))
        story.append(Spacer(1, 0.1*inch))
        
        # Footer info
        footer_text = f"""
        Kore Collective Pty Ltd | {ENTITY_CONFIG['physicalAddress']}
        Email: {ENTITY_CONFIG['soleSignatory']['email']} | Phone: {ENTITY_CONFIG['soleSignatory']['phone']}
        """
        story.append(Paragraph(footer_text, styles['KoreFooter']))

    def generate_treasury_setup_letter(self) -> str:
        """
        PHASE 1A: Treasury Account Setup & Operational Enablement Letter
        """
        filename = f"01_Treasury_Account_Setup_Letter_{self.session_id}.pdf"
        filepath = os.path.join(self.output_dir, filename)
        
        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch,
        )
        
        styles = self.get_styles()
        story = []
        
        # Letterhead
        self.create_letterhead(story, styles, "TREASURY ACCOUNT SETUP & OPERATIONAL ENABLEMENT")
        
        # Addressee
        story.append(Paragraph("<b>TO: Treasury Operations Department</b>", styles['KoreBodyBold']))
        story.append(Paragraph(f"{BANK_CONFIG['bankName']}", styles['KoreBody']))
        story.append(Paragraph(f"{BANK_CONFIG['bankAddress']}", styles['KoreBody']))
        story.append(Spacer(1, 0.15*inch))
        
        # Subject
        story.append(Paragraph(
            f"<b>RE: Treasury Account Operational Enablement Request - {ENTITY_CONFIG['legalEntityName']}</b>",
            styles['KoreBodyBold']
        ))
        story.append(Spacer(1, 0.15*inch))
        
        # Introduction
        intro = f"""
        We hereby formally request the operational enablement of our treasury account at {BANK_CONFIG['bankName']} 
        to function as a FULLY OPERATIONAL TREASURY OPERATING ACCOUNT with complete transactional capabilities.
        """
        story.append(Paragraph(intro, styles['KoreBody']))
        story.append(Spacer(1, 0.1*inch))
        
        # Entity Details Section
        story.append(Paragraph("<b>1. ENTITY DETAILS</b>", styles['KoreHeading']))
        
        entity_data = [
            ["Legal Entity Name:", ENTITY_CONFIG['legalEntityName']],
            ["Registration Number:", ENTITY_CONFIG['registrationNumber']],
            ["Country of Incorporation:", ENTITY_CONFIG['country']],
            ["Physical Address:", ENTITY_CONFIG['physicalAddress']],
            ["Existing Account Number:", BANK_CONFIG['existingAccount']['accountNumber']],
            ["KoreID:", BANK_CONFIG['existingAccount']['koreId']],
            ["Fund Classification:", ENTITY_CONFIG['fundClassification']],
        ]
        entity_table = Table(entity_data, colWidths=[2*inch, 4.5*inch])
        entity_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        story.append(entity_table)
        story.append(Spacer(1, 0.15*inch))
        
        # Sole Signatory Section
        story.append(Paragraph("<b>2. SOLE SIGNATORY DETAILS</b>", styles['KoreHeading']))
        
        signatory_data = [
            ["Full Name:", ENTITY_CONFIG['soleSignatory']['fullName']],
            ["Title:", ENTITY_CONFIG['soleSignatory']['title']],
            ["ID Number:", ENTITY_CONFIG['soleSignatory']['idNumber']],
            ["Email:", ENTITY_CONFIG['soleSignatory']['email']],
            ["Phone:", ENTITY_CONFIG['soleSignatory']['phone']],
        ]
        signatory_table = Table(signatory_data, colWidths=[2*inch, 4.5*inch])
        signatory_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ]))
        story.append(signatory_table)
        story.append(Spacer(1, 0.15*inch))
        
        # Operational Requirements Section
        story.append(Paragraph("<b>3. OPERATIONAL ENABLEMENT REQUIREMENTS</b>", styles['KoreHeading']))
        
        requirements = [
            "Account Classification: Correct classification as TREASURY-ENABLED OPERATING ACCOUNT",
            "Fund Status: All funds must be USABLE, SPENDABLE, and VALUE-DATED (not memo, suspense, courtesy, or NCD-only)",
            "Signatory Authority: SOLE SIGNATORY mandate for single-actor execution authority",
            "Treasury Ops Visibility: Full visibility in Treasury Operations systems",
            "Internet Banking: Full admin and transactional access enabled",
            "Mobile Banking: Full mobile banking access enabled",
            "Internal Transfers: Ability to execute internal journals and ops-posted credits/debits",
            "Maker-Checker: Removal of maker-checker requirements unless legally mandated",
            "Independent Execution: Customer must have independent execution capability without RM-only execution",
        ]
        
        for req in requirements:
            story.append(Paragraph(f"• {req}", styles['KoreBody']))
        story.append(Spacer(1, 0.15*inch))
        
        # Card Requirements Section
        story.append(Paragraph("<b>4. CARD ISSUANCE REQUIREMENTS</b>", styles['KoreHeading']))
        
        for card in CARD_CONFIG['cards']:
            card_text = f"""
            <b>{card['cardType']}</b> ({card['cardNetwork']})<br/>
            Cardholder: {card['cardholderName']}<br/>
            Features: {', '.join(card['features'])}<br/>
            ATM: {'Enabled' if card['atmEnabled'] else card.get('atmNote', 'Disabled')}
            """
            story.append(Paragraph(card_text, styles['KoreBody']))
            story.append(Spacer(1, 0.1*inch))
        
        # Currency Requirements
        story.append(Paragraph("<b>5. CURRENCY REQUIREMENTS</b>", styles['KoreHeading']))
        story.append(Paragraph(
            f"The account must support the following currencies: {', '.join(ENTITY_CONFIG['currencies'])}",
            styles['KoreBody']
        ))
        story.append(Spacer(1, 0.15*inch))
        
        # Non-Negotiable Principles
        story.append(Paragraph("<b>6. NON-NEGOTIABLE PRINCIPLES</b>", styles['KoreHeading']))
        
        principles = [
            "Account must be classified as a TREASURY-ENABLED OPERATING ACCOUNT",
            "Funds must be USABLE, SPENDABLE, and VALUE-DATED",
            "Sole signatory = single-actor authority",
            "No RM-only execution",
            "No committee or credit review for operational enablement",
            "No silent holds or courtesy-only treatment",
            "Customer must have independent execution capability",
        ]
        
        for principle in principles:
            story.append(Paragraph(f"• {principle}", styles['KoreBody']))
        story.append(Spacer(1, 0.15*inch))
        
        # SLA Requirements
        story.append(Paragraph("<b>7. SERVICE LEVEL AGREEMENT</b>", styles['KoreHeading']))
        story.append(Paragraph(
            "We request acknowledgement of this request within <b>4 business hours</b> and full operational "
            "enablement within <b>48 business hours</b>. Failure to meet these timelines will result in "
            "escalation to senior management.",
            styles['KoreBody']
        ))
        story.append(Spacer(1, 0.2*inch))
        
        # Signature Block
        story.append(Paragraph("<b>AUTHORIZED SIGNATORY</b>", styles['KoreHeading']))
        story.append(Spacer(1, 0.3*inch))
        
        sig_data = [
            ["_" * 40, "_" * 30],
            [ENTITY_CONFIG['soleSignatory']['fullName'], "Date"],
            [ENTITY_CONFIG['soleSignatory']['title'], ""],
            [ENTITY_CONFIG['legalEntityName'], ""],
        ]
        sig_table = Table(sig_data, colWidths=[3.5*inch, 2.5*inch])
        sig_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
        ]))
        story.append(sig_table)
        
        # Footer
        self.create_footer(story, styles)
        
        doc.build(story)
        self.documents_generated.append(filename)
        print(f"[+] Generated: {filename}")
        return filepath

    def generate_sole_signatory_declaration(self) -> str:
        """
        PHASE 1B: Sole Signatory Declaration
        """
        filename = f"02_Sole_Signatory_Declaration_{self.session_id}.pdf"
        filepath = os.path.join(self.output_dir, filename)
        
        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch,
        )
        
        styles = self.get_styles()
        story = []
        
        # Letterhead
        self.create_letterhead(story, styles, "SOLE SIGNATORY DECLARATION")
        
        # Declaration text
        declaration = f"""
        I, <b>{ENTITY_CONFIG['soleSignatory']['fullName']}</b>, in my capacity as <b>{ENTITY_CONFIG['soleSignatory']['title']}</b> 
        of <b>{ENTITY_CONFIG['legalEntityName']}</b> (Registration Number: {ENTITY_CONFIG['registrationNumber']}), 
        hereby declare and confirm the following:
        """
        story.append(Paragraph(declaration, styles['KoreBody']))
        story.append(Spacer(1, 0.15*inch))
        
        # Authority Scope
        story.append(Paragraph("<b>1. AUTHORITY SCOPE</b>", styles['KoreHeading']))
        
        authority_items = [
            "I am duly authorized to act as the SOLE SIGNATORY for all banking and treasury operations",
            "I have full authority to initiate, approve, and execute all financial transactions without additional signatories",
            "I have authority to manage all aspects of the treasury account including but not limited to transfers, payments, and account modifications",
            "I have authority to issue instructions to the bank regarding account operations, card issuance, and digital banking access",
            "My authority extends to all currencies held in the account: " + ", ".join(ENTITY_CONFIG['currencies']),
        ]
        
        for item in authority_items:
            story.append(Paragraph(f"• {item}", styles['KoreBody']))
        story.append(Spacer(1, 0.15*inch))
        
        # Execution Rights
        story.append(Paragraph("<b>2. EXECUTION RIGHTS</b>", styles['KoreHeading']))
        
        execution_items = [
            "Single-signature authority for all transaction types regardless of value",
            "Authority to execute internal transfers between accounts",
            "Authority to execute external payments via all available channels (SWIFT, EFT, RTGS, etc.)",
            "Authority to manage beneficiaries and payment templates",
            "Authority to access and download all account statements and transaction records",
            "Authority to modify account settings and preferences",
            "Authority to request and manage debit/credit cards linked to the account",
        ]
        
        for item in execution_items:
            story.append(Paragraph(f"• {item}", styles['KoreBody']))
        story.append(Spacer(1, 0.15*inch))
        
        # No Delegation
        story.append(Paragraph("<b>3. DELEGATION OF AUTHORITY</b>", styles['KoreHeading']))
        story.append(Paragraph(
            "No delegation of signatory authority is granted unless explicitly provided in writing by the undersigned. "
            "Any delegation must be formally documented and communicated to the bank in writing.",
            styles['KoreBody']
        ))
        story.append(Spacer(1, 0.15*inch))
        
        # Indemnity
        story.append(Paragraph("<b>4. INDEMNITY</b>", styles['KoreHeading']))
        story.append(Paragraph(
            f"The bank is hereby indemnified against any claims arising from the execution of instructions "
            f"provided by the undersigned sole signatory, provided such instructions are authenticated "
            f"through the bank's standard verification procedures.",
            styles['KoreBody']
        ))
        story.append(Spacer(1, 0.15*inch))
        
        # Confirmation
        story.append(Paragraph("<b>5. CONFIRMATION</b>", styles['KoreHeading']))
        story.append(Paragraph(
            "I confirm that this declaration supersedes any previous signatory arrangements and shall remain "
            "in effect until formally revoked in writing.",
            styles['KoreBody']
        ))
        story.append(Spacer(1, 0.3*inch))
        
        # Signature Block
        story.append(Paragraph("<b>DECLARED AND SIGNED</b>", styles['KoreHeading']))
        story.append(Spacer(1, 0.3*inch))
        
        sig_data = [
            ["_" * 40, "_" * 30],
            [ENTITY_CONFIG['soleSignatory']['fullName'], "Date"],
            [ENTITY_CONFIG['soleSignatory']['title'], ""],
            [ENTITY_CONFIG['legalEntityName'], ""],
            ["", ""],
            ["ID Number: " + ENTITY_CONFIG['soleSignatory']['idNumber'], ""],
        ]
        sig_table = Table(sig_data, colWidths=[3.5*inch, 2.5*inch])
        sig_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
        ]))
        story.append(sig_table)
        
        # Footer
        self.create_footer(story, styles)
        
        doc.build(story)
        self.documents_generated.append(filename)
        print(f"[+] Generated: {filename}")
        return filepath

    def generate_make_funds_usable_annex(self) -> str:
        """
        PHASE 1C: Make Funds Usable Annex
        """
        filename = f"03_Make_Funds_Usable_Annex_{self.session_id}.pdf"
        filepath = os.path.join(self.output_dir, filename)
        
        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch,
        )
        
        styles = self.get_styles()
        story = []
        
        # Letterhead
        self.create_letterhead(story, styles, "MAKE FUNDS USABLE ANNEX")
        
        # Introduction
        intro = f"""
        This annex provides specific instructions for the reclassification and operational enablement of funds 
        currently held in the account of <b>{ENTITY_CONFIG['legalEntityName']}</b> at <b>{BANK_CONFIG['bankName']}</b>.
        """
        story.append(Paragraph(intro, styles['KoreBody']))
        story.append(Spacer(1, 0.15*inch))
        
        # Current Classification
        story.append(Paragraph("<b>1. CURRENT FUND CLASSIFICATION</b>", styles['KoreHeading']))
        
        current_data = [
            ["Account Number:", BANK_CONFIG['existingAccount']['accountNumber']],
            ["Current Classification:", ENTITY_CONFIG['fundClassification']],
            ["Required Classification:", "TREASURY-ENABLED OPERATING FUNDS"],
            ["Required Status:", "USABLE, SPENDABLE, VALUE-DATED"],
        ]
        current_table = Table(current_data, colWidths=[2.5*inch, 4*inch])
        current_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f5f5f5')),
            ('BOX', (0, 0), (-1, -1), 1, colors.black),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ]))
        story.append(current_table)
        story.append(Spacer(1, 0.15*inch))
        
        # Reclassification Instructions
        story.append(Paragraph("<b>2. RECLASSIFICATION INSTRUCTIONS</b>", styles['KoreHeading']))
        
        reclass_items = [
            "Remove any 'Courtesy Deposit' classification and reclassify as operational funds",
            "Remove any 'NCD-only' restrictions and enable full transactional capabilities",
            "Remove any 'Treasury Hold' status and make funds immediately available",
            "Remove any 'Memo' or 'Suspense' classifications",
            "Ensure all funds are VALUE-DATED with immediate effect",
            "Ensure all funds are SPENDABLE via all available channels",
            "Remove any silent holds or internal restrictions",
        ]
        
        for item in reclass_items:
            story.append(Paragraph(f"• {item}", styles['KoreBody']))
        story.append(Spacer(1, 0.15*inch))
        
        # Internal Rebooking Guidance
        story.append(Paragraph("<b>3. INTERNAL REBOOKING / REPOSTING GUIDANCE</b>", styles['KoreHeading']))
        
        rebooking_items = [
            "Execute internal journal entry to reclassify funds from current classification to operational",
            "Post credit to operational ledger with same-day value date",
            "Ensure GL reconciliation reflects the reclassification",
            "Update account flags to reflect operational status",
            "Remove any system-level blocks or holds",
            "Ensure real-time balance reflects usable funds",
        ]
        
        for item in rebooking_items:
            story.append(Paragraph(f"• {item}", styles['KoreBody']))
        story.append(Spacer(1, 0.15*inch))
        
        # Evidence Required
        story.append(Paragraph("<b>4. EVIDENCE REQUIRED FROM BANK OPS</b>", styles['KoreHeading']))
        
        evidence_items = [
            "Updated account statement showing correct classification",
            "Confirmation of value date for all funds",
            "Screenshot or export showing account flags/status",
            "Written confirmation that funds are USABLE and SPENDABLE",
            "Confirmation that all holds have been removed",
            "Test transaction confirmation (if requested)",
        ]
        
        for item in evidence_items:
            story.append(Paragraph(f"• {item}", styles['KoreBody']))
        story.append(Spacer(1, 0.15*inch))
        
        # Currencies
        story.append(Paragraph("<b>5. CURRENCIES TO BE ENABLED</b>", styles['KoreHeading']))
        
        currency_data = [["Currency", "Status Required"]]
        for currency in ENTITY_CONFIG['currencies']:
            currency_data.append([currency, "USABLE, SPENDABLE, VALUE-DATED"])
        
        currency_table = Table(currency_data, colWidths=[2*inch, 4.5*inch])
        currency_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('BOX', (0, 0), (-1, -1), 1, colors.black),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ]))
        story.append(currency_table)
        story.append(Spacer(1, 0.15*inch))
        
        # Timeline
        story.append(Paragraph("<b>6. TIMELINE</b>", styles['KoreHeading']))
        story.append(Paragraph(
            "Reclassification and operational enablement must be completed within <b>48 business hours</b> "
            "of receipt of this annex. Failure to meet this timeline will result in escalation.",
            styles['KoreBody']
        ))
        
        # Footer
        self.create_footer(story, styles)
        
        doc.build(story)
        self.documents_generated.append(filename)
        print(f"[+] Generated: {filename}")
        return filepath

    def generate_bank_execution_checklist(self) -> str:
        """
        PHASE 1D: Bank Execution Checklist
        """
        filename = f"04_Bank_Execution_Checklist_{self.session_id}.pdf"
        filepath = os.path.join(self.output_dir, filename)
        
        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch,
        )
        
        styles = self.get_styles()
        story = []
        
        # Letterhead
        self.create_letterhead(story, styles, "BANK EXECUTION CHECKLIST")
        
        # Introduction
        intro = f"""
        This checklist must be completed by <b>{BANK_CONFIG['bankName']}</b> Treasury Operations and returned 
        to the client as confirmation of operational enablement.
        """
        story.append(Paragraph(intro, styles['KoreBody']))
        story.append(Spacer(1, 0.15*inch))
        
        # Client Details
        story.append(Paragraph("<b>CLIENT DETAILS</b>", styles['KoreHeading']))
        
        client_data = [
            ["Entity Name:", ENTITY_CONFIG['legalEntityName']],
            ["Registration:", ENTITY_CONFIG['registrationNumber']],
            ["Account Number:", BANK_CONFIG['existingAccount']['accountNumber']],
            ["Sole Signatory:", ENTITY_CONFIG['soleSignatory']['fullName']],
        ]
        client_table = Table(client_data, colWidths=[2*inch, 4.5*inch])
        client_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ]))
        story.append(client_table)
        story.append(Spacer(1, 0.15*inch))
        
        # Checklist
        story.append(Paragraph("<b>EXECUTION CHECKLIST</b>", styles['KoreHeading']))
        story.append(Paragraph(
            "Bank must confirm each item by initialing and dating:",
            styles['KoreBody']
        ))
        story.append(Spacer(1, 0.1*inch))
        
        checklist_items = [
            ("Account Classification", "Account correctly classified as TREASURY-ENABLED OPERATING ACCOUNT"),
            ("Funds Status", "All funds are USABLE, SPENDABLE, and VALUE-DATED"),
            ("Sole Signatory", "Sole signatory mandate registered and active"),
            ("Ops Visibility", "Treasury Ops visibility enabled"),
            ("Internet Banking - Admin", "Full admin access enabled"),
            ("Internet Banking - Payments", "Full payment capabilities enabled"),
            ("Mobile Banking", "Mobile banking access enabled"),
            ("Internal Transfers", "Internal transfer capabilities enabled"),
            ("Maker-Checker", "Maker-checker removed (or exception documented)"),
            ("Card 1 - Investec", "Investec Business Debit Card issued"),
            ("Card 2 - KoreOne", "KoreOne Global Black Works Elite issued"),
            ("Ops Owner Assigned", "Named ops owner assigned to account"),
        ]
        
        checklist_data = [["#", "Item", "Description", "Initials", "Date"]]
        for i, (item, desc) in enumerate(checklist_items, 1):
            checklist_data.append([str(i), item, desc, "", ""])
        
        checklist_table = Table(checklist_data, colWidths=[0.4*inch, 1.3*inch, 2.8*inch, 0.8*inch, 1*inch])
        checklist_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('BOX', (0, 0), (-1, -1), 1, colors.black),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.gray),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        story.append(checklist_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Exceptions
        story.append(Paragraph("<b>EXCEPTIONS / NOTES</b>", styles['KoreHeading']))
        story.append(Paragraph(
            "Document any exceptions or items that could not be completed:",
            styles['KoreBody']
        ))
        
        # Exception box
        exception_data = [[""], [""], [""]]
        exception_table = Table(exception_data, colWidths=[6.5*inch], rowHeights=[0.5*inch, 0.5*inch, 0.5*inch])
        exception_table.setStyle(TableStyle([
            ('BOX', (0, 0), (-1, -1), 1, colors.black),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.gray),
        ]))
        story.append(exception_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Bank Confirmation
        story.append(Paragraph("<b>BANK CONFIRMATION</b>", styles['KoreHeading']))
        
        confirm_data = [
            ["Completed By:", "_" * 40],
            ["Title:", "_" * 40],
            ["Department:", "_" * 40],
            ["Date:", "_" * 40],
            ["Signature:", "_" * 40],
        ]
        confirm_table = Table(confirm_data, colWidths=[1.5*inch, 5*inch])
        confirm_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ]))
        story.append(confirm_table)
        
        # Footer
        self.create_footer(story, styles)
        
        doc.build(story)
        self.documents_generated.append(filename)
        print(f"[+] Generated: {filename}")
        return filepath

    def generate_ops_action_email(self) -> str:
        """
        PHASE 2A: Ops Action Email (Copy-Paste Ready)
        """
        filename = f"05_Ops_Action_Email_{self.session_id}.txt"
        filepath = os.path.join(self.output_dir, filename)
        
        email_content = f"""
================================================================================
OPS ACTION EMAIL - COPY/PASTE READY
================================================================================
STATUS: READY_FOR_HUMAN_SEND
================================================================================

TO: {BANK_CONFIG['treasuryOpsEmail']}
CC: {BANK_CONFIG['relationshipManager']['email']}
BCC: {ENTITY_CONFIG['soleSignatory']['email']}

SUBJECT: Treasury Account Enablement - Ops Action Required - Sole Signatory - {ENTITY_CONFIG['legalEntityName']}

--------------------------------------------------------------------------------
EMAIL BODY:
--------------------------------------------------------------------------------

Dear Treasury Operations Team,

RE: TREASURY ACCOUNT OPERATIONAL ENABLEMENT REQUEST
Reference: {self.reference_number}
Entity: {ENTITY_CONFIG['legalEntityName']}
Registration: {ENTITY_CONFIG['registrationNumber']}
Account: {BANK_CONFIG['existingAccount']['accountNumber']}

We hereby request the operational enablement of the above-referenced treasury account to function as a FULLY OPERATIONAL TREASURY OPERATING ACCOUNT.

OPERATIONAL SCOPE:
- Account Classification: TREASURY-ENABLED OPERATING ACCOUNT
- Fund Status: USABLE, SPENDABLE, VALUE-DATED
- Signatory: SOLE SIGNATORY - {ENTITY_CONFIG['soleSignatory']['fullName']} ({ENTITY_CONFIG['soleSignatory']['title']})
- Currencies: {', '.join(ENTITY_CONFIG['currencies'])}
- Current Classification: {ENTITY_CONFIG['fundClassification']}

REQUIRED ACTIONS:
1. Reclassify funds from current classification to operational treasury funds
2. Enable sole signatory mandate
3. Enable full internet banking (admin + transactional)
4. Enable Treasury Ops visibility
5. Issue Investec Business Debit Card (Virtual + Physical)
6. Issue KoreOne Global Black Works Elite Card
7. Remove maker-checker requirements (unless legally mandated)
8. Assign named Ops owner

ATTACHMENTS:
1. Treasury Account Setup & Operational Enablement Letter
2. Sole Signatory Declaration
3. Make Funds Usable Annex
4. Bank Execution Checklist

CONFIRMATION REQUEST:
Please acknowledge receipt of this request within 4 business hours and provide full operational enablement within 48 business hours.

SLA NOTICE:
Failure to acknowledge within 4 hours or complete enablement within 48 hours will result in escalation to Head of Treasury Operations and Treasury Director.

ESCALATION CONTACTS:
- Head of Ops: {BANK_CONFIG['headOfOpsEmail']}
- Treasury Director: {BANK_CONFIG['treasuryDirectorEmail']}

Please confirm receipt and provide an estimated completion timeline.

Kind regards,

{ENTITY_CONFIG['soleSignatory']['fullName']}
{ENTITY_CONFIG['soleSignatory']['title']}
{ENTITY_CONFIG['legalEntityName']}
Email: {ENTITY_CONFIG['soleSignatory']['email']}
Phone: {ENTITY_CONFIG['soleSignatory']['phone']}

================================================================================
END OF EMAIL
================================================================================
"""
        
        with open(filepath, 'w') as f:
            f.write(email_content)
        
        self.documents_generated.append(filename)
        print(f"[+] Generated: {filename}")
        return filepath

    def generate_ops_task_description(self) -> str:
        """
        PHASE 2B: Ops Task Description (For Ticketing Systems)
        """
        filename = f"06_Ops_Task_Description_{self.session_id}.txt"
        filepath = os.path.join(self.output_dir, filename)
        
        task_content = f"""
================================================================================
OPS TASK DESCRIPTION - FOR TICKETING SYSTEMS
================================================================================
STATUS: READY_FOR_HUMAN_SEND
================================================================================

TICKET TITLE: Treasury Account Enablement - {ENTITY_CONFIG['legalEntityName']} - {BANK_CONFIG['existingAccount']['accountNumber']}

PRIORITY: HIGH
CATEGORY: Treasury Operations
SUB-CATEGORY: Account Enablement
REFERENCE: {self.reference_number}

--------------------------------------------------------------------------------
OBJECTIVE:
--------------------------------------------------------------------------------
Enable treasury account {BANK_CONFIG['existingAccount']['accountNumber']} for {ENTITY_CONFIG['legalEntityName']} 
as a FULLY OPERATIONAL TREASURY OPERATING ACCOUNT with sole signatory authority, 
full digital banking access, and card issuance.

--------------------------------------------------------------------------------
REQUIRED ACTIONS:
--------------------------------------------------------------------------------
[ ] 1. ACCOUNT CLASSIFICATION
    - Reclassify from {ENTITY_CONFIG['fundClassification']} to TREASURY-ENABLED OPERATING ACCOUNT
    - Ensure funds are USABLE, SPENDABLE, VALUE-DATED
    - Remove any holds, blocks, or restrictions

[ ] 2. SIGNATORY SETUP
    - Register sole signatory mandate for {ENTITY_CONFIG['soleSignatory']['fullName']}
    - Enable single-signature authority for all transaction types
    - Remove maker-checker requirements (unless legally mandated)

[ ] 3. DIGITAL BANKING
    - Enable full internet banking admin access
    - Enable full payment capabilities
    - Enable mobile banking access
    - Provide login credentials

[ ] 4. TREASURY OPS VISIBILITY
    - Enable account visibility in Treasury Ops systems
    - Assign named Ops owner

[ ] 5. CARD ISSUANCE
    - Issue Investec Business Debit Card (Virtual: Same Day, Physical: Branch Collection)
    - Issue KoreOne Global Black Works Elite Card
    - Configure card controls as per specification

[ ] 6. CURRENCY ENABLEMENT
    - Enable multi-currency: {', '.join(ENTITY_CONFIG['currencies'])}

--------------------------------------------------------------------------------
BLOCKING CONDITIONS:
--------------------------------------------------------------------------------
- Missing KYC/AML documentation (verify on file)
- Outstanding compliance requirements
- System access issues
- Card production delays

--------------------------------------------------------------------------------
EVIDENCE REQUIRED:
--------------------------------------------------------------------------------
- Updated account statement showing correct classification
- Screenshot of account flags/status
- Internet banking credentials issued confirmation
- Card issuance confirmation (virtual card details)
- Written confirmation of operational status
- Completed Bank Execution Checklist

--------------------------------------------------------------------------------
SLA:
--------------------------------------------------------------------------------
- Acknowledgement: 4 business hours
- Full Completion: 48 business hours

--------------------------------------------------------------------------------
ESCALATION PATH:
--------------------------------------------------------------------------------
Level 1 (4 hours): Head of Treasury Operations - {BANK_CONFIG['headOfOpsEmail']}
Level 2 (24 hours): Treasury Director - {BANK_CONFIG['treasuryDirectorEmail']}
Level 3 (48 hours): Executive Escalation

--------------------------------------------------------------------------------
CONTACT DETAILS:
--------------------------------------------------------------------------------
Client: {ENTITY_CONFIG['soleSignatory']['fullName']}
Email: {ENTITY_CONFIG['soleSignatory']['email']}
Phone: {ENTITY_CONFIG['soleSignatory']['phone']}

Relationship Manager: {BANK_CONFIG['relationshipManager']['name']}
Email: {BANK_CONFIG['relationshipManager']['email']}
Phone: {BANK_CONFIG['relationshipManager']['phone']}

================================================================================
END OF TASK DESCRIPTION
================================================================================
"""
        
        with open(filepath, 'w') as f:
            f.write(task_content)
        
        self.documents_generated.append(filename)
        print(f"[+] Generated: {filename}")
        return filepath

    def generate_krpt_triggers(self) -> str:
        """
        PHASE 3: KRPT/Sentinel Tracking Triggers
        """
        filename = f"07_KRPT_Sentinel_Triggers_{self.session_id}.yaml"
        filepath = os.path.join(self.output_dir, filename)
        
        triggers_yaml = f"""# KRPT/Sentinel Tracking Triggers for Treasury Enablement
# Reference: {self.reference_number}
# Entity: {ENTITY_CONFIG['legalEntityName']}
# Bank: {BANK_CONFIG['bankName']}
# Generated: {datetime.now(timezone.utc).isoformat()}

apiVersion: krpt.korenet.cloud/v1
kind: KrptTriggerSet
metadata:
  name: treasury-enablement-{self.session_id}
  namespace: sentinel-core
  labels:
    app: korenet
    module: treasury-enablement
    bank: {BANK_CONFIG['bankShortName'].lower()}
    entity: kore-collective
  annotations:
    reference: "{self.reference_number}"
    entity: "{ENTITY_CONFIG['legalEntityName']}"
    account: "{BANK_CONFIG['existingAccount']['accountNumber']}"

spec:
  triggers:
"""
        
        for trigger in KRPT_TRIGGERS:
            triggers_yaml += f"""
    - triggerId: "{trigger['triggerId']}"
      name: "{trigger['name']}"
      owner: "{trigger['owner']}"
      evidenceRequired: "{trigger['evidenceRequired']}"
      sla:
        hours: {trigger['slaHours']}
        escalationRule: "{trigger['escalationRule']}"
      status: "PENDING"
      createdAt: "{datetime.now(timezone.utc).isoformat()}"
      humanAckRequired: true
      humanAckGate: "EXECUTE_WITH_HUMAN_ACK"
"""
        
        triggers_yaml += f"""
  workflow:
    initialState: "KRPT_TREASURY_ENABLEMENT_REQUESTED"
    finalState: "KRPT_TREASURY_OPERATIONAL"
    transitions:
      - from: "KRPT_TREASURY_ENABLEMENT_REQUESTED"
        to: "KRPT_OPS_ACK_RECEIVED"
        condition: "ops_acknowledgement_received"
      - from: "KRPT_OPS_ACK_RECEIVED"
        to: "KRPT_FUNDS_RECLASSIFIED"
        condition: "funds_reclassified_confirmed"
      - from: "KRPT_FUNDS_RECLASSIFIED"
        to: "KRPT_DIGITAL_BANKING_ENABLED"
        condition: "digital_banking_enabled"
      - from: "KRPT_DIGITAL_BANKING_ENABLED"
        to: "KRPT_CARD_ISSUED"
        condition: "card_issued"
      - from: "KRPT_CARD_ISSUED"
        to: "KRPT_TREASURY_OPERATIONAL"
        condition: "full_operational_confirmation"

  audit:
    enabled: true
    targets:
      - name: kore-ledger
        type: ledger
        retention: 2555  # 7 years
      - name: sentinel-core
        type: event-store
        retention: 2555
    
  propagation:
    targets:
      - Sentinel.Core
      - KRPT.Matrix
      - KoreFabric.Operations
      - KoreLedger.FinalityEngine
      - Fabric.Data
      - ULL.ComplianceBroadcast

  security:
    requiredSignature: "LICK.V3[BRYAN_W_MAIDEN]"
    requiredRole: "Sovereign.Controller"
    allowedIssuers:
      - "LICK.V3[BRYAN_W_MAIDEN]"
      - "LICK.V3[GENERAL_BENJII]"
      - "LICK.V3[KORE_SOCIETY_DAO]"
      - "LICK.V3[NOTARY_PUBLIC]"

  notifications:
    channels:
      - type: email
        recipients:
          - "{ENTITY_CONFIG['soleSignatory']['email']}"
          - "ops@korenet.cloud"
      - type: sentinel-dashboard
        priority: high
"""
        
        with open(filepath, 'w') as f:
            f.write(triggers_yaml)
        
        self.documents_generated.append(filename)
        print(f"[+] Generated: {filename}")
        return filepath

    def generate_escalation_email(self) -> str:
        """
        PHASE 4: Escalation Email Template
        """
        filename = f"08_Escalation_Email_Template_{self.session_id}.txt"
        filepath = os.path.join(self.output_dir, filename)
        
        escalation_content = f"""
================================================================================
ESCALATION EMAIL TEMPLATE - USE IF NO OPS ACK WITHIN SLA
================================================================================
STATUS: READY_FOR_HUMAN_SEND (IF ESCALATION REQUIRED)
================================================================================

TO: {BANK_CONFIG['headOfOpsEmail']}
CC: {BANK_CONFIG['treasuryDirectorEmail']}, {BANK_CONFIG['relationshipManager']['email']}
BCC: {ENTITY_CONFIG['soleSignatory']['email']}

SUBJECT: URGENT ESCALATION - Treasury Account Enablement - SLA Breach - {ENTITY_CONFIG['legalEntityName']}

--------------------------------------------------------------------------------
EMAIL BODY:
--------------------------------------------------------------------------------

Dear Head of Treasury Operations,

RE: URGENT ESCALATION - TREASURY ACCOUNT ENABLEMENT SLA BREACH
Reference: {self.reference_number}
Entity: {ENTITY_CONFIG['legalEntityName']}
Account: {BANK_CONFIG['existingAccount']['accountNumber']}

I am writing to escalate the treasury account enablement request submitted on [DATE] which has not received acknowledgement within the agreed SLA of 4 business hours.

ORIGINAL REQUEST SUMMARY:
- Request Type: Treasury Account Operational Enablement
- Account: {BANK_CONFIG['existingAccount']['accountNumber']}
- Sole Signatory: {ENTITY_CONFIG['soleSignatory']['fullName']}
- Current Classification: {ENTITY_CONFIG['fundClassification']}
- Required Status: TREASURY-ENABLED OPERATING ACCOUNT

OPERATIONAL IMPACT:
The delay in enabling this treasury account is causing significant operational impact:
- Inability to execute time-sensitive treasury operations
- Blocked payment flows affecting business operations
- Compliance and reporting implications
- Reputational risk to both parties

IMMEDIATE ACTION REQUIRED:
1. Acknowledge this escalation within 2 hours
2. Assign dedicated resource to complete enablement
3. Provide timeline for full operational enablement
4. Escalate internally if additional approvals required

ESCALATION PATH:
If no response is received within 2 hours, this matter will be escalated to:
- Treasury Director: {BANK_CONFIG['treasuryDirectorEmail']}
- Executive Management

Please treat this as a matter of urgency.

Kind regards,

{ENTITY_CONFIG['soleSignatory']['fullName']}
{ENTITY_CONFIG['soleSignatory']['title']}
{ENTITY_CONFIG['legalEntityName']}
Email: {ENTITY_CONFIG['soleSignatory']['email']}
Phone: {ENTITY_CONFIG['soleSignatory']['phone']}

================================================================================
END OF ESCALATION EMAIL
================================================================================
"""
        
        with open(filepath, 'w') as f:
            f.write(escalation_content)
        
        self.documents_generated.append(filename)
        print(f"[+] Generated: {filename}")
        return filepath

    def generate_human_gate_summary(self) -> str:
        """
        PHASE 5: Human Gate Send Summary
        """
        filename = f"09_Human_Gate_Send_Summary_{self.session_id}.txt"
        filepath = os.path.join(self.output_dir, filename)
        
        summary_content = f"""
================================================================================
HUMAN GATE - SEND SUMMARY
================================================================================
STATUS: OPS_PACK_PREPARED | READY_FOR_HUMAN_ACK
================================================================================

REFERENCE: {self.reference_number}
GENERATED: {datetime.now(timezone.utc).isoformat()}

================================================================================
SEND SUMMARY
================================================================================

BANK: {BANK_CONFIG['bankName']}
BANK OPS EMAIL: {BANK_CONFIG['treasuryOpsEmail']}
RELATIONSHIP MANAGER: {BANK_CONFIG['relationshipManager']['name']} ({BANK_CONFIG['relationshipManager']['email']})

--------------------------------------------------------------------------------
DOCUMENTS TO BE SENT:
--------------------------------------------------------------------------------
"""
        
        for i, doc in enumerate(self.documents_generated, 1):
            summary_content += f"  {i}. {doc}\n"
        
        summary_content += f"""
--------------------------------------------------------------------------------
OPS ROUTING MESSAGE:
--------------------------------------------------------------------------------
  - Primary: Ops Action Email (copy-paste ready)
  - Secondary: Ops Task Description (for ticketing)

--------------------------------------------------------------------------------
RISKS / BLOCKERS:
--------------------------------------------------------------------------------
  - Potential delay if KYC/AML documentation not on file
  - Card issuance may take additional time for physical cards
  - Maker-checker removal may require compliance sign-off
  - Multi-currency enablement may require additional approvals

--------------------------------------------------------------------------------
EXPECTED TIMELINE:
--------------------------------------------------------------------------------
  - Ops Acknowledgement: 4 business hours
  - Funds Reclassification: 24 business hours
  - Digital Banking Enablement: 24 business hours
  - Card Issuance (Virtual): 24 business hours
  - Card Issuance (Physical): 5-7 business days
  - Full Operational Status: 48 business hours

================================================================================
AUTHORIZATION REQUEST
================================================================================

To proceed with sending the Ops Pack to {BANK_CONFIG['bankName']}, please confirm:

  AUTHORISE SEND TO OPS - YES / NO

If YES:
  - Ops Action Email will be sent to: {BANK_CONFIG['treasuryOpsEmail']}
  - CC: {BANK_CONFIG['relationshipManager']['email']}
  - All documents will be attached

If NO:
  - Ops Pack will remain in PREPARED status
  - No external communication will be sent
  - Documents available for manual review/send

================================================================================
KRPT TRIGGERS TO BE ACTIVATED:
================================================================================
"""
        
        for trigger in KRPT_TRIGGERS:
            summary_content += f"""
  {trigger['triggerId']}
    - Owner: {trigger['owner']}
    - SLA: {trigger['slaHours']} hours
    - Escalation: {trigger['escalationRule']}
"""
        
        summary_content += f"""
================================================================================
DIGITAL SIGNATURES REQUIRED:
================================================================================
  1. BW Maiden, Governor
  2. Kore Society Sovereign DAO Cooperative
  3. General Benjii
  4. Notary Public

================================================================================
FINAL STATE AFTER SEND:
================================================================================
  PREPARED -> OPS_ROUTED -> AWAITING_CONFIRMATION -> TREASURY_OPERATIONAL

================================================================================
END OF HUMAN GATE SUMMARY
================================================================================
"""
        
        with open(filepath, 'w') as f:
            f.write(summary_content)
        
        self.documents_generated.append(filename)
        print(f"[+] Generated: {filename}")
        return filepath

    def generate_complete_ops_pack_json(self) -> str:
        """
        Generate complete ops pack as JSON for system integration
        """
        filename = f"10_Complete_Ops_Pack_{self.session_id}.json"
        filepath = os.path.join(self.output_dir, filename)
        
        ops_pack = {
            "reference": self.reference_number,
            "status": "OPS_PACK_PREPARED",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "entity": ENTITY_CONFIG,
            "bank": BANK_CONFIG,
            "cards": CARD_CONFIG,
            "krptTriggers": KRPT_TRIGGERS,
            "documentsGenerated": self.documents_generated,
            "opsRoutingPreference": ENTITY_CONFIG['opsRoutingPreference'],
            "humanGate": {
                "required": True,
                "status": "AWAITING_AUTHORIZATION",
                "authorizationRequest": "AUTHORISE SEND TO OPS - YES / NO",
            },
            "sla": {
                "acknowledgement": "4 business hours",
                "fullEnablement": "48 business hours",
            },
            "escalationPath": [
                {"level": 1, "contact": BANK_CONFIG['headOfOpsEmail'], "triggerAfterHours": 4},
                {"level": 2, "contact": BANK_CONFIG['treasuryDirectorEmail'], "triggerAfterHours": 24},
            ],
            "digitalSignaturesRequired": [
                "BW Maiden, Governor",
                "Kore Society Sovereign DAO Cooperative",
                "General Benjii",
                "Notary Public",
            ],
            "finalStates": [
                "PREPARED",
                "OPS_ROUTED",
                "AWAITING_CONFIRMATION",
                "TREASURY_OPERATIONAL",
            ],
        }
        
        with open(filepath, 'w') as f:
            json.dump(ops_pack, f, indent=2)
        
        self.documents_generated.append(filename)
        print(f"[+] Generated: {filename}")
        return filepath

    def execute_complete_workflow(self):
        """
        Execute complete South Africa Universal Treasury Enablement workflow
        """
        print("=" * 70)
        print("SOUTH AFRICA UNIVERSAL TREASURY ENABLEMENT ORCHESTRATOR")
        print("=" * 70)
        print(f"Reference: {self.reference_number}")
        print(f"Entity: {ENTITY_CONFIG['legalEntityName']}")
        print(f"Bank: {BANK_CONFIG['bankName']}")
        print(f"Account: {BANK_CONFIG['existingAccount']['accountNumber']}")
        print("=" * 70)
        
        # Phase 1: Document Generation
        print("\n[PHASE 1] DOCUMENT GENERATION")
        print("-" * 40)
        self.generate_treasury_setup_letter()
        self.generate_sole_signatory_declaration()
        self.generate_make_funds_usable_annex()
        self.generate_bank_execution_checklist()
        
        # Phase 2: Ops Routing
        print("\n[PHASE 2] OPS ROUTING")
        print("-" * 40)
        self.generate_ops_action_email()
        self.generate_ops_task_description()
        
        # Phase 3: KRPT/Sentinel Triggers
        print("\n[PHASE 3] KRPT/SENTINEL TRIGGERS")
        print("-" * 40)
        self.generate_krpt_triggers()
        
        # Phase 4: Escalation Logic
        print("\n[PHASE 4] ESCALATION LOGIC")
        print("-" * 40)
        self.generate_escalation_email()
        
        # Phase 5: Human Gate
        print("\n[PHASE 5] HUMAN GATE")
        print("-" * 40)
        self.generate_human_gate_summary()
        
        # Complete Ops Pack JSON
        print("\n[FINAL] COMPLETE OPS PACK")
        print("-" * 40)
        self.generate_complete_ops_pack_json()
        
        print("\n" + "=" * 70)
        print("OPS PACK GENERATION COMPLETE")
        print("=" * 70)
        print(f"Status: {self.ops_pack_status}")
        print(f"Documents Generated: {len(self.documents_generated)}")
        print(f"Output Directory: {self.output_dir}")
        print("=" * 70)
        
        return {
            "status": self.ops_pack_status,
            "reference": self.reference_number,
            "documents": self.documents_generated,
            "outputDir": self.output_dir,
        }


def main():
    """Main entry point"""
    orchestrator = SATreasuryEnablementOrchestrator()
    result = orchestrator.execute_complete_workflow()
    
    print("\n" + "=" * 70)
    print("READY FOR HUMAN AUTHORIZATION")
    print("=" * 70)
    print("\nTo proceed, review the Human Gate Send Summary and confirm:")
    print("  AUTHORISE SEND TO OPS - YES / NO")
    print("=" * 70)
    
    return result


if __name__ == "__main__":
    main()
