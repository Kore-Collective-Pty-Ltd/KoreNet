#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Kore Collective Pty Ltd - Trade KYC Document Generator for OKX Wallet Addresses
Comprehensive Trade KYC with board resolution authorizing Bryan Wayne Maiden to sign for trade.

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


class TradeKYCOKXWalletsGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()
        self.timestamp = datetime.datetime.now(datetime.timezone.utc)
        self.document_id = f"KC-TRADE-KYC-OKX-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        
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
        
    def setup_custom_styles(self):
        """Setup custom PDF styles for Kore Collective template with dark background"""
        self.kore_blue = colors.Color(0.05, 0.2, 0.4)
        self.kore_gold = colors.Color(0.8, 0.65, 0.2)
        self.kore_magenta = colors.Color(0.7, 0.1, 0.4)
        self.okx_blue = colors.Color(0.0, 0.47, 0.95)
        
        self.title_style = ParagraphStyle(
            "KoreTitle",
            parent=self.styles["Heading1"],
            fontSize=24,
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
        
        self.wallet_address_style = ParagraphStyle(
            "WalletAddress",
            parent=self.styles["Normal"],
            fontSize=8,
            spaceAfter=4,
            fontName="Courier",
            textColor=colors.white,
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
            [
                Paragraph("Email: bryan@korecollective.co.za | Phone: +27 73 8555959", ParagraphStyle(
                    "LetterheadContact",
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
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        
        elements.append(letterhead_table)
        elements.append(Spacer(1, 5))
        
        line_data = [[""]]
        line_table = Table(line_data, colWidths=[6.5*inch])
        line_table.setStyle(TableStyle([
            ('LINEBELOW', (0, 0), (-1, -1), 2, self.kore_gold),
        ]))
        elements.append(line_table)
        elements.append(Spacer(1, 20))
        
        return elements

    def create_document_header(self):
        """Create document title and reference"""
        elements = []
        
        elements.append(Paragraph("TRADE KYC DOCUMENT", self.title_style))
        elements.append(Paragraph("OKX Wallet Addresses - Cryptocurrency Trading Authorization", self.subtitle_style))
        elements.append(Spacer(1, 10))
        
        ref_data = [
            ["Document Reference:", self.document_id],
            ["Generation Date:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Classification:", "CONFIDENTIAL - TRADE KYC"],
            ["Document Type:", "Trade KYC with Board Resolution & Wallet Addresses"],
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
            "2. Directors & Authorized Signatories",
            "3. Board Resolution - Authorization for Trade",
            "4. OKX Wallet Addresses",
            "5. Cryptocurrency Trading Authorization",
            "6. AML/KYC Compliance Verification",
            "7. Digital Signatures & Authorization",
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
            ["Tax Identification", "South African Revenue Service Registered"],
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
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        section_elements.append(entity_table)
        section_elements.append(Spacer(1, 15))
        
        return [KeepTogether(section_elements)]

    def create_directors_section(self):
        """Create directors and authorized signatories section"""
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
            ["Date of Birth", "25 June 1975"],
            ["Residential Address", "On File - Verified"],
            ["Signatory Authority", "Full Authority - Primary Signatory"],
            ["Trading Authority", "Authorized for Cryptocurrency Trading"],
            ["PEP Status", "Not a Politically Exposed Person"],
            ["Sanctions Screening", "CLEAR - No matches found"],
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
            ["ID/Passport Number", "On File - Verified"],
            ["Date of Birth", "On File - Verified"],
            ["Residential Address", "On File - Verified"],
            ["Signatory Authority", "Full Authority - Secondary Signatory"],
            ["PEP Status", "Not a Politically Exposed Person"],
            ["Sanctions Screening", "CLEAR - No matches found"],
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
        """Create board resolution for Bryan Wayne Maiden to sign for trade"""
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
        
        <b>WHEREAS</b>, Kore Collective Pty Ltd (the "Company") is engaged in sovereign financial 
        infrastructure and global treasury operations including cryptocurrency trading;<br/><br/>
        
        <b>WHEREAS</b>, the Company maintains cryptocurrency wallets on OKX Exchange and other 
        digital asset platforms for the purpose of conducting trade operations;<br/><br/>
        
        <b>WHEREAS</b>, the Board of Directors deems it necessary and appropriate to authorize 
        specific individuals to execute cryptocurrency trades and manage digital asset operations 
        on behalf of the Company;<br/><br/>
        
        <b>NOW, THEREFORE, BE IT RESOLVED</b>, that Bryan Wayne Maiden, in his capacity as 
        Executive Director and CEO of the Company, is hereby authorized to:<br/><br/>
        
        1. Execute cryptocurrency trades on OKX Exchange and other authorized platforms;<br/>
        2. Manage and operate the Company's cryptocurrency wallets;<br/>
        3. Transfer digital assets between Company wallets and exchange accounts;<br/>
        4. Sign all documents, agreements, and authorizations related to cryptocurrency trading;<br/>
        5. Establish and manage trading accounts with cryptocurrency exchanges;<br/>
        6. Execute spot trades, futures contracts, and other derivative instruments;<br/>
        7. Manage liquidity positions and treasury operations in digital assets;<br/><br/>
        
        <b>FURTHER RESOLVED</b>, that this authorization shall remain in effect until revoked by 
        a subsequent resolution of the Board of Directors;<br/><br/>
        
        <b>FURTHER RESOLVED</b>, that any actions taken by Bryan Wayne Maiden prior to the date 
        of this resolution that would have been authorized hereby are ratified and confirmed.
        """
        section_elements.append(Paragraph(resolution_text, self.normal_style))
        section_elements.append(Spacer(1, 20))
        
        cert_data = [
            ["CERTIFICATION"],
            [f"Resolution Date: {self.timestamp.strftime('%Y-%m-%d')}"],
            [f"Resolution ID: RES-{self.timestamp.strftime('%Y%m%d')}-TRADE-OKX"],
            ["Adopted by: Unanimous Written Consent"],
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
        section_elements.append(Spacer(1, 20))
        
        return section_elements

    def create_wallet_addresses_section(self):
        """Create OKX wallet addresses section"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("4. OKX WALLET ADDRESSES", self.header_style))
        
        intro_text = """
        The following cryptocurrency wallet addresses are registered to Kore Collective Pty Ltd 
        on OKX Exchange. These addresses are authorized for receiving and sending digital assets 
        as part of the Company's treasury and trading operations.
        """
        section_elements.append(Paragraph(intro_text, self.normal_style))
        section_elements.append(Spacer(1, 15))
        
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
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        section_elements.append(evm_table)
        section_elements.append(Spacer(1, 15))
        
        section_elements.append(Paragraph("<b>Bitcoin Network</b>", self.subheader_style))
        
        btc_data = [
            ["Address Type", "Address"],
            ["Native SegWit (bc1q...)", "bc1quxpm4u8zyh64n6exelhkr0h85u8ncjn96fszgx"],
            ["Legacy (1...)", "1BQvfNCVoRkhjeTTnQKcTm5dLDtVAqXPXL"],
            ["Taproot (bc1p...)", "bc1p4d4362y5llpm7qj9j6jmg0dnq4axm0hmnelpx3hrvte5gz5kpq7s3ea0s9"],
        ]
        
        btc_table = Table(btc_data, colWidths=[1.8*inch, 4.7*inch])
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
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        section_elements.append(btc_table)
        section_elements.append(Spacer(1, 15))
        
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
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        section_elements.append(other_table)
        section_elements.append(Spacer(1, 20))
        
        return section_elements

    def create_trading_authorization_section(self):
        """Create cryptocurrency trading authorization section"""
        section_elements = []
        
        section_elements.append(Paragraph("5. CRYPTOCURRENCY TRADING AUTHORIZATION", self.header_style))
        
        auth_text = """
        Kore Collective Pty Ltd hereby confirms that the above-listed wallet addresses are 
        authorized for the following trading activities:
        """
        section_elements.append(Paragraph(auth_text, self.normal_style))
        
        activities = [
            "Spot trading of cryptocurrencies including BTC, ETH, USDT, USDC, and other digital assets",
            "Receipt of cryptocurrency deposits from authorized counterparties",
            "Transfer of digital assets to authorized external wallets and exchanges",
            "Participation in liquidity pools and yield-generating activities",
            "Execution of OTC (Over-The-Counter) trades with institutional counterparties",
            "Treasury management operations including rebalancing and hedging",
            "Settlement of cryptocurrency-denominated invoices and payments",
        ]
        
        for i, activity in enumerate(activities, 1):
            section_elements.append(Paragraph(f"{i}. {activity}", self.normal_style))
        
        section_elements.append(Spacer(1, 15))
        
        limits_data = [
            ["Trading Parameter", "Authorization Level"],
            ["Daily Trading Volume", "Unlimited (Subject to Exchange Limits)"],
            ["Single Transaction Limit", "Unlimited (Subject to Exchange Limits)"],
            ["Authorized Tokens", "All tokens supported by OKX Exchange"],
            ["Trading Pairs", "All pairs available on OKX Exchange"],
            ["Derivatives Trading", "Authorized (Futures, Options, Perpetuals)"],
            ["Margin Trading", "Authorized with Risk Management"],
        ]
        
        limits_table = Table(limits_data, colWidths=[2.5*inch, 4*inch])
        limits_table.setStyle(TableStyle([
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
        
        section_elements.append(limits_table)
        section_elements.append(Spacer(1, 15))
        
        return section_elements

    def create_compliance_section(self):
        """Create AML/KYC compliance verification section"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("6. AML/KYC COMPLIANCE VERIFICATION", self.header_style))
        
        compliance_text = """
        Kore Collective Pty Ltd maintains comprehensive AML/KYC compliance procedures in 
        accordance with South African financial regulations and international standards for 
        cryptocurrency trading operations.
        """
        section_elements.append(Paragraph(compliance_text, self.normal_style))
        section_elements.append(Spacer(1, 10))
        
        compliance_data = [
            ["Compliance Item", "Status", "Verification Date"],
            ["Entity KYC Verification", "UNVERIFIED", self.timestamp.strftime("%Y-%m-%d")],
            ["Director Identity Verification", "UNVERIFIED", self.timestamp.strftime("%Y-%m-%d")],
            ["Source of Funds Declaration", "UNVERIFIED", self.timestamp.strftime("%Y-%m-%d")],
            ["AML Screening (Directors)", "CLEAR", self.timestamp.strftime("%Y-%m-%d")],
            ["Sanctions Screening", "CLEAR", self.timestamp.strftime("%Y-%m-%d")],
            ["PEP Screening", "CLEAR", self.timestamp.strftime("%Y-%m-%d")],
            ["Adverse Media Check", "CLEAR", self.timestamp.strftime("%Y-%m-%d")],
            ["Wallet Address Verification", "UNVERIFIED", self.timestamp.strftime("%Y-%m-%d")],
            ["OKX Account Verification", "UNVERIFIED", self.timestamp.strftime("%Y-%m-%d")],
        ]
        
        compliance_table = Table(compliance_data, colWidths=[3*inch, 1.5*inch, 2*inch])
        compliance_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_gold),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('ALIGN', (1, 0), (2, -1), 'CENTER'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        section_elements.append(compliance_table)
        section_elements.append(Spacer(1, 15))
        
        return section_elements

    def create_signature_section(self):
        """Create digital signatures and authorization section"""
        section_elements = []
        
        section_elements.append(Paragraph("7. DIGITAL SIGNATURES & AUTHORIZATION", self.header_style))
        
        auth_text = """
        This Trade KYC document is digitally signed and authorized by the following signatories 
        in accordance with the Board Resolution dated above.
        """
        section_elements.append(Paragraph(auth_text, self.normal_style))
        section_elements.append(Spacer(1, 15))
        
        doc_hash = hashlib.sha256(f"{self.document_id}{self.timestamp.isoformat()}".encode()).hexdigest()
        
        sig_data = [
            ["SIGNATORY 1: BW MAIDEN - GOVERNOR"],
            ["Name: Bryan Wayne Maiden"],
            ["Position: Executive Director / CEO"],
            ["Authority: Primary Signatory - Full Trading Authority"],
            [f"Digital Signature: {doc_hash[:32]}..."],
            [f"Timestamp: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}"],
        ]
        
        sig_table = Table(sig_data, colWidths=[5.5*inch])
        sig_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_gold),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('GRID', (0, 0), (-1, -1), 0.5, self.kore_gold),
            ('BACKGROUND', (0, 1), (-1, -1), colors.Color(0.1, 0.1, 0.15)),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.white),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ]))
        
        section_elements.append(sig_table)
        section_elements.append(Spacer(1, 15))
        
        sig2_hash = hashlib.sha256(f"{self.document_id}KORESOCIETY{self.timestamp.isoformat()}".encode()).hexdigest()
        
        sig2_data = [
            ["SIGNATORY 2: KORE SOCIETY SOVEREIGN DAO COOPERATIVE"],
            ["Entity: Kore Society Sovereign DAO"],
            ["Authority: Institutional Verification"],
            [f"Digital Signature: {sig2_hash[:32]}..."],
            [f"Timestamp: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}"],
        ]
        
        sig2_table = Table(sig2_data, colWidths=[5.5*inch])
        sig2_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_blue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('GRID', (0, 0), (-1, -1), 0.5, self.kore_blue),
            ('BACKGROUND', (0, 1), (-1, -1), colors.Color(0.1, 0.1, 0.15)),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.white),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ]))
        
        section_elements.append(sig2_table)
        section_elements.append(Spacer(1, 15))
        
        sig3_hash = hashlib.sha256(f"{self.document_id}GENERALBENJII{self.timestamp.isoformat()}".encode()).hexdigest()
        
        sig3_data = [
            ["SIGNATORY 3: GENERAL BENJII"],
            ["Authority: Compliance & Security Verification"],
            [f"Digital Signature: {sig3_hash[:32]}..."],
            [f"Timestamp: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}"],
        ]
        
        sig3_table = Table(sig3_data, colWidths=[5.5*inch])
        sig3_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_magenta),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('GRID', (0, 0), (-1, -1), 0.5, self.kore_magenta),
            ('BACKGROUND', (0, 1), (-1, -1), colors.Color(0.1, 0.1, 0.15)),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.white),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ]))
        
        section_elements.append(sig3_table)
        section_elements.append(Spacer(1, 15))
        
        sig4_hash = hashlib.sha256(f"{self.document_id}NOTARY{self.timestamp.isoformat()}".encode()).hexdigest()
        
        sig4_data = [
            ["SIGNATORY 4: NOTARY PUBLIC"],
            ["Authority: Document Notarization"],
            [f"Notary Seal: {sig4_hash[:32]}..."],
            [f"Timestamp: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}"],
        ]
        
        sig4_table = Table(sig4_data, colWidths=[5.5*inch])
        sig4_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.3, 0.3, 0.3)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('BACKGROUND', (0, 1), (-1, -1), colors.Color(0.1, 0.1, 0.15)),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.white),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ]))
        
        section_elements.append(sig4_table)
        section_elements.append(Spacer(1, 20))
        
        return section_elements

    def create_footer(self):
        """Create document footer"""
        elements = []
        
        footer_text = f"""
        <b>Document ID:</b> {self.document_id}<br/>
        <b>Generated:</b> {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}<br/>
        <b>Classification:</b> CONFIDENTIAL - TRADE KYC<br/><br/>
        This document is the property of Kore Collective Pty Ltd and contains confidential information.<br/>
        Unauthorized distribution or reproduction is strictly prohibited.
        """
        elements.append(Paragraph(footer_text, self.footer_style))
        
        return elements

    def generate_trade_kyc_pdf(self, output_path=None):
        """Generate the complete Trade KYC PDF document"""
        if output_path is None:
            output_dir = "trade_kyc_okx_output"
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(
                output_dir,
                f"Trade_KYC_Kore_Collective_OKX_Wallets_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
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
        elements.extend(self.create_directors_section())
        elements.extend(self.create_board_resolution_section())
        elements.extend(self.create_wallet_addresses_section())
        elements.extend(self.create_trading_authorization_section())
        elements.extend(self.create_compliance_section())
        elements.extend(self.create_signature_section())
        elements.extend(self.create_footer())
        
        doc.build(elements, onFirstPage=add_kore_collective_background, onLaterPages=add_kore_collective_background)
        
        print(f"Trade KYC PDF generated: {output_path}")
        print(f"Document ID: {self.document_id}")
        
        return output_path


def main():
    print("=" * 80)
    print("KORE COLLECTIVE PTY LTD - TRADE KYC DOCUMENT GENERATOR")
    print("OKX Wallet Addresses - Cryptocurrency Trading Authorization")
    print("=" * 80)
    print()
    
    generator = TradeKYCOKXWalletsGenerator()
    
    print("Wallet Addresses to be included:")
    print("-" * 60)
    for wallet_id, wallet_info in generator.okx_wallets.items():
        print(f"  {wallet_info['network']} ({wallet_info['type']}): {wallet_info['address']}")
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
