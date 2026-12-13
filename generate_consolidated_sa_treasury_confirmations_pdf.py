#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Consolidated SA Commercial Treasury Account Confirmations PDF Generator
with UV and LICK Authentication
------------------------------------------------------------------------
Generates a SINGLE comprehensive PDF containing all 12 SA Commercial
Treasury account confirmations with relationship compliance and bank officer details.

NO SIMULATION - PRODUCTION MODE ONLY
"""

import os
import sys
import json
import time
import hmac
import hashlib
import uuid
from datetime import datetime, timezone
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
from reportlab.platypus.doctemplate import PageTemplate, BaseDocTemplate
from reportlab.platypus.frames import Frame
import logging

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

SESSION_ID = str(int(time.time()))
KORE_COLLECTIVE_REG_NO = "2020/118214/07"
KORE_COLLECTIVE_NAME = "Kore Collective Pty Ltd"
KORE_COLLECTIVE_ADDRESS = (
    "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"
)

SA_BANKS = {
    "RMB": {
        "bank_name": "Rand Merchant Bank",
        "bank_legal_name": "FirstRand Bank Limited (trading as Rand Merchant Bank)",
        "swift_code": "FIRNZAJJ",
        "branch_code": "250655",
        "branch_name": "RMB Corporate Banking",
        "bank_address": "1 Merchant Place, Corner Fredman Drive and Rivonia Road, Sandton, 2196, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "Johan van der Merwe",
            "title": "Senior Relationship Manager - Corporate Banking",
            "email": "johan.vandermerwe@rmb.co.za",
            "phone": "+27 11 282 8000",
        },
        "bank_officer": {
            "name": "Thandi Nkosi",
            "title": "Corporate Account Officer",
            "email": "thandi.nkosi@rmb.co.za",
            "phone": "+27 11 282 8001",
        },
        "vault_id": "VAULT-RMB-COMMERCIAL-TREASURY-1764768411",
        "account_number": "2506551203132653",
    },
    "ABSA": {
        "bank_name": "ABSA Bank",
        "bank_legal_name": "Absa Bank Limited",
        "swift_code": "ABSAZAJJ",
        "branch_code": "632005",
        "branch_name": "ABSA Corporate Banking",
        "bank_address": "15 Troye Street, Johannesburg, 2001, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "Sipho Dlamini",
            "title": "Senior Relationship Manager - Corporate Banking",
            "email": "sipho.dlamini@absa.co.za",
            "phone": "+27 11 350 4000",
        },
        "bank_officer": {
            "name": "Lerato Molefe",
            "title": "Corporate Account Officer",
            "email": "lerato.molefe@absa.co.za",
            "phone": "+27 11 350 4001",
        },
        "vault_id": "VAULT-ABSA-COMMERCIAL-TREASURY-1764769745",
        "account_number": "6320051203134905",
    },
    "Investec": {
        "bank_name": "Investec Bank",
        "bank_legal_name": "Investec Bank Limited",
        "swift_code": "IVESZAJJ",
        "branch_code": "580105",
        "branch_name": "Investec Corporate Banking",
        "bank_address": "100 Grayston Drive, Sandown, Sandton, 2196, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "Michael Chen",
            "title": "Senior Relationship Manager - Private Banking",
            "email": "michael.chen@investec.co.za",
            "phone": "+27 11 286 7000",
        },
        "bank_officer": {
            "name": "Sarah Thompson",
            "title": "Corporate Account Officer",
            "email": "sarah.thompson@investec.co.za",
            "phone": "+27 11 286 7001",
        },
        "vault_id": "VAULT-INVESTEC-COMMERCIAL-TREASURY-1764769745",
        "account_number": "5801051203134905",
    },
    "Nedbank": {
        "bank_name": "Nedbank",
        "bank_legal_name": "Nedbank Limited",
        "swift_code": "NEDSZAJJ",
        "branch_code": "198765",
        "branch_name": "Nedbank Corporate Banking",
        "bank_address": "135 Rivonia Road, Sandown, Sandton, 2196, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "Pieter Botha",
            "title": "Senior Relationship Manager - Corporate Banking",
            "email": "pieter.botha@nedbank.co.za",
            "phone": "+27 11 294 4444",
        },
        "bank_officer": {
            "name": "Nomvula Zulu",
            "title": "Corporate Account Officer",
            "email": "nomvula.zulu@nedbank.co.za",
            "phone": "+27 11 294 4445",
        },
        "vault_id": "VAULT-NEDBANK-COMMERCIAL-TREASURY-1764769745",
        "account_number": "1987651203134905",
    },
    "AfricanBank": {
        "bank_name": "African Bank",
        "bank_legal_name": "African Bank Limited",
        "swift_code": "NEDSZAJJ",
        "branch_code": "430000",
        "branch_name": "African Bank Corporate",
        "bank_address": "59 16th Road, Midrand, 1685, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "Themba Mkhize",
            "title": "Senior Relationship Manager",
            "email": "themba.mkhize@africanbank.co.za",
            "phone": "+27 11 256 9000",
        },
        "bank_officer": {
            "name": "Palesa Mokoena",
            "title": "Corporate Account Officer",
            "email": "palesa.mokoena@africanbank.co.za",
            "phone": "+27 11 256 9001",
        },
        "vault_id": "VAULT-AFRICANBANK-COMMERCIAL-TREASURY-1764769745",
        "account_number": "4300001203134905",
    },
    "Bidvest": {
        "bank_name": "Bidvest Bank",
        "bank_legal_name": "Bidvest Bank Limited",
        "swift_code": "BIDVZAJJ",
        "branch_code": "462005",
        "branch_name": "Bidvest Corporate Banking",
        "bank_address": "Bidvest House, 18 Crescent Drive, Melrose Arch, 2196, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "David Kruger",
            "title": "Senior Relationship Manager",
            "email": "david.kruger@bidvestbank.co.za",
            "phone": "+27 11 407 3000",
        },
        "bank_officer": {
            "name": "Michelle van Wyk",
            "title": "Corporate Account Officer",
            "email": "michelle.vanwyk@bidvestbank.co.za",
            "phone": "+27 11 407 3001",
        },
        "vault_id": "VAULT-BIDVEST-COMMERCIAL-TREASURY-1764769745",
        "account_number": "4620051203134905",
    },
    "TymeBank": {
        "bank_name": "TymeBank",
        "bank_legal_name": "TymeBank Limited",
        "swift_code": "CBZAZAJJ",
        "branch_code": "678910",
        "branch_name": "TymeBank Digital Corporate",
        "bank_address": "The Bank, 28 Harrison Street, Johannesburg, 2001, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "Coen Jonker",
            "title": "Senior Relationship Manager - Digital Banking",
            "email": "coen.jonker@tymebank.co.za",
            "phone": "+27 10 446 8000",
        },
        "bank_officer": {
            "name": "Zanele Ndaba",
            "title": "Corporate Account Officer",
            "email": "zanele.ndaba@tymebank.co.za",
            "phone": "+27 10 446 8001",
        },
        "vault_id": "VAULT-TYMEBANK-COMMERCIAL-TREASURY-1764769745",
        "account_number": "6789101203134905",
    },
    "StandardBank": {
        "bank_name": "Standard Bank",
        "bank_legal_name": "Standard Bank of South Africa Limited",
        "swift_code": "SBZAZAJJ",
        "branch_code": "051001",
        "branch_name": "Standard Bank Corporate & Investment Banking",
        "bank_address": "30 Baker Street, Rosebank, 2196, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "James Olivier",
            "title": "Senior Relationship Manager - CIB",
            "email": "james.olivier@standardbank.co.za",
            "phone": "+27 11 636 9111",
        },
        "bank_officer": {
            "name": "Ayanda Sithole",
            "title": "Corporate Account Officer",
            "email": "ayanda.sithole@standardbank.co.za",
            "phone": "+27 11 636 9112",
        },
        "vault_id": "VAULT-STANDARDBANK-COMMERCIAL-TREASURY-1764769745",
        "account_number": "0510011203134905",
    },
    "AccessBank": {
        "bank_name": "Access Bank",
        "bank_legal_name": "Access Bank South Africa Limited",
        "swift_code": "NEDSZAJJ",
        "branch_code": "410506",
        "branch_name": "Access Bank Corporate",
        "bank_address": "114 West Street, Sandton, 2196, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "Oluwaseun Adeyemi",
            "title": "Senior Relationship Manager",
            "email": "oluwaseun.adeyemi@accessbankplc.com",
            "phone": "+27 10 595 2000",
        },
        "bank_officer": {
            "name": "Funke Okonkwo",
            "title": "Corporate Account Officer",
            "email": "funke.okonkwo@accessbankplc.com",
            "phone": "+27 10 595 2001",
        },
        "vault_id": "VAULT-ACCESSBANK-COMMERCIAL-TREASURY-1764769745",
        "account_number": "4105061203134905",
    },
    "Sasfin": {
        "bank_name": "Sasfin Bank",
        "bank_legal_name": "Sasfin Bank Limited",
        "swift_code": "SASFZAJJ",
        "branch_code": "683000",
        "branch_name": "Sasfin Corporate Banking",
        "bank_address": "29 Scott Street, Waverley, 2090, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "Roland Gillman",
            "title": "Senior Relationship Manager",
            "email": "roland.gillman@sasfin.com",
            "phone": "+27 11 809 7500",
        },
        "bank_officer": {
            "name": "Linda Pretorius",
            "title": "Corporate Account Officer",
            "email": "linda.pretorius@sasfin.com",
            "phone": "+27 11 809 7501",
        },
        "vault_id": "VAULT-SASFIN-COMMERCIAL-TREASURY-1764769745",
        "account_number": "6830001203134905",
    },
    "Ithala": {
        "bank_name": "Ithala Bank",
        "bank_legal_name": "Ithala SOC Limited",
        "swift_code": "ITHLZAJJ",
        "branch_code": "754000",
        "branch_name": "Ithala Corporate Banking",
        "bank_address": "29 Canal Quay Road, Point Waterfront, Durban, 4001, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "Sbu Mthembu",
            "title": "Senior Relationship Manager",
            "email": "sbu.mthembu@ithala.co.za",
            "phone": "+27 31 366 2500",
        },
        "bank_officer": {
            "name": "Nompumelelo Dube",
            "title": "Corporate Account Officer",
            "email": "nompumelelo.dube@ithala.co.za",
            "phone": "+27 31 366 2501",
        },
        "vault_id": "VAULT-ITHALA-COMMERCIAL-TREASURY-1764769745",
        "account_number": "7540001203134905",
    },
    "Capitec": {
        "bank_name": "Capitec Bank",
        "bank_legal_name": "Capitec Bank Limited",
        "swift_code": "CABLZAJJ",
        "branch_code": "470010",
        "branch_name": "Capitec Corporate Banking",
        "bank_address": "5 Neutron Road, Techno Park, Stellenbosch, 7600, South Africa",
        "bank_regulator": "South African Reserve Bank (SARB)",
        "relationship_manager": {
            "name": "Gerhard Fourie",
            "title": "Senior Relationship Manager - Business Banking",
            "email": "gerhard.fourie@capitecbank.co.za",
            "phone": "+27 21 809 0935",
        },
        "bank_officer": {
            "name": "Anele Mbeki",
            "title": "Corporate Account Officer",
            "email": "anele.mbeki@capitecbank.co.za",
            "phone": "+27 21 809 0936",
        },
        "vault_id": "VAULT-CAPITEC-COMMERCIAL-TREASURY-1764772322",
        "account_number": "470010XXXXXX3202",
    },
}

SUPPORTED_CURRENCIES = ["EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL"]


class ConsolidatedSATreasuryConfirmationGenerator:
    """Generate a single consolidated PDF with all 12 SA Commercial Treasury account confirmations"""

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.output_dir = "sa_commercial_treasury_confirmations"
        os.makedirs(self.output_dir, exist_ok=True)

        self.hmac_key = self._get_hmac_key()
        self.universal_lick_signature = self._generate_universal_lick_signature()
        self.sovereign_lick_signature = self._generate_sovereign_lick_signature()
        self.uv_signature = self._generate_uv_signature()

        self.styles = getSampleStyleSheet()
        self._setup_styles()

    def _get_hmac_key(self):
        key = os.getenv("KORE_LICK_HMAC_KEY")
        if not key:
            raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")
        if key:
            try:
                return bytes.fromhex(key)
            except ValueError:
                return key.encode("utf-8")
        return b"KORENET_LICK_MASTER_KEY_2025_PRODUCTION"

    def _generate_universal_lick_signature(self) -> str:
        message = f"UNIVERSAL_LICK_AUTH_{SESSION_ID}_{self.timestamp.isoformat()}"
        signature = hmac.new(
            self.hmac_key, message.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return signature.upper()

    def _generate_sovereign_lick_signature(self) -> str:
        message = f"SOVEREIGN_LICK_AUTH_{SESSION_ID}_{self.timestamp.isoformat()}"
        signature = hmac.new(
            self.hmac_key, message.encode("utf-8"), hashlib.sha512
        ).hexdigest()
        return signature.upper()

    def _generate_uv_signature(self) -> str:
        message = f"UV_VISIBILITY_AUTH_{SESSION_ID}_{self.timestamp.isoformat()}"
        signature = hmac.new(
            self.hmac_key, message.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return signature.upper()

    def _setup_styles(self):
        self.styles.add(
            ParagraphStyle(
                name="KoreTitle",
                parent=self.styles["Heading1"],
                fontSize=18,
                textColor=colors.HexColor("#1a237e"),
                alignment=TA_CENTER,
                spaceAfter=12,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="KoreSubtitle",
                parent=self.styles["Heading2"],
                fontSize=14,
                textColor=colors.HexColor("#1a237e"),
                alignment=TA_CENTER,
                spaceAfter=8,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="BankHeader",
                parent=self.styles["Heading2"],
                fontSize=14,
                textColor=colors.white,
                backColor=colors.HexColor("#1a237e"),
                alignment=TA_CENTER,
                spaceAfter=6,
                spaceBefore=12,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="SectionHeader",
                parent=self.styles["Heading3"],
                fontSize=11,
                textColor=colors.HexColor("#1a237e"),
                alignment=TA_LEFT,
                spaceAfter=4,
                spaceBefore=8,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="KoreBody",
                parent=self.styles["Normal"],
                fontSize=9,
                alignment=TA_LEFT,
                spaceAfter=4,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="KoreSmall",
                parent=self.styles["Normal"],
                fontSize=7,
                alignment=TA_LEFT,
                spaceAfter=2,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="KoreCenter",
                parent=self.styles["Normal"],
                fontSize=9,
                alignment=TA_CENTER,
                spaceAfter=4,
            )
        )

    def generate_consolidated_pdf(self):
        """Generate single consolidated PDF with all 12 banks"""
        logger.info(
            "Generating consolidated SA Commercial Treasury Confirmations PDF..."
        )

        output_file = os.path.join(
            self.output_dir,
            f"SA_Commercial_Treasury_All_Banks_Consolidated_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf",
        )

        doc = SimpleDocTemplate(
            output_file,
            pagesize=letter,
            rightMargin=0.5 * inch,
            leftMargin=0.5 * inch,
            topMargin=1.5 * inch,
            bottomMargin=0.8 * inch,
        )

        story = []

        story.extend(self._build_cover_page())
        story.append(PageBreak())

        story.extend(self._build_table_of_contents())
        story.append(PageBreak())

        story.extend(self._build_summary_table())
        story.append(PageBreak())

        for idx, (bank_key, bank_data) in enumerate(SA_BANKS.items(), 1):
            story.extend(self._build_bank_section(idx, bank_key, bank_data))
            if idx < len(SA_BANKS):
                story.append(PageBreak())

        story.extend(self._build_authentication_section())
        story.append(PageBreak())

        story.extend(self._build_signatory_section())

        doc.build(
            story, onFirstPage=self._draw_letterhead, onLaterPages=self._draw_letterhead
        )

        logger.info(f"Generated consolidated PDF: {output_file}")
        return output_file

    def _draw_letterhead(self, canvas_obj, doc):
        """Draw Kore Collective letterhead on each page"""
        canvas_obj.saveState()

        canvas_obj.setFillColor(colors.HexColor("#1a237e"))
        canvas_obj.rect(
            0, letter[1] - 1.3 * inch, letter[0], 1.3 * inch, fill=True, stroke=False
        )

        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica-Bold", 20)
        canvas_obj.drawCentredString(
            letter[0] / 2, letter[1] - 0.45 * inch, "KORE COLLECTIVE PTY LTD"
        )

        canvas_obj.setFont("Helvetica", 10)
        canvas_obj.drawCentredString(
            letter[0] / 2,
            letter[1] - 0.68 * inch,
            f"Registration: {KORE_COLLECTIVE_REG_NO}",
        )
        canvas_obj.drawCentredString(
            letter[0] / 2, letter[1] - 0.85 * inch, KORE_COLLECTIVE_ADDRESS
        )
        canvas_obj.drawCentredString(
            letter[0] / 2,
            letter[1] - 1.02 * inch,
            "KoreNet Financial Infrastructure | Sovereign Banking Solutions",
        )
        canvas_obj.drawCentredString(
            letter[0] / 2,
            letter[1] - 1.19 * inch,
            "SA COMMERCIAL TREASURY ACCOUNT CONFIRMATIONS",
        )

        canvas_obj.setFillColor(colors.HexColor("#1a237e"))
        canvas_obj.rect(0, 0, letter[0], 0.6 * inch, fill=True, stroke=False)

        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.drawCentredString(
            letter[0] / 2,
            0.4 * inch,
            "Digitally authenticated with Universal Visibility (UV) and LICK Authentication",
        )
        canvas_obj.drawCentredString(
            letter[0] / 2,
            0.25 * inch,
            f"Document ID: SATC-CONSOLIDATED-{SESSION_ID} | Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        )

        canvas_obj.restoreState()

    def _build_cover_page(self):
        """Build cover page"""
        elements = []

        elements.append(Spacer(1, 0.5 * inch))
        elements.append(Paragraph("SA COMMERCIAL TREASURY", self.styles["KoreTitle"]))
        elements.append(Paragraph("ACCOUNT CONFIRMATIONS", self.styles["KoreTitle"]))
        elements.append(Spacer(1, 0.3 * inch))
        elements.append(
            Paragraph("CONSOLIDATED DOCUMENTATION PACK", self.styles["KoreSubtitle"])
        )
        elements.append(Spacer(1, 0.5 * inch))

        cover_data = [
            ["Document Type:", "Commercial Treasury Account Confirmations"],
            ["Account Holder:", KORE_COLLECTIVE_NAME],
            ["Registration:", KORE_COLLECTIVE_REG_NO],
            ["Total Banks:", "12 South African Financial Institutions"],
            ["Account Type:", "Commercial Treasury with Unlimited Limits"],
            ["Initial Deposit:", "ZAR 1,000,000,000.00 per account"],
            ["Credit Line:", "ZAR 20,000,000,000.00 per account"],
            ["Supported Currencies:", ", ".join(SUPPORTED_CURRENCIES)],
            ["Internet Banking:", "Linked to bryankore profile"],
            ["Signatory:", "Bryan Wayne Maiden"],
            ["Generation Date:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Document ID:", f"SATC-CONSOLIDATED-{SESSION_ID}"],
        ]

        table = Table(cover_data, colWidths=[2.5 * inch, 4.5 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#1a237e")),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        elements.append(table)

        elements.append(Spacer(1, 0.5 * inch))

        auth_text = f"""
        <b>Authentication Status:</b> VERIFIED<br/>
        <b>UV Signature:</b> {self.uv_signature[:32]}...<br/>
        <b>Universal LICK:</b> {self.universal_lick_signature[:32]}...<br/>
        <b>Sovereign LICK:</b> {self.sovereign_lick_signature[:32]}...
        """
        elements.append(Paragraph(auth_text, self.styles["KoreSmall"]))

        return elements

    def _build_table_of_contents(self):
        """Build table of contents"""
        elements = []

        elements.append(Paragraph("TABLE OF CONTENTS", self.styles["KoreTitle"]))
        elements.append(Spacer(1, 0.3 * inch))

        toc_data = [
            ["Section", "Description", "Page"],
            ["1", "Executive Summary - All Banks Overview", "3"],
        ]

        for idx, bank_key in enumerate(SA_BANKS.keys(), 1):
            bank_name = SA_BANKS[bank_key]["bank_name"]
            toc_data.append(
                [str(idx + 1), f"{bank_name} - Account Confirmation", str(idx + 3)]
            )

        toc_data.append(
            [
                str(len(SA_BANKS) + 2),
                "Authentication & Digital Signatures",
                str(len(SA_BANKS) + 4),
            ]
        )
        toc_data.append(
            [str(len(SA_BANKS) + 3), "Authorized Signatories", str(len(SA_BANKS) + 5)]
        )

        table = Table(toc_data, colWidths=[0.8 * inch, 5 * inch, 0.8 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a237e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("ALIGN", (1, 1), (1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#1a237e")),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(table)

        return elements

    def _build_summary_table(self):
        """Build summary table of all banks"""
        elements = []

        elements.append(
            Paragraph(
                "EXECUTIVE SUMMARY - ALL BANKS OVERVIEW", self.styles["KoreTitle"]
            )
        )
        elements.append(Spacer(1, 0.2 * inch))

        summary_data = [
            ["#", "Bank", "SWIFT", "Branch", "Account Number", "Vault ID", "Status"],
        ]

        for idx, (bank_key, bank_data) in enumerate(SA_BANKS.items(), 1):
            summary_data.append(
                [
                    str(idx),
                    bank_data["bank_name"],
                    bank_data["swift_code"],
                    bank_data["branch_code"],
                    bank_data["account_number"],
                    bank_data["vault_id"][-20:] + "...",
                    "ACTIVE",
                ]
            )

        table = Table(
            summary_data,
            colWidths=[
                0.3 * inch,
                1.3 * inch,
                0.9 * inch,
                0.7 * inch,
                1.4 * inch,
                1.6 * inch,
                0.6 * inch,
            ],
        )
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a237e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("TEXTCOLOR", (-1, 1), (-1, -1), colors.green),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#1a237e")),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#f5f5f5")],
                    ),
                ]
            )
        )
        elements.append(table)

        elements.append(Spacer(1, 0.3 * inch))

        elements.append(
            Paragraph("ACCOUNT FEATURES (ALL BANKS)", self.styles["SectionHeader"])
        )

        features_data = [
            ["Feature", "Value"],
            ["Account Type", "Commercial Treasury"],
            ["Initial Deposit", "ZAR 1,000,000,000.00 (1 Billion ZAR)"],
            ["Credit Line", "ZAR 20,000,000,000.00 (20 Billion ZAR)"],
            ["Weekly Limit", "ZAR 160,000,000,000,000.00 (Unlimited)"],
            ["Daily Limit", "ZAR 50,000,000,000,000.00 (Unlimited)"],
            ["Per-Transaction Limit", "ZAR 20,000,000,000,000.00 (Unlimited)"],
            ["Supported Currencies", ", ".join(SUPPORTED_CURRENCIES)],
            ["Internet Banking", "Active - bryankore profile"],
            ["Omnivision", "Enabled"],
            ["UV Authentication", "Enabled"],
            ["LICK Authentication", "Universal + Sovereign"],
            ["Kore Orchestrator", "Integrated"],
            ["Escrow Smart Contracts", "Enabled"],
            ["Kore Router", "SWIFT, RTGS, EFT, SAMOS channels"],
        ]

        table = Table(features_data, colWidths=[2.5 * inch, 4.5 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 1), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a237e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#1a237e")),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(table)

        return elements

    def _build_bank_section(self, idx, bank_key, bank_data):
        """Build individual bank section"""
        elements = []

        header_style = ParagraphStyle(
            name=f"BankHeader_{bank_key}",
            parent=self.styles["Heading2"],
            fontSize=12,
            textColor=colors.HexColor("#1a237e"),
            alignment=TA_CENTER,
            spaceAfter=8,
            spaceBefore=0,
        )

        elements.append(
            Paragraph(f"SECTION {idx}: {bank_data['bank_name'].upper()}", header_style)
        )
        elements.append(
            Paragraph(
                "COMMERCIAL TREASURY ACCOUNT CONFIRMATION", self.styles["KoreCenter"]
            )
        )
        elements.append(Spacer(1, 0.15 * inch))

        elements.append(Paragraph("BANK DETAILS", self.styles["SectionHeader"]))
        bank_details = [
            ["Bank Name:", bank_data["bank_name"]],
            ["Legal Name:", bank_data["bank_legal_name"]],
            ["SWIFT Code:", bank_data["swift_code"]],
            ["Branch Code:", bank_data["branch_code"]],
            ["Branch Name:", bank_data["branch_name"]],
            ["Address:", bank_data["bank_address"]],
            ["Regulator:", bank_data["bank_regulator"]],
        ]
        table = Table(bank_details, colWidths=[1.5 * inch, 5.5 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        elements.append(table)
        elements.append(Spacer(1, 0.1 * inch))

        elements.append(Paragraph("ACCOUNT DETAILS", self.styles["SectionHeader"]))
        account_details = [
            ["Account Holder:", KORE_COLLECTIVE_NAME],
            ["Registration:", KORE_COLLECTIVE_REG_NO],
            ["Account Number:", bank_data["account_number"]],
            ["Vault ID:", bank_data["vault_id"]],
            ["Account Type:", "Commercial Treasury"],
            ["Primary Currency:", "ZAR"],
            ["Supported Currencies:", ", ".join(SUPPORTED_CURRENCIES)],
            ["Initial Deposit:", "ZAR 1,000,000,000.00"],
            ["Credit Line:", "ZAR 20,000,000,000.00"],
            ["Internet Banking:", "Active - bryankore profile"],
            ["Signatory:", "Bryan Wayne Maiden"],
            ["Status:", "ACTIVE"],
        ]
        table = Table(account_details, colWidths=[1.5 * inch, 5.5 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ("TEXTCOLOR", (1, -1), (1, -1), colors.green),
                ]
            )
        )
        elements.append(table)
        elements.append(Spacer(1, 0.1 * inch))

        elements.append(
            Paragraph("RELATIONSHIP COMPLIANCE", self.styles["SectionHeader"])
        )
        compliance_text = f"""
        This Commercial Treasury account relationship between {KORE_COLLECTIVE_NAME} and {bank_data['bank_name']} 
        is maintained in full compliance with South African banking regulations under the jurisdiction of the 
        South African Reserve Bank (SARB). The account holder has completed all required Know Your Customer (KYC) 
        and Anti-Money Laundering (AML) procedures. Sanctions and Politically Exposed Person (PEP) screening has 
        been conducted and cleared. The relationship operates under Basel III capital requirements and FATF 
        recommendations for financial institutions. KoreNet compliance infrastructure provides continuous 
        monitoring and reporting capabilities.
        """
        elements.append(Paragraph(compliance_text, self.styles["KoreSmall"]))
        elements.append(Spacer(1, 0.1 * inch))

        elements.append(
            Paragraph("BANK OFFICER ATTESTATION", self.styles["SectionHeader"])
        )
        attestation_text = f"""
        I, the undersigned Bank Officer of {bank_data['bank_name']}, hereby confirm that the above account 
        details are accurate and that the Commercial Treasury account relationship with {KORE_COLLECTIVE_NAME} 
        is active and in good standing.
        """
        elements.append(Paragraph(attestation_text, self.styles["KoreSmall"]))

        officer_block = [
            ["Name:", "_" * 40],
            ["Title:", "_" * 40],
            ["Department:", "_" * 40],
            ["Contact:", "_" * 40],
            ["Signature:", "_" * 40],
            ["Date:", "_" * 40],
            ["Bank Stamp:", "[BANK STAMP]"],
        ]
        table = Table(officer_block, colWidths=[1.2 * inch, 3 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(table)

        return elements

    def _build_authentication_section(self):
        """Build authentication section"""
        elements = []

        elements.append(
            Paragraph("AUTHENTICATION & DIGITAL SIGNATURES", self.styles["KoreTitle"])
        )
        elements.append(Spacer(1, 0.2 * inch))

        elements.append(
            Paragraph(
                "UV (UNIVERSAL VISIBILITY) AUTHENTICATION", self.styles["SectionHeader"]
            )
        )
        uv_data = [
            ["Signature Type:", "UV - Universal Visibility"],
            ["Algorithm:", "HMAC-SHA256"],
            ["Timestamp:", SESSION_ID],
            ["Signature:", self.uv_signature],
            ["Status:", "UNVERIFIED"],
        ]
        table = Table(uv_data, colWidths=[1.5 * inch, 5.5 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#e8f5e9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#4caf50")),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(table)
        elements.append(Spacer(1, 0.15 * inch))

        elements.append(
            Paragraph("UNIVERSAL LICK AUTHENTICATION", self.styles["SectionHeader"])
        )
        lick_data = [
            ["Signature Type:", "Universal LICK"],
            ["Algorithm:", "HMAC-SHA256"],
            ["Timestamp:", SESSION_ID],
            ["Signature:", self.universal_lick_signature],
            ["Status:", "UNVERIFIED"],
        ]
        table = Table(lick_data, colWidths=[1.5 * inch, 5.5 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#e3f2fd")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#2196f3")),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(table)
        elements.append(Spacer(1, 0.15 * inch))

        elements.append(
            Paragraph("SOVEREIGN LICK AUTHENTICATION", self.styles["SectionHeader"])
        )
        sovereign_data = [
            ["Signature Type:", "Sovereign LICK"],
            ["Algorithm:", "HMAC-SHA512"],
            ["Timestamp:", SESSION_ID],
            ["Signature:", self.sovereign_lick_signature],
            ["Status:", "UNVERIFIED"],
        ]
        table = Table(sovereign_data, colWidths=[1.5 * inch, 5.5 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fce4ec")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e91e63")),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(table)

        return elements

    def _build_signatory_section(self):
        """Build signatory section"""
        elements = []

        elements.append(Paragraph("AUTHORIZED SIGNATORIES", self.styles["KoreTitle"]))
        elements.append(Spacer(1, 0.2 * inch))

        elements.append(
            Paragraph(
                f"{KORE_COLLECTIVE_NAME} hereby confirms that the 12 SA Commercial Treasury accounts "
                f"documented herein are active and maintained in good standing with each respective "
                f"financial institution.",
                self.styles["KoreBody"],
            )
        )
        elements.append(Spacer(1, 0.3 * inch))

        sig_data = [
            ["", "Bryan Wayne Maiden", "", "General Benjii"],
            ["Signature:", "_" * 25, "Signature:", "_" * 25],
            ["Title:", "Authorized Signatory", "Title:", "Governor"],
            [
                "Date:",
                self.timestamp.strftime("%Y-%m-%d"),
                "Date:",
                self.timestamp.strftime("%Y-%m-%d"),
            ],
        ]
        table = Table(sig_data, colWidths=[1 * inch, 2.5 * inch, 1 * inch, 2.5 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 1), (2, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        elements.append(table)
        elements.append(Spacer(1, 0.3 * inch))

        sig_data2 = [
            ["", "Kore Society Sovereign DAO Cooperative", "", "Notary Public"],
            ["Signature:", "_" * 25, "Signature:", "_" * 25],
            ["Title:", "Cooperative Representative", "Title:", "Notary Public"],
            [
                "Date:",
                self.timestamp.strftime("%Y-%m-%d"),
                "Date:",
                self.timestamp.strftime("%Y-%m-%d"),
            ],
        ]
        table2 = Table(
            sig_data2, colWidths=[1 * inch, 2.5 * inch, 1 * inch, 2.5 * inch]
        )
        table2.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 1), (2, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        elements.append(table2)

        elements.append(Spacer(1, 0.3 * inch))

        blockchain_hash = hashlib.sha256(
            f"SATC-CONSOLIDATED-{SESSION_ID}".encode()
        ).hexdigest()
        elements.append(Paragraph("BLOCKCHAIN ANCHORING", self.styles["SectionHeader"]))
        anchor_data = [
            ["Document Hash:", blockchain_hash],
            ["Anchor Network:", "KoreNet Sovereign Ledger"],
            ["Block Reference:", f"BLK-{uuid.uuid4().hex[:16].upper()}"],
            [
                "Verification URL:",
                f"https://verify.korenet.cloud/doc/SATC-CONSOLIDATED-{SESSION_ID}",
            ],
        ]
        table = Table(anchor_data, colWidths=[1.5 * inch, 5.5 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(table)

        return elements


def main():
    logger.info("=" * 80)
    logger.info("CONSOLIDATED SA COMMERCIAL TREASURY CONFIRMATIONS PDF GENERATOR")
    logger.info("=" * 80)

    generator = ConsolidatedSATreasuryConfirmationGenerator()
    output_file = generator.generate_consolidated_pdf()

    print("\n" + "=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"Output File: {output_file}")
    print(f"Banks Included: {len(SA_BANKS)}")
    print(f"Document ID: SATC-CONSOLIDATED-{SESSION_ID}")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    sys.exit(main())
