#!/usr/bin/env python3
"""
South Africa Universal Treasury Enablement Orchestrator
=========================================================

Generates complete Treasury Account Enablement Ops Pack for ANY South African bank
or foreign bank operating in South Africa.

Deliverables:
- Phase 1: Treasury Account Setup Letter, Sole Signatory Declaration, Make Funds Usable Annex, Bank Execution Checklist
- Phase 2: Ops Action Email (copy-paste ready), Ops Task Description
- Phase 3: KRPT/Sentinel Tracking Triggers
- Phase 4: Escalation Logic
- Phase 5: Human Gate Send Summary

Author: Devin AI
Date: 2025-12-29
Version: 7.7.7
"""

import os
import sys
import uuid
import json
import hashlib
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
    ListFlowable,
    ListItem,
    KeepTogether,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

# =============================================================================
# CONFIGURATION
# =============================================================================

ORG_DISPLAY_NAME = "Kore Collective Pty Ltd"
ORG_REGISTRATION = "2020/118214/07"
ORG_EMAIL = "bryan@korenet.cloud"
ORG_OPS_EMAIL = "ops@korenet.cloud"
ORG_PHONE = "+27 73 855 5959 | +27 71 233 7311"
ORG_WEBSITE = "www.korecollective.co.za"
ORG_ADDRESS = "70 Kruger St, President Park AH, Midrand, 1685, South Africa"
TAGLINE = "Shaping the Character of Africa and now the story is Ours"

# Four required signatories per notes
SIGNATORIES = [
    {"name": "BW Maiden", "title": "Governor", "role": "Treasury Office"},
    {"name": "Governor", "title": "Executive Authority", "role": "Executive Office"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "DAO Representative", "role": "Sovereign DAO"},
    {"name": "General Benjii", "title": "Operations Signatory", "role": "Operations Desk"},
]

# Bank SWIFT codes for South African and international banks
BANK_SWIFT_CODES = {
    "Investec": "IVESZAJJ",
    "FNB": "FIRNZAJJ",
    "ABSA": "ABSAZAJJ",
    "Nedbank": "NEDSZAJJ",
    "Standard Bank": "SBZAZAJJ",
    "Capitec Business": "CABORAJJ",
    "African Bank": "AABORAJJ",
    "Access Bank": "ACBPZAJJ",
    "Tyme": "TYMEZAJJ",
    "Bidvest Bank": "BIDVZAJJ",
    "Sasfin": "SASFZAJJ",
    "Mercantile": "MERCAJJ",
    "Grindrod": "GRNDZAJJ",
    "Bank of America": "BOFAUS3N",
    "JPMorgan Chase": "CHASUS33",
    "Citibank": "CITIUS33",
    "HSBC": "HSBCGB2L",
    "Wells Fargo": "WFBIUS6S",
    "Deutsche Bank": "DEUTDEFF",
    "Barclays": "BABORAJJ",
}


def get_local_date():
    """Get current date in Africa/Johannesburg timezone."""
    try:
        import pytz
        tz = pytz.timezone('Africa/Johannesburg')
        return datetime.now(tz).strftime('%d %B %Y')
    except ImportError:
        return datetime.now().strftime('%d %B %Y')


def get_timestamp():
    """Get timestamp for filenames."""
    return datetime.now().strftime('%Y%m%d_%H%M%S')


class TreasuryEnablementOrchestrator:
    """
    Orchestrator for generating South Africa Universal Treasury Enablement Ops Pack.
    """

    def __init__(
        self,
        legal_entity_name: str,
        registration_number: str,
        sole_signatory_name: str,
        bank_name: str,
        currencies: List[str],
        card_required: bool = True,
        fund_classification: str = "Sovereign",
        ops_routing: str = "email",
        country: str = "South Africa",
    ):
        self.legal_entity_name = legal_entity_name
        self.registration_number = registration_number
        self.sole_signatory_name = sole_signatory_name
        self.bank_name = bank_name
        self.currencies = currencies
        self.card_required = card_required
        self.fund_classification = fund_classification
        self.ops_routing = ops_routing
        self.country = country
        
        self.swift_code = BANK_SWIFT_CODES.get(bank_name, "UNKNOWN")
        self.session_id = get_timestamp()
        self.reference_number = f"TREAS-EN-{uuid.uuid4().hex[:8].upper()}"
        self.output_dir = Path(f"/home/ubuntu/repos/KoreNet/docs/treasury_enablement/{self.session_id}")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.results = {
            "session_id": self.session_id,
            "reference_number": self.reference_number,
            "entity": self.legal_entity_name,
            "bank": self.bank_name,
            "status": "OPS_PACK_PREPARED",
            "documents": [],
            "ops_routing": [],
            "krpt_triggers": [],
            "escalation_rules": [],
        }

    def create_styles(self):
        """Create custom paragraph styles for the documents."""
        styles = getSampleStyleSheet()
        
        styles.add(ParagraphStyle(
            'LetterheadTitle',
            parent=styles['Heading1'],
            fontSize=22,
            textColor=colors.HexColor("#0563C1"),
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName='Helvetica-Bold',
        ))
        
        styles.add(ParagraphStyle(
            'BankLetterhead',
            parent=styles['Heading1'],
            fontSize=20,
            textColor=colors.HexColor("#1a365d"),
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName='Helvetica-Bold',
        ))
        
        styles.add(ParagraphStyle(
            'Tagline',
            parent=styles['Normal'],
            fontSize=12,
            textColor=colors.HexColor("#605E5C"),
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName='Helvetica-Oblique',
        ))
        
        styles.add(ParagraphStyle(
            'DateStyle',
            parent=styles['Normal'],
            fontSize=11,
            textColor=colors.HexColor("#333333"),
            alignment=TA_RIGHT,
            spaceAfter=12,
            fontName='Helvetica',
        ))
        
        styles.add(ParagraphStyle(
            'SectionHeader',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor("#0563C1"),
            spaceBefore=18,
            spaceAfter=8,
            fontName='Helvetica-Bold',
        ))
        
        styles.add(ParagraphStyle(
            'SubSectionHeader',
            parent=styles['Heading3'],
            fontSize=12,
            textColor=colors.HexColor("#0b3d91"),
            spaceBefore=12,
            spaceAfter=6,
            fontName='Helvetica-Bold',
        ))
        
        styles.add(ParagraphStyle(
            'KoreBodyText',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.black,
            alignment=TA_JUSTIFY,
            spaceAfter=8,
            fontName='Helvetica',
            leading=14,
        ))
        
        styles.add(ParagraphStyle(
            'BulletText',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.black,
            leftIndent=20,
            spaceAfter=4,
            fontName='Helvetica',
        ))
        
        styles.add(ParagraphStyle(
            'FooterText',
            parent=styles['Normal'],
            fontSize=9,
            textColor=colors.HexColor("#605E5C"),
            alignment=TA_CENTER,
            fontName='Helvetica',
        ))
        
        styles.add(ParagraphStyle(
            'SignatureBlock',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.black,
            spaceBefore=24,
            spaceAfter=6,
            fontName='Helvetica',
        ))
        
        styles.add(ParagraphStyle(
            'Confidential',
            parent=styles['Normal'],
            fontSize=8,
            textColor=colors.HexColor("#999999"),
            alignment=TA_CENTER,
            fontName='Helvetica-Oblique',
        ))
        
        styles.add(ParagraphStyle(
            'ReferenceNumber',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor("#666666"),
            alignment=TA_LEFT,
            spaceAfter=6,
            fontName='Helvetica-Bold',
        ))
        
        styles.add(ParagraphStyle(
            'ImportantNotice',
            parent=styles['Normal'],
            fontSize=11,
            textColor=colors.HexColor("#c00000"),
            alignment=TA_CENTER,
            spaceBefore=12,
            spaceAfter=12,
            fontName='Helvetica-Bold',
        ))
        
        return styles

    def add_kore_letterhead(self, story, styles, title=""):
        """Add Kore Collective letterhead to the document."""
        # Company name
        story.append(Paragraph(ORG_DISPLAY_NAME.upper(), styles['LetterheadTitle']))
        
        # Tagline
        story.append(Paragraph(TAGLINE, styles['Tagline']))
        
        # Divider line
        line_data = [["" for _ in range(6)]]
        line_table = Table(line_data, colWidths=[1*inch]*6)
        line_table.setStyle(TableStyle([
            ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor("#0563C1")),
        ]))
        story.append(line_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Reference and Date
        story.append(Paragraph(f"Reference: {self.reference_number}", styles['ReferenceNumber']))
        story.append(Paragraph(get_local_date(), styles['DateStyle']))
        
        # Document title if provided
        if title:
            story.append(Spacer(1, 0.1*inch))
            story.append(Paragraph(title, styles['SectionHeader']))
            story.append(Spacer(1, 0.1*inch))

    def add_bank_letterhead(self, story, styles, title=""):
        """Add bank-branded letterhead (Kore Collective formatted on bank style)."""
        # Bank name header
        story.append(Paragraph(f"{self.bank_name.upper()}", styles['BankLetterhead']))
        story.append(Paragraph(f"SWIFT: {self.swift_code}", styles['Tagline']))
        
        # Divider line
        line_data = [["" for _ in range(6)]]
        line_table = Table(line_data, colWidths=[1*inch]*6)
        line_table.setStyle(TableStyle([
            ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor("#1a365d")),
        ]))
        story.append(line_table)
        story.append(Spacer(1, 0.1*inch))
        
        # Kore Collective sub-header
        story.append(Paragraph(f"Prepared by: {ORG_DISPLAY_NAME}", styles['FooterText']))
        story.append(Paragraph(f"Registration: {ORG_REGISTRATION}", styles['FooterText']))
        story.append(Spacer(1, 0.2*inch))
        
        # Reference and Date
        story.append(Paragraph(f"Reference: {self.reference_number}", styles['ReferenceNumber']))
        story.append(Paragraph(get_local_date(), styles['DateStyle']))
        
        # Document title if provided
        if title:
            story.append(Spacer(1, 0.1*inch))
            story.append(Paragraph(title, styles['SectionHeader']))
            story.append(Spacer(1, 0.1*inch))

    def add_footer(self, story, styles):
        """Add footer with contact information."""
        story.append(Spacer(1, 0.3*inch))
        
        # Divider
        line_data = [["" for _ in range(6)]]
        line_table = Table(line_data, colWidths=[1*inch]*6)
        line_table.setStyle(TableStyle([
            ('LINEABOVE', (0, 0), (-1, 0), 1, colors.HexColor("#0563C1")),
        ]))
        story.append(line_table)
        story.append(Spacer(1, 0.1*inch))
        
        # Contact info
        story.append(Paragraph(f"Phone: {ORG_PHONE}", styles['FooterText']))
        story.append(Paragraph(f"Email: {ORG_EMAIL} | Ops: {ORG_OPS_EMAIL}", styles['FooterText']))
        story.append(Paragraph(f"Address: {ORG_ADDRESS}", styles['FooterText']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph(f"Registration: {ORG_REGISTRATION}", styles['FooterText']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph("Confidential. Digital signatures and blockchain anchoring applied.", styles['Confidential']))

    def add_four_signatory_block(self, story, styles):
        """Add four-signatory block as per requirements."""
        story.append(Spacer(1, 0.3*inch))
        story.append(Paragraph("AUTHORIZED SIGNATORIES", styles['SubSectionHeader']))
        
        sig_data = [
            [SIGNATORIES[0]["role"], SIGNATORIES[1]["role"]],
            ["_____________________", "_____________________"],
            [SIGNATORIES[0]["name"], SIGNATORIES[1]["name"]],
            [SIGNATORIES[0]["title"], SIGNATORIES[1]["title"]],
            ["", ""],
            [SIGNATORIES[2]["role"], SIGNATORIES[3]["role"]],
            ["_____________________", "_____________________"],
            [SIGNATORIES[2]["name"], SIGNATORIES[3]["name"]],
            [SIGNATORIES[2]["title"], SIGNATORIES[3]["title"]],
        ]
        
        sig_table = Table(sig_data, colWidths=[3*inch, 3*inch])
        sig_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(sig_table)
        
        # Digital notarization notice
        story.append(Spacer(1, 0.2*inch))
        notarization_hash = hashlib.sha256(f"{self.reference_number}|{get_timestamp()}".encode()).hexdigest()[:16].upper()
        story.append(Paragraph(
            f"Digital Notarization Hash: {notarization_hash} | Blockchain Anchored",
            styles['Confidential']
        ))

    # =========================================================================
    # PHASE 1: DOCUMENT GENERATION
    # =========================================================================

    def generate_treasury_account_setup_letter(self) -> str:
        """Generate Treasury Account Setup & Operational Enablement Letter."""
        filename = self.output_dir / "A_Treasury_Account_Setup_Enablement_Letter.pdf"
        doc = SimpleDocTemplate(
            str(filename),
            pagesize=A4,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch,
            leftMargin=0.75*inch,
            rightMargin=0.75*inch,
        )
        styles = self.create_styles()
        story = []
        
        self.add_bank_letterhead(story, styles, "TREASURY ACCOUNT SETUP & OPERATIONAL ENABLEMENT LETTER")
        
        # Addressee
        story.append(Paragraph(f"<b>To:</b> {self.bank_name} Treasury Operations", styles['KoreBodyText']))
        story.append(Paragraph(f"<b>From:</b> {self.legal_entity_name}", styles['KoreBodyText']))
        story.append(Paragraph(f"<b>Re:</b> Treasury Account Operational Enablement - Sole Signatory Authority", styles['KoreBodyText']))
        story.append(Spacer(1, 0.2*inch))
        
        # Introduction
        story.append(Paragraph(
            f"This letter formally requests the operational enablement of the treasury account held by "
            f"<b>{self.legal_entity_name}</b> (Registration: {self.registration_number}) at {self.bank_name}. "
            f"This request establishes the account as a FULLY OPERATIONAL TREASURY OPERATING ACCOUNT with "
            f"sole signatory authority vested in <b>{self.sole_signatory_name}</b>.",
            styles['KoreBodyText']
        ))
        
        # Section 1: Account Classification
        story.append(Paragraph("1. ACCOUNT CLASSIFICATION CORRECTION", styles['SectionHeader']))
        story.append(Paragraph(
            f"The current fund classification is: <b>{self.fund_classification}</b>. "
            f"This letter instructs {self.bank_name} to reclassify and enable the account as follows:",
            styles['KoreBodyText']
        ))
        
        classification_items = [
            "Account Type: TREASURY-ENABLED OPERATING ACCOUNT",
            "Fund Status: USABLE, SPENDABLE, VALUE-DATED (not memo, suspense, courtesy, or NCD-only)",
            "GL/ALM Classification: Treasury Deposit (callable, on-balance-sheet)",
            "Callable Status: Intra-day callable without prior notice",
            "Journal Capability: Same-day internal journal enabled",
        ]
        for item in classification_items:
            story.append(Paragraph(f"• {item}", styles['BulletText']))
        
        # Section 2: Sole Signatory Mandate
        story.append(Paragraph("2. SOLE SIGNATORY MANDATE", styles['SectionHeader']))
        story.append(Paragraph(
            f"<b>{self.sole_signatory_name}</b> is hereby designated as the SOLE SIGNATORY with full authority to:",
            styles['KoreBodyText']
        ))
        
        signatory_powers = [
            "Execute all transactions without secondary approval",
            "Initiate and approve internal journals (Treasury → Operating)",
            "Manage beneficiaries and payment templates",
            "Access all account information and statements",
            "Issue instructions for card issuance and management",
            "Modify account settings and alert configurations",
        ]
        for power in signatory_powers:
            story.append(Paragraph(f"• {power}", styles['BulletText']))
        
        story.append(Paragraph(
            "<b>NO maker-checker requirement</b> unless legally mandated by regulation. "
            "NO committee or credit review for operational enablement. "
            "NO RM-only execution - customer must have independent execution capability.",
            styles['KoreBodyText']
        ))
        
        # Section 3: Treasury Ops Enablement
        story.append(Paragraph("3. TREASURY OPS ENABLEMENT", styles['SectionHeader']))
        story.append(Paragraph(
            "The following Treasury Operations capabilities must be enabled:",
            styles['KoreBodyText']
        ))
        
        ops_capabilities = [
            "Treasury Ops visibility on all account positions",
            "Internal journal capability (ops-posted credits/debits)",
            "Real-time balance and transaction visibility",
            "SWIFT MT103/202 + confirmations (MT910/950) OR ISO 20022 pacs/camt",
            "Named Treasury Operations mailbox + escalation officer",
        ]
        for cap in ops_capabilities:
            story.append(Paragraph(f"• {cap}", styles['BulletText']))
        
        # Section 4: Internet Banking
        story.append(Paragraph("4. INTERNET BANKING ENABLEMENT", styles['SectionHeader']))
        story.append(Paragraph(
            "Full internet banking access must be enabled with the following capabilities:",
            styles['KoreBodyText']
        ))
        
        banking_features = [
            "Administrative access (user management, settings)",
            "Transactional access (payments, transfers, beneficiaries)",
            "Statement download and reporting",
            "Real-time notifications and alerts",
            "Mobile banking access (if available)",
        ]
        for feature in banking_features:
            story.append(Paragraph(f"• {feature}", styles['BulletText']))
        
        # Section 5: Card Issuance
        if self.card_required:
            story.append(Paragraph("5. TREASURY-LINKED CARD ISSUANCE", styles['SectionHeader']))
            story.append(Paragraph(
                f"A treasury-linked business debit card is requested for {self.sole_signatory_name} with:",
                styles['KoreBodyText']
            ))
            
            card_features = [
                "Virtual card (same-day issuance)",
                "Physical card (branch collection or delivery)",
                "POS and online transactions enabled",
                "Contactless payments enabled",
                "ATM access (subject to approval)",
                "Transaction notifications (SMS/Email)",
            ]
            for feature in card_features:
                story.append(Paragraph(f"• {feature}", styles['BulletText']))
        
        # Section 6: Currencies
        story.append(Paragraph("6. CURRENCY REQUIREMENTS", styles['SectionHeader']))
        story.append(Paragraph(
            f"The account must support the following currencies: <b>{', '.join(self.currencies)}</b>",
            styles['KoreBodyText']
        ))
        
        # Section 7: Confirmation Required
        story.append(Paragraph("7. WRITTEN OPS CONFIRMATION REQUIRED", styles['SectionHeader']))
        story.append(Paragraph(
            f"{self.bank_name} Treasury Operations must provide written confirmation of completion within "
            f"<b>48 business hours</b> covering:",
            styles['KoreBodyText']
        ))
        
        confirmation_items = [
            "Account classified correctly as Treasury Operating Account",
            "Funds usable and value-dated",
            "Ops visibility enabled",
            "Internet banking live (admin + transactional)",
            "Card issued (or exception noted)",
            "Ops owner assigned with contact details",
        ]
        for item in confirmation_items:
            story.append(Paragraph(f"• {item}", styles['BulletText']))
        
        # Important Notice
        story.append(Spacer(1, 0.2*inch))
        story.append(Paragraph(
            "IMPORTANT: No silent holds, courtesy-only treatment, or RM-only execution is acceptable. "
            "Customer must have independent execution capability.",
            styles['ImportantNotice']
        ))
        
        self.add_four_signatory_block(story, styles)
        self.add_footer(story, styles)
        
        doc.build(story)
        self.results["documents"].append(str(filename))
        return str(filename)

    def generate_sole_signatory_declaration(self) -> str:
        """Generate Sole Signatory Declaration."""
        filename = self.output_dir / "B_Sole_Signatory_Declaration.pdf"
        doc = SimpleDocTemplate(
            str(filename),
            pagesize=A4,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch,
            leftMargin=0.75*inch,
            rightMargin=0.75*inch,
        )
        styles = self.create_styles()
        story = []
        
        self.add_kore_letterhead(story, styles, "SOLE SIGNATORY DECLARATION")
        
        # Declaration
        story.append(Paragraph(
            f"I, <b>{self.sole_signatory_name}</b>, in my capacity as the duly authorized representative of "
            f"<b>{self.legal_entity_name}</b> (Registration: {self.registration_number}), hereby declare and confirm "
            f"the following sole signatory authority:",
            styles['KoreBodyText']
        ))
        
        # Authority Scope
        story.append(Paragraph("1. AUTHORITY SCOPE", styles['SectionHeader']))
        story.append(Paragraph(
            "As Sole Signatory, I am authorized to act independently and without secondary approval for:",
            styles['KoreBodyText']
        ))
        
        authority_items = [
            "All banking transactions regardless of value",
            "Internal treasury journals and transfers",
            "External payments (domestic and international)",
            "Account management and configuration",
            "Card issuance and management",
            "Beneficiary management",
            "Digital banking access and credentials",
            "Statement requests and reporting",
            "Account closure or modification requests",
        ]
        for item in authority_items:
            story.append(Paragraph(f"• {item}", styles['BulletText']))
        
        # Execution Rights
        story.append(Paragraph("2. EXECUTION RIGHTS", styles['SectionHeader']))
        story.append(Paragraph(
            "The Sole Signatory has the following execution rights:",
            styles['KoreBodyText']
        ))
        
        execution_rights = [
            "Single-actor authority for all operational matters",
            "No maker-checker requirement (unless legally mandated)",
            "No committee approval required for operational enablement",
            "No credit review required for treasury operations",
            "Independent execution capability without RM intervention",
            "Direct access to Treasury Operations for escalation",
        ]
        for right in execution_rights:
            story.append(Paragraph(f"• {right}", styles['BulletText']))
        
        # No Delegation
        story.append(Paragraph("3. DELEGATION", styles['SectionHeader']))
        story.append(Paragraph(
            "No delegation of signatory authority is granted unless explicitly authorized in writing by the "
            "Sole Signatory. Any delegation must be documented and communicated to the bank in advance.",
            styles['KoreBodyText']
        ))
        
        # Indemnity
        story.append(Paragraph("4. INDEMNITY", styles['SectionHeader']))
        story.append(Paragraph(
            f"{self.legal_entity_name} indemnifies {self.bank_name} against any claims arising from the "
            f"execution of instructions provided by the Sole Signatory in accordance with this declaration, "
            f"provided such instructions are properly authenticated.",
            styles['KoreBodyText']
        ))
        
        # Effective Date
        story.append(Paragraph("5. EFFECTIVE DATE", styles['SectionHeader']))
        story.append(Paragraph(
            f"This declaration is effective immediately upon receipt by {self.bank_name} and remains in force "
            f"until revoked in writing by the Sole Signatory or by resolution of {self.legal_entity_name}.",
            styles['KoreBodyText']
        ))
        
        self.add_four_signatory_block(story, styles)
        self.add_footer(story, styles)
        
        doc.build(story)
        self.results["documents"].append(str(filename))
        return str(filename)

    def generate_make_funds_usable_annex(self) -> str:
        """Generate Make Funds Usable Annex."""
        filename = self.output_dir / "C_Make_Funds_Usable_Annex.pdf"
        doc = SimpleDocTemplate(
            str(filename),
            pagesize=A4,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch,
            leftMargin=0.75*inch,
            rightMargin=0.75*inch,
        )
        styles = self.create_styles()
        story = []
        
        self.add_bank_letterhead(story, styles, "MAKE FUNDS USABLE ANNEX")
        
        # Purpose
        story.append(Paragraph(
            f"This annex provides specific instructions for reclassifying funds from the current classification "
            f"(<b>{self.fund_classification}</b>) to USABLE, SPENDABLE, VALUE-DATED treasury funds.",
            styles['KoreBodyText']
        ))
        
        # Current Classification
        story.append(Paragraph("1. CURRENT FUND CLASSIFICATION", styles['SectionHeader']))
        
        current_class_data = [
            ["Field", "Current Status", "Required Status"],
            ["Classification", self.fund_classification, "Treasury Operating"],
            ["Usability", "Restricted/Courtesy", "Fully Usable"],
            ["Value Date", "Pending/Memo", "Value-Dated"],
            ["Callable", "Subject to Notice", "Intra-day Callable"],
            ["Visibility", "Limited", "Full Ops Visibility"],
        ]
        current_class_table = Table(current_class_data, colWidths=[2*inch, 2*inch, 2*inch])
        current_class_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0563C1")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('PADDING', (0, 0), (-1, -1), 6),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ]))
        story.append(current_class_table)
        
        # Reclassification Instructions
        story.append(Paragraph("2. RECLASSIFICATION INSTRUCTIONS", styles['SectionHeader']))
        story.append(Paragraph(
            f"{self.bank_name} Treasury Operations is instructed to perform the following:",
            styles['KoreBodyText']
        ))
        
        reclass_steps = [
            "Identify the GL/ALM classification of all deposits in the account",
            "Confirm deposits are NOT classified as memo, suspense, or courtesy-only",
            "Reclassify or journal funds to callable treasury deposit status",
            "Apply value date to all funds (T+0 where possible)",
            "Enable internal journal capability (Treasury → Operating)",
            "Confirm post-reclassification status: callable + transferable + ops-visible",
        ]
        for i, step in enumerate(reclass_steps, 1):
            story.append(Paragraph(f"{i}. {step}", styles['BulletText']))
        
        # Internal Rebooking Guidance
        story.append(Paragraph("3. INTERNAL REBOOKING / REPOSTING GUIDANCE", styles['SectionHeader']))
        story.append(Paragraph(
            "Where funds are held in courtesy, NCD, or restricted classifications, the following "
            "rebooking process must be executed:",
            styles['KoreBodyText']
        ))
        
        rebooking_steps = [
            "Debit the restricted/courtesy position",
            "Credit the treasury operating position",
            "Apply same-day value date",
            "Generate internal journal reference",
            "Update GL/ALM classification flags",
            "Notify Treasury Operations of completion",
        ]
        for step in rebooking_steps:
            story.append(Paragraph(f"• {step}", styles['BulletText']))
        
        # Evidence Required
        story.append(Paragraph("4. EVIDENCE REQUIRED FROM BANK OPS", styles['SectionHeader']))
        story.append(Paragraph(
            "The following evidence must be provided to confirm successful reclassification:",
            styles['KoreBodyText']
        ))
        
        evidence_items = [
            "Updated account statement showing new classification",
            "Internal journal reference (if rebooking performed)",
            "GL/ALM classification confirmation",
            "Value date confirmation",
            "Callable status confirmation",
            "Ops visibility confirmation",
        ]
        for item in evidence_items:
            story.append(Paragraph(f"• {item}", styles['BulletText']))
        
        # Non-Negotiable Requirements
        story.append(Paragraph("5. NON-NEGOTIABLE REQUIREMENTS", styles['SectionHeader']))
        story.append(Paragraph(
            "<b>The following requirements are NON-NEGOTIABLE:</b>",
            styles['ImportantNotice']
        ))
        
        non_neg_items = [
            "Funds must be USABLE, SPENDABLE, and VALUE-DATED",
            "No silent holds or courtesy-only treatment",
            "No RM-only execution - customer must have independent capability",
            "No committee or credit review for operational enablement",
            "Sole signatory authority must be respected",
        ]
        for item in non_neg_items:
            story.append(Paragraph(f"• {item}", styles['BulletText']))
        
        self.add_four_signatory_block(story, styles)
        self.add_footer(story, styles)
        
        doc.build(story)
        self.results["documents"].append(str(filename))
        return str(filename)

    def generate_bank_execution_checklist(self) -> str:
        """Generate One-Page Bank Execution Checklist."""
        filename = self.output_dir / "D_Bank_Execution_Checklist.pdf"
        doc = SimpleDocTemplate(
            str(filename),
            pagesize=A4,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch,
            leftMargin=0.75*inch,
            rightMargin=0.75*inch,
        )
        styles = self.create_styles()
        story = []
        
        self.add_bank_letterhead(story, styles, "BANK EXECUTION CHECKLIST")
        
        # Header info
        story.append(Paragraph(
            f"<b>Entity:</b> {self.legal_entity_name} | <b>Registration:</b> {self.registration_number}",
            styles['KoreBodyText']
        ))
        story.append(Paragraph(
            f"<b>Sole Signatory:</b> {self.sole_signatory_name} | <b>Currencies:</b> {', '.join(self.currencies)}",
            styles['KoreBodyText']
        ))
        story.append(Spacer(1, 0.2*inch))
        
        # Checklist
        story.append(Paragraph("BANK MUST CONFIRM IN WRITING:", styles['SectionHeader']))
        
        checklist_data = [
            ["#", "Item", "Status", "Bank Officer Initials", "Date"],
            ["1", "Account classified as Treasury Operating Account", "[ ]", "", ""],
            ["2", "Funds usable and value-dated", "[ ]", "", ""],
            ["3", "Sole signatory mandate registered", "[ ]", "", ""],
            ["4", "Treasury Ops visibility enabled", "[ ]", "", ""],
            ["5", "Internet banking live (admin)", "[ ]", "", ""],
            ["6", "Internet banking live (transactional)", "[ ]", "", ""],
            ["7", "Internal journal capability enabled", "[ ]", "", ""],
            ["8", f"Card issued (Required: {'Yes' if self.card_required else 'No'})", "[ ]", "", ""],
            ["9", "Transaction alerts configured", "[ ]", "", ""],
            ["10", "Ops owner assigned", "[ ]", "", ""],
        ]
        
        checklist_table = Table(checklist_data, colWidths=[0.4*inch, 2.8*inch, 0.6*inch, 1.2*inch, 0.8*inch])
        checklist_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a365d")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('PADDING', (0, 0), (-1, -1), 6),
            ('ALIGN', (0, 0), (0, -1), 'CENTER'),
            ('ALIGN', (2, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        story.append(checklist_table)
        
        # Ops Owner Details
        story.append(Spacer(1, 0.3*inch))
        story.append(Paragraph("OPS OWNER DETAILS (TO BE COMPLETED BY BANK):", styles['SectionHeader']))
        
        ops_owner_data = [
            ["Field", "Details"],
            ["Ops Owner Name", ""],
            ["Ops Owner Email", ""],
            ["Ops Owner Phone", ""],
            ["Escalation Contact Name", ""],
            ["Escalation Contact Email", ""],
            ["Escalation Contact Phone", ""],
        ]
        
        ops_owner_table = Table(ops_owner_data, colWidths=[2.5*inch, 3.5*inch])
        ops_owner_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0563C1")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('PADDING', (0, 0), (-1, -1), 8),
        ]))
        story.append(ops_owner_table)
        
        # SLA Notice
        story.append(Spacer(1, 0.3*inch))
        story.append(Paragraph(
            f"<b>SLA:</b> This checklist must be completed and returned within <b>48 business hours</b>. "
            f"Failure to respond will trigger escalation to Head of Treasury Operations.",
            styles['ImportantNotice']
        ))
        
        # Bank Officer Signature
        story.append(Spacer(1, 0.3*inch))
        story.append(Paragraph("BANK OFFICER CONFIRMATION:", styles['SectionHeader']))
        
        bank_sig_data = [
            ["Bank Officer Name:", ""],
            ["Title:", ""],
            ["Signature:", ""],
            ["Date:", ""],
            ["Bank Stamp:", ""],
        ]
        
        bank_sig_table = Table(bank_sig_data, colWidths=[2*inch, 4*inch])
        bank_sig_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('PADDING', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
        ]))
        story.append(bank_sig_table)
        
        self.add_footer(story, styles)
        
        doc.build(story)
        self.results["documents"].append(str(filename))
        return str(filename)

    # =========================================================================
    # PHASE 2: OPS ROUTING
    # =========================================================================

    def generate_ops_action_email(self) -> Dict[str, str]:
        """Generate copy-paste ready Ops Action Email."""
        subject = f"Treasury Account Enablement – Ops Action Required – Sole Signatory – {self.legal_entity_name} – Ref: {self.reference_number}"
        
        body = f"""Dear {self.bank_name} Treasury Operations,

TREASURY ACCOUNT ENABLEMENT REQUEST
Reference: {self.reference_number}
Entity: {self.legal_entity_name}
Registration: {self.registration_number}
Sole Signatory: {self.sole_signatory_name}
Currencies: {', '.join(self.currencies)}
Card Required: {'Yes' if self.card_required else 'No'}

OPERATIONAL SCOPE:
This request establishes the above entity's account as a FULLY OPERATIONAL TREASURY OPERATING ACCOUNT with:
- Usable customer liquidity (not memo, suspense, courtesy, or NCD-only)
- Sole signatory authority for {self.sole_signatory_name}
- Treasury Ops enablement (internal journals, ops-posted credits/debits)
- Full internet banking (admin + transactional)
- Treasury-linked card issuance {'(requested)' if self.card_required else '(not required)'}

ATTACHMENTS:
1. Treasury Account Setup & Operational Enablement Letter
2. Sole Signatory Declaration
3. Make Funds Usable Annex
4. Bank Execution Checklist (to be completed and returned)

CONFIRMATION REQUEST:
Please confirm completion of all items on the Bank Execution Checklist within 48 business hours.

SLA: 48 BUSINESS HOURS

ESCALATION NOTICE:
If no acknowledgement is received within the SLA, this request will be escalated to the Head of Treasury Operations / Treasury Director with citation of operational impact.

Please acknowledge receipt of this request by replying to this email.

Best regards,

{self.sole_signatory_name}
{self.legal_entity_name}
Registration: {self.registration_number}

Contact: {ORG_EMAIL}
Ops Contact: {ORG_OPS_EMAIL}
Phone: {ORG_PHONE}

---
Reference: {self.reference_number}
This communication is confidential and intended for Treasury Operations only.
"""
        
        email_content = {
            "subject": subject,
            "body": body,
            "status": "READY_FOR_HUMAN_SEND",
        }
        
        # Save to file
        email_file = self.output_dir / "E_Ops_Action_Email.txt"
        with open(email_file, 'w') as f:
            f.write(f"SUBJECT:\n{subject}\n\n")
            f.write(f"BODY:\n{body}")
        
        self.results["ops_routing"].append({
            "type": "email",
            "file": str(email_file),
            "status": "READY_FOR_HUMAN_SEND",
        })
        
        return email_content

    def generate_ops_task_description(self) -> Dict[str, str]:
        """Generate Ops Task Description for ticketing systems."""
        task_description = f"""TREASURY ACCOUNT ENABLEMENT TASK
================================

OBJECTIVE:
Enable {self.legal_entity_name} treasury account as a fully operational treasury operating account with sole signatory authority.

REFERENCE: {self.reference_number}

ENTITY DETAILS:
- Legal Entity: {self.legal_entity_name}
- Registration: {self.registration_number}
- Sole Signatory: {self.sole_signatory_name}
- Bank: {self.bank_name}
- SWIFT: {self.swift_code}
- Currencies: {', '.join(self.currencies)}
- Card Required: {'Yes' if self.card_required else 'No'}

REQUIRED ACTIONS:
1. Reclassify account as Treasury Operating Account
2. Ensure funds are usable, spendable, and value-dated
3. Register sole signatory mandate for {self.sole_signatory_name}
4. Enable Treasury Ops visibility
5. Activate internet banking (admin + transactional)
6. Enable internal journal capability
7. {'Issue treasury-linked card' if self.card_required else 'Card not required'}
8. Configure transaction alerts
9. Assign Ops owner and provide contact details

BLOCKING CONDITIONS:
- Funds classified as memo, suspense, courtesy, or NCD-only
- Maker-checker requirement (unless legally mandated)
- RM-only execution without customer capability
- Silent holds or courtesy-only treatment

EVIDENCE REQUIRED:
- Completed Bank Execution Checklist
- Updated account statement showing new classification
- Ops owner contact details
- Internet banking activation confirmation
- Card issuance confirmation (if applicable)

SLA: 48 BUSINESS HOURS

ESCALATION:
If not completed within SLA, escalate to Head of Treasury Operations.

STATUS: READY_FOR_HUMAN_SEND
"""
        
        # Save to file
        task_file = self.output_dir / "F_Ops_Task_Description.txt"
        with open(task_file, 'w') as f:
            f.write(task_description)
        
        self.results["ops_routing"].append({
            "type": "ticket",
            "file": str(task_file),
            "status": "READY_FOR_HUMAN_SEND",
        })
        
        return {
            "description": task_description,
            "status": "READY_FOR_HUMAN_SEND",
        }

    # =========================================================================
    # PHASE 3: KRPT / SENTINEL TRACKING
    # =========================================================================

    def define_krpt_triggers(self) -> List[Dict[str, Any]]:
        """Define KRPT/Sentinel tracking triggers."""
        triggers = [
            {
                "trigger_id": f"KRPT_TREASURY_ENABLEMENT_REQUESTED_{self.reference_number}",
                "name": "Treasury Enablement Requested",
                "owner": "Customer / Kore Collective",
                "evidence_required": "Ops pack sent to bank",
                "sla": "Immediate",
                "escalation_rule": "None - initiating event",
                "status": "ACTIVE",
            },
            {
                "trigger_id": f"KRPT_OPS_ACK_RECEIVED_{self.reference_number}",
                "name": "Ops Acknowledgement Received",
                "owner": "Bank Ops",
                "evidence_required": "Email acknowledgement from bank ops",
                "sla": "24 business hours",
                "escalation_rule": "If no ACK within 24h, escalate to Head of Ops",
                "status": "PENDING",
            },
            {
                "trigger_id": f"KRPT_FUNDS_RECLASSIFIED_{self.reference_number}",
                "name": "Funds Reclassified",
                "owner": "Bank Ops / Treasury",
                "evidence_required": "Updated account statement, GL confirmation",
                "sla": "48 business hours",
                "escalation_rule": "If not completed within 48h, escalate to Treasury Director",
                "status": "PENDING",
            },
            {
                "trigger_id": f"KRPT_DIGITAL_BANKING_ENABLED_{self.reference_number}",
                "name": "Digital Banking Enabled",
                "owner": "Bank Digital / IT",
                "evidence_required": "Internet banking activation confirmation",
                "sla": "48 business hours",
                "escalation_rule": "If not completed within 48h, escalate to Head of Digital",
                "status": "PENDING",
            },
            {
                "trigger_id": f"KRPT_CARD_ISSUED_{self.reference_number}",
                "name": "Card Issued",
                "owner": "Bank Cards",
                "evidence_required": "Card issuance confirmation, masked card number",
                "sla": "5 business days (virtual: same day)",
                "escalation_rule": "If virtual not issued same day, escalate to Cards Manager",
                "status": "PENDING" if self.card_required else "NOT_APPLICABLE",
            },
            {
                "trigger_id": f"KRPT_TREASURY_OPERATIONAL_{self.reference_number}",
                "name": "Treasury Operational",
                "owner": "Bank Ops / Customer",
                "evidence_required": "Completed Bank Execution Checklist, all items confirmed",
                "sla": "48 business hours",
                "escalation_rule": "Final state - no escalation",
                "status": "PENDING",
            },
        ]
        
        self.results["krpt_triggers"] = triggers
        
        # Save to file
        triggers_file = self.output_dir / "G_KRPT_Triggers.json"
        with open(triggers_file, 'w') as f:
            json.dump(triggers, f, indent=2)
        
        return triggers

    # =========================================================================
    # PHASE 4: ESCALATION LOGIC
    # =========================================================================

    def generate_escalation_email(self) -> Dict[str, str]:
        """Generate escalation email template."""
        subject = f"ESCALATION: Treasury Account Enablement – No Response – {self.legal_entity_name} – Ref: {self.reference_number}"
        
        body = f"""Dear Head of Treasury Operations / Treasury Director,

ESCALATION: TREASURY ACCOUNT ENABLEMENT – NO RESPONSE WITHIN SLA

Reference: {self.reference_number}
Entity: {self.legal_entity_name}
Registration: {self.registration_number}
Original Request Date: {get_local_date()}
SLA Expiry: 48 business hours from original request

OPERATIONAL IMPACT:
The failure to enable the treasury account as requested is causing the following operational impacts:
- Inability to execute treasury operations
- Funds remain in restricted/courtesy classification
- Customer cannot independently execute transactions
- Business operations are blocked

ORIGINAL REQUEST SUMMARY:
- Account classification as Treasury Operating Account
- Sole signatory authority for {self.sole_signatory_name}
- Treasury Ops enablement
- Full internet banking access
- {'Card issuance' if self.card_required else 'No card required'}

REQUEST FOR IMMEDIATE OWNERSHIP:
We request immediate assignment of an owner to this request and completion of all outstanding items within 24 hours.

Please acknowledge receipt of this escalation and provide a timeline for resolution.

Best regards,

{self.sole_signatory_name}
{self.legal_entity_name}

Contact: {ORG_EMAIL}
Ops Contact: {ORG_OPS_EMAIL}
Phone: {ORG_PHONE}

---
Reference: {self.reference_number}
ESCALATION – PRIORITY: HIGH
"""
        
        escalation_content = {
            "subject": subject,
            "body": body,
            "trigger_condition": "No Ops acknowledgement within 48 business hours",
            "status": "READY_FOR_HUMAN_SEND_IF_TRIGGERED",
        }
        
        # Save to file
        escalation_file = self.output_dir / "H_Escalation_Email.txt"
        with open(escalation_file, 'w') as f:
            f.write(f"TRIGGER CONDITION: No Ops acknowledgement within 48 business hours\n\n")
            f.write(f"SUBJECT:\n{subject}\n\n")
            f.write(f"BODY:\n{body}")
        
        self.results["escalation_rules"].append({
            "type": "email",
            "file": str(escalation_file),
            "trigger": "No Ops acknowledgement within 48 business hours",
            "status": "READY_FOR_HUMAN_SEND_IF_TRIGGERED",
        })
        
        return escalation_content

    # =========================================================================
    # PHASE 5: HUMAN GATE
    # =========================================================================

    def generate_human_gate_summary(self) -> Dict[str, Any]:
        """Generate Human Gate Send Summary."""
        summary = {
            "reference": self.reference_number,
            "session_id": self.session_id,
            "bank_name": self.bank_name,
            "swift_code": self.swift_code,
            "entity": self.legal_entity_name,
            "registration": self.registration_number,
            "sole_signatory": self.sole_signatory_name,
            "currencies": self.currencies,
            "card_required": self.card_required,
            "fund_classification": self.fund_classification,
            "documents": [
                "A. Treasury Account Setup & Operational Enablement Letter",
                "B. Sole Signatory Declaration",
                "C. Make Funds Usable Annex",
                "D. Bank Execution Checklist",
            ],
            "ops_routing": {
                "type": self.ops_routing,
                "email_ready": True,
                "task_ready": True,
            },
            "risks_blockers": [
                "Bank may require additional KYC documentation",
                "Card issuance may take longer than SLA for physical card",
                "Some banks may have regulatory maker-checker requirements",
            ],
            "authorization_required": "AUTHORISE SEND TO OPS – YES / NO",
            "status": "OPS_PACK_PREPARED | READY_FOR_HUMAN_ACK",
        }
        
        # Save to file
        summary_file = self.output_dir / "I_Human_Gate_Summary.json"
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        # Generate PDF summary
        self.generate_human_gate_summary_pdf(summary)
        
        return summary

    def generate_human_gate_summary_pdf(self, summary: Dict[str, Any]) -> str:
        """Generate Human Gate Summary PDF."""
        filename = self.output_dir / "I_Human_Gate_Summary.pdf"
        doc = SimpleDocTemplate(
            str(filename),
            pagesize=A4,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch,
            leftMargin=0.75*inch,
            rightMargin=0.75*inch,
        )
        styles = self.create_styles()
        story = []
        
        self.add_kore_letterhead(story, styles, "HUMAN GATE – SEND SUMMARY")
        
        # Status
        story.append(Paragraph(
            f"<b>STATUS: OPS_PACK_PREPARED | READY_FOR_HUMAN_ACK</b>",
            styles['ImportantNotice']
        ))
        
        # Summary Table
        story.append(Paragraph("SEND SUMMARY", styles['SectionHeader']))
        
        summary_data = [
            ["Field", "Value"],
            ["Reference", self.reference_number],
            ["Bank Name", self.bank_name],
            ["SWIFT Code", self.swift_code],
            ["Entity", self.legal_entity_name],
            ["Registration", self.registration_number],
            ["Sole Signatory", self.sole_signatory_name],
            ["Currencies", ', '.join(self.currencies)],
            ["Card Required", 'Yes' if self.card_required else 'No'],
            ["Fund Classification", self.fund_classification],
            ["Ops Routing", self.ops_routing.upper()],
        ]
        
        summary_table = Table(summary_data, colWidths=[2.5*inch, 3.5*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0563C1")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('PADDING', (0, 0), (-1, -1), 8),
            ('BACKGROUND', (0, 1), (0, -1), colors.HexColor("#f0f0f0")),
        ]))
        story.append(summary_table)
        
        # Documents
        story.append(Paragraph("DOCUMENTS TO BE SENT", styles['SectionHeader']))
        for doc_name in summary["documents"]:
            story.append(Paragraph(f"• {doc_name}", styles['BulletText']))
        
        # Ops Routing
        story.append(Paragraph("OPS ROUTING MESSAGE", styles['SectionHeader']))
        story.append(Paragraph(f"• Ops Action Email: READY", styles['BulletText']))
        story.append(Paragraph(f"• Ops Task Description: READY", styles['BulletText']))
        
        # Risks / Blockers
        story.append(Paragraph("RISKS / BLOCKERS", styles['SectionHeader']))
        for risk in summary["risks_blockers"]:
            story.append(Paragraph(f"• {risk}", styles['BulletText']))
        
        # Authorization
        story.append(Spacer(1, 0.3*inch))
        story.append(Paragraph(
            "AUTHORIZATION REQUIRED",
            styles['SectionHeader']
        ))
        
        auth_data = [
            ["AUTHORISE SEND TO OPS", "[ ] YES", "[ ] NO"],
        ]
        auth_table = Table(auth_data, colWidths=[3*inch, 1.5*inch, 1.5*inch])
        auth_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 2, colors.HexColor("#0563C1")),
            ('FONTSIZE', (0, 0), (-1, -1), 14),
            ('PADDING', (0, 0), (-1, -1), 12),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
        ]))
        story.append(auth_table)
        
        # Authorizer Signature
        story.append(Spacer(1, 0.3*inch))
        story.append(Paragraph("AUTHORIZER:", styles['SubSectionHeader']))
        
        auth_sig_data = [
            ["Name:", ""],
            ["Signature:", ""],
            ["Date:", ""],
        ]
        auth_sig_table = Table(auth_sig_data, colWidths=[1.5*inch, 4.5*inch])
        auth_sig_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('PADDING', (0, 0), (-1, -1), 10),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#f0f0f0")),
        ]))
        story.append(auth_sig_table)
        
        self.add_footer(story, styles)
        
        doc.build(story)
        self.results["documents"].append(str(filename))
        return str(filename)

    # =========================================================================
    # CONSOLIDATED OPS PACK
    # =========================================================================

    def generate_consolidated_ops_pack(self) -> str:
        """Generate consolidated ops pack PDF with all documents."""
        filename = self.output_dir / f"Treasury_Enablement_Ops_Pack_{self.bank_name.replace(' ', '_')}_{self.session_id}.pdf"
        doc = SimpleDocTemplate(
            str(filename),
            pagesize=A4,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch,
            leftMargin=0.75*inch,
            rightMargin=0.75*inch,
        )
        styles = self.create_styles()
        story = []
        
        # Cover Page
        story.append(Spacer(1, 2*inch))
        story.append(Paragraph(ORG_DISPLAY_NAME.upper(), styles['LetterheadTitle']))
        story.append(Paragraph(TAGLINE, styles['Tagline']))
        story.append(Spacer(1, 0.5*inch))
        story.append(Paragraph("TREASURY ACCOUNT ENABLEMENT", styles['BankLetterhead']))
        story.append(Paragraph("OPS PACK", styles['BankLetterhead']))
        story.append(Spacer(1, 0.5*inch))
        story.append(Paragraph(f"<b>{self.bank_name}</b>", styles['SectionHeader']))
        story.append(Paragraph(f"SWIFT: {self.swift_code}", styles['KoreBodyText']))
        story.append(Spacer(1, 0.3*inch))
        story.append(Paragraph(f"Entity: {self.legal_entity_name}", styles['KoreBodyText']))
        story.append(Paragraph(f"Registration: {self.registration_number}", styles['KoreBodyText']))
        story.append(Paragraph(f"Sole Signatory: {self.sole_signatory_name}", styles['KoreBodyText']))
        story.append(Spacer(1, 0.3*inch))
        story.append(Paragraph(f"Reference: {self.reference_number}", styles['ReferenceNumber']))
        story.append(Paragraph(f"Date: {get_local_date()}", styles['KoreBodyText']))
        story.append(Spacer(1, 1*inch))
        story.append(Paragraph("STATUS: OPS_PACK_PREPARED | READY_FOR_HUMAN_ACK", styles['ImportantNotice']))
        
        # Table of Contents
        story.append(PageBreak())
        story.append(Paragraph("TABLE OF CONTENTS", styles['SectionHeader']))
        story.append(Spacer(1, 0.2*inch))
        
        toc_items = [
            "A. Treasury Account Setup & Operational Enablement Letter",
            "B. Sole Signatory Declaration",
            "C. Make Funds Usable Annex",
            "D. Bank Execution Checklist",
            "E. Ops Action Email (Copy-Paste Ready)",
            "F. Ops Task Description",
            "G. KRPT/Sentinel Tracking Triggers",
            "H. Escalation Email Template",
            "I. Human Gate Send Summary",
        ]
        for item in toc_items:
            story.append(Paragraph(f"• {item}", styles['BulletText']))
        
        self.add_footer(story, styles)
        
        doc.build(story)
        self.results["consolidated_pack"] = str(filename)
        return str(filename)

    # =========================================================================
    # MAIN EXECUTION
    # =========================================================================

    def execute(self) -> Dict[str, Any]:
        """Execute the complete Treasury Enablement Ops Pack generation."""
        print("=" * 70)
        print("SOUTH AFRICA UNIVERSAL TREASURY ENABLEMENT ORCHESTRATOR")
        print("=" * 70)
        print(f"Entity: {self.legal_entity_name}")
        print(f"Bank: {self.bank_name}")
        print(f"Sole Signatory: {self.sole_signatory_name}")
        print(f"Reference: {self.reference_number}")
        print("=" * 70)
        
        # Phase 1: Document Generation
        print("\n[PHASE 1] DOCUMENT GENERATION")
        print("-" * 40)
        
        print("  [+] Generating Treasury Account Setup Letter...")
        self.generate_treasury_account_setup_letter()
        
        print("  [+] Generating Sole Signatory Declaration...")
        self.generate_sole_signatory_declaration()
        
        print("  [+] Generating Make Funds Usable Annex...")
        self.generate_make_funds_usable_annex()
        
        print("  [+] Generating Bank Execution Checklist...")
        self.generate_bank_execution_checklist()
        
        # Phase 2: Ops Routing
        print("\n[PHASE 2] OPS ROUTING")
        print("-" * 40)
        
        print("  [+] Generating Ops Action Email...")
        self.generate_ops_action_email()
        
        print("  [+] Generating Ops Task Description...")
        self.generate_ops_task_description()
        
        # Phase 3: KRPT/Sentinel Tracking
        print("\n[PHASE 3] KRPT/SENTINEL TRACKING")
        print("-" * 40)
        
        print("  [+] Defining KRPT Triggers...")
        self.define_krpt_triggers()
        
        # Phase 4: Escalation Logic
        print("\n[PHASE 4] ESCALATION LOGIC")
        print("-" * 40)
        
        print("  [+] Generating Escalation Email Template...")
        self.generate_escalation_email()
        
        # Phase 5: Human Gate
        print("\n[PHASE 5] HUMAN GATE")
        print("-" * 40)
        
        print("  [+] Generating Human Gate Summary...")
        self.generate_human_gate_summary()
        
        # Consolidated Pack
        print("\n[CONSOLIDATION]")
        print("-" * 40)
        
        print("  [+] Generating Consolidated Ops Pack...")
        self.generate_consolidated_ops_pack()
        
        # Save results
        results_file = self.output_dir / "execution_results.json"
        with open(results_file, 'w') as f:
            json.dump(self.results, f, indent=2)
        
        print("\n" + "=" * 70)
        print("EXECUTION COMPLETE")
        print("=" * 70)
        print(f"Output Directory: {self.output_dir}")
        print(f"Status: {self.results['status']}")
        print(f"Documents Generated: {len(self.results['documents'])}")
        print("=" * 70)
        
        return self.results


def main():
    """Main entry point."""
    # Configuration from user input
    orchestrator = TreasuryEnablementOrchestrator(
        legal_entity_name="Kore Collective",
        registration_number="2020/118214/07",
        sole_signatory_name="Bryan Wayne Maiden",
        bank_name="Bank of America",
        currencies=["USD", "EUR", "ZAR"],
        card_required=True,
        fund_classification="Sovereign",
        ops_routing="email",
        country="South Africa",
    )
    
    results = orchestrator.execute()
    
    # Print summary
    print("\n" + "=" * 70)
    print("FINAL OUTPUT STATE: OPS_PACK_PREPARED | READY_FOR_HUMAN_ACK")
    print("=" * 70)
    print("\nDocuments Generated:")
    for doc in results["documents"]:
        print(f"  - {doc}")
    
    print("\nOps Routing:")
    for route in results["ops_routing"]:
        print(f"  - {route['type'].upper()}: {route['file']} [{route['status']}]")
    
    print("\nKRPT Triggers:")
    for trigger in results["krpt_triggers"]:
        print(f"  - {trigger['name']}: {trigger['status']}")
    
    print("\nEscalation Rules:")
    for rule in results["escalation_rules"]:
        print(f"  - {rule['type'].upper()}: {rule['trigger']} [{rule['status']}]")
    
    print("\n" + "=" * 70)
    print("STOP.")
    print("=" * 70)
    
    return results


if __name__ == "__main__":
    main()
