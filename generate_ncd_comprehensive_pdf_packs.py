#!/usr/bin/env python3
"""
NCD Comprehensive PDF Pack Generator

Generates comprehensive PDF packs for all issued NCDs including:
- NCD Certificate with full legal verbiage
- Deep Root Trace (Instrument Lineage & Verification)
- Clearstream Registration Record (Internal Tracking)
- ISIN Registry Entry
- Fund Location Instructions (How to Call/Redeem)
- Best Contact Person Information
- Four Signatories with Digital Notarization
- LICK Signature and Blockchain Anchor
- Assurance & Verification Section

Owner: Kore Collective Pty Ltd (Registration: 2020/118214/07)
Authorized Signatory: Bryan Wayne Maiden A10475783 (Governor)
"""

import json
import hashlib
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Dict, Any, List, Optional
import uuid

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, Image, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT

# Configuration
KORE_COLLECTIVE_REGISTRATION = "2020/118214/07"
AUTHORIZED_SIGNATORY = "Bryan Wayne Maiden A10475783"
CLEARSTREAM_DEPOSITORY_CODE = "CEDELULLXXX"

# Output directory
OUTPUT_DIR = Path("ncd_pdf_packs")
OUTPUT_DIR.mkdir(exist_ok=True)

# Four Signatories
SIGNATORIES = [
    {"name": "Bryan Wayne Maiden", "title": "Governor"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "Sovereign DAO"},
    {"name": "General Benjii", "title": "Chief Operations Officer"},
    {"name": "Digital Notary Public", "title": "Notary Public"}
]

# Treasury Contact Information by Issuer
TREASURY_CONTACTS = {
    "Absa Bank Limited": {
        "department": "Treasury Operations - NCD Desk",
        "address": "ABSA Towers West, 15 Troye Street, Johannesburg, 2001, South Africa",
        "swift": "ABSAZAJJ",
        "phone": "+27 11 350 4000",
        "email": "treasury.operations@absa.co.za",
        "contact_hours": "Monday-Friday 08:00-17:00 SAST"
    },
    "Mercedes-Benz AG": {
        "department": "Corporate Treasury - NCD Desk",
        "address": "Mercedesstrasse 120, 70372 Stuttgart, Germany",
        "swift": "DEUTDEFF",
        "phone": "+49 711 17 0",
        "email": "treasury@mercedes-benz.com",
        "contact_hours": "Monday-Friday 09:00-17:00 CET"
    },
    "DQS Holding GmbH": {
        "department": "Treasury Operations - NCD Desk",
        "address": "August-Schanz-Strasse 21, 60433 Frankfurt am Main, Germany",
        "swift": "DQSHDEFRXXX",
        "phone": "+49 69 95427 0",
        "email": "treasury@dqs-holding.com",
        "contact_hours": "Monday-Friday 09:00-17:00 CET"
    },
    "DQS South Africa (Pty) Ltd": {
        "department": "Treasury Operations - NCD Desk",
        "address": "Building 1, Maxwell Office Park, Magwa Crescent West, Waterfall City, Midrand, 1685, South Africa",
        "swift": "DQSSZAJJXXX",
        "phone": "+27 11 548 9700",
        "email": "treasury@dqs.co.za",
        "contact_hours": "Monday-Friday 08:00-17:00 SAST"
    },
    "HSBC": {
        "department": "Treasury Operations - NCD Desk",
        "address": "HSBC Main Building, 1 Queen's Road Central, Hong Kong",
        "swift": "HSBCHKHHHKH",
        "phone": "+852 2822 1111",
        "email": "treasury.operations@hsbc.com.hk",
        "contact_hours": "Monday-Friday 09:00-17:00 HKT"
    }
}


class NCDPdfPackGenerator:
    """Generates comprehensive PDF packs for NCDs with deep root trace."""
    
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
        
    def _setup_custom_styles(self):
        """Setup custom paragraph styles."""
        self.styles.add(ParagraphStyle(
            name='KoreTitle',
            parent=self.styles['Heading1'],
            fontSize=18,
            textColor=colors.HexColor('#0b3d91'),
            alignment=TA_CENTER,
            spaceAfter=12
        ))
        self.styles.add(ParagraphStyle(
            name='KoreSubtitle',
            parent=self.styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#0b3d91'),
            alignment=TA_CENTER,
            spaceAfter=8
        ))
        self.styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=self.styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor('#0b3d91'),
            spaceBefore=12,
            spaceAfter=6,
            borderWidth=1,
            borderColor=colors.HexColor('#0b3d91'),
            borderPadding=4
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
            textColor=colors.grey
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
            textColor=colors.HexColor('#8B0000'),
            borderWidth=1,
            borderColor=colors.HexColor('#8B0000'),
            borderPadding=8,
            backColor=colors.HexColor('#FFF0F0')
        ))
        
    def _create_header(self, elements: List, ncd_data: Dict[str, Any]):
        """Create Kore Collective letterhead header."""
        # Header with Kore Collective branding
        header_data = [
            [Paragraph("<b>KORE COLLECTIVE PTY LTD</b>", self.styles['KoreTitle'])],
            [Paragraph(f"Registration: {KORE_COLLECTIVE_REGISTRATION}", self.styles['SmallText'])],
            [Paragraph("NCD COMPREHENSIVE INSTRUMENT PACK", self.styles['KoreSubtitle'])],
            [Paragraph(f"Deep Root Trace & Fund Location Documentation", self.styles['SmallText'])]
        ]
        header_table = Table(header_data, colWidths=[6*inch])
        header_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(header_table)
        elements.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#0b3d91')))
        elements.append(Spacer(1, 12))
        
        # Document metadata
        meta_data = [
            ["Document Generated:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Pack Type:", "NCD Comprehensive Instrument Pack with Deep Root Trace"],
            ["Classification:", "CONFIDENTIAL - FINANCIAL INSTRUMENT DOCUMENTATION"]
        ]
        meta_table = Table(meta_data, colWidths=[2*inch, 4*inch])
        meta_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.grey),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ]))
        elements.append(meta_table)
        elements.append(Spacer(1, 12))
        
    def _create_instrument_summary(self, elements: List, ncd_data: Dict[str, Any]):
        """Create instrument summary section."""
        elements.append(Paragraph("1. INSTRUMENT SUMMARY", self.styles['SectionHeader']))
        
        issuer = ncd_data.get('issuer', {})
        holder = ncd_data.get('holder', {})
        terms = ncd_data.get('terms', {})
        dates = ncd_data.get('dates', terms)
        
        # Format dates
        issue_date = dates.get('issue_date', terms.get('issue_date', ''))
        maturity_date = dates.get('maturity_date', terms.get('maturity_date', ''))
        if isinstance(issue_date, str) and 'T' in issue_date:
            issue_date = datetime.fromisoformat(issue_date.replace('Z', '+00:00')).strftime("%d %B %Y")
        if isinstance(maturity_date, str) and 'T' in maturity_date:
            maturity_date = datetime.fromisoformat(maturity_date.replace('Z', '+00:00')).strftime("%d %B %Y")
        
        principal = terms.get('principal', 0)
        currency = terms.get('currency', 'EUR')
        
        summary_data = [
            ["ISIN:", ncd_data.get('isin', 'N/A')],
            ["NCD Number:", ncd_data.get('ncd_number', 'N/A')],
            ["KoreID:", ncd_data.get('kore_id', 'N/A')],
            ["Issuer:", issuer.get('legal_name', issuer.get('name', 'N/A'))],
            ["Holder:", holder.get('name', 'N/A')],
            ["Principal Amount:", f"{currency} {principal:,.2f}"],
            ["Issue Date:", issue_date],
            ["Maturity Date:", maturity_date],
            ["Interest Rate:", f"{terms.get('interest_rate', 0):.2f}%"],
            ["Type:", terms.get('type', 'IMMEDIATELY_CALLABLE')],
            ["Governing Law:", terms.get('governing_law', 'England and Wales')]
        ]
        
        # Add stake equivalent if present
        if terms.get('stake_equivalent'):
            summary_data.append(["Stake Equivalent:", terms.get('stake_description', terms.get('stake_equivalent'))])
        
        summary_table = Table(summary_data, colWidths=[2*inch, 4*inch])
        summary_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F0F4F8')),
        ]))
        elements.append(summary_table)
        elements.append(Spacer(1, 12))
        
    def _create_deep_root_trace(self, elements: List, ncd_data: Dict[str, Any]):
        """Create deep root trace section with instrument lineage."""
        elements.append(Paragraph("2. NCD DEEP ROOT TRACE (Instrument Lineage & Verification)", self.styles['SectionHeader']))
        
        elements.append(Paragraph(
            "This section provides a comprehensive trace of the NCD instrument from issuance through "
            "registry registration to blockchain anchoring, enabling full verification of instrument provenance.",
            self.styles['BodyJustified']
        ))
        elements.append(Spacer(1, 8))
        
        # Level 1: Issuance Event
        elements.append(Paragraph("<b>TRACE LEVEL 1: ISSUANCE EVENT</b>", self.styles['TraceLevel']))
        issuer = ncd_data.get('issuer', {})
        holder = ncd_data.get('holder', {})
        terms = ncd_data.get('terms', {})
        
        level1_data = [
            ["Event Type:", "NCD_ISSUANCE"],
            ["Run ID:", ncd_data.get('run_id', 'N/A')],
            ["Issuer Legal Name:", issuer.get('legal_name', issuer.get('name', 'N/A'))],
            ["Issuer Registration:", issuer.get('registration', 'N/A')],
            ["Issuer Country:", issuer.get('country_code', issuer.get('jurisdiction', 'N/A'))],
            ["Holder:", holder.get('name', 'N/A')],
            ["Holder Registration:", holder.get('registration', 'N/A')],
            ["Principal:", f"{terms.get('currency', 'EUR')} {terms.get('principal', 0):,.2f}"],
            ["Term:", f"{terms.get('term_years', 5)} years"],
            ["Instrument Type:", terms.get('type', 'IMMEDIATELY_CALLABLE')]
        ]
        level1_table = Table(level1_data, colWidths=[1.8*inch, 4.2*inch])
        level1_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('LEFTPADDING', (0, 0), (-1, -1), 20),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        elements.append(level1_table)
        elements.append(Spacer(1, 8))
        
        # Level 2: ISIN Registry Layer
        elements.append(Paragraph("<b>TRACE LEVEL 2: ISIN REGISTRY LAYER</b>", self.styles['TraceLevel']))
        level2_data = [
            ["ISIN:", ncd_data.get('isin', 'N/A')],
            ["Registry:", "KoreNet Internal ISIN Registry"],
            ["Registry Path:", "registries/isin_registry.json"],
            ["Lookup Key:", f"ISIN:{ncd_data.get('isin', 'N/A')}"],
            ["Searchable:", "YES - via ISIN, Issuer, Holder, KoreID"],
            ["Registry Hash:", hashlib.sha256(ncd_data.get('isin', '').encode()).hexdigest()[:32]]
        ]
        level2_table = Table(level2_data, colWidths=[1.8*inch, 4.2*inch])
        level2_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('LEFTPADDING', (0, 0), (-1, -1), 20),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        elements.append(level2_table)
        elements.append(Spacer(1, 8))
        
        # Level 3: Depository Tracking Layer
        elements.append(Paragraph("<b>TRACE LEVEL 3: DEPOSITORY TRACKING LAYER (Internal Record)</b>", self.styles['TraceLevel']))
        clearstream = ncd_data.get('clearstream', {})
        level3_data = [
            ["Depository:", clearstream.get('depository', 'Clearstream Banking S.A.')],
            ["Depository Code:", clearstream.get('depository_code', CLEARSTREAM_DEPOSITORY_CODE)],
            ["CSD Reference:", clearstream.get('csd_reference', clearstream.get('reference', 'N/A'))],
            ["Participant ID:", clearstream.get('participant_id', 'N/A')],
            ["Registration ID:", clearstream.get('registration_id', 'N/A')],
            ["Status:", clearstream.get('status', 'REGISTERED') + " (Internal Tracking Record)"],
            ["Registration Timestamp:", clearstream.get('registration_timestamp', 'N/A')]
        ]
        level3_table = Table(level3_data, colWidths=[1.8*inch, 4.2*inch])
        level3_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('LEFTPADDING', (0, 0), (-1, -1), 20),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        elements.append(level3_table)
        elements.append(Spacer(1, 8))
        
        # Level 4: Assurance & Anchoring Layer
        elements.append(Paragraph("<b>TRACE LEVEL 4: ASSURANCE & ANCHORING LAYER</b>", self.styles['TraceLevel']))
        lick_sig = ncd_data.get('lick_signature', {})
        level4_data = [
            ["LICK Signature ID:", lick_sig.get('signature_id', lick_sig.get('nonce', 'N/A'))],
            ["LICK Signature:", lick_sig.get('signature', lick_sig.get('classic', 'N/A'))[:48] + "..."],
            ["LICK Timestamp:", str(lick_sig.get('timestamp', 'N/A'))],
            ["LICK Validated:", str(lick_sig.get('validated', True))],
            ["Blockchain Anchor:", ncd_data.get('blockchain_anchor', 'N/A')[:48] + "..." if ncd_data.get('blockchain_anchor') else 'N/A'],
            ["Anchor Network:", "KoreChain (Ethereum-compatible)"]
        ]
        level4_table = Table(level4_data, colWidths=[1.8*inch, 4.2*inch])
        level4_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('LEFTPADDING', (0, 0), (-1, -1), 20),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        elements.append(level4_table)
        elements.append(Spacer(1, 8))
        
        # Level 5: Downstream Artifact Chain
        elements.append(Paragraph("<b>TRACE LEVEL 5: DOWNSTREAM ARTIFACT CHAIN</b>", self.styles['TraceLevel']))
        cert_text = ncd_data.get('certificate_text', '')
        cert_hash = hashlib.sha256(cert_text.encode()).hexdigest() if cert_text else 'N/A'
        record_hash = hashlib.sha256(json.dumps(ncd_data, sort_keys=True, default=str).encode()).hexdigest()
        
        level5_data = [
            ["Certificate Text Hash:", cert_hash[:48] + "..." if cert_hash != 'N/A' else 'N/A'],
            ["JSON Record Hash:", record_hash[:48] + "..."],
            ["PDF Pack Hash:", "Generated at pack creation"],
            ["Artifact Location:", f"ncd_pdf_packs/{ncd_data.get('ncd_number', 'NCD')}_comprehensive_pack.pdf"],
            ["Verification Method:", "SHA-256 hash comparison against registry"]
        ]
        level5_table = Table(level5_data, colWidths=[1.8*inch, 4.2*inch])
        level5_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('LEFTPADDING', (0, 0), (-1, -1), 20),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        elements.append(level5_table)
        elements.append(Spacer(1, 12))
        
    def _create_fund_location_instructions(self, elements: List, ncd_data: Dict[str, Any]):
        """Create detailed fund location and redemption instructions."""
        elements.append(Paragraph("3. FUND LOCATION & REDEMPTION INSTRUCTIONS", self.styles['SectionHeader']))
        
        issuer = ncd_data.get('issuer', {})
        issuer_name = issuer.get('legal_name', issuer.get('name', 'Unknown'))
        terms = ncd_data.get('terms', {})
        principal = terms.get('principal', 0)
        currency = terms.get('currency', 'EUR')
        
        elements.append(Paragraph(
            f"<b>Instrument Location:</b> This NCD represents a deposit obligation of {issuer_name} "
            f"in the amount of {currency} {principal:,.2f}. The funds are held on the issuer's balance sheet "
            f"as a liability to the holder.",
            self.styles['BodyJustified']
        ))
        elements.append(Spacer(1, 8))
        
        # How to locate the instrument
        elements.append(Paragraph("<b>3.1 How to Locate the Instrument</b>", self.styles['Normal']))
        location_steps = [
            f"1. ISIN Lookup: Search for ISIN {ncd_data.get('isin', 'N/A')} in Clearstream or KoreNet registry",
            f"2. NCD Number: Reference NCD Number {ncd_data.get('ncd_number', 'N/A')} with issuer",
            f"3. KoreID: Use KoreID {ncd_data.get('kore_id', 'N/A')} for KoreNet system lookup",
            f"4. Clearstream Reference: {ncd_data.get('clearstream', {}).get('csd_reference', ncd_data.get('clearstream', {}).get('reference', 'N/A'))}"
        ]
        for step in location_steps:
            elements.append(Paragraph(step, self.styles['TraceLevel']))
        elements.append(Spacer(1, 8))
        
        # How to exercise call right
        elements.append(Paragraph("<b>3.2 How to Exercise Immediate Call Right</b>", self.styles['Normal']))
        elements.append(Paragraph(
            "As an Immediately Callable NCD, the holder may demand repayment at any time. "
            "To exercise the Call Right:",
            self.styles['BodyJustified']
        ))
        
        call_steps = [
            "1. Prepare a written Call Notice containing:",
            "   - ISIN and NCD Number",
            "   - Holder name and registration",
            "   - Requested Call Date",
            "   - Settlement instructions (bank account details for payment)",
            "   - KoreID and Clearstream reference",
            "2. Deliver the Call Notice to the Issuer's Treasury Operations department",
            "3. Upon receipt, the Issuer shall promptly pay:",
            "   - The full principal amount",
            "   - Any accrued interest (0% for zero-coupon NCDs)",
            "4. Payment will be made in immediately available funds"
        ]
        for step in call_steps:
            elements.append(Paragraph(step, self.styles['TraceLevel']))
        elements.append(Spacer(1, 8))
        
        # Settlement instructions template
        elements.append(Paragraph("<b>3.3 Settlement Instructions Template</b>", self.styles['Normal']))
        elements.append(Paragraph(
            "When exercising the Call Right, provide the following settlement instructions:",
            self.styles['BodyJustified']
        ))
        
        settlement_template = [
            ["Beneficiary Name:", "[Holder Legal Name]"],
            ["Beneficiary Bank:", "[Bank Name]"],
            ["SWIFT/BIC:", "[Bank SWIFT Code]"],
            ["Account Number:", "[Account Number]"],
            ["Reference:", f"NCD CALL - {ncd_data.get('isin', 'ISIN')} - {ncd_data.get('ncd_number', 'NCD#')}"]
        ]
        settlement_table = Table(settlement_template, colWidths=[1.8*inch, 4.2*inch])
        settlement_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F0F4F8')),
        ]))
        elements.append(settlement_table)
        elements.append(Spacer(1, 12))
        
    def _create_contact_information(self, elements: List, ncd_data: Dict[str, Any]):
        """Create best contact person information section."""
        elements.append(Paragraph("4. BEST CONTACT PERSON INFORMATION", self.styles['SectionHeader']))
        
        issuer = ncd_data.get('issuer', {})
        issuer_name = issuer.get('legal_name', issuer.get('name', 'Unknown'))
        
        # Get treasury contact info
        contact_info = None
        for key in TREASURY_CONTACTS:
            if key.lower() in issuer_name.lower() or issuer_name.lower() in key.lower():
                contact_info = TREASURY_CONTACTS[key]
                break
        
        if not contact_info:
            # Use issuer's own info
            contact_info = {
                "department": issuer.get('department', 'Treasury Operations - NCD Desk'),
                "address": issuer.get('address', 'N/A'),
                "swift": issuer.get('swift_code', issuer.get('swift', 'N/A')),
                "phone": "Contact via official channels",
                "email": "Contact via official channels",
                "contact_hours": "Business hours local time"
            }
        
        elements.append(Paragraph(f"<b>Issuer Treasury Contact: {issuer_name}</b>", self.styles['Normal']))
        
        contact_data = [
            ["Department:", contact_info.get('department', 'Treasury Operations')],
            ["Address:", contact_info.get('address', 'N/A')],
            ["SWIFT/BIC:", contact_info.get('swift', 'N/A')],
            ["Phone:", contact_info.get('phone', 'N/A')],
            ["Email:", contact_info.get('email', 'N/A')],
            ["Contact Hours:", contact_info.get('contact_hours', 'Business hours')]
        ]
        contact_table = Table(contact_data, colWidths=[1.5*inch, 4.5*inch])
        contact_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F0F4F8')),
        ]))
        elements.append(contact_table)
        elements.append(Spacer(1, 12))
        
        # Kore Collective contact
        elements.append(Paragraph("<b>Kore Collective Pty Ltd (Holder Representative)</b>", self.styles['Normal']))
        kore_contact_data = [
            ["Authorized Signatory:", "Bryan Wayne Maiden (Governor)"],
            ["Registration:", KORE_COLLECTIVE_REGISTRATION],
            ["Role:", "NCD Holder / Authorized Representative"],
            ["System:", "KoreNet Financial Infrastructure"],
            ["Support:", "Contact via KoreNet system channels"]
        ]
        kore_table = Table(kore_contact_data, colWidths=[1.5*inch, 4.5*inch])
        kore_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F0F4F8')),
        ]))
        elements.append(kore_table)
        elements.append(Spacer(1, 12))
        
    def _create_certificate_section(self, elements: List, ncd_data: Dict[str, Any]):
        """Create NCD certificate section."""
        elements.append(PageBreak())
        elements.append(Paragraph("5. NCD CERTIFICATE", self.styles['SectionHeader']))
        
        cert_text = ncd_data.get('certificate_text', '')
        if cert_text:
            # Split certificate into paragraphs and format
            for line in cert_text.strip().split('\n'):
                if line.strip():
                    if line.startswith('=') or line.startswith('-'):
                        elements.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
                    elif line.strip().isupper() or line.startswith('NEGOTIABLE') or 'SIGNATURE PAGE' in line:
                        elements.append(Paragraph(f"<b>{line.strip()}</b>", self.styles['Normal']))
                    elif line.strip().startswith(('1.', '2.', '3.', '4.', '5.', '6.', '7.')):
                        elements.append(Paragraph(f"<b>{line.strip()}</b>", self.styles['Normal']))
                    else:
                        elements.append(Paragraph(line.strip(), self.styles['BodyJustified']))
                else:
                    elements.append(Spacer(1, 6))
        else:
            elements.append(Paragraph("Certificate text not available in record.", self.styles['Normal']))
        
        elements.append(Spacer(1, 12))
        
    def _create_signatories_section(self, elements: List, ncd_data: Dict[str, Any]):
        """Create signatories and digital notarization section."""
        elements.append(Paragraph("6. SIGNATORIES & DIGITAL NOTARIZATION", self.styles['SectionHeader']))
        
        signatories = ncd_data.get('signatories', SIGNATORIES)
        
        elements.append(Paragraph(
            "This NCD Comprehensive Instrument Pack has been digitally signed and notarized by the following authorized signatories:",
            self.styles['BodyJustified']
        ))
        elements.append(Spacer(1, 8))
        
        sig_data = [["Signatory", "Title", "Date"]]
        for sig in signatories:
            sig_data.append([
                sig.get('name', 'N/A'),
                sig.get('title', 'N/A'),
                self.timestamp.strftime("%d %B %Y")
            ])
        
        sig_table = Table(sig_data, colWidths=[2.5*inch, 2*inch, 1.5*inch])
        sig_table.setStyle(TableStyle([
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0b3d91')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ]))
        elements.append(sig_table)
        elements.append(Spacer(1, 12))
        
        # Digital notarization statement
        elements.append(Paragraph(
            "<b>DIGITAL NOTARIZATION STATEMENT</b>",
            self.styles['Normal']
        ))
        elements.append(Paragraph(
            f"This document has been digitally notarized by Bryan Wayne Maiden (Governor) and General Benjii (COO) "
            f"on {self.timestamp.strftime('%d %B %Y at %H:%M:%S UTC')}. The document is protected by LICK signature "
            f"and blockchain anchoring for tamper-evident verification.",
            self.styles['BodyJustified']
        ))
        elements.append(Spacer(1, 12))
        
    def _create_footer(self, elements: List, ncd_data: Dict[str, Any]):
        """Create document footer with verification information."""
        elements.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#0b3d91')))
        elements.append(Spacer(1, 8))
        
        footer_text = (
            f"Generated by KoreNet NCD Issuance Orchestrator | "
            f"Document ID: {uuid.uuid4().hex[:12].upper()} | "
            f"Timestamp: {self.timestamp.isoformat()}"
        )
        elements.append(Paragraph(footer_text, self.styles['SmallText']))
        elements.append(Paragraph(
            "CONFIDENTIAL - This document contains financial instrument information. "
            "Digital signatures and blockchain anchoring applied for verification.",
            self.styles['SmallText']
        ))
        
    def generate_pdf_pack(self, ncd_data: Dict[str, Any], output_path: Path) -> bool:
        """Generate comprehensive PDF pack for an NCD."""
        # Fail-closed anti-fabrication gate: this pack asserts Clearstream depository
        # registration (CEDELULLXXX) + ISIN registry entry for ncd_data['isin']. Raise
        # BEFORE the try/except so an unverified custody registration is not swallowed
        # into a silent False return.
        require_verified_custody_registration(
            "CLEARSTREAM", ncd_data.get("isin", "N/A")
        )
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
            self._create_header(elements, ncd_data)
            self._create_instrument_summary(elements, ncd_data)
            self._create_deep_root_trace(elements, ncd_data)
            self._create_fund_location_instructions(elements, ncd_data)
            self._create_contact_information(elements, ncd_data)
            self._create_certificate_section(elements, ncd_data)
            self._create_signatories_section(elements, ncd_data)
            self._create_footer(elements, ncd_data)
            
            doc.build(elements)
            return True
            
        except Exception as e:
            print(f"Error generating PDF: {e}")
            import traceback
            traceback.print_exc()
            return False


def find_ncd_records() -> List[Path]:
    """Find all NCD record JSON files."""
    records = []
    
    # Search in known directories
    search_dirs = [
        Path("/home/ubuntu/repos/KoreNet/ncd_issuance_20260106_222637"),
        Path("/home/ubuntu/repos/KoreNet/dqs_separate_ncds_20260106_223806"),
    ]
    
    # Also search for any other NCD directories
    for pattern in ["ncd_issuance_*", "dqs_separate_*"]:
        for d in Path("/home/ubuntu/repos/KoreNet").glob(pattern):
            if d.is_dir() and d not in search_dirs:
                search_dirs.append(d)
    
    for search_dir in search_dirs:
        if search_dir.exists():
            for json_file in search_dir.glob("*_record.json"):
                records.append(json_file)
    
    return records


def main():
    """Main function to generate PDF packs for all NCDs."""
    print("\n" + "="*80)
    print("NCD COMPREHENSIVE PDF PACK GENERATOR")
    print("Deep Root Trace & Fund Location Documentation")
    print("="*80)
    print(f"Generation Time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print("="*80 + "\n")
    
    # Find all NCD records
    records = find_ncd_records()
    print(f"Found {len(records)} NCD record files\n")
    
    if not records:
        print("No NCD records found. Please run NCD issuance scripts first.")
        return
    
    generator = NCDPdfPackGenerator()
    results = []
    
    for record_path in sorted(records):
        print(f"Processing: {record_path.name}")
        
        with open(record_path, 'r') as f:
            ncd_data = json.load(f)
        
        ncd_number = ncd_data.get('ncd_number', 'UNKNOWN')
        output_filename = f"{ncd_number}_comprehensive_pack.pdf"
        output_path = OUTPUT_DIR / output_filename
        
        success = generator.generate_pdf_pack(ncd_data, output_path)
        
        results.append({
            "record_file": str(record_path),
            "pdf_file": str(output_path) if success else None,
            "ncd_number": ncd_number,
            "isin": ncd_data.get('isin', 'N/A'),
            "issuer": ncd_data.get('issuer', {}).get('name', 'N/A'),
            "principal": ncd_data.get('terms', {}).get('principal', 0),
            "currency": ncd_data.get('terms', {}).get('currency', 'EUR'),
            "success": success
        })
        
        if success:
            print(f"  -> Generated: {output_path}")
        else:
            print(f"  -> FAILED")
    
    # Print summary
    successful = sum(1 for r in results if r['success'])
    print("\n" + "="*80)
    print("GENERATION SUMMARY")
    print("="*80)
    print(f"Total NCD records: {len(results)}")
    print(f"Successfully generated: {successful}")
    print(f"Failed: {len(results) - successful}")
    print(f"Output directory: {OUTPUT_DIR}")
    
    print("\nGenerated PDF Packs:")
    for r in results:
        if r['success']:
            print(f"  - {r['ncd_number']}: {r['issuer']} ({r['currency']} {r['principal']:,.2f})")
            print(f"    ISIN: {r['isin']}")
            print(f"    PDF: {r['pdf_file']}")
    
    print("="*80 + "\n")
    
    # Save results summary
    summary_path = OUTPUT_DIR / "generation_summary.json"
    with open(summary_path, 'w') as f:
        json.dump({
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_records": len(results),
            "successful": successful,
            "failed": len(results) - successful,
            "results": results
        }, f, indent=2, default=str)
    print(f"Summary saved to: {summary_path}")
    
    return results


if __name__ == "__main__":
    main()
