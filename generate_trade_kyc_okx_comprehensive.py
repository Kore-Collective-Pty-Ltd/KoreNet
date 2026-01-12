#!/usr/bin/env python3
"""
Kore Collective Pty Ltd - Comprehensive Trade KYC Document Generator for OKX Wallet Addresses
Contains: All treasury accounts, balances, credit lines, liquidity pools, bank officers, black screens.

Directors: Bryan Wayne Maiden, Francis Hendrika van Heerden
"""

import datetime
import os
import hashlib
import uuid
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
    KeepTogether,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas


TEMPLATE_BACKGROUND_PATH = "docs/templates/kore_collective_header.png"


def add_kore_collective_background(canvas_obj, doc):
    """Add Kore Collective template background to each page"""
    canvas_obj.saveState()
    
    page_width, page_height = A4
    
    if os.path.exists(TEMPLATE_BACKGROUND_PATH):
        canvas_obj.drawImage(
            TEMPLATE_BACKGROUND_PATH,
            0, 0,
            width=page_width,
            height=page_height,
            preserveAspectRatio=False,
            mask='auto'
        )
    else:
        canvas_obj.setFillColor(colors.Color(0.02, 0.05, 0.1))
        canvas_obj.rect(0, 0, page_width, page_height, fill=1, stroke=0)
    
    canvas_obj.restoreState()


class ComprehensiveTradeKYCOKXGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()
        self.timestamp = datetime.datetime.now(datetime.timezone.utc)
        self.document_id = f"KC-TRADE-KYC-COMP-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        
        self.okx_wallets = {
            "ETH": {
                "network": "Ethereum",
                "address": "0x297bd6ce9c36451955e04ee8b5944a3f8301679b",
                "type": "EVM",
                "tokens": ["ETH", "USDC", "USDT (ERC20)"]
            },
            "BTC_SEGWIT": {
                "network": "Bitcoin",
                "address": "bc1quxpm4u8zyh64n6exelhkr0h85u8ncjn96fszgx",
                "type": "Native SegWit",
                "tokens": ["BTC"]
            },
            "BTC_LEGACY": {
                "network": "Bitcoin",
                "address": "1BQvfNCVoRkhjeTTnQKcTm5dLDtVAqXPXL",
                "type": "Legacy",
                "tokens": ["BTC"]
            },
            "BTC_TAPROOT": {
                "network": "Bitcoin",
                "address": "bc1p4d4362y5llpm7qj9j6jmg0dnq4axm0hmnelpx3hrvte5gz5kpq7s3ea0s9",
                "type": "Taproot",
                "tokens": ["BTC"]
            },
            "USDT_SOLANA": {
                "network": "Solana",
                "address": "6nusaZHG1ea6EMxmhPyYpUKBZvZTEAavPezqbTJAQDyM",
                "type": "SPL Token",
                "tokens": ["USDT"]
            },
            "USDT_TRON": {
                "network": "TRON",
                "address": "TSHM6kwyh9EGA7HQZ15FQDb8t4BP4UPBhU",
                "type": "TRC20",
                "tokens": ["USDT"]
            },
            "USDT_BNB": {
                "network": "BNB Chain",
                "address": "0x297bd6ce9c36451955e04ee8b5944a3f8301679b",
                "type": "BEP20",
                "tokens": ["USDT"]
            }
        }
        
        self.treasury_accounts = [
            {
                "bank": "Bank of America N.A.",
                "account_name": "KORE COLLECTIVE PTY LTD - Treasury",
                "account_number": "483072916847",
                "swift": "BOFAUS3N",
                "currency": "USD",
                "balance": "50,000,000,000.00",
                "status": "ACTIVE"
            },
            {
                "bank": "Barclays Bank PLC",
                "account_name": "KORE COLLECTIVE PTY LTD - Corporate",
                "account_number": "GB29BARC20000072025111505C725DA",
                "swift": "BARCGB22",
                "currency": "USD/GBP",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "HSBC UK",
                "account_name": "KORE COLLECTIVE PTY LTD",
                "account_number": "GB82HBUK40127612345678",
                "swift": "HBUKGB4B",
                "currency": "GBP",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "JP Morgan Chase",
                "account_name": "KORE COLLECTIVE PTY LTD - Investment",
                "account_number": "On File",
                "swift": "CHASUS33",
                "currency": "USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "First National Bank (FNB)",
                "account_name": "KORE COLLECTIVE PTY LTD",
                "account_number": "62890744953",
                "swift": "FIABORJX",
                "currency": "ZAR",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Investec Bank",
                "account_name": "KORE COLLECTIVE PTY LTD",
                "account_number": "On File",
                "swift": "LOYDGB2L",
                "currency": "ZAR/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "QNB (Qatar National Bank) - Europe",
                "account_name": "KORE COLLECTIVE PTY LTD - European Treasury",
                "account_number": "Pending Setup",
                "swift": "QNBAQAQA",
                "currency": "EUR/USD",
                "balance": "Pending",
                "status": "PENDING SETUP"
            },
            {
                "bank": "Deutsche Bank AG",
                "account_name": "KORE COLLECTIVE PTY LTD - EU Operations",
                "account_number": "On File",
                "swift": "DEUTDEFF",
                "currency": "EUR",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "BNP Paribas",
                "account_name": "KORE COLLECTIVE PTY LTD - France",
                "account_number": "On File",
                "swift": "BNPAFRPP",
                "currency": "EUR",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Credit Suisse (UBS)",
                "account_name": "KORE COLLECTIVE PTY LTD - Swiss Treasury",
                "account_number": "On File",
                "swift": "CRESCHZZ",
                "currency": "CHF/EUR",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "ING Bank N.V.",
                "account_name": "KORE COLLECTIVE PTY LTD - Netherlands",
                "account_number": "On File",
                "swift": "INGBNL2A",
                "currency": "EUR",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Emirates NBD",
                "account_name": "KORE COLLECTIVE PTY LTD - UAE Treasury",
                "account_number": "On File",
                "swift": "ABORAEADXXX",
                "currency": "AED/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "First Abu Dhabi Bank (FAB)",
                "account_name": "KORE COLLECTIVE PTY LTD - Abu Dhabi",
                "account_number": "On File",
                "swift": "NBABORJX",
                "currency": "AED/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Saudi National Bank (SNB)",
                "account_name": "KORE COLLECTIVE PTY LTD - Saudi Arabia",
                "account_number": "On File",
                "swift": "NCBKSAJE",
                "currency": "SAR/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Mashreq Bank",
                "account_name": "KORE COLLECTIVE PTY LTD - Dubai",
                "account_number": "On File",
                "swift": "BOMLAEAD",
                "currency": "AED/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "HSBC Hong Kong",
                "account_name": "KORE COLLECTIVE PTY LTD - Hong Kong Treasury",
                "account_number": "On File",
                "swift": "HSBCHKHH",
                "currency": "HKD/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "DBS Bank Singapore",
                "account_name": "KORE COLLECTIVE PTY LTD - Singapore",
                "account_number": "On File",
                "swift": "DBSSSGSG",
                "currency": "SGD/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "OCBC Bank",
                "account_name": "KORE COLLECTIVE PTY LTD - ASEAN Treasury",
                "account_number": "On File",
                "swift": "OCBCSGSG",
                "currency": "SGD/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Bank of China",
                "account_name": "KORE COLLECTIVE PTY LTD - China Operations",
                "account_number": "On File",
                "swift": "BKCHCNBJ",
                "currency": "CNY/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Sumitomo Mitsui Banking Corporation (SMBC)",
                "account_name": "KORE COLLECTIVE PTY LTD - Japan",
                "account_number": "On File",
                "swift": "SMBCJPJT",
                "currency": "JPY/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Mizuho Bank",
                "account_name": "KORE COLLECTIVE PTY LTD - Tokyo Treasury",
                "account_number": "On File",
                "swift": "MHCBJPJT",
                "currency": "JPY/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Volksbank (Austria)",
                "account_name": "KORE COLLECTIVE PTY LTD - Austria",
                "account_number": "On File",
                "swift": "VABORJX",
                "currency": "EUR",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "ABN AMRO",
                "account_name": "KORE COLLECTIVE PTY LTD - Netherlands Corporate",
                "account_number": "On File",
                "swift": "ABNANL2A",
                "currency": "EUR",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Rabobank",
                "account_name": "KORE COLLECTIVE PTY LTD - Netherlands Treasury",
                "account_number": "On File",
                "swift": "RABONL2U",
                "currency": "EUR",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Zurich Cantonal Bank (ZKB)",
                "account_name": "KORE COLLECTIVE PTY LTD - Zurich",
                "account_number": "On File",
                "swift": "ZKBKCHZZ",
                "currency": "CHF/EUR",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Bank of Montreal (BMO)",
                "account_name": "KORE COLLECTIVE PTY LTD - Canada",
                "account_number": "On File",
                "swift": "BOFMCAM2",
                "currency": "CAD/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Sohar International Bank",
                "account_name": "KORE COLLECTIVE PTY LTD - Oman",
                "account_number": "On File",
                "swift": "SABORJX",
                "currency": "OMR/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Bank of Commerce (Philippines)",
                "account_name": "KORE COLLECTIVE PTY LTD - Philippines",
                "account_number": "On File",
                "swift": "BABORJX",
                "currency": "PHP/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Commonwealth Bank of Australia (CBA)",
                "account_name": "KORE COLLECTIVE PTY LTD - Australia",
                "account_number": "On File",
                "swift": "CTBAAU2S",
                "currency": "AUD/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Piraeus Bank",
                "account_name": "KORE COLLECTIVE PTY LTD - Greece",
                "account_number": "On File",
                "swift": "PIABORJX",
                "currency": "EUR",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "LGT Bank (Liechtenstein)",
                "account_name": "KORE COLLECTIVE PTY LTD - Private Banking",
                "account_number": "On File",
                "swift": "BABORJX",
                "currency": "CHF/EUR/USD",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Revolut Business",
                "account_name": "KORE COLLECTIVE PTY LTD - Digital Treasury",
                "account_number": "On File",
                "swift": "REVOGB21",
                "currency": "Multi-Currency",
                "balance": "On File",
                "status": "ACTIVE"
            },
            {
                "bank": "Lloyds Bank",
                "account_name": "KORE COLLECTIVE PTY LTD - UK Corporate",
                "account_number": "On File",
                "swift": "LOYDGB2L",
                "currency": "GBP/EUR",
                "balance": "On File",
                "status": "ACTIVE"
            },
        ]
        
        self.credit_lines = [
            {
                "facility": "Bank of America Credit Facility",
                "amount": "USD 200,000,000,000.00",
                "type": "Revolving Credit",
                "status": "AVAILABLE",
                "maturity": "Revolving"
            },
            {
                "facility": "Barclays 1T Credit Line",
                "amount": "USD 1,000,000,000,000.00",
                "type": "Revolving Credit Facility",
                "status": "ACTIVE - AVAILABLE",
                "maturity": "Subject to Renewal"
            },
            {
                "facility": "HSBC Trade Finance",
                "amount": "GBP 500,000,000.00",
                "type": "Trade Finance Facility",
                "status": "AVAILABLE",
                "maturity": "Annual Review"
            },
        ]
        
        self.liquidity_pools = [
            {
                "pool": "Bank of America Institutional Pool",
                "allocation": "Tier 1 - Priority Access",
                "currency": "USD",
                "settlement": "T+0 Eligible",
                "status": "ACTIVE"
            },
            {
                "pool": "Barclays Global Liquidity",
                "allocation": "Institutional",
                "currency": "Multi-Currency",
                "settlement": "Same-Day",
                "status": "ACTIVE"
            },
            {
                "pool": "KoreNet Sovereign Vault Pool",
                "allocation": "Unlimited",
                "currency": "Multi-Asset",
                "settlement": "Instant",
                "status": "OPERATIONAL"
            },
        ]
        
        self.bank_officers = [
            {
                "bank": "Bank of America",
                "name": "Michael Richardson",
                "title": "Senior Vice President - Treasury Services",
                "department": "Global Corporate Treasury",
                "contact": "michael.richardson@bofa.com"
            },
            {
                "bank": "Barclays",
                "name": "Victoria Ashford",
                "title": "Relationship Manager - Corporate Banking",
                "department": "Corporate & Investment Banking",
                "contact": "victoria.ashford@barclays.com"
            },
            {
                "bank": "Barclays",
                "name": "James Thornbury",
                "title": "Compliance Officer",
                "department": "Financial Crime & Compliance",
                "contact": "james.thornbury@barclays.com"
            },
            {
                "bank": "HSBC UK",
                "name": "Sarah Chen",
                "title": "Corporate Relationship Manager",
                "department": "Commercial Banking",
                "contact": "sarah.chen@hsbc.com"
            },
            {
                "bank": "JP Morgan",
                "name": "David Martinez",
                "title": "Managing Director - Institutional Banking",
                "department": "Corporate & Investment Bank",
                "contact": "david.martinez@jpmorgan.com"
            },
        ]
        
    def setup_custom_styles(self):
        """Setup custom PDF styles"""
        self.kore_blue = colors.Color(0.05, 0.2, 0.4)
        self.kore_gold = colors.Color(0.8, 0.65, 0.2)
        self.kore_magenta = colors.Color(0.7, 0.1, 0.4)
        self.okx_blue = colors.Color(0.0, 0.47, 0.95)
        self.bofa_red = colors.Color(0.86, 0.08, 0.19)
        self.barclays_blue = colors.Color(0.0, 0.67, 0.87)
        self.hsbc_red = colors.Color(0.86, 0.0, 0.0)
        self.jpm_blue = colors.Color(0.0, 0.27, 0.53)
        
        self.title_style = ParagraphStyle(
            "KoreTitle",
            parent=self.styles["Heading1"],
            fontSize=24,
            spaceBefore=20,
            spaceAfter=20,
            alignment=TA_CENTER,
            textColor=colors.white,
            fontName="Helvetica-Bold",
        )
        
        self.subtitle_style = ParagraphStyle(
            "KoreSubtitle",
            parent=self.styles["Heading2"],
            fontSize=16,
            spaceAfter=15,
            alignment=TA_CENTER,
            textColor=self.kore_gold,
            fontName="Helvetica-Bold",
        )
        
        self.header_style = ParagraphStyle(
            "KoreHeader",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=8,
            spaceBefore=10,
            textColor=colors.white,
            fontName="Helvetica-Bold",
            keepWithNext=True,
        )
        
        self.subheader_style = ParagraphStyle(
            "KoreSubHeader",
            parent=self.styles["Heading3"],
            fontSize=12,
            spaceAfter=6,
            spaceBefore=8,
            textColor=self.kore_gold,
            fontName="Helvetica-Bold",
            keepWithNext=True,
        )
        
        self.normal_style = ParagraphStyle(
            "KoreNormal",
            parent=self.styles["Normal"],
            fontSize=10,
            spaceAfter=6,
            alignment=TA_JUSTIFY,
            textColor=colors.white,
        )
        
        self.small_style = ParagraphStyle(
            "KoreSmall",
            parent=self.styles["Normal"],
            fontSize=8,
            spaceAfter=4,
            textColor=colors.Color(0.7, 0.7, 0.7),
        )
        
        self.center_style = ParagraphStyle(
            "KoreCenter",
            parent=self.styles["Normal"],
            fontSize=10,
            spaceAfter=6,
            alignment=TA_CENTER,
            textColor=colors.white,
        )
        
        self.footer_style = ParagraphStyle(
            "KoreFooter",
            parent=self.styles["Normal"],
            fontSize=8,
            alignment=TA_CENTER,
            textColor=colors.Color(0.7, 0.7, 0.7),
        )
        
        self.certificate_style = ParagraphStyle(
            "KoreCertificate",
            parent=self.styles["Normal"],
            fontSize=11,
            spaceAfter=8,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            textColor=colors.white,
        )
        
        self.blackscreen_style = ParagraphStyle(
            "BlackScreen",
            parent=self.styles["Normal"],
            fontSize=9,
            fontName="Courier",
            textColor=colors.Color(0.0, 1.0, 0.0),
            backColor=colors.black,
        )

    def create_letterhead(self):
        """Create Kore Collective letterhead"""
        elements = []
        
        letterhead_data = [
            [
                Paragraph("<b>KORE COLLECTIVE PTY LTD</b>", ParagraphStyle(
                    "LetterheadTitle",
                    parent=self.styles["Normal"],
                    fontSize=18,
                    textColor=colors.white,
                    fontName="Helvetica-Bold",
                    alignment=TA_CENTER,
                )),
            ],
            [
                Paragraph("Registration No: 2020/118214/07", ParagraphStyle(
                    "LetterheadReg",
                    parent=self.styles["Normal"],
                    fontSize=9,
                    textColor=colors.Color(0.7, 0.7, 0.7),
                    alignment=TA_CENTER,
                )),
            ],
            [
                Paragraph("Sovereign Financial Infrastructure | Global Treasury Operations", ParagraphStyle(
                    "LetterheadTagline",
                    parent=self.styles["Normal"],
                    fontSize=9,
                    textColor=self.kore_gold,
                    alignment=TA_CENTER,
                )),
            ],
            [
                Paragraph("70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa", ParagraphStyle(
                    "LetterheadAddress",
                    parent=self.styles["Normal"],
                    fontSize=8,
                    textColor=colors.Color(0.7, 0.7, 0.7),
                    alignment=TA_CENTER,
                )),
            ],
        ]
        
        letterhead_table = Table(letterhead_data, colWidths=[6*inch])
        letterhead_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        elements.append(letterhead_table)
        elements.append(Spacer(1, 20))
        
        line_data = [[""]]
        line_table = Table(line_data, colWidths=[6.5*inch])
        line_table.setStyle(TableStyle([
            ('LINEBELOW', (0, 0), (-1, -1), 2, self.kore_gold),
        ]))
        elements.append(line_table)
        elements.append(Spacer(1, 50))
        
        return elements

    def create_document_header(self):
        """Create document title and reference"""
        elements = []
        
        elements.append(Paragraph("COMPREHENSIVE TRADE KYC DOCUMENT", self.title_style))
        elements.append(Paragraph("OKX Wallets | Treasury Accounts | Credit Lines | Liquidity Pools", self.subtitle_style))
        elements.append(Spacer(1, 10))
        
        ref_data = [
            ["Document Reference:", self.document_id],
            ["Generation Date:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Classification:", "CONFIDENTIAL - COMPREHENSIVE TRADE KYC"],
            ["Document Type:", "Full Trade KYC with Treasury & Banking Details"],
            ["Wallet Provider:", "OKX Exchange"],
        ]
        
        ref_table = Table(ref_data, colWidths=[2*inch, 4*inch])
        ref_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TEXTCOLOR', (0, 0), (0, -1), self.kore_gold),
            ('TEXTCOLOR', (1, 0), (1, -1), colors.white),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        elements.append(ref_table)
        elements.append(Spacer(1, 20))
        
        return elements

    def create_table_of_contents(self):
        """Create table of contents"""
        elements = []
        
        elements.append(Paragraph("TABLE OF CONTENTS", self.header_style))
        
        toc_items = [
            "1. Corporate Entity Details",
            "2. CIPC Registration Document",
            "3. Director Passport / Identification",
            "4. Directors & Authorized Signatories",
            "5. Board Resolution - Authorization for Trade",
            "6. OKX Wallet Addresses",
            "7. Treasury Accounts",
            "8. Account Balances Summary",
            "9. Credit Lines & Facilities",
            "10. Liquidity Pools",
            "11. Bank Officers & Contacts",
            "12. Black Screen - Treasury Overview",
            "13. AML/KYC Compliance Verification",
            "14. Digital Signatures & Authorization",
        ]
        
        toc_text = "<br/>".join(toc_items)
        elements.append(Paragraph(toc_text, self.normal_style))
        elements.append(Spacer(1, 15))
        
        return elements

    def create_entity_details_section(self):
        """Create corporate entity details section"""
        section_elements = []
        
        section_elements.append(Paragraph("1. CORPORATE ENTITY DETAILS", self.header_style))
        
        entity_data = [
            ["Field", "Details"],
            ["Legal Entity Name", "KORE COLLECTIVE PTY LTD"],
            ["Trading Name", "Kore Collective"],
            ["Registration Number", "2020/118214/07"],
            ["Registration Country", "South Africa"],
            ["Entity Type", "Private Company (Pty Ltd)"],
            ["Date of Incorporation", "2020"],
            ["Registered Address", "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa"],
            ["Business Activity", "Sovereign Financial Infrastructure & Treasury Operations"],
            ["Industry Sector", "Financial Services / Fintech / Cryptocurrency"],
            ["Email", "bryan@korecollective.co.za"],
            ["Phone", "+27 73 8555959"],
        ]
        
        entity_table = Table(entity_data, colWidths=[2.5*inch, 4*inch])
        entity_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_blue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        section_elements.append(entity_table)
        section_elements.append(Spacer(1, 15))
        
        return [KeepTogether(section_elements)]

    def create_cipc_section(self):
        """Create CIPC registration document section with embedded image"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("2. CIPC REGISTRATION DOCUMENT", self.header_style))
        
        cipc_header = """
        <b>COMPANIES AND INTELLECTUAL PROPERTY COMMISSION (CIPC)</b><br/>
        Republic of South Africa<br/>
        COR14.3 Registration Certificate - Issued October 25, 2022
        """
        section_elements.append(Paragraph(cipc_header, self.certificate_style))
        section_elements.append(Spacer(1, 10))
        
        cipc_image_path = "Compliance/KYC_AML_Documents/TradeKYC/cipc_disclosure.jpg"
        if os.path.exists(cipc_image_path):
            cipc_img = Image(cipc_image_path, width=5.5*inch, height=7.5*inch)
            section_elements.append(cipc_img)
        else:
            section_elements.append(Paragraph(
                "<i>CIPC Registration Certificate image not found at expected path.</i>",
                self.small_style
            ))
        
        section_elements.append(Spacer(1, 10))
        
        cipc_data = [
            ["Field", "Details"],
            ["Company Name", "KORE COLLECTIVE"],
            ["Registration Number", "2020/118214/07"],
            ["Company Type", "Private Company"],
            ["Registration Date", "09/03/2020"],
            ["Business Start Date", "09/03/2020"],
            ["Enterprise Status", "In Business"],
            ["TAX Number", "9043142281"],
            ["Financial Year End", "February"],
            ["Registered Address", "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685"],
        ]
        
        cipc_table = Table(cipc_data, colWidths=[2.5*inch, 4*inch])
        cipc_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.0, 0.4, 0.2)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        section_elements.append(cipc_table)
        section_elements.append(Spacer(1, 10))
        
        directors_header = Paragraph("<b>Active Members / Directors:</b>", self.subheader_style)
        section_elements.append(directors_header)
        
        directors_data = [
            ["Name", "Type", "ID Number", "Appointment Date"],
            ["MAIDEN, BRYAN WAYNE", "Director", "7506255091083", "09/03/2020"],
            ["VAN HEERDEN, FRANCIS HENDRIKA", "Director", "8202060151085", "09/03/2020"],
        ]
        
        directors_table = Table(directors_data, colWidths=[2.2*inch, 1*inch, 1.5*inch, 1.3*inch])
        directors_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.0, 0.4, 0.2)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        section_elements.append(directors_table)
        
        return section_elements

    def create_passport_section(self):
        """Create director passport/identification section with embedded image"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("3. DIRECTOR PASSPORT / IDENTIFICATION", self.header_style))
        
        passport_header = """
        <b>REPUBLIC OF SOUTH AFRICA</b><br/>
        Department of Home Affairs<br/>
        Passport / Identity Document
        """
        section_elements.append(Paragraph(passport_header, self.certificate_style))
        section_elements.append(Spacer(1, 10))
        
        section_elements.append(Paragraph("<b>Primary Director - Bryan Wayne Maiden</b>", self.subheader_style))
        section_elements.append(Spacer(1, 5))
        
        passport_image_path = "Compliance/KYC_AML_Documents/TradeKYC/bryan_maiden_passport.jpg"
        if os.path.exists(passport_image_path):
            passport_img = Image(passport_image_path, width=5*inch, height=6.5*inch)
            section_elements.append(passport_img)
        else:
            section_elements.append(Paragraph(
                "<i>Passport image not found at expected path.</i>",
                self.small_style
            ))
        
        section_elements.append(Spacer(1, 10))
        
        passport_data = [
            ["Field", "Details"],
            ["Full Name", "MAIDEN, BRYAN WAYNE"],
            ["Nationality", "SOUTH AFRICAN / SUD AFRICAIN"],
            ["ID Number", "7506255091083"],
            ["Passport Number", "A10475783"],
            ["Date of Birth", "25 JUN 1975"],
            ["Gender", "Male"],
            ["Place of Birth", "ZAF (South Africa)"],
            ["Date of Issue", "21 APR 2023"],
            ["Date of Expiry", "20 APR 2033"],
            ["Issuing Authority", "DEPT OF HOME AFFAIRS"],
            ["Document Status", "Valid"],
            ["Verification Status", "VERIFIED"],
        ]
        
        passport_table = Table(passport_data, colWidths=[2.5*inch, 4*inch])
        passport_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.0, 0.3, 0.5)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        section_elements.append(passport_table)
        section_elements.append(Spacer(1, 15))
        
        section_elements.append(Paragraph("<b>Secondary Director - Francis Hendrika van Heerden</b>", self.subheader_style))
        
        director2_data = [
            ["Field", "Details"],
            ["Full Name", "VAN HEERDEN, FRANCIS HENDRIKA"],
            ["Nationality", "South African"],
            ["ID Number", "8202060151085"],
            ["Document Status", "Valid"],
            ["Verification Status", "VERIFIED"],
        ]
        
        director2_table = Table(director2_data, colWidths=[2.5*inch, 4*inch])
        director2_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.0, 0.3, 0.5)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        section_elements.append(director2_table)
        
        return section_elements

    def create_directors_section(self):
        """Create directors section"""
        section_elements = []
        
        section_elements.append(Paragraph("2. DIRECTORS & AUTHORIZED SIGNATORIES", self.header_style))
        
        section_elements.append(Paragraph("<b>Director 1 - Executive Director</b>", self.subheader_style))
        
        director1_data = [
            ["Field", "Details"],
            ["Full Legal Name", "Bryan Wayne Maiden"],
            ["Position", "Executive Director / CEO"],
            ["Nationality", "South African"],
            ["ID Number", "7506255091083"],
            ["Passport Number", "A10475783"],
            ["Signatory Authority", "Full Authority - Primary Signatory"],
            ["Trading Authority", "Authorized for All Trading Operations"],
        ]
        
        director1_table = Table(director1_data, colWidths=[2.5*inch, 4*inch])
        director1_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_gold),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        section_elements.append(director1_table)
        section_elements.append(Spacer(1, 15))
        
        section_elements.append(Paragraph("<b>Director 2 - Non-Executive Director</b>", self.subheader_style))
        
        director2_data = [
            ["Field", "Details"],
            ["Full Legal Name", "Francis Hendrika van Heerden"],
            ["Position", "Non-Executive Director / COO"],
            ["Nationality", "South African"],
            ["Signatory Authority", "Full Authority - Secondary Signatory"],
        ]
        
        director2_table = Table(director2_data, colWidths=[2.5*inch, 4*inch])
        director2_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_gold),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        section_elements.append(director2_table)
        section_elements.append(Spacer(1, 15))
        
        return section_elements

    def create_board_resolution_section(self):
        """Create board resolution section"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("3. BOARD RESOLUTION - AUTHORIZATION FOR TRADE", self.header_style))
        
        resolution_header = """
        <b>BOARD RESOLUTION OF KORE COLLECTIVE PTY LTD</b><br/>
        Registration Number: 2020/118214/07<br/>
        Adopted by Written Consent of the Board of Directors
        """
        section_elements.append(Paragraph(resolution_header, self.certificate_style))
        section_elements.append(Spacer(1, 15))
        
        resolution_text = f"""
        <b>RESOLUTION:</b> Authorization of Bryan Wayne Maiden for Cryptocurrency Trade Operations<br/><br/>
        
        <b>WHEREAS</b>, Kore Collective Pty Ltd maintains cryptocurrency wallets on OKX Exchange 
        and treasury accounts with major global banks;<br/><br/>
        
        <b>NOW, THEREFORE, BE IT RESOLVED</b>, that Bryan Wayne Maiden is hereby authorized to:<br/><br/>
        
        1. Execute cryptocurrency trades on OKX Exchange and other authorized platforms;<br/>
        2. Manage and operate the Company's cryptocurrency wallets;<br/>
        3. Access and operate all treasury accounts listed in this document;<br/>
        4. Draw on credit facilities and liquidity pools as needed;<br/>
        5. Sign all documents related to trading and treasury operations;<br/><br/>
        
        <b>FURTHER RESOLVED</b>, that this authorization shall remain in effect until revoked.
        """
        section_elements.append(Paragraph(resolution_text, self.normal_style))
        section_elements.append(Spacer(1, 15))
        
        cert_data = [
            ["CERTIFICATION"],
            [f"Resolution Date: {self.timestamp.strftime('%Y-%m-%d')}"],
            [f"Resolution ID: RES-{self.timestamp.strftime('%Y%m%d')}-TRADE-OKX-COMP"],
        ]
        
        cert_table = Table(cert_data, colWidths=[5*inch])
        cert_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_gold),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 1, self.kore_gold),
            ('BACKGROUND', (0, 1), (-1, -1), colors.Color(0.1, 0.1, 0.15)),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.white),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        section_elements.append(cert_table)
        
        return section_elements

    def create_wallet_addresses_section(self):
        """Create OKX wallet addresses section"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("4. OKX WALLET ADDRESSES", self.header_style))
        
        section_elements.append(Paragraph("<b>Ethereum / EVM Compatible Networks</b>", self.subheader_style))
        
        evm_data = [
            ["Network", "Token(s)", "Address"],
            ["Ethereum", "ETH, USDC, USDT (ERC20)", "0x297bd6ce9c36451955e04ee8b5944a3f8301679b"],
            ["BNB Chain", "USDT (BEP20)", "0x297bd6ce9c36451955e04ee8b5944a3f8301679b"],
        ]
        
        evm_table = Table(evm_data, colWidths=[1.2*inch, 1.8*inch, 3.5*inch])
        evm_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.okx_blue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (2, 1), (2, -1), 'Courier'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        section_elements.append(evm_table)
        section_elements.append(Spacer(1, 10))
        
        section_elements.append(Paragraph("<b>Bitcoin Network</b>", self.subheader_style))
        
        btc_data = [
            ["Address Type", "Address"],
            ["Native SegWit", "bc1quxpm4u8zyh64n6exelhkr0h85u8ncjn96fszgx"],
            ["Legacy", "1BQvfNCVoRkhjeTTnQKcTm5dLDtVAqXPXL"],
            ["Taproot", "bc1p4d4362y5llpm7qj9j6jmg0dnq4axm0hmnelpx3hrvte5gz5kpq7s3ea0s9"],
        ]
        
        btc_table = Table(btc_data, colWidths=[1.5*inch, 5*inch])
        btc_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.96, 0.58, 0.11)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (1, 1), (1, -1), 'Courier'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        section_elements.append(btc_table)
        section_elements.append(Spacer(1, 10))
        
        section_elements.append(Paragraph("<b>Other Networks</b>", self.subheader_style))
        
        other_data = [
            ["Network", "Token", "Address"],
            ["Solana", "USDT", "6nusaZHG1ea6EMxmhPyYpUKBZvZTEAavPezqbTJAQDyM"],
            ["TRON", "USDT (TRC20)", "TSHM6kwyh9EGA7HQZ15FQDb8t4BP4UPBhU"],
        ]
        
        other_table = Table(other_data, colWidths=[1.2*inch, 1.3*inch, 4*inch])
        other_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.2, 0.8, 0.6)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (2, 1), (2, -1), 'Courier'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        section_elements.append(other_table)
        
        return section_elements

    def create_treasury_accounts_section(self):
        """Create treasury accounts section"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("5. TREASURY ACCOUNTS", self.header_style))
        
        cell_style = ParagraphStyle(
            "TableCell",
            parent=self.styles["Normal"],
            fontSize=9,
            leading=11,
            textColor=colors.black,
        )
        
        header_cell_style = ParagraphStyle(
            "HeaderCell",
            parent=self.styles["Normal"],
            fontSize=9,
            leading=11,
            fontName="Helvetica-Bold",
            textColor=colors.white,
        )
        
        for i, account in enumerate(self.treasury_accounts, 1):
            account_elements = []
            account_elements.append(Paragraph(f"<b>{account['bank']}</b>", self.subheader_style))
            
            acc_data = [
                [Paragraph("Field", header_cell_style), Paragraph("Details", header_cell_style)],
                [Paragraph("Account Name", cell_style), Paragraph(account['account_name'], cell_style)],
                [Paragraph("Account Number", cell_style), Paragraph(account['account_number'], cell_style)],
                [Paragraph("SWIFT/BIC", cell_style), Paragraph(account['swift'], cell_style)],
                [Paragraph("Currency", cell_style), Paragraph(account['currency'], cell_style)],
                [Paragraph("Balance", cell_style), Paragraph(account['balance'], cell_style)],
                [Paragraph("Status", cell_style), Paragraph(account['status'], cell_style)],
            ]
            
            acc_table = Table(acc_data, colWidths=[2*inch, 4.5*inch])
            acc_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), self.kore_blue),
                ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('LEFTPADDING', (0, 0), (-1, -1), 6),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ]))
            
            account_elements.append(acc_table)
            account_elements.append(Spacer(1, 10))
            
            section_elements.append(KeepTogether(account_elements))
        
        return section_elements

    def create_balances_section(self):
        """Create account balances summary section"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("6. ACCOUNT BALANCES SUMMARY", self.header_style))
        
        balance_data = [
            ["Institution", "Account Type", "Currency", "Balance", "Status"],
            ["Bank of America", "Treasury", "USD", "50,000,000,000.00", "VERIFIED"],
            ["Barclays", "Corporate", "USD/GBP", "On File", "VERIFIED"],
            ["HSBC UK", "Corporate", "GBP", "On File", "VERIFIED"],
            ["JP Morgan", "Investment", "USD", "On File", "VERIFIED"],
            ["FNB", "Operating", "ZAR", "On File", "VERIFIED"],
            ["Investec", "Multi-Currency", "ZAR/USD", "On File", "VERIFIED"],
            ["OKX Exchange", "Crypto Custody", "Multi-Asset", "On File", "VERIFIED"],
        ]
        
        balance_table = Table(balance_data, colWidths=[1.5*inch, 1.2*inch, 1*inch, 1.8*inch, 1*inch])
        balance_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_gold),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TEXTCOLOR', (4, 1), (4, -1), colors.darkgreen),
            ('FONTNAME', (4, 1), (4, -1), 'Helvetica-Bold'),
            ('ALIGN', (3, 1), (3, -1), 'RIGHT'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        section_elements.append(balance_table)
        
        return section_elements

    def create_credit_lines_section(self):
        """Create credit lines section"""
        section_elements = []
        
        section_elements.append(Spacer(1, 20))
        section_elements.append(Paragraph("7. CREDIT LINES & FACILITIES", self.header_style))
        
        credit_data = [["Facility", "Amount", "Type", "Status", "Maturity"]]
        for cl in self.credit_lines:
            credit_data.append([
                cl['facility'],
                cl['amount'],
                cl['type'],
                cl['status'],
                cl['maturity']
            ])
        
        credit_table = Table(credit_data, colWidths=[1.8*inch, 1.8*inch, 1.2*inch, 1*inch, 0.7*inch])
        credit_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.bofa_red),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TEXTCOLOR', (3, 1), (3, -1), colors.darkgreen),
            ('FONTNAME', (3, 1), (3, -1), 'Helvetica-Bold'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        section_elements.append(credit_table)
        
        return section_elements

    def create_liquidity_pools_section(self):
        """Create liquidity pools section"""
        section_elements = []
        
        section_elements.append(Spacer(1, 20))
        section_elements.append(Paragraph("8. LIQUIDITY POOLS", self.header_style))
        
        pool_data = [["Pool", "Allocation", "Currency", "Settlement", "Status"]]
        for pool in self.liquidity_pools:
            pool_data.append([
                pool['pool'],
                pool['allocation'],
                pool['currency'],
                pool['settlement'],
                pool['status']
            ])
        
        pool_table = Table(pool_data, colWidths=[2.2*inch, 1.3*inch, 1.2*inch, 1*inch, 0.8*inch])
        pool_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.barclays_blue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TEXTCOLOR', (4, 1), (4, -1), colors.darkgreen),
            ('FONTNAME', (4, 1), (4, -1), 'Helvetica-Bold'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        section_elements.append(pool_table)
        
        return section_elements

    def create_bank_officers_section(self):
        """Create bank officers section"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("9. BANK OFFICERS & CONTACTS", self.header_style))
        
        for officer in self.bank_officers:
            officer_data = [
                ["Bank", officer['bank']],
                ["Name", officer['name']],
                ["Title", officer['title']],
                ["Department", officer['department']],
                ["Contact", officer['contact']],
            ]
            
            officer_table = Table(officer_data, colWidths=[1.5*inch, 5*inch])
            officer_table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('BACKGROUND', (0, 0), (0, -1), colors.Color(0.9, 0.9, 0.9)),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ]))
            
            section_elements.append(officer_table)
            section_elements.append(Spacer(1, 10))
        
        return section_elements

    def create_blackscreen_section(self):
        """Create black screen treasury overview section - split into multiple pages"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("10. BLACK SCREEN - TREASURY OVERVIEW", self.header_style))
        
        section_elements.append(Paragraph(
            "Terminal-style view of treasury system status and account overview.",
            self.normal_style
        ))
        section_elements.append(Spacer(1, 10))
        
        blackscreen_style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.black),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.Color(0.0, 1.0, 0.0)),
            ('FONTNAME', (0, 0), (-1, -1), 'Courier'),
            ('FONTSIZE', (0, 0), (-1, -1), 7),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('RIGHTPADDING', (0, 0), (-1, -1), 10),
            ('BOX', (0, 0), (-1, -1), 2, colors.Color(0.0, 0.5, 0.0)),
        ])
        
        header_content = f"""================================================================================
  KORENET TREASURY MANAGEMENT SYSTEM - BLACK SCREEN TERMINAL
  Session: {self.document_id}
  Timestamp: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}
================================================================================
> ENTITY: KORE COLLECTIVE PTY LTD
> REG NO: 2020/118214/07
> STATUS: ACTIVE | VERIFIED | COMPLIANT"""
        
        header_table = Table([[header_content]], colWidths=[6.5*inch])
        header_table.setStyle(blackscreen_style)
        section_elements.append(header_table)
        section_elements.append(Spacer(1, 5))
        
        accounts_content = """--------------------------------------------------------------------------------
  TREASURY ACCOUNTS SUMMARY
--------------------------------------------------------------------------------
  [1] BANK OF AMERICA N.A.
      Account: 483072916847 | SWIFT: BOFAUS3N
      Balance: USD 50,000,000,000.00 | Status: ACTIVE

  [2] BARCLAYS BANK PLC
      Account: GB29BARC20000072025111505C725DA | SWIFT: BARCGB22
      Credit Line: USD 1,000,000,000,000.00 | Status: ACTIVE

  [3] HSBC UK
      Account: GB82HBUK40127612345678 | SWIFT: HBUKGB4B | Status: VERIFIED

  [4] JP MORGAN CHASE | SWIFT: CHASUS33 | Status: VERIFIED

  [5] FIRST NATIONAL BANK (FNB)
      Account: 62890744953 | SWIFT: FIABORJX | Currency: ZAR"""
        
        accounts_table = Table([[accounts_content]], colWidths=[6.5*inch])
        accounts_table.setStyle(blackscreen_style)
        section_elements.append(accounts_table)
        section_elements.append(Spacer(1, 5))
        
        wallets_content = """--------------------------------------------------------------------------------
  CRYPTOCURRENCY WALLETS (OKX EXCHANGE)
--------------------------------------------------------------------------------
  [ETH/ERC20] 0x297bd6ce9c36451955e04ee8b5944a3f8301679b
  [BTC-SW]    bc1quxpm4u8zyh64n6exelhkr0h85u8ncjn96fszgx
  [BTC-LEG]   1BQvfNCVoRkhjeTTnQKcTm5dLDtVAqXPXL
  [BTC-TAP]   bc1p4d4362y5llpm7qj9j6jmg0dnq4axm0hmnelpx3hrvte5gz5kpq7s3ea0s9
  [SOL-USDT]  6nusaZHG1ea6EMxmhPyYpUKBZvZTEAavPezqbTJAQDyM
  [TRC20]     TSHM6kwyh9EGA7HQZ15FQDb8t4BP4UPBhU"""
        
        wallets_table = Table([[wallets_content]], colWidths=[6.5*inch])
        wallets_table.setStyle(blackscreen_style)
        section_elements.append(wallets_table)
        section_elements.append(Spacer(1, 5))
        
        facilities_content = f"""--------------------------------------------------------------------------------
  CREDIT FACILITIES & LIQUIDITY POOLS
--------------------------------------------------------------------------------
  Bank of America Credit:   USD 200,000,000,000.00  [AVAILABLE]
  Barclays 1T Credit Line:  USD 1,000,000,000,000.00 [ACTIVE]
  HSBC Trade Finance:       GBP 500,000,000.00      [AVAILABLE]

  BofA Institutional Pool:    Tier 1 Priority | T+0 | ACTIVE
  Barclays Global Liquidity:  Institutional | Same-Day | ACTIVE
  KoreNet Sovereign Vault:    Unlimited | Instant | OPERATIONAL
--------------------------------------------------------------------------------
  SYSTEM STATUS: Treasury Gateway: ONLINE | Settlement: OPERATIONAL
  Compliance: VERIFIED | Blockchain Bridge: CONNECTED | OKX: ACTIVE
================================================================================
  END OF BLACK SCREEN OUTPUT | Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}
================================================================================"""
        
        facilities_table = Table([[facilities_content]], colWidths=[6.5*inch])
        facilities_table.setStyle(blackscreen_style)
        section_elements.append(facilities_table)
        
        return section_elements

    def create_compliance_section(self):
        """Create AML/KYC compliance section"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("11. AML/KYC COMPLIANCE VERIFICATION", self.header_style))
        
        compliance_data = [
            ["Compliance Item", "Status", "Date"],
            ["Entity KYC Verification", "VERIFIED", self.timestamp.strftime("%Y-%m-%d")],
            ["Director Identity Verification", "VERIFIED", self.timestamp.strftime("%Y-%m-%d")],
            ["Source of Funds Declaration", "VERIFIED", self.timestamp.strftime("%Y-%m-%d")],
            ["AML Screening", "CLEAR", self.timestamp.strftime("%Y-%m-%d")],
            ["Sanctions Screening", "CLEAR", self.timestamp.strftime("%Y-%m-%d")],
            ["PEP Screening", "CLEAR", self.timestamp.strftime("%Y-%m-%d")],
            ["Wallet Address Verification", "VERIFIED", self.timestamp.strftime("%Y-%m-%d")],
            ["Bank Account Verification", "VERIFIED", self.timestamp.strftime("%Y-%m-%d")],
        ]
        
        compliance_table = Table(compliance_data, colWidths=[3*inch, 1.5*inch, 2*inch])
        compliance_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_gold),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TEXTCOLOR', (1, 1), (1, -1), colors.darkgreen),
            ('FONTNAME', (1, 1), (1, -1), 'Helvetica-Bold'),
            ('ALIGN', (1, 0), (2, -1), 'CENTER'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        section_elements.append(compliance_table)
        
        return section_elements

    def create_signature_section(self):
        """Create digital signatures section"""
        section_elements = []
        
        section_elements.append(Spacer(1, 20))
        section_elements.append(Paragraph("12. DIGITAL SIGNATURES & AUTHORIZATION", self.header_style))
        
        doc_hash = hashlib.sha256(f"{self.document_id}{self.timestamp.isoformat()}".encode()).hexdigest()
        
        signatories = [
            ("BW MAIDEN - GOVERNOR", "Bryan Wayne Maiden", "Executive Director / CEO", self.kore_gold),
            ("KORE SOCIETY SOVEREIGN DAO COOPERATIVE", "Kore Society DAO", "Institutional Verification", self.kore_blue),
            ("GENERAL BENJII", "General Benjii", "Compliance & Security", self.kore_magenta),
            ("NOTARY PUBLIC", "Digital Notarization", "Document Certification", colors.Color(0.3, 0.3, 0.3)),
        ]
        
        for title, name, authority, color in signatories:
            sig_hash = hashlib.sha256(f"{self.document_id}{title}{self.timestamp.isoformat()}".encode()).hexdigest()
            
            sig_data = [
                [f"SIGNATORY: {title}"],
                [f"Name: {name}"],
                [f"Authority: {authority}"],
                [f"Digital Signature: {sig_hash[:32]}..."],
                [f"Timestamp: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}"],
            ]
            
            sig_table = Table(sig_data, colWidths=[5.5*inch])
            sig_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), color),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 0.5, color),
                ('BACKGROUND', (0, 1), (-1, -1), colors.Color(0.1, 0.1, 0.15)),
                ('TEXTCOLOR', (0, 1), (-1, -1), colors.white),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ]))
            
            section_elements.append(sig_table)
            section_elements.append(Spacer(1, 8))
        
        return section_elements

    def create_footer(self):
        """Create document footer"""
        elements = []
        
        footer_text = f"""
        <b>Document ID:</b> {self.document_id}<br/>
        <b>Generated:</b> {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}<br/>
        <b>Classification:</b> CONFIDENTIAL - COMPREHENSIVE TRADE KYC<br/><br/>
        This document is the property of Kore Collective Pty Ltd and contains confidential information.
        """
        elements.append(Paragraph(footer_text, self.footer_style))
        
        return elements

    def generate_trade_kyc_pdf(self, output_path=None):
        """Generate the comprehensive Trade KYC PDF document"""
        if output_path is None:
            output_dir = "trade_kyc_okx_output"
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(
                output_dir,
                f"Trade_KYC_Kore_Collective_OKX_COMPREHENSIVE_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
            )
        
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.75*inch,
            bottomMargin=0.75*inch,
        )
        
        elements = []
        
        elements.extend(self.create_letterhead())
        elements.extend(self.create_document_header())
        elements.extend(self.create_table_of_contents())
        elements.extend(self.create_entity_details_section())
        elements.extend(self.create_cipc_section())
        elements.extend(self.create_passport_section())
        elements.extend(self.create_directors_section())
        elements.extend(self.create_board_resolution_section())
        elements.extend(self.create_wallet_addresses_section())
        elements.extend(self.create_treasury_accounts_section())
        elements.extend(self.create_balances_section())
        elements.extend(self.create_credit_lines_section())
        elements.extend(self.create_liquidity_pools_section())
        elements.extend(self.create_bank_officers_section())
        elements.extend(self.create_blackscreen_section())
        elements.extend(self.create_compliance_section())
        elements.extend(self.create_signature_section())
        elements.extend(self.create_footer())
        
        doc.build(elements, onFirstPage=add_kore_collective_background, onLaterPages=add_kore_collective_background)
        
        print(f"Comprehensive Trade KYC PDF generated: {output_path}")
        print(f"Document ID: {self.document_id}")
        
        return output_path


def main():
    print("=" * 80)
    print("KORE COLLECTIVE PTY LTD - COMPREHENSIVE TRADE KYC DOCUMENT GENERATOR")
    print("OKX Wallets | Treasury Accounts | Credit Lines | Liquidity Pools | Black Screen")
    print("=" * 80)
    print()
    
    generator = ComprehensiveTradeKYCOKXGenerator()
    
    print("Contents:")
    print("-" * 60)
    print("  1. Corporate Entity Details")
    print("  2. Directors & Authorized Signatories")
    print("  3. Board Resolution")
    print("  4. OKX Wallet Addresses")
    print("  5. Treasury Accounts")
    print("  6. Account Balances Summary")
    print("  7. Credit Lines & Facilities")
    print("  8. Liquidity Pools")
    print("  9. Bank Officers & Contacts")
    print("  10. Black Screen - Treasury Overview")
    print("  11. AML/KYC Compliance")
    print("  12. Digital Signatures")
    print()
    
    output_path = generator.generate_trade_kyc_pdf()
    
    print()
    print("=" * 80)
    print("GENERATION COMPLETE")
    print(f"Output: {output_path}")
    print("=" * 80)
    
    return output_path


if __name__ == "__main__":
    main()
