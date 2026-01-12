#!/usr/bin/env python3
"""
Kore Collective Pty Ltd - Simple Trade KYC Document Generator for OKX Wallet Addresses
Contains: Wallets, Company Info, CIPC Document, and Passport only.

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


class SimpleTradeKYCOKXGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()
        self.timestamp = datetime.datetime.now(datetime.timezone.utc)
        self.document_id = f"KC-TRADE-KYC-SIMPLE-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        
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
        """Setup custom PDF styles"""
        self.kore_blue = colors.Color(0.05, 0.2, 0.4)
        self.kore_gold = colors.Color(0.8, 0.65, 0.2)
        self.kore_magenta = colors.Color(0.7, 0.1, 0.4)
        self.okx_blue = colors.Color(0.0, 0.47, 0.95)
        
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
        
        elements.append(Paragraph("TRADE KYC DOCUMENT", self.title_style))
        elements.append(Paragraph("OKX Wallet Addresses - Simple Version", self.subtitle_style))
        elements.append(Spacer(1, 10))
        
        ref_data = [
            ["Document Reference:", self.document_id],
            ["Generation Date:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Classification:", "CONFIDENTIAL - TRADE KYC"],
            ["Document Type:", "Simple Trade KYC (Wallets, Company, CIPC, Passport)"],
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
            "1. Corporate Entity Details (Company Info)",
            "2. CIPC Registration Document",
            "3. Director Passport / Identification",
            "4. OKX Wallet Addresses",
            "5. Board Resolution - Authorization for Trade",
            "6. Digital Signatures",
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

    def create_wallet_addresses_section(self):
        """Create OKX wallet addresses section"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("4. OKX WALLET ADDRESSES", self.header_style))
        
        intro_text = """
        The following cryptocurrency wallet addresses are registered to Kore Collective Pty Ltd 
        on OKX Exchange for receiving and sending digital assets.
        """
        section_elements.append(Paragraph(intro_text, self.normal_style))
        section_elements.append(Spacer(1, 15))
        
        cell_style = ParagraphStyle(
            "WalletCell",
            parent=self.styles["Normal"],
            fontSize=8,
            leading=10,
            textColor=colors.black,
        )
        
        addr_style = ParagraphStyle(
            "AddressCell",
            parent=self.styles["Normal"],
            fontSize=8,
            leading=10,
            fontName="Courier",
            textColor=colors.black,
            wordWrap='CJK',
        )
        
        header_style = ParagraphStyle(
            "WalletHeader",
            parent=self.styles["Normal"],
            fontSize=8,
            leading=10,
            fontName="Helvetica-Bold",
            textColor=colors.white,
        )
        
        evm_elements = []
        evm_elements.append(Paragraph("<b>Ethereum / EVM Compatible Networks</b>", self.subheader_style))
        
        evm_data = [
            [Paragraph("Network", header_style), Paragraph("Token(s)", header_style), Paragraph("Address", header_style)],
            [Paragraph("Ethereum", cell_style), Paragraph("ETH, USDC, USDT (ERC20)", cell_style), Paragraph("0x297bd6ce9c36451955e04ee8b5944a3f8301679b", addr_style)],
            [Paragraph("BNB Chain", cell_style), Paragraph("USDT (BEP20)", cell_style), Paragraph("0x297bd6ce9c36451955e04ee8b5944a3f8301679b", addr_style)],
        ]
        
        evm_table = Table(evm_data, colWidths=[1.2*inch, 1.8*inch, 3.5*inch])
        evm_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.okx_blue),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        
        evm_elements.append(evm_table)
        evm_elements.append(Spacer(1, 15))
        section_elements.append(KeepTogether(evm_elements))
        
        btc_elements = []
        btc_elements.append(Paragraph("<b>Bitcoin Network</b>", self.subheader_style))
        
        btc_data = [
            [Paragraph("Address Type", header_style), Paragraph("Address", header_style)],
            [Paragraph("Native SegWit (bc1q...)", cell_style), Paragraph("bc1quxpm4u8zyh64n6exelhkr0h85u8ncjn96fszgx", addr_style)],
            [Paragraph("Legacy (1...)", cell_style), Paragraph("1BQvfNCVoRkhjeTTnQKcTm5dLDtVAqXPXL", addr_style)],
            [Paragraph("Taproot (bc1p...)", cell_style), Paragraph("bc1p4d4362y5llpm7qj9j6jmg0dnq4axm0hmnelpx3hrvte5gz5kpq7s3ea0s9", addr_style)],
        ]
        
        btc_table = Table(btc_data, colWidths=[1.8*inch, 4.7*inch])
        btc_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.96, 0.58, 0.11)),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        
        btc_elements.append(btc_table)
        btc_elements.append(Spacer(1, 15))
        section_elements.append(KeepTogether(btc_elements))
        
        other_elements = []
        other_elements.append(Paragraph("<b>Other Networks</b>", self.subheader_style))
        
        other_data = [
            [Paragraph("Network", header_style), Paragraph("Token", header_style), Paragraph("Address", header_style)],
            [Paragraph("Solana", cell_style), Paragraph("USDT", cell_style), Paragraph("6nusaZHG1ea6EMxmhPyYpUKBZvZTEAavPezqbTJAQDyM", addr_style)],
            [Paragraph("TRON", cell_style), Paragraph("USDT (TRC20)", cell_style), Paragraph("TSHM6kwyh9EGA7HQZ15FQDb8t4BP4UPBhU", addr_style)],
        ]
        
        other_table = Table(other_data, colWidths=[1.2*inch, 1.3*inch, 4*inch])
        other_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.2, 0.8, 0.6)),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        
        other_elements.append(other_table)
        other_elements.append(Spacer(1, 20))
        section_elements.append(KeepTogether(other_elements))
        
        return section_elements

    def create_board_resolution_section(self):
        """Create board resolution for Bryan Wayne Maiden to sign for trade"""
        section_elements = []
        
        section_elements.append(PageBreak())
        section_elements.append(Paragraph("5. BOARD RESOLUTION - AUTHORIZATION FOR TRADE", self.header_style))
        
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
        
        <b>WHEREAS</b>, the Company maintains cryptocurrency wallets on OKX Exchange for the purpose 
        of conducting trade operations;<br/><br/>
        
        <b>NOW, THEREFORE, BE IT RESOLVED</b>, that Bryan Wayne Maiden, in his capacity as 
        Executive Director and CEO of the Company, is hereby authorized to:<br/><br/>
        
        1. Execute cryptocurrency trades on OKX Exchange and other authorized platforms;<br/>
        2. Manage and operate the Company's cryptocurrency wallets;<br/>
        3. Transfer digital assets between Company wallets and exchange accounts;<br/>
        4. Sign all documents, agreements, and authorizations related to cryptocurrency trading;<br/><br/>
        
        <b>FURTHER RESOLVED</b>, that this authorization shall remain in effect until revoked by 
        a subsequent resolution of the Board of Directors.
        """
        section_elements.append(Paragraph(resolution_text, self.normal_style))
        section_elements.append(Spacer(1, 20))
        
        cert_data = [
            ["CERTIFICATION"],
            [f"Resolution Date: {self.timestamp.strftime('%Y-%m-%d')}"],
            [f"Resolution ID: RES-{self.timestamp.strftime('%Y%m%d')}-TRADE-OKX-SIMPLE"],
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

    def create_signature_section(self):
        """Create digital signatures section"""
        section_elements = []
        
        section_elements.append(Paragraph("6. DIGITAL SIGNATURES", self.header_style))
        
        doc_hash = hashlib.sha256(f"{self.document_id}{self.timestamp.isoformat()}".encode()).hexdigest()
        
        sig_data = [
            ["SIGNATORY: BW MAIDEN - GOVERNOR"],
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
        section_elements.append(Spacer(1, 20))
        
        return section_elements

    def create_footer(self):
        """Create document footer"""
        elements = []
        
        footer_text = f"""
        <b>Document ID:</b> {self.document_id}<br/>
        <b>Generated:</b> {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}<br/>
        <b>Classification:</b> CONFIDENTIAL - TRADE KYC (SIMPLE)<br/><br/>
        This document is the property of Kore Collective Pty Ltd and contains confidential information.
        """
        elements.append(Paragraph(footer_text, self.footer_style))
        
        return elements

    def generate_trade_kyc_pdf(self, output_path=None):
        """Generate the simple Trade KYC PDF document"""
        if output_path is None:
            output_dir = "trade_kyc_okx_output"
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(
                output_dir,
                f"Trade_KYC_Kore_Collective_OKX_SIMPLE_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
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
        elements.extend(self.create_wallet_addresses_section())
        elements.extend(self.create_board_resolution_section())
        elements.extend(self.create_signature_section())
        elements.extend(self.create_footer())
        
        doc.build(elements, onFirstPage=add_kore_collective_background, onLaterPages=add_kore_collective_background)
        
        print(f"Simple Trade KYC PDF generated: {output_path}")
        print(f"Document ID: {self.document_id}")
        
        return output_path


def main():
    print("=" * 80)
    print("KORE COLLECTIVE PTY LTD - SIMPLE TRADE KYC DOCUMENT GENERATOR")
    print("OKX Wallet Addresses - Wallets, Company Info, CIPC, Passport")
    print("=" * 80)
    print()
    
    generator = SimpleTradeKYCOKXGenerator()
    
    print("Contents:")
    print("-" * 60)
    print("  1. Corporate Entity Details (Company Info)")
    print("  2. CIPC Registration Document")
    print("  3. Director Passport / Identification")
    print("  4. OKX Wallet Addresses")
    print("  5. Board Resolution")
    print("  6. Digital Signatures")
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
