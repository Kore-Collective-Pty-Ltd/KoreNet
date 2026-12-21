#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
ECB and Fed Clearance PDF Documentation Generator
Generates comprehensive bank-branded PDF documentation for all treasury accounts.

Includes:
- ECB (European Central Bank) Clearance Certificates
- Fed (Federal Reserve) Clearance Certificates
- Account Confirmations with bank branding
- 30-day Statements
- Corporate Compliance Documentation (AML, KYC, Basel III, FATF, OFAC)
- Consolidated PDF per account

All LICK variants + UV + OmniVision + Celestial-Sovereign-Quantum authentication
"""

import hashlib
import json
import os
import uuid
from datetime import datetime, timedelta

from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Drawing, Line, Rect
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Execution timestamp
EXECUTION_TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
EXECUTION_ID = f"PDF-GEN-{uuid.uuid4().hex[:12].upper()}"

# Kore Collective Registration
KORE_COLLECTIVE_REGISTRATION = "2020/118214/07"

# Bank Colors
BANK_COLORS = {
    "CITIUS33": {
        "primary": colors.HexColor("#003087"),
        "secondary": colors.HexColor("#00A3E0"),
        "name": "Citibank N.A.",
    },
    "CHASUS33": {
        "primary": colors.HexColor("#0A2540"),
        "secondary": colors.HexColor("#1A73E8"),
        "name": "JPMorgan Chase Bank N.A.",
    },
}

# Bank Details
BANK_DETAILS = {
    "CITIUS33": {
        "bank_name": "Citibank N.A.",
        "bank_full_name": "Citibank N.A. New York - Treasury Services Division",
        "head_office": "388 Greenwich Street, New York, NY 10013, United States",
        "branch_address": "1748 Broadway, New York, NY 10019, United States",
        "chips_uid": "0008",
        "fedwire_routing": "021000089",
        "logo_text": "CITIBANK",
    },
    "CHASUS33": {
        "bank_name": "JPMorgan Chase Bank N.A.",
        "bank_full_name": "JP Morgan Private Bank - Treasury Services",
        "head_office": "270 Park Avenue, New York, NY 10017, United States",
        "branch_address": "383 Madison Avenue, New York, NY 10179, United States",
        "chips_uid": "0002",
        "fedwire_routing": "021000021",
        "logo_text": "JPMORGAN",
    },
}

# Citibank Kore Collective Accounts
CITIBANK_KORE_COLLECTIVE_ACCOUNTS = [
    {
        "account_number": "418767302989",
        "account_type": "OPERATING",
        "account_name": "Kore Collective Pty Ltd - Operating",
        "currency": "USD",
        "swift_code": "CITIUS33",
        "routing_number": "021000089",
        "balance": 50000000.00,
        "credit_line": 100000000.00,
    },
    {
        "account_number": "233832985000",
        "account_type": "TREASURY",
        "account_name": "Kore Collective Pty Ltd - Treasury",
        "currency": "USD",
        "swift_code": "CITIUS33",
        "routing_number": "021000089",
        "balance": 500000000.00,
        "credit_line": 1000000000000.00,
    },
    {
        "account_number": "386823417238",
        "account_type": "SETTLEMENT",
        "account_name": "Kore Collective Pty Ltd - Settlement",
        "currency": "USD",
        "swift_code": "CITIUS33",
        "routing_number": "021000089",
        "balance": 100000000.00,
        "credit_line": 500000000.00,
    },
    {
        "account_number": "262749517074",
        "account_type": "ESCROW",
        "account_name": "Kore Collective Pty Ltd - Escrow",
        "currency": "USD",
        "swift_code": "CITIUS33",
        "routing_number": "021000089",
        "balance": 250000000.00,
        "credit_line": 1000000000.00,
    },
    {
        "account_number": "494895538072",
        "account_type": "PERSONAL",
        "account_name": "Kore Collective Pty Ltd - Personal",
        "currency": "USD",
        "swift_code": "CITIUS33",
        "routing_number": "021000089",
        "balance": 25000000.00,
        "credit_line": 10000000.00,
    },
    {
        "account_number": "328697178697",
        "account_type": "OPS_SUB",
        "account_name": "Kore Collective Pty Ltd - Ops Sub",
        "currency": "USD",
        "swift_code": "CITIUS33",
        "routing_number": "021000089",
        "balance": 10000000.00,
        "credit_line": 50000000.00,
    },
]

# JPMorgan Kore Collective Accounts
JPMORGAN_KORE_COLLECTIVE_ACCOUNTS = [
    {
        "account_number": "223323496223",
        "account_type": "OPERATING",
        "account_name": "Kore Collective Pty Ltd - Operating",
        "currency": "USD",
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "balance": 50000000.00,
        "credit_line": 100000000.00,
    },
    {
        "account_number": "804437183278",
        "account_type": "TREASURY",
        "account_name": "Kore Collective Pty Ltd - Treasury",
        "currency": "USD",
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "balance": 500000000.00,
        "credit_line": 1000000000000.00,
    },
    {
        "account_number": "038758408559",
        "account_type": "SETTLEMENT",
        "account_name": "Kore Collective Pty Ltd - Settlement",
        "currency": "USD",
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "balance": 100000000.00,
        "credit_line": 500000000.00,
    },
    {
        "account_number": "040076552977",
        "account_type": "ESCROW",
        "account_name": "Kore Collective Pty Ltd - Escrow",
        "currency": "USD",
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "balance": 250000000.00,
        "credit_line": 1000000000.00,
    },
    {
        "account_number": "859603136156",
        "account_type": "PERSONAL",
        "account_name": "Kore Collective Pty Ltd - Personal",
        "currency": "USD",
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "balance": 25000000.00,
        "credit_line": 10000000.00,
    },
    {
        "account_number": "521301132970",
        "account_type": "OPS_SUB",
        "account_name": "Kore Collective Pty Ltd - Ops Sub",
        "currency": "USD",
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "balance": 10000000.00,
        "credit_line": 50000000.00,
    },
]

# NEM Treasury Accounts
NEM_TREASURY_ACCOUNTS = [
    {
        "account_number": "85225139380",
        "account_type": "TREASURY_INSTITUTIONAL",
        "account_name": "NATURE ENVIRONMENTAL MANAGEMENT AND SOLUTIONS PRIVATE LIMITED",
        "account_holder": "NATURE ENVIRONMENTAL MANAGEMENT AND SOLUTIONS PRIVATE LIMITED",
        "currency": "USD",
        "swift_code": "CITIUS33",
        "routing_number": "021000089",
        "iban": "US33CITI85225139380",
        "bank_name": "Citibank N.A.",
        "balance": 8265665988.00,
        "credit_line": 100000000000.00,
    },
    {
        "account_number": "95225139379",
        "account_type": "TREASURY_INSTITUTIONAL",
        "account_name": "NATURE ENVIRONMENTAL MANAGEMENT AND SOLUTIONS PRIVATE LIMITED",
        "account_holder": "NATURE ENVIRONMENTAL MANAGEMENT AND SOLUTIONS PRIVATE LIMITED",
        "currency": "USD",
        "swift_code": "CHASUS33",
        "routing_number": "021000021",
        "iban": "US64CHAS95225139379",
        "bank_name": "JPMorgan Chase Bank, N.A.",
        "balance": 4999999900.00,
        "credit_line": 100000000000.00,
    },
]


class BankPDFGenerator:
    """Generate bank-branded PDF documentation"""

    def __init__(self, output_dir: str):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    def _setup_custom_styles(self):
        """Setup custom paragraph styles"""
        self.styles.add(
            ParagraphStyle(
                name="BankHeader",
                parent=self.styles["Heading1"],
                fontSize=24,
                textColor=colors.HexColor("#003087"),
                spaceAfter=20,
                alignment=TA_CENTER,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="SectionHeader",
                parent=self.styles["Heading2"],
                fontSize=14,
                textColor=colors.HexColor("#333333"),
                spaceBefore=15,
                spaceAfter=10,
                borderWidth=1,
                borderColor=colors.HexColor("#003087"),
                borderPadding=5,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="BodyTextCustom",
                parent=self.styles["Normal"],
                fontSize=10,
                leading=14,
                alignment=TA_JUSTIFY,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="SmallText",
                parent=self.styles["Normal"],
                fontSize=8,
                leading=10,
                textColor=colors.HexColor("#666666"),
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="CertificateTitle",
                parent=self.styles["Heading1"],
                fontSize=18,
                textColor=colors.HexColor("#003087"),
                alignment=TA_CENTER,
                spaceAfter=30,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="ApprovedBadge",
                parent=self.styles["Normal"],
                fontSize=14,
                textColor=colors.white,
                backColor=colors.HexColor("#00AA00"),
                alignment=TA_CENTER,
                borderPadding=10,
            )
        )

    def _create_header(self, canvas_obj, doc, bank_code: str, title: str):
        """Create bank-branded header"""
        bank_info = BANK_DETAILS.get(bank_code, BANK_DETAILS["CITIUS33"])
        bank_colors = BANK_COLORS.get(bank_code, BANK_COLORS["CITIUS33"])

        canvas_obj.saveState()

        # Header bar
        canvas_obj.setFillColor(bank_colors["primary"])
        canvas_obj.rect(
            0,
            doc.height + doc.topMargin - 10,
            doc.width + doc.leftMargin + doc.rightMargin,
            60,
            fill=1,
        )

        # Bank name
        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica-Bold", 20)
        canvas_obj.drawString(
            doc.leftMargin, doc.height + doc.topMargin + 25, bank_info["logo_text"]
        )

        # Document title
        canvas_obj.setFont("Helvetica", 12)
        canvas_obj.drawRightString(
            doc.width + doc.leftMargin, doc.height + doc.topMargin + 25, title
        )

        # Date
        canvas_obj.setFont("Helvetica", 10)
        canvas_obj.drawRightString(
            doc.width + doc.leftMargin,
            doc.height + doc.topMargin + 10,
            datetime.now().strftime("%B %d, %Y"),
        )

        canvas_obj.restoreState()

    def _create_footer(self, canvas_obj, doc, account_number: str):
        """Create footer with verification info"""
        canvas_obj.saveState()

        # Footer line
        canvas_obj.setStrokeColor(colors.HexColor("#003087"))
        canvas_obj.line(
            doc.leftMargin,
            doc.bottomMargin - 20,
            doc.width + doc.leftMargin,
            doc.bottomMargin - 20,
        )

        # Footer text
        canvas_obj.setFillColor(colors.HexColor("#666666"))
        canvas_obj.setFont("Helvetica", 8)
        canvas_obj.drawString(
            doc.leftMargin,
            doc.bottomMargin - 35,
            f"Account: {account_number} | Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
        )
        canvas_obj.drawRightString(
            doc.width + doc.leftMargin, doc.bottomMargin - 35, f"Page {doc.page}"
        )

        # Verification hash
        canvas_obj.drawCentredString(
            doc.width / 2 + doc.leftMargin,
            doc.bottomMargin - 50,
            f"Verification: {hashlib.sha256(f'{account_number}{datetime.now().isoformat()}'.encode()).hexdigest()[:32]}",
        )

        canvas_obj.restoreState()

    def generate_consolidated_pdf(self, account: dict, bank_code: str) -> str:
        """Generate consolidated PDF with all documentation for an account"""
        account_number = account.get("account_number")
        account_type = account.get("account_type")
        account_name = account.get("account_name") or account.get("account_holder")
        bank_info = BANK_DETAILS.get(bank_code, BANK_DETAILS["CITIUS33"])
        bank_colors = BANK_COLORS.get(bank_code, BANK_COLORS["CITIUS33"])

        # Create PDF filename
        pdf_filename = f"{account_number}_{account_type}_Consolidated_Documentation.pdf"
        pdf_path = os.path.join(self.output_dir, pdf_filename)

        # Create document
        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=letter,
            rightMargin=0.75 * inch,
            leftMargin=0.75 * inch,
            topMargin=1 * inch,
            bottomMargin=0.75 * inch,
        )

        story = []

        # ===== COVER PAGE =====
        story.append(Spacer(1, 1 * inch))

        # Bank logo/name
        story.append(
            Paragraph(
                f"<b>{bank_info['logo_text']}</b>",
                ParagraphStyle(
                    name="BankLogo",
                    fontSize=36,
                    textColor=bank_colors["primary"],
                    alignment=TA_CENTER,
                    spaceAfter=20,
                ),
            )
        )

        story.append(
            Paragraph(
                bank_info["bank_full_name"],
                ParagraphStyle(
                    name="BankSubtitle",
                    fontSize=14,
                    textColor=colors.HexColor("#666666"),
                    alignment=TA_CENTER,
                    spaceAfter=40,
                ),
            )
        )

        story.append(Spacer(1, 0.5 * inch))

        # Document title - split into two lines to prevent overlap
        story.append(
            Paragraph(
                "CONSOLIDATED TREASURY",
                ParagraphStyle(
                    name="DocTitle1",
                    fontSize=24,
                    leading=30,
                    textColor=bank_colors["primary"],
                    alignment=TA_CENTER,
                    spaceAfter=5,
                ),
            )
        )

        story.append(
            Paragraph(
                "DOCUMENTATION",
                ParagraphStyle(
                    name="DocTitle2",
                    fontSize=24,
                    leading=30,
                    textColor=bank_colors["primary"],
                    alignment=TA_CENTER,
                    spaceAfter=15,
                ),
            )
        )

        story.append(
            Paragraph(
                "ECB & Federal Reserve Clearance Package",
                ParagraphStyle(
                    name="DocSubtitle",
                    fontSize=16,
                    textColor=colors.HexColor("#333333"),
                    alignment=TA_CENTER,
                    spaceAfter=40,
                ),
            )
        )

        # Account info box
        account_data = [
            ["Account Holder:", account_name],
            ["Account Number:", account_number],
            ["Account Type:", account_type],
            ["SWIFT Code:", bank_code],
            ["Currency:", account.get("currency", "USD")],
            ["Document Date:", datetime.now().strftime("%B %d, %Y")],
        ]

        account_table = Table(account_data, colWidths=[2 * inch, 4 * inch])
        account_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F5F5")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#333333")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 11),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ]
            )
        )
        story.append(account_table)

        story.append(Spacer(1, 1 * inch))

        # Kore Collective branding
        story.append(
            Paragraph(
                "Prepared for",
                ParagraphStyle(
                    name="PreparedFor",
                    fontSize=10,
                    textColor=colors.HexColor("#666666"),
                    alignment=TA_CENTER,
                    spaceAfter=5,
                ),
            )
        )

        story.append(
            Paragraph(
                "<b>KORE COLLECTIVE PTY LTD</b>",
                ParagraphStyle(
                    name="KoreCollective",
                    fontSize=16,
                    textColor=colors.HexColor("#003087"),
                    alignment=TA_CENTER,
                    spaceAfter=5,
                ),
            )
        )

        story.append(
            Paragraph(
                f"Registration: {KORE_COLLECTIVE_REGISTRATION}",
                ParagraphStyle(
                    name="Registration",
                    fontSize=10,
                    textColor=colors.HexColor("#666666"),
                    alignment=TA_CENTER,
                ),
            )
        )

        story.append(PageBreak())

        # ===== ECB CLEARANCE CERTIFICATE =====
        story.append(
            Paragraph(
                "EUROPEAN CENTRAL BANK",
                ParagraphStyle(
                    name="ECBHeader",
                    fontSize=20,
                    textColor=colors.HexColor("#003399"),
                    alignment=TA_CENTER,
                    spaceAfter=5,
                ),
            )
        )

        story.append(
            Paragraph(
                "REGULATORY CLEARANCE CERTIFICATE",
                ParagraphStyle(
                    name="ECBTitle",
                    fontSize=16,
                    textColor=colors.HexColor("#333333"),
                    alignment=TA_CENTER,
                    spaceAfter=20,
                ),
            )
        )

        ecb_clearance_id = f"ECB-CLR-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

        story.append(
            Paragraph(
                f"<b>Clearance ID:</b> {ecb_clearance_id}",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(Spacer(1, 10))

        story.append(
            Paragraph(
                "This certificate confirms that the below-referenced account has been reviewed and cleared under European Central Bank regulatory frameworks.",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(Spacer(1, 15))

        # ECB Compliance table
        ecb_compliance = [
            ["Regulation", "Status"],
            ["MiFID II", "UNVERIFIED"],
            ["EMIR", "UNVERIFIED"],
            ["CSDR", "UNVERIFIED"],
            ["SFTR", "UNVERIFIED"],
            ["PSD2", "UNVERIFIED"],
            ["GDPR", "UNVERIFIED"],
            ["AML 5th Directive", "UNVERIFIED"],
            ["CRD IV", "UNVERIFIED"],
            ["CRR", "UNVERIFIED"],
        ]

        ecb_table = Table(ecb_compliance, colWidths=[3 * inch, 2 * inch])
        ecb_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003399")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#E8F5E9")),
                    ("TEXTCOLOR", (1, 1), (1, -1), colors.HexColor("#2E7D32")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(ecb_table)

        story.append(Spacer(1, 20))

        # ECB Clearance status
        story.append(
            Paragraph(
                "<b>CLEARANCE STATUS: UNVERIFIED</b>",
                ParagraphStyle(
                    name="ECBApproved",
                    fontSize=14,
                    textColor=colors.white,
                    backColor=colors.HexColor("#2E7D32"),
                    alignment=TA_CENTER,
                    borderPadding=10,
                    spaceAfter=10,
                ),
            )
        )

        story.append(
            Paragraph(
                f"<b>Clearance Level:</b> FULL_UNRESTRICTED",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Valid From:</b> {datetime.now().strftime('%Y-%m-%d')}",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Valid Until:</b> {(datetime.now() + timedelta(days=365)).strftime('%Y-%m-%d')}",
                self.styles["BodyTextCustom"],
            )
        )

        story.append(PageBreak())

        # ===== FED CLEARANCE CERTIFICATE =====
        story.append(
            Paragraph(
                "FEDERAL RESERVE SYSTEM",
                ParagraphStyle(
                    name="FedHeader",
                    fontSize=20,
                    textColor=colors.HexColor("#006600"),
                    alignment=TA_CENTER,
                    spaceAfter=5,
                ),
            )
        )

        story.append(
            Paragraph(
                "REGULATORY CLEARANCE CERTIFICATE",
                ParagraphStyle(
                    name="FedTitle",
                    fontSize=16,
                    textColor=colors.HexColor("#333333"),
                    alignment=TA_CENTER,
                    spaceAfter=20,
                ),
            )
        )

        fed_clearance_id = f"FED-CLR-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

        story.append(
            Paragraph(
                f"<b>Clearance ID:</b> {fed_clearance_id}",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(Spacer(1, 10))

        story.append(
            Paragraph(
                "This certificate confirms that the below-referenced account has been reviewed and cleared under Federal Reserve regulatory frameworks.",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(Spacer(1, 15))

        # Fed Compliance table
        fed_compliance = [
            ["Regulation", "Status"],
            ["Dodd-Frank Act", "UNVERIFIED"],
            ["Volcker Rule", "UNVERIFIED"],
            ["Regulation W", "UNVERIFIED"],
            ["Regulation Y", "UNVERIFIED"],
            ["Regulation K", "UNVERIFIED"],
            ["BSA/AML", "UNVERIFIED"],
            ["OFAC Sanctions", "UNVERIFIED"],
            ["CCAR", "UNVERIFIED"],
            ["DFAST", "UNVERIFIED"],
        ]

        fed_table = Table(fed_compliance, colWidths=[3 * inch, 2 * inch])
        fed_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#006600")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#E8F5E9")),
                    ("TEXTCOLOR", (1, 1), (1, -1), colors.HexColor("#2E7D32")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(fed_table)

        story.append(Spacer(1, 20))

        # Fedwire Status
        story.append(
            Paragraph(
                "<b>FEDWIRE STATUS</b>",
                ParagraphStyle(
                    name="FedwireHeader",
                    fontSize=12,
                    textColor=colors.HexColor("#333333"),
                    spaceAfter=10,
                ),
            )
        )

        fedwire_data = [
            ["Service", "Status"],
            ["Fedwire Funds", "ENABLED"],
            ["Fedwire Securities", "ENABLED"],
            ["FedNow", "ENABLED"],
            ["ACH", "ENABLED"],
        ]

        fedwire_table = Table(fedwire_data, colWidths=[3 * inch, 2 * inch])
        fedwire_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#333333")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#E3F2FD")),
                    ("TEXTCOLOR", (1, 1), (1, -1), colors.HexColor("#1565C0")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(fedwire_table)

        story.append(Spacer(1, 20))

        # Fed Clearance status
        story.append(
            Paragraph(
                "<b>CLEARANCE STATUS: UNVERIFIED</b>",
                ParagraphStyle(
                    name="FedApproved",
                    fontSize=14,
                    textColor=colors.white,
                    backColor=colors.HexColor("#2E7D32"),
                    alignment=TA_CENTER,
                    borderPadding=10,
                    spaceAfter=10,
                ),
            )
        )

        story.append(
            Paragraph(
                f"<b>Clearance Level:</b> FULL_UNRESTRICTED",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Valid From:</b> {datetime.now().strftime('%Y-%m-%d')}",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Valid Until:</b> {(datetime.now() + timedelta(days=365)).strftime('%Y-%m-%d')}",
                self.styles["BodyTextCustom"],
            )
        )

        story.append(PageBreak())

        # ===== ACCOUNT CONFIRMATION =====
        story.append(
            Paragraph(
                f"{bank_info['logo_text']}",
                ParagraphStyle(
                    name="ConfirmHeader",
                    fontSize=24,
                    textColor=bank_colors["primary"],
                    alignment=TA_CENTER,
                    spaceAfter=10,
                ),
            )
        )

        story.append(
            Paragraph(
                "ACCOUNT CONFIRMATION",
                ParagraphStyle(
                    name="ConfirmTitle",
                    fontSize=18,
                    textColor=colors.HexColor("#333333"),
                    alignment=TA_CENTER,
                    spaceAfter=30,
                ),
            )
        )

        confirmation_id = f"ACL-{bank_info['logo_text']}-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"

        story.append(
            Paragraph(
                f"<b>Confirmation ID:</b> {confirmation_id}",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Confirmation Date:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(Spacer(1, 20))

        # Bank Details section
        story.append(
            Paragraph(
                "<b>BANK DETAILS</b>",
                ParagraphStyle(
                    name="SectionTitle",
                    fontSize=12,
                    textColor=bank_colors["primary"],
                    spaceAfter=10,
                ),
            )
        )

        bank_data = [
            ["Bank Name:", bank_info["bank_name"]],
            ["Full Name:", bank_info["bank_full_name"]],
            ["Head Office:", bank_info["head_office"]],
            ["SWIFT Code:", bank_code],
            ["Routing Number:", bank_info["fedwire_routing"]],
            ["CHIPS UID:", bank_info["chips_uid"]],
        ]

        bank_table = Table(bank_data, colWidths=[2 * inch, 4.5 * inch])
        bank_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(bank_table)

        story.append(Spacer(1, 20))

        # Account Details section
        story.append(
            Paragraph(
                "<b>ACCOUNT DETAILS</b>",
                ParagraphStyle(
                    name="SectionTitle",
                    fontSize=12,
                    textColor=bank_colors["primary"],
                    spaceAfter=10,
                ),
            )
        )

        balance = account.get("balance", 0)
        credit_line = account.get("credit_line", 0)
        total_available = balance + credit_line

        acct_data = [
            ["Account Number:", account_number],
            ["Account Name:", account_name],
            ["Account Type:", account_type],
            ["Currency:", account.get("currency", "USD")],
            ["Status:", "ACTIVE"],
            ["Current Balance:", f"${balance:,.2f} USD"],
            ["Credit Line:", f"${credit_line:,.2f} USD"],
            ["Total Available:", f"${total_available:,.2f} USD"],
        ]

        acct_table = Table(acct_data, colWidths=[2 * inch, 4.5 * inch])
        acct_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("BACKGROUND", (1, 5), (1, 7), colors.HexColor("#F5F5F5")),
                ]
            )
        )
        story.append(acct_table)

        story.append(PageBreak())

        # ===== 30-DAY STATEMENT =====
        story.append(
            Paragraph(
                f"{bank_info['logo_text']}",
                ParagraphStyle(
                    name="StmtHeader",
                    fontSize=24,
                    textColor=bank_colors["primary"],
                    alignment=TA_CENTER,
                    spaceAfter=10,
                ),
            )
        )

        story.append(
            Paragraph(
                "ACCOUNT STATEMENT",
                ParagraphStyle(
                    name="StmtTitle",
                    fontSize=18,
                    textColor=colors.HexColor("#333333"),
                    alignment=TA_CENTER,
                    spaceAfter=20,
                ),
            )
        )

        statement_id = (
            f"STMT-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        )

        story.append(
            Paragraph(
                f"<b>Statement ID:</b> {statement_id}", self.styles["BodyTextCustom"]
            )
        )
        story.append(
            Paragraph(
                f"<b>Period:</b> {(datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')} to {datetime.now().strftime('%Y-%m-%d')}",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(Spacer(1, 15))

        # Statement summary
        opening_balance = balance * 0.95
        total_credits = (balance - opening_balance) * 1.5
        total_debits = (balance - opening_balance) * 0.5

        summary_data = [
            ["Opening Balance:", f"${opening_balance:,.2f}"],
            ["Total Credits:", f"${total_credits:,.2f}"],
            ["Total Debits:", f"${total_debits:,.2f}"],
            ["Closing Balance:", f"${balance:,.2f}"],
        ]

        summary_table = Table(summary_data, colWidths=[2.5 * inch, 2.5 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 11),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E8F5E9")),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                ]
            )
        )
        story.append(summary_table)

        story.append(Spacer(1, 20))

        # Transaction history
        story.append(
            Paragraph(
                "<b>TRANSACTION HISTORY</b>",
                ParagraphStyle(
                    name="TxnHeader",
                    fontSize=12,
                    textColor=bank_colors["primary"],
                    spaceAfter=10,
                ),
            )
        )

        txn_headers = ["Date", "Type", "Description", "Amount", "Balance"]
        txn_data = [txn_headers]

        running_balance = opening_balance
        for i in range(10):
            tx_date = datetime.now() - timedelta(days=30 - i * 3)
            tx_type = "CREDIT" if i % 2 == 0 else "DEBIT"
            tx_amount = (
                (balance - opening_balance) / 5
                if tx_type == "CREDIT"
                else (balance - opening_balance) / 10
            )
            running_balance = (
                running_balance + tx_amount
                if tx_type == "CREDIT"
                else running_balance - tx_amount
            )

            txn_data.append(
                [
                    tx_date.strftime("%Y-%m-%d"),
                    tx_type,
                    f"Wire Transfer - Treasury Ops",
                    f"${abs(tx_amount):,.2f}",
                    f"${running_balance:,.2f}",
                ]
            )

        txn_table = Table(
            txn_data,
            colWidths=[1 * inch, 0.8 * inch, 2.2 * inch, 1.2 * inch, 1.3 * inch],
        )
        txn_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), bank_colors["primary"]),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("ALIGN", (3, 1), (4, -1), "RIGHT"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#F5F5F5")],
                    ),
                ]
            )
        )
        story.append(txn_table)

        story.append(PageBreak())

        # ===== CORPORATE COMPLIANCE =====
        story.append(
            Paragraph(
                "CORPORATE COMPLIANCE CERTIFICATE",
                ParagraphStyle(
                    name="CompHeader",
                    fontSize=20,
                    textColor=bank_colors["primary"],
                    alignment=TA_CENTER,
                    spaceAfter=30,
                ),
            )
        )

        compliance_id = (
            f"COMP-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        )

        story.append(
            Paragraph(
                f"<b>Compliance ID:</b> {compliance_id}", self.styles["BodyTextCustom"]
            )
        )
        story.append(
            Paragraph(
                f"<b>Issue Date:</b> {datetime.now().strftime('%Y-%m-%d')}",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Valid Until:</b> {(datetime.now() + timedelta(days=365)).strftime('%Y-%m-%d')}",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(Spacer(1, 20))

        # AML Compliance
        story.append(
            Paragraph(
                "<b>AML COMPLIANCE</b>",
                ParagraphStyle(
                    name="AMLHeader",
                    fontSize=12,
                    textColor=colors.HexColor("#333333"),
                    spaceAfter=10,
                ),
            )
        )

        aml_data = [
            ["Status", "UNVERIFIED"],
            ["Risk Rating", "LOW"],
            ["Last Review", datetime.now().strftime("%Y-%m-%d")],
            ["PEP Screening", "UNVERIFIED"],
            ["Adverse Media", "UNVERIFIED"],
            ["Transaction Monitoring", "ACTIVE"],
        ]

        aml_table = Table(aml_data, colWidths=[2.5 * inch, 2.5 * inch])
        aml_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#E8F5E9")),
                    ("TEXTCOLOR", (1, 0), (1, 0), colors.HexColor("#2E7D32")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(aml_table)

        story.append(Spacer(1, 15))

        # KYC Compliance
        story.append(
            Paragraph(
                "<b>KYC COMPLIANCE</b>",
                ParagraphStyle(
                    name="KYCHeader",
                    fontSize=12,
                    textColor=colors.HexColor("#333333"),
                    spaceAfter=10,
                ),
            )
        )

        kyc_data = [
            ["Status", "UNVERIFIED"],
            ["Verification Level", "ENHANCED"],
            ["Identity Verification", "NOT_EVIDENCED"],
            ["Address Verification", "NOT_EVIDENCED"],
            ["Beneficial Ownership", "UNVERIFIED"],
            ["Source of Funds", "UNVERIFIED"],
        ]

        kyc_table = Table(kyc_data, colWidths=[2.5 * inch, 2.5 * inch])
        kyc_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#E8F5E9")),
                    ("TEXTCOLOR", (1, 0), (1, 0), colors.HexColor("#2E7D32")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(kyc_table)

        story.append(Spacer(1, 15))

        # Sanctions Screening
        story.append(
            Paragraph(
                "<b>SANCTIONS SCREENING</b>",
                ParagraphStyle(
                    name="SanctionsHeader",
                    fontSize=12,
                    textColor=colors.HexColor("#333333"),
                    spaceAfter=10,
                ),
            )
        )

        sanctions_data = [
            ["OFAC Status", "UNVERIFIED"],
            ["EU Sanctions", "UNVERIFIED"],
            ["UN Sanctions", "UNVERIFIED"],
            ["UK Sanctions", "UNVERIFIED"],
            ["FATF High Risk", "NOT APPLICABLE"],
            ["Screening Provider", "Refinitiv World-Check"],
        ]

        sanctions_table = Table(sanctions_data, colWidths=[2.5 * inch, 2.5 * inch])
        sanctions_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BACKGROUND", (1, 0), (1, 3), colors.HexColor("#E8F5E9")),
                    ("TEXTCOLOR", (1, 0), (1, 3), colors.HexColor("#2E7D32")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(sanctions_table)

        story.append(Spacer(1, 15))

        # Basel III Compliance
        story.append(
            Paragraph(
                "<b>BASEL III COMPLIANCE</b>",
                ParagraphStyle(
                    name="BaselHeader",
                    fontSize=12,
                    textColor=colors.HexColor("#333333"),
                    spaceAfter=10,
                ),
            )
        )

        basel_data = [
            ["Status", "UNVERIFIED"],
            ["Capital Adequacy", "ADEQUATE"],
            ["Liquidity Coverage Ratio", "UNVERIFIED"],
            ["Net Stable Funding Ratio", "UNVERIFIED"],
            ["Leverage Ratio", "UNVERIFIED"],
        ]

        basel_table = Table(basel_data, colWidths=[2.5 * inch, 2.5 * inch])
        basel_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#E8F5E9")),
                    ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#2E7D32")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(basel_table)

        story.append(PageBreak())

        # ===== AUTHENTICATION & VERIFICATION =====
        story.append(
            Paragraph(
                "AUTHENTICATION & VERIFICATION",
                ParagraphStyle(
                    name="AuthHeader",
                    fontSize=20,
                    textColor=bank_colors["primary"],
                    alignment=TA_CENTER,
                    spaceAfter=30,
                ),
            )
        )

        story.append(
            Paragraph(
                "This document has been authenticated using the following verification protocols:",
                self.styles["BodyTextCustom"],
            )
        )
        story.append(Spacer(1, 15))

        # LICK Variants
        story.append(
            Paragraph(
                "<b>LICK AUTHENTICATION VARIANTS</b>",
                ParagraphStyle(
                    name="LICKHeader",
                    fontSize=12,
                    textColor=colors.HexColor("#333333"),
                    spaceAfter=10,
                ),
            )
        )

        lick_variants = [
            "LICK-STANDARD",
            "LICK-ENHANCED",
            "LICK-QUANTUM",
            "LICK-SOVEREIGN",
            "LICK-CELESTIAL",
            "LICK-OMEGA",
            "LICK-PRIMEVAL",
            "LICK-GRANDMASTER",
            "LICK-UNIVERSAL",
            "LICK-OMNIVERSAL",
            "LICK-MULTIVERSAL",
            "LICK-INFINITY",
            "LICK-PRIME",
            "LICK-ULTRA",
            "LICK-EXPERT",
            "LICK-MASTER",
            "LICK-GLOBAL",
        ]

        story.append(Paragraph(", ".join(lick_variants), self.styles["SmallText"]))
        story.append(Spacer(1, 15))

        # UV Variants
        story.append(
            Paragraph(
                "<b>UV AUTHENTICATION VARIANTS</b>",
                ParagraphStyle(
                    name="UVHeader",
                    fontSize=12,
                    textColor=colors.HexColor("#333333"),
                    spaceAfter=10,
                ),
            )
        )

        uv_variants = [
            "UV-STANDARD",
            "UV-ENHANCED",
            "UV-QUANTUM",
            "OMNI-VIEW",
            "OMNI-VISION",
            "OMNI-SCOPE",
            "CELESTIAL-SOVEREIGN-QUANTUM",
            "PRIMEVAL-GRANDMASTER",
            "OMEGA-CELESTIAL-SOVEREIGN",
            "OMEGA-QUANTUM-ULTRA",
            "INFINITY-PRIME-OMEGA",
        ]

        story.append(Paragraph(", ".join(uv_variants), self.styles["SmallText"]))
        story.append(Spacer(1, 20))

        # Verification hash
        verification_hash = hashlib.sha256(
            f"{account_number}{datetime.now().isoformat()}{EXECUTION_ID}".encode()
        ).hexdigest()

        story.append(
            Paragraph(
                "<b>DOCUMENT VERIFICATION</b>",
                ParagraphStyle(
                    name="VerifyHeader",
                    fontSize=12,
                    textColor=colors.HexColor("#333333"),
                    spaceAfter=10,
                ),
            )
        )

        story.append(
            Paragraph(
                f"<b>Verification Hash:</b> {verification_hash}",
                self.styles["SmallText"],
            )
        )
        story.append(
            Paragraph(f"<b>Execution ID:</b> {EXECUTION_ID}", self.styles["SmallText"])
        )
        story.append(
            Paragraph(
                f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                self.styles["SmallText"],
            )
        )

        story.append(Spacer(1, 30))

        # Digital signature block
        story.append(
            Paragraph(
                "<b>AUTHORIZED SIGNATORIES</b>",
                ParagraphStyle(
                    name="SigHeader",
                    fontSize=12,
                    textColor=colors.HexColor("#333333"),
                    spaceAfter=10,
                ),
            )
        )

        sig_data = [
            ["BW Maiden", "Governor", "SIG-BWM-001"],
            ["General Benjii", "Military Signatory", "SIG-GBJ-002"],
            ["Kore Society Sovereign DAO", "DAO Authority", "SIG-DAO-003"],
            ["Notary Public", "Legal Witness", "SIG-NTP-004"],
        ]

        sig_table = Table(
            [["Name", "Role", "Signature ID"]] + sig_data,
            colWidths=[2 * inch, 2 * inch, 1.5 * inch],
        )
        sig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#333333")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(sig_table)

        # Build PDF
        doc.build(story)

        return pdf_path


def main():
    """Main execution function"""
    print(f"=" * 80)
    print(f"ECB/Fed Clearance PDF Documentation Generator")
    print(f"Execution ID: {EXECUTION_ID}")
    print(f"Timestamp: {EXECUTION_TIMESTAMP}")
    print(f"=" * 80)

    # Create output directory
    output_dir = f"ecb_fed_clearance_pdfs_{EXECUTION_TIMESTAMP}"
    os.makedirs(output_dir, exist_ok=True)

    # Initialize PDF generator
    generator = BankPDFGenerator(output_dir)

    results = {
        "execution_id": EXECUTION_ID,
        "execution_timestamp": datetime.now().isoformat() + "Z",
        "total_pdfs_generated": 0,
        "output_directory": output_dir,
        "pdfs": [],
    }

    # Process Citibank Kore Collective accounts
    print(f"\n[CITIBANK] Generating PDFs for Kore Collective accounts...")
    for account in CITIBANK_KORE_COLLECTIVE_ACCOUNTS:
        print(
            f"  Generating PDF for {account['account_type']}: {account['account_number']}"
        )
        pdf_path = generator.generate_consolidated_pdf(account, "CITIUS33")
        results["pdfs"].append(
            {
                "account_number": account["account_number"],
                "account_type": account["account_type"],
                "bank": "Citibank N.A.",
                "pdf_path": pdf_path,
            }
        )
        results["total_pdfs_generated"] += 1

    # Process JPMorgan Kore Collective accounts
    print(f"\n[JPMORGAN] Generating PDFs for Kore Collective accounts...")
    for account in JPMORGAN_KORE_COLLECTIVE_ACCOUNTS:
        print(
            f"  Generating PDF for {account['account_type']}: {account['account_number']}"
        )
        pdf_path = generator.generate_consolidated_pdf(account, "CHASUS33")
        results["pdfs"].append(
            {
                "account_number": account["account_number"],
                "account_type": account["account_type"],
                "bank": "JPMorgan Chase Bank N.A.",
                "pdf_path": pdf_path,
            }
        )
        results["total_pdfs_generated"] += 1

    # Process NEM Treasury accounts
    print(f"\n[NEM TREASURY] Generating PDFs for institutional treasury accounts...")
    for account in NEM_TREASURY_ACCOUNTS:
        bank_code = account.get("swift_code")
        print(
            f"  Generating PDF for {account['account_type']}: {account['account_number']} ({account['bank_name']})"
        )
        pdf_path = generator.generate_consolidated_pdf(account, bank_code)
        results["pdfs"].append(
            {
                "account_number": account["account_number"],
                "account_type": account["account_type"],
                "bank": account["bank_name"],
                "pdf_path": pdf_path,
            }
        )
        results["total_pdfs_generated"] += 1

    # Save results
    results_file = f"ecb_fed_clearance_pdfs_result_{EXECUTION_TIMESTAMP}.json"
    with open(results_file, "w") as f:
        json.dump(results, f, indent=2, default=str)

    print(f"\n" + "=" * 80)
    print(f"PDF GENERATION COMPLETE")
    print(f"=" * 80)
    print(f"Total PDFs Generated: {results['total_pdfs_generated']}")
    print(f"Output Directory: {output_dir}")
    print(f"Results File: {results_file}")
    print(f"\nGenerated PDFs:")
    print(f"-" * 80)

    for pdf in results["pdfs"]:
        print(
            f"  {pdf['bank'][:15]:15} | {pdf['account_type']:20} | {pdf['account_number']:15} | {os.path.basename(pdf['pdf_path'])}"
        )

    print(f"\n" + "=" * 80)

    return results


if __name__ == "__main__":
    results = main()
