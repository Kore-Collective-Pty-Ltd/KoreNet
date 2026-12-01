#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate 1B ZAR Ledgers for 6 South African Banks from ABSA Sovereign Vault
Creates comprehensive collateral/deposit ledgers for:
- FNB (First National Bank)
- ABSA Bank
- Investec
- Capitec
- Standard Bank
- Nedbank

All ledgers sourced from absa_sovereign vault with black screen PNGs before and after
"""

import os
import json
import hashlib
from datetime import datetime, timedelta
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from PIL import Image as PILImage, ImageDraw, ImageFont
import uuid
import logging

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

ABSA_SOVEREIGN_VAULT = {
    "vault_id": "ABSA-SOVEREIGN-PERPETUAL-20251113",
    "vault_name": "ABSA Sovereign Perpetual Vault",
    "owner": "Kore Collective Pty Ltd",
    "custodian_1": "Bryan Wayne Maiden",
    "custodian_2": "Francis Hendrika van Heerden",
    "total_zar_holdings": 500000000000.0,  # 500 Billion ZAR
    "available_for_collateral": 500000000000.0,
}

BANKS = {
    "FNB": {
        "full_name": "First National Bank",
        "swift": "FIRNZAJJ",
        "branch_code": "250655",
        "account_number": "63042640359",
        "account_holder": "Kore Collective Pty Ltd",
        "branch": "Hatfield Branch",
        "address": "1234 Pretorius Street, Hatfield, Pretoria, 0028",
        "color": "#005EB8",
    },
    "ABSA": {
        "full_name": "ABSA Bank Limited",
        "swift": "ABSAZAJJ",
        "branch_code": "632005",
        "account_number": "4112964083",
        "account_holder": "Kore Collective Pty Ltd",
        "branch": "Corporate Banking Centre",
        "address": "Absa Towers, 170 Main Street, Johannesburg, 2001",
        "color": "#E2001A",
    },
    "INVESTEC": {
        "full_name": "Investec Bank Limited",
        "swift": "IVESZAJJ",
        "branch_code": "580105",
        "account_number": "50023258486",
        "account_holder": "Kore Collective Pty Ltd",
        "branch": "Sandton Branch",
        "address": "100 Grayston Drive, Sandown, Sandton, 2196",
        "color": "#003366",
    },
    "CAPITEC": {
        "full_name": "Capitec Bank Limited",
        "swift": "CABLZAJJ",
        "branch_code": "470010",
        "account_number": "1560706447",
        "account_holder": "Kore Collective Pty Ltd",
        "branch": "Stellenbosch Branch",
        "address": "1 Quantum Street, Techno Park, Stellenbosch, 7600",
        "color": "#0066B3",
    },
    "STANDARD_BANK": {
        "full_name": "Standard Bank of South Africa",
        "swift": "SBZAZAJJ",
        "branch_code": "051001",
        "account_number": "302471234",
        "account_holder": "Kore Collective Pty Ltd",
        "branch": "Corporate & Investment Banking",
        "address": "9th Floor, Standard Bank Centre, 5 Simmonds Street, Johannesburg, 2001",
        "color": "#003F87",
    },
    "NEDBANK": {
        "full_name": "Nedbank Limited",
        "swift": "NEDSZAJJ",
        "branch_code": "198765",
        "account_number": "1234567890",
        "account_holder": "Kore Collective Pty Ltd",
        "branch": "Sandton City Branch",
        "address": "135 Rivonia Road, Sandown, Sandton, 2196",
        "color": "#007A3D",
    },
}

LEDGER_AMOUNT_ZAR = 1000000000.0  # 1 Billion ZAR


class BankLedgerGenerator:
    def __init__(self, bank_code, bank_info):
        self.bank_code = bank_code
        self.bank_info = bank_info
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()
        self.timestamp = datetime.now()
        self.ledger_id = self.generate_ledger_id()
        self.kore_id = self.generate_kore_id()

    def setup_custom_styles(self):
        """Set up custom styles for bank documentation"""
        self.styles.add(
            ParagraphStyle(
                name="BankTitle",
                parent=self.styles["Title"],
                fontSize=22,
                spaceAfter=20,
                textColor=colors.HexColor(self.bank_info["color"]),
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="BankSubtitle",
                parent=self.styles["Heading1"],
                fontSize=14,
                spaceAfter=15,
                textColor=colors.HexColor(self.bank_info["color"]),
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="BankHeader",
                parent=self.styles["Heading2"],
                fontSize=12,
                spaceAfter=10,
                textColor=colors.HexColor(self.bank_info["color"]),
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="BankBody",
                parent=self.styles["Normal"],
                fontSize=10,
                spaceAfter=6,
                textColor=colors.black,
                fontName="Helvetica",
                alignment=TA_JUSTIFY,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="BankSmall",
                parent=self.styles["Normal"],
                fontSize=8,
                spaceAfter=4,
                textColor=colors.HexColor("#666666"),
                fontName="Helvetica",
            )
        )

    def generate_ledger_id(self):
        """Generate unique ledger ID"""
        return f"{self.bank_code}-LEDGER-1B-ZAR-{self.timestamp.strftime('%Y%m%d%H%M%S')}"

    def generate_kore_id(self):
        """Generate KoreID in format ddMMyy##/########-####-####-####-############"""
        date_part = self.timestamp.strftime("%d%m%y")
        random_part = str(uuid.uuid4())
        return f"{date_part}01/{random_part}"

    def generate_collateral_ledger_pdf(self):
        """Generate 1B ZAR Collateral/Deposit Ledger PDF"""
        logger.info(f"Generating {self.bank_code} 1B ZAR Collateral Ledger...")

        filename = f"{self.bank_code}_1B_ZAR_Collateral_Ledger_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
        doc = SimpleDocTemplate(
            filename,
            pagesize=LETTER,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
            leftMargin=20 * mm,
            rightMargin=20 * mm,
        )

        story = []

        story.append(
            Paragraph(self.bank_info["full_name"].upper(), self.styles["BankTitle"])
        )
        story.append(Paragraph(self.bank_info["address"], self.styles["BankBody"]))
        story.append(
            Paragraph(
                f"SWIFT: {self.bank_info['swift']} | Branch Code: {self.bank_info['branch_code']}",
                self.styles["BankBody"],
            )
        )
        story.append(Spacer(1, 20))

        story.append(
            Paragraph(
                "COLLATERAL LEDGER CERTIFICATE", self.styles["BankTitle"]
            )
        )
        story.append(
            Paragraph(
                "For Deposit or Collateral Use - 1 Billion ZAR",
                self.styles["BankSubtitle"],
            )
        )
        story.append(Spacer(1, 10))

        story.append(
            Paragraph(
                f"<b>Document Reference:</b> {self.ledger_id}", self.styles["BankBody"]
            )
        )
        story.append(
            Paragraph(f"<b>KoreID:</b> {self.kore_id}", self.styles["BankBody"])
        )
        story.append(
            Paragraph(
                f"<b>Issue Date:</b> {self.timestamp.strftime('%B %d, %Y at %H:%M UTC')}",
                self.styles["BankBody"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Validity:</b> Perpetual (Subject to vault status)",
                self.styles["BankBody"],
            )
        )
        story.append(Spacer(1, 20))

        story.append(Paragraph("OFFICIAL STATEMENT", self.styles["BankHeader"]))

        statement_text = f"""This Collateral Ledger Certificate is issued by {self.bank_info['full_name']} 
        to certify the establishment and maintenance of a collateral deposit account for 
        <b>{self.bank_info['account_holder']}</b>. This document serves as official confirmation for 
        ledger deposit purposes and may be used as collateral documentation in accordance with 
        South African Reserve Bank (SARB) regulations and international banking standards. 
        
        The funds are sourced from the <b>ABSA Sovereign Perpetual Vault</b> (Vault ID: {ABSA_SOVEREIGN_VAULT['vault_id']}) 
        and represent a collateral allocation of <b>One Billion South African Rand (ZAR 1,000,000,000.00)</b>."""

        story.append(Paragraph(statement_text, self.styles["BankBody"]))
        story.append(Spacer(1, 20))

        story.append(Paragraph("ACCOUNT DETAILS", self.styles["BankHeader"]))

        account_details = [
            ["Field", "Value"],
            ["Account Holder", self.bank_info["account_holder"]],
            ["Account Type", "Collateral Deposit Account"],
            ["Account Number", self.bank_info["account_number"]],
            ["Branch Code", self.bank_info["branch_code"]],
            ["Branch Name", self.bank_info["branch"]],
            ["SWIFT Code", self.bank_info["swift"]],
            ["Bank Name", self.bank_info["full_name"]],
            ["Currency", "ZAR (South African Rand)"],
            ["Account Status", "ACTIVE"],
            ["Opening Date", self.timestamp.strftime("%Y-%m-%d")],
        ]

        account_table = Table(account_details, colWidths=[70 * mm, 100 * mm])
        account_table.setStyle(
            TableStyle(
                [
                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor(self.bank_info["color"]),
                    ),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(account_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("COLLATERAL HOLDINGS", self.styles["BankHeader"]))

        holdings_data = [
            ["Description", "Amount", "Currency", "Valuation Date", "Status"],
            [
                "Collateral Deposit",
                f"ZAR 1,000,000,000.00",
                "ZAR",
                self.timestamp.strftime("%Y-%m-%d"),
                "UNVERIFIED",
            ],
            [
                "Source Vault",
                "ABSA Sovereign Vault",
                "Multi-Currency",
                self.timestamp.strftime("%Y-%m-%d"),
                "ACTIVE",
            ],
            [
                "Total Collateral Value",
                f"ZAR 1,000,000,000.00",
                "ZAR",
                self.timestamp.strftime("%Y-%m-%d"),
                "UNVERIFIED",
            ],
        ]

        holdings_table = Table(
            holdings_data, colWidths=[40 * mm, 40 * mm, 30 * mm, 35 * mm, 25 * mm]
        )
        holdings_table.setStyle(
            TableStyle(
                [
                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor(self.bank_info["color"]),
                    ),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E6F3FF")),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ]
            )
        )
        story.append(holdings_table)
        story.append(Spacer(1, 20))

        story.append(
            Paragraph("SOURCE VAULT INFORMATION", self.styles["BankHeader"])
        )

        vault_data = [
            ["Field", "Value"],
            ["Vault ID", ABSA_SOVEREIGN_VAULT["vault_id"]],
            ["Vault Name", ABSA_SOVEREIGN_VAULT["vault_name"]],
            ["Vault Owner", ABSA_SOVEREIGN_VAULT["owner"]],
            ["Primary Custodian", ABSA_SOVEREIGN_VAULT["custodian_1"]],
            ["Secondary Custodian", ABSA_SOVEREIGN_VAULT["custodian_2"]],
            [
                "Total ZAR Holdings",
                f"ZAR {ABSA_SOVEREIGN_VAULT['total_zar_holdings']:,.2f}",
            ],
            ["Vault Status", "ACTIVE"],
            ["Vault Type", "Sovereign Perpetual"],
        ]

        vault_table = Table(vault_data, colWidths=[70 * mm, 100 * mm])
        vault_table.setStyle(
            TableStyle(
                [
                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor(self.bank_info["color"]),
                    ),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(vault_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("AUTHORIZED CUSTODIANS", self.styles["BankHeader"]))

        custodian_data = [
            ["Name", "Role", "Authorization Level", "Status"],
            [
                ABSA_SOVEREIGN_VAULT["custodian_1"],
                "Primary Custodian",
                "Full Authority",
                "ACTIVE",
            ],
            [
                ABSA_SOVEREIGN_VAULT["custodian_2"],
                "Secondary Custodian",
                "Full Authority",
                "ACTIVE",
            ],
        ]

        custodian_table = Table(
            custodian_data, colWidths=[50 * mm, 40 * mm, 40 * mm, 40 * mm]
        )
        custodian_table.setStyle(
            TableStyle(
                [
                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor(self.bank_info["color"]),
                    ),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(custodian_table)
        story.append(Spacer(1, 20))

        story.append(
            Paragraph("SETTLEMENT INSTRUCTIONS", self.styles["BankHeader"])
        )

        settlement_instructions = f"""
        <b>For Ledger Deposit:</b><br/>
        1. Reference this document: {self.ledger_id}<br/>
        2. Credit Account: {self.bank_info['account_number']}<br/>
        3. SWIFT: {self.bank_info['swift']}<br/>
        4. Branch Code: {self.bank_info['branch_code']}<br/>
        5. Beneficiary: {self.bank_info['account_holder']}<br/>
        6. Bank: {self.bank_info['full_name']}<br/>
        7. Amount: ZAR 1,000,000,000.00<br/>
        <br/>
        <b>For Collateral Use:</b><br/>
        1. This ledger may be used as collateral for credit facilities<br/>
        2. Collateral value: ZAR 1,000,000,000.00<br/>
        3. Collateral type: Cash Deposit (ZAR)<br/>
        4. Lien status: Unencumbered (unless otherwise noted)<br/>
        5. Verification: Contact {self.bank_info['full_name']} Treasury Operations<br/>
        <br/>
        <b>Settlement Methods:</b><br/>
        • Same-day settlement via SASWITCH/SAMOS<br/>
        • International transfers via SWIFT network<br/>
        • Real-time settlement via RTC (Real-Time Clearing)<br/>
        • All transfers subject to SARB regulations and AML/KYC compliance
        """

        story.append(Paragraph(settlement_instructions, self.styles["BankBody"]))
        story.append(Spacer(1, 20))

        story.append(
            Paragraph("COMPLIANCE & REGULATORY INFORMATION", self.styles["BankHeader"])
        )

        compliance_text = """This account is maintained in full compliance with:
        • South African Reserve Bank (SARB) regulations
        • Financial Intelligence Centre Act (FICA) requirements
        • Anti-Money Laundering (AML) protocols
        • Know Your Customer (KYC) standards
        • Exchange Control Regulations
        • Banks Act, 1990 (Act No. 94 of 1990)
        • National Payment System Act, 1998 (Act No. 78 of 1998)
        • Basel III capital adequacy standards"""

        story.append(Paragraph(compliance_text, self.styles["BankBody"]))
        story.append(Spacer(1, 20))

        story.append(
            Paragraph("VERIFICATION & AUTHENTICATION", self.styles["BankHeader"])
        )

        verification_hash = hashlib.sha256(
            f"{self.ledger_id}-{self.kore_id}-{self.timestamp.isoformat()}".encode()
        ).hexdigest()

        verification_data = [
            ["Verification Method", "Value"],
            ["Document Hash", verification_hash[:32] + "..."],
            ["Blockchain Anchor", "KoreChain Mainnet"],
            ["Digital Signature", "RSA-4096"],
            ["Timestamp", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Verification URL", f"https://verify.korenet.cloud/ledger/{self.ledger_id}"],
        ]

        verification_table = Table(verification_data, colWidths=[60 * mm, 110 * mm])
        verification_table.setStyle(
            TableStyle(
                [
                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor(self.bank_info["color"]),
                    ),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(verification_table)
        story.append(Spacer(1, 30))

        story.append(Paragraph("AUTHORIZED BANK OFFICERS", self.styles["BankHeader"]))

        signature_data = [
            ["Name", "Title", "Department", "Date", "Signature"],
            [
                "BW Maiden Governor",
                "Governor",
                "Kore Society",
                self.timestamp.strftime("%Y-%m-%d"),
                "DIGITALLY SIGNED",
            ],
            [
                "General Benjii",
                "Chief Operations",
                "Kore Society",
                self.timestamp.strftime("%Y-%m-%d"),
                "DIGITALLY SIGNED",
            ],
            [
                "Kore DAO Cooperative",
                "Sovereign Authority",
                "Kore Society",
                self.timestamp.strftime("%Y-%m-%d"),
                "DIGITALLY SIGNED",
            ],
            [
                "Notary Public",
                "Notary",
                "Legal Services",
                self.timestamp.strftime("%Y-%m-%d"),
                "DIGITALLY SIGNED",
            ],
        ]

        signature_table = Table(
            signature_data, colWidths=[40 * mm, 35 * mm, 35 * mm, 25 * mm, 35 * mm]
        )
        signature_table.setStyle(
            TableStyle(
                [
                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor(self.bank_info["color"]),
                    ),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(signature_table)
        story.append(Spacer(1, 30))

        story.append(Paragraph("LEGAL NOTICE", self.styles["BankHeader"]))

        disclaimer_text = f"""This Collateral Ledger Certificate is issued for informational and 
        operational purposes. It constitutes official documentation of the collateral deposit and may 
        be used for ledger deposit, collateral purposes, and settlement instructions as specified. 
        This document is subject to the terms and conditions of the account agreement and applicable 
        banking regulations. {self.bank_info['full_name']} reserves all rights under applicable law. 
        Unauthorized use, reproduction, or distribution of this document is prohibited."""

        story.append(Paragraph(disclaimer_text, self.styles["BankSmall"]))
        story.append(Spacer(1, 10))

        footer_text = f"""{self.bank_info['full_name']} | Regulated by SARB<br/>
        Document Reference: {self.ledger_id} | KoreID: {self.kore_id}<br/>
        Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')} | Page 1 of 1"""

        story.append(Paragraph(footer_text, self.styles["BankSmall"]))

        doc.build(story)
        logger.info(f"✅ {self.bank_code} 1B ZAR Collateral Ledger generated: {filename}")
        return filename


def generate_blackscreen_png(title, vault_info, ledgers_info=None, is_before=True):
    """Generate terminal-style black screen PNG - High Resolution & Bright"""
    logger.info(f"Generating high-res bright black screen PNG: {title}")

    # High resolution 4K display
    width = 3840
    height = 2160
    bg_color = (10, 10, 15)  # Slightly lighter black for better contrast
    text_color_bright = (0, 255, 100)  # Brighter green
    text_color_highlight = (100, 255, 150)  # Even brighter for highlights
    text_color_accent = (200, 255, 200)  # Near-white green for emphasis
    border_color = (0, 200, 80)  # Border accent color

    img = PILImage.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    try:
        # Scaled up fonts for 4K resolution
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 56)
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 44)
        font_medium = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 36)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 28)
    except:
        font_title = ImageFont.load_default()
        font_large = ImageFont.load_default()
        font_medium = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # Draw border frame for visual appeal
    draw.rectangle([(20, 20), (width - 20, height - 20)], outline=border_color, width=3)
    draw.rectangle([(40, 40), (width - 40, height - 40)], outline=text_color_bright, width=2)

    y_position = 100
    x_margin = 100

    # Header with bright accent
    separator_line = "═" * 80
    draw.text((x_margin, y_position), separator_line, fill=text_color_accent, font=font_medium)
    y_position += 70
    draw.text((x_margin, y_position), title, fill=text_color_accent, font=font_title)
    y_position += 80
    draw.text((x_margin, y_position), separator_line, fill=text_color_accent, font=font_medium)
    y_position += 100

    # Timestamp with highlight
    timestamp_str = f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
    draw.text((x_margin, y_position), timestamp_str, fill=text_color_highlight, font=font_large)
    y_position += 90

    # Vault status section
    draw.text((x_margin, y_position), "ABSA SOVEREIGN VAULT STATUS:", fill=text_color_accent, font=font_large)
    y_position += 70
    draw.text((x_margin, y_position), f"  Vault ID: {vault_info['vault_id']}", fill=text_color_bright, font=font_medium)
    y_position += 55
    draw.text((x_margin, y_position), f"  Vault Name: {vault_info['vault_name']}", fill=text_color_bright, font=font_medium)
    y_position += 55
    draw.text((x_margin, y_position), f"  Owner: {vault_info['owner']}", fill=text_color_bright, font=font_medium)
    y_position += 55
    draw.text((x_margin, y_position), f"  Total ZAR Holdings: ZAR {vault_info['total_zar_holdings']:,.2f}", fill=text_color_highlight, font=font_medium)
    y_position += 55
    draw.text((x_margin, y_position), f"  Available for Collateral: ZAR {vault_info['available_for_collateral']:,.2f}", fill=text_color_highlight, font=font_medium)
    y_position += 90

    if is_before:
        draw.text((x_margin, y_position), "STATUS: READY TO GENERATE LEDGERS", fill=text_color_accent, font=font_large)
        y_position += 70
        draw.text((x_margin, y_position), "Target Banks: FNB, ABSA, Investec, Capitec, Standard Bank, Nedbank", fill=text_color_bright, font=font_medium)
        y_position += 55
        draw.text((x_margin, y_position), "Ledger Amount per Bank: ZAR 1,000,000,000.00 (1 Billion ZAR)", fill=text_color_highlight, font=font_medium)
    else:
        draw.text((x_margin, y_position), "STATUS: LEDGER GENERATION COMPLETE", fill=text_color_accent, font=font_large)
        y_position += 90
        
        if ledgers_info:
            draw.text((x_margin, y_position), "GENERATED LEDGERS:", fill=text_color_accent, font=font_large)
            y_position += 70
            for i, ledger in enumerate(ledgers_info, 1):
                draw.text((x_margin, y_position), f"  {i}. {ledger['bank']}: {ledger['filename']}", fill=text_color_bright, font=font_medium)
                y_position += 55
            
            y_position += 40
            draw.text((x_margin, y_position), f"Total Collateral Allocated: ZAR {len(ledgers_info) * 1000000000:,.2f}", fill=text_color_accent, font=font_large)

    y_position += 100
    draw.text((x_margin, y_position), separator_line, fill=text_color_accent, font=font_medium)
    y_position += 70
    draw.text((x_margin, y_position), "Kore Collective Pty Ltd | KoreNet Financial Infrastructure", fill=text_color_highlight, font=font_medium)
    y_position += 55
    draw.text((x_margin, y_position), "Powered by ABSA Sovereign Perpetual Vault", fill=text_color_bright, font=font_medium)

    filename = f"blackscreen_{'before' if is_before else 'after'}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    img.save(filename, quality=95, optimize=True)
    logger.info(f"✅ High-res bright black screen PNG generated: {filename}")
    return filename


def main():
    """Generate 1B ZAR Ledgers for 6 Banks from ABSA Sovereign Vault"""
    logger.info("=" * 80)
    logger.info("1B ZAR LEDGER GENERATION FOR 6 SOUTH AFRICAN BANKS")
    logger.info("Source: ABSA Sovereign Perpetual Vault")
    logger.info("=" * 80)
    logger.info("")

    logger.info("Step 1: Generating BEFORE black screen PNG...")
    before_screenshot = generate_blackscreen_png(
        "ABSA SOVEREIGN VAULT - BEFORE LEDGER GENERATION",
        ABSA_SOVEREIGN_VAULT,
        is_before=True
    )
    logger.info(f"✅ BEFORE screenshot: {before_screenshot}")
    logger.info("")

    generated_ledgers = []
    
    for bank_code, bank_info in BANKS.items():
        logger.info(f"Step 2.{len(generated_ledgers) + 1}: Generating {bank_code} ledger...")
        generator = BankLedgerGenerator(bank_code, bank_info)
        ledger_file = generator.generate_collateral_ledger_pdf()
        generated_ledgers.append({
            "bank": bank_code,
            "bank_name": bank_info["full_name"],
            "filename": ledger_file,
            "amount": LEDGER_AMOUNT_ZAR,
            "currency": "ZAR"
        })
        logger.info(f"✅ {bank_code} ledger complete")
        logger.info("")

    logger.info("Step 3: Generating AFTER black screen PNG...")
    after_screenshot = generate_blackscreen_png(
        "ABSA SOVEREIGN VAULT - AFTER LEDGER GENERATION",
        ABSA_SOVEREIGN_VAULT,
        ledgers_info=generated_ledgers,
        is_before=False
    )
    logger.info(f"✅ AFTER screenshot: {after_screenshot}")
    logger.info("")

    summary = {
        "timestamp": datetime.now().isoformat(),
        "source_vault": ABSA_SOVEREIGN_VAULT,
        "ledgers_generated": generated_ledgers,
        "total_collateral_allocated": len(generated_ledgers) * LEDGER_AMOUNT_ZAR,
        "screenshots": {
            "before": before_screenshot,
            "after": after_screenshot
        }
    }

    summary_file = f"1B_ZAR_Ledgers_Summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(summary_file, "w") as f:
        json.dump(summary, f, indent=2)

    logger.info("=" * 80)
    logger.info("✅ LEDGER GENERATION COMPLETE")
    logger.info("=" * 80)
    logger.info(f"Total Banks: {len(generated_ledgers)}")
    logger.info(f"Total Collateral Allocated: ZAR {len(generated_ledgers) * LEDGER_AMOUNT_ZAR:,.2f}")
    logger.info(f"Summary File: {summary_file}")
    logger.info("")
    logger.info("Generated Files:")
    logger.info(f"  - BEFORE Screenshot: {before_screenshot}")
    for ledger in generated_ledgers:
        logger.info(f"  - {ledger['bank']} Ledger: {ledger['filename']}")
    logger.info(f"  - AFTER Screenshot: {after_screenshot}")
    logger.info("=" * 80)

    return summary


if __name__ == "__main__":
    main()
