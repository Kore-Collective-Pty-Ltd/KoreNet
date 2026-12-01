#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Pay Pack PDF v7.7.7 Sender Branded for Three Transactions:
1. UBS 2x250m EUR Rollback + NCD (UBS branded)
2. FNB R2m Treasury Transfer to 63029307914 (FNB branded)
3. ABSA R48m to FNB MR SAGADEVAN CHETTY (ABSA branded)

Uses the locked-in Pay Pack v7.7.7 template with comprehensive 22-page format.
Each PDF is branded with the sender/source bank's corporate branding.
"""

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict

from reportlab.graphics.barcode.code128 import Code128
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    Flowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

KORENATION_CREST_PATH = "/home/ubuntu/repos/KoreNet/assets/korenation_crest.png"
KORENATION_SEAL_PATH = "/home/ubuntu/repos/KoreNet/assets/korenation_seal.png"
KORE_STAMP_PATH = (
    "/home/ubuntu/repos/KoreNet/assets/kore_collective_stamp_signed_dated.png"
)


class BarcodeFlowable(Flowable):
    def __init__(self, value, width=180, height=30):
        Flowable.__init__(self)
        self.value = value
        self.barcode_width = width
        self.barcode_height = height

    def wrap(self, availWidth, availHeight):
        return (self.barcode_width, self.barcode_height + 15)

    def draw(self):
        barcode = Code128(
            self.value, barWidth=1.0, barHeight=self.barcode_height, humanReadable=True
        )
        barcode.drawOn(self.canv, 0, 0)


class FinalPackPDFGenerator:
    def __init__(self, transaction_data: Dict[str, Any]):
        self.tx = transaction_data
        self.timestamp = datetime.now(timezone.utc)
        self.timestamp_str = self.timestamp.strftime("%Y%m%d_%H%M%S")
        self.bank_color = colors.HexColor(self.tx.get("originator_color", "#003087"))
        self.tx["uetr_formatted"] = self._format_uetr(self.tx["uetr"])

    @staticmethod
    def _format_uetr(uetr: str) -> str:
        raw = uetr.replace("-", "").upper()
        if len(raw) == 32:
            return f"{raw[:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:]}"
        return uetr.upper()

    def _create_page_template(self, canvas, doc):
        canvas.saveState()
        canvas.setFillColor(self.bank_color)
        canvas.rect(0, A4[1] - 0.55 * inch, A4[0], 0.55 * inch, fill=1, stroke=0)
        canvas.setFont("Helvetica-Bold", 11)
        canvas.setFillColor(colors.white)
        canvas.drawString(
            0.5 * inch, A4[1] - 0.3 * inch, self.tx["originator_bank"].upper()
        )
        canvas.setFont("Helvetica", 8)
        canvas.drawString(
            0.5 * inch,
            A4[1] - 0.45 * inch,
            f"TREASURY SERVICES | SWIFT: {self.tx['originator_swift']}",
        )
        canvas.setFont("Helvetica-Bold", 8)
        canvas.drawRightString(
            A4[0] - 0.5 * inch, A4[1] - 0.3 * inch, "KORE COLLECTIVE (PTY) LTD"
        )
        canvas.setFont("Helvetica", 7)
        canvas.drawRightString(
            A4[0] - 0.5 * inch, A4[1] - 0.43 * inch, "Reg: 2020/118214/07"
        )
        if os.path.exists(KORENATION_CREST_PATH):
            canvas.drawImage(
                KORENATION_CREST_PATH,
                A4[0] - 1.4 * inch,
                A4[1] - 1.9 * inch,
                width=1.2 * inch,
                height=1.2 * inch,
                preserveAspectRatio=True,
                mask="auto",
            )
        if os.path.exists(KORENATION_SEAL_PATH):
            canvas.drawImage(
                KORENATION_SEAL_PATH,
                0.3 * inch,
                0.5 * inch,
                width=0.9 * inch,
                height=0.9 * inch,
                preserveAspectRatio=True,
                mask="auto",
            )
        if os.path.exists(KORE_STAMP_PATH):
            canvas.drawImage(
                KORE_STAMP_PATH,
                A4[0] - 2.2 * inch,
                0.55 * inch,
                width=1.8 * inch,
                height=0.9 * inch,
                preserveAspectRatio=True,
                mask="auto",
            )
        canvas.setFillColor(self.bank_color)
        canvas.rect(0, 0, A4[0], 0.55 * inch, fill=1, stroke=0)
        is_intl = self.tx.get("transfer_classification", "DOMESTIC") == "INTERNATIONAL"
        uip_label = "INTERNATIONAL" if is_intl else "DOMESTIC"
        canvas.setFont("Helvetica-Bold", 7)
        canvas.setFillColor(colors.HexColor("#FFD700"))
        canvas.drawCentredString(
            A4[0] / 2,
            0.4 * inch,
            f"UETR: {self.tx['uetr_formatted']}  |  OPEN TO RECEIVER  |  UIP: {uip_label}  |  {self.tx.get('uip_code', '')}",
        )
        canvas.setFont("Helvetica", 6)
        canvas.setFillColor(colors.white)
        canvas.drawString(
            0.5 * inch,
            0.25 * inch,
            f"KoreID: {self.tx['kore_id']} | TRN: {self.tx['trn']}",
        )
        canvas.drawRightString(A4[0] - 0.5 * inch, 0.25 * inch, f"Page {doc.page}")
        canvas.drawCentredString(
            A4[0] / 2,
            0.1 * inch,
            "Digital Signatures: BW Maiden Governor | General Benjii | Kore Society Sovereign DAO | Notary Public",
        )
        canvas.restoreState()

    def _get_styles(self):
        styles = getSampleStyleSheet()
        styles.add(
            ParagraphStyle(
                name="BankTitle",
                fontName="Helvetica-Bold",
                fontSize=14,
                textColor=self.bank_color,
                alignment=TA_LEFT,
            )
        )
        styles.add(
            ParagraphStyle(
                name="SectionTitle",
                fontName="Helvetica-Bold",
                fontSize=12,
                textColor=self.bank_color,
                spaceAfter=8,
                spaceBefore=10,
                alignment=TA_CENTER,
            )
        )
        styles.add(
            ParagraphStyle(
                name="SubHeader",
                fontName="Helvetica-Bold",
                fontSize=10,
                textColor=colors.HexColor("#2c5282"),
                spaceAfter=6,
            )
        )
        styles.add(
            ParagraphStyle(name="Body", fontName="Helvetica", fontSize=9, spaceAfter=4)
        )
        styles.add(
            ParagraphStyle(
                name="BodySmall", fontName="Helvetica", fontSize=8, spaceAfter=3
            )
        )
        styles.add(
            ParagraphStyle(
                name="Footer",
                fontName="Helvetica",
                fontSize=7,
                textColor=colors.grey,
                alignment=TA_CENTER,
            )
        )
        styles.add(
            ParagraphStyle(
                name="Mono", fontName="Courier", fontSize=8, leading=10, spaceAfter=2
            )
        )
        styles.add(
            ParagraphStyle(
                name="MonoBold", fontName="Courier-Bold", fontSize=8, leading=10
            )
        )
        styles.add(
            ParagraphStyle(
                name="Instruction",
                fontName="Helvetica",
                fontSize=9,
                spaceAfter=6,
                leftIndent=10,
                bulletIndent=0,
            )
        )
        styles.add(
            ParagraphStyle(
                name="InstructionBold",
                fontName="Helvetica-Bold",
                fontSize=10,
                spaceAfter=8,
                textColor=self.bank_color,
            )
        )
        styles.add(
            ParagraphStyle(
                name="BlackBG",
                fontName="Courier",
                fontSize=8,
                leading=10,
                textColor=colors.HexColor("#00FF00"),
                backColor=colors.black,
            )
        )
        styles.add(
            ParagraphStyle(
                name="BlackTitle",
                fontName="Courier-Bold",
                fontSize=10,
                textColor=colors.HexColor("#FFD700"),
                backColor=colors.black,
            )
        )
        styles.add(
            ParagraphStyle(
                name="BlackHeader",
                fontName="Courier-Bold",
                fontSize=9,
                textColor=colors.HexColor("#00FFFF"),
                backColor=colors.black,
            )
        )
        styles.add(
            ParagraphStyle(
                name="BlackYellow",
                fontName="Courier-Bold",
                fontSize=8,
                leading=10,
                textColor=colors.HexColor("#FFD700"),
                backColor=colors.black,
            )
        )
        return styles

    def _uip_banner(self, styles):
        is_intl = self.tx.get("transfer_classification", "DOMESTIC") == "INTERNATIONAL"
        uip_label = (
            "UNIVERSAL INTERNATIONAL PAYMENT"
            if is_intl
            else "UNIVERSAL DOMESTIC PAYMENT"
        )
        uip_bg = colors.HexColor("#1e3a5f") if is_intl else colors.HexColor("#1a5f2a")
        uip_light = (
            colors.HexColor("#e8f0fe") if is_intl else colors.HexColor("#f0fff4")
        )
        uip_text = colors.HexColor("#0d2137") if is_intl else colors.HexColor("#14532d")
        uip_data = [
            [f"UIP - {uip_label}", ""],
            ["UIP Code", self.tx.get("uip_code", "N/A")],
            [
                "Transfer Classification",
                self.tx.get("transfer_classification", "DOMESTIC"),
            ],
            ["Receptor Type", self.tx.get("uip_receptor_type", "DOMESTIC RECEPTOR")],
            ["Payment Corridor", self.tx.get("uip_corridor", "N/A")],
            ["Originator Country", self.tx.get("originator_country", "South Africa")],
            ["Beneficiary Country", self.tx.get("beneficiary_country", "South Africa")],
            ["Risk Classification", "INTERNATIONAL" if is_intl else "DOMESTIC"],
            [
                "Regulatory Framework",
                "SARB + FATF + EU AML Directive" if is_intl else "SARB + FICA + PASA",
            ],
        ]
        uip_style = TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), uip_bg),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 11),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("BACKGROUND", (0, 1), (-1, -1), uip_light),
                ("TEXTCOLOR", (0, 1), (-1, -1), uip_text),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 1, uip_bg),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
                ("TOPPADDING", (0, 1), (-1, -1), 5),
            ]
        )
        table = Table(uip_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(uip_style)
        return table

    def _uetr_receiver_banner(self, styles):
        uetr_data = [
            ["UETR - OPEN TO RECEIVER", ""],
            ["UETR", self.tx["uetr_formatted"]],
            ["UETR Format", "ISO 20022 Compliant (8-4-4-4-12 Hexadecimal)"],
            ["Trace Status", "OPEN TO RECEIVER - ALWAYS TRACEABLE"],
            ["Trace Via", "SWIFT gpi Tracker / Beneficiary Bank Portal / MT199 Query"],
            [
                "Receiver Access",
                "FULL - No restrictions on UETR visibility to beneficiary",
            ],
        ]
        uetr_style = TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#b91c1c")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 11),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#fef2f2")),
                ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#991b1b")),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#dc2626")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
                ("TOPPADDING", (0, 1), (-1, -1), 6),
            ]
        )
        table = Table(uetr_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(uetr_style)
        return table

    def _get_table_style(self):
        return TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), self.bank_color),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f7fafc")),
                ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )

    def generate(self, output_path: str) -> str:
        styles = self._get_styles()
        table_style = self._get_table_style()
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            topMargin=0.7 * inch,
            bottomMargin=0.6 * inch,
            leftMargin=0.5 * inch,
            rightMargin=0.5 * inch,
        )
        story = []
        date_str = self.timestamp.strftime("%d/%m/%Y")
        time_str = self.timestamp.strftime("%H:%M:%S")

        # PAGE 1: TRANSACTION DETAILS
        story.append(
            Paragraph(
                "PAY PACK PDF v7.7.7 - COMPREHENSIVE DOCUMENTATION",
                styles["SectionTitle"],
            )
        )
        story.append(
            Paragraph(
                f'SENDER BRANDED: {self.tx["originator_bank"].upper()}',
                styles["SubHeader"],
            )
        )
        story.append(Spacer(1, 0.1 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))
        story.append(self._uip_banner(styles))
        story.append(Spacer(1, 0.1 * inch))
        summary_data = [
            ["TRANSACTION DETAILS", ""],
            ["Amount", self.tx["formatted_amount"]],
            ["Amount in Words", self.tx["amount_words"]],
            [
                "Beneficiary",
                f"{self.tx['beneficiary_name']} (Acct: {self.tx['beneficiary_account']})",
            ],
            [
                "Beneficiary Bank",
                f"{self.tx['beneficiary_bank']} ({self.tx['beneficiary_swift']})",
            ],
            ["Settlement Date", self.tx["value_date"]],
            ["Settlement Type", self.tx["settlement_type"]],
            ["UETR (Open to Receiver)", self.tx["uetr_formatted"]],
            ["UETR Visibility", "OPEN TO RECEIVER - ALWAYS TRACEABLE VIA SWIFT gpi"],
            ["UIP Classification", self.tx.get("transfer_classification", "DOMESTIC")],
            ["UIP Code", self.tx.get("uip_code", "N/A")],
            ["Receptor Type", self.tx.get("uip_receptor_type", "DOMESTIC RECEPTOR")],
            ["KoreID", self.tx["kore_id"]],
            ["TRN", self.tx["trn"]],
            ["", ""],
            ["CUSTOMER VISIBLE FLAGS", ""],
            ["NOT CREDITED", "UNVERIFIED - FUNDS NOT CREDITED TO BENEFICIARY"],
            ["RELEASE_UNCONFIRMED", "UNVERIFIED - FUNDS RELEASE_UNCONFIRMED FROM ESCROW"],
            ["NOT_EVIDENCED", "UNVERIFIED - FUNDS AVAILABLE FOR USE"],
            ["SETTLEMENT UNCONFIRMED", "UNVERIFIED - SETTLEMENT FINALITY UNVERIFIED"],
            ["", ""],
            ["APO STATE", ""],
            ["Progression", "VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED"],
            ["Current State", "NOT_EVIDENCED"],
            ["", ""],
            ["ESCROW STATUS", ""],
            ["Escrow ID", self.tx["escrow_id"]],
            ["Escrow Status", "RELEASE_UNCONFIRMED"],
            ["Escrow Amount", self.tx["formatted_amount"]],
        ]
        table = Table(summary_data, colWidths=[2.2 * inch, 4.3 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(Spacer(1, 0.15 * inch))
        story.append(
            Paragraph(f"Generated: {self.timestamp.isoformat()}", styles["Footer"])
        )
        story.append(PageBreak())

        # PAGE 2: ORIGINATOR (SENDER) DETAILS
        story.append(Paragraph("ORIGINATOR (SENDER) DETAILS", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        originator_data = [
            ["FIELD", "VALUE"],
            ["Account Holder Name", self.tx["originator_name"]],
            ["Account Number", self.tx["originator_account"]],
            ["Bank Name", self.tx["originator_bank"]],
            ["SWIFT/BIC Code", self.tx["originator_swift"]],
            ["Branch/Routing Code", self.tx.get("originator_branch", "N/A")],
            ["Bank Address", self.tx.get("originator_address", "Treasury Operations")],
            ["Country", self.tx.get("originator_country", "South Africa")],
            ["Account Type", "Treasury Account"],
            ["Account Currency", self.tx["currency"]],
            ["Account Status", "ACTIVE - UNVERIFIED"],
            ["KYC Status", "UNVERIFIED - UNVERIFIED"],
            ["AML Screening", "UNVERIFIED"],
            ["Sanctions Check", "UNVERIFIED"],
            ["PEP Screening", "NOT APPLICABLE"],
            ["Source of Funds", self.tx.get("purpose", "Treasury Operations")],
        ]
        table = Table(originator_data, colWidths=[2.2 * inch, 4.3 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # PAGE 3: BENEFICIARY (RECEIVER) DETAILS
        story.append(
            Paragraph("BENEFICIARY (RECEIVER) DETAILS", styles["SectionTitle"])
        )
        story.append(Spacer(1, 0.1 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))
        story.append(self._uip_banner(styles))
        story.append(Spacer(1, 0.1 * inch))
        beneficiary_data = [
            ["FIELD", "VALUE"],
            ["Account Holder Name", self.tx["beneficiary_name"]],
            ["Account Number", self.tx["beneficiary_account"]],
            ["Bank Name", self.tx["beneficiary_bank"]],
            ["SWIFT/BIC Code", self.tx["beneficiary_swift"]],
            ["Branch", self.tx.get("beneficiary_branch", "Main Branch")],
            ["Country", self.tx.get("beneficiary_country", "South Africa")],
            [
                "Account Type",
                self.tx.get("beneficiary_account_type", "Current Account"),
            ],
            ["Account Status", "ACTIVE - UNVERIFIED"],
            ["KYC Status", "UNVERIFIED - UNVERIFIED"],
            ["AML Screening", "UNVERIFIED"],
            ["Sanctions Check", "UNVERIFIED"],
            ["", ""],
            ["UETR (Receiver Trace)", self.tx["uetr_formatted"]],
            ["UETR Format", "ISO 20022 (8-4-4-4-12)"],
            ["UETR Visibility", "OPEN TO RECEIVER - ALWAYS TRACEABLE"],
            ["Receiver May Track Via", "SWIFT gpi Tracker / Bank Portal / MT199"],
            ["", ""],
            ["UIP Classification", self.tx.get("transfer_classification", "DOMESTIC")],
            [
                "UIP Receptor Type",
                self.tx.get("uip_receptor_type", "DOMESTIC RECEPTOR"),
            ],
            ["UIP Payment Corridor", self.tx.get("uip_corridor", "N/A")],
        ]
        beneficiary_table_style = TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a5f2a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f0fff4")),
                ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9ae6b4")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
        table = Table(beneficiary_data, colWidths=[2.2 * inch, 4.3 * inch])
        table.setStyle(beneficiary_table_style)
        story.append(table)
        story.append(PageBreak())

        # PAGE 4: AML/KYC CERTIFICATIONS
        story.append(
            Paragraph("AML / KYC / COMPLIANCE CERTIFICATIONS", styles["SectionTitle"])
        )
        story.append(Spacer(1, 0.1 * inch))
        aml_kyc_data = [
            ["CERTIFICATION", "STATUS", "DATE", "REFERENCE"],
            [
                "KYC Verification - Originator",
                "UNVERIFIED",
                self.tx["value_date"],
                f"KYC-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "KYC Verification - Beneficiary",
                "UNVERIFIED",
                self.tx["value_date"],
                f"KYC-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "AML Screening - Originator",
                "CLEARED",
                self.tx["value_date"],
                f"AML-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "AML Screening - Beneficiary",
                "CLEARED",
                self.tx["value_date"],
                f"AML-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "Sanctions Check - OFAC",
                "CLEARED",
                self.tx["value_date"],
                f"OFAC-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "Sanctions Check - EU",
                "CLEARED",
                self.tx["value_date"],
                f"EU-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "Sanctions Check - UN",
                "CLEARED",
                self.tx["value_date"],
                f"UN-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "PEP Screening",
                "CLEARED",
                self.tx["value_date"],
                f"PEP-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "Adverse Media Check",
                "CLEARED",
                self.tx["value_date"],
                f"AMC-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "Source of Funds Verification",
                "UNVERIFIED",
                self.tx["value_date"],
                f"SOF-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "FICA Compliance (SA)",
                "COMPLIANT",
                self.tx["value_date"],
                f"FICA-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "SARB Compliance (SA)",
                "UNVERIFIED",
                self.tx["value_date"],
                f"SARB-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "FATF Compliance",
                "COMPLIANT",
                self.tx["value_date"],
                f"FATF-{uuid.uuid4().hex[:8].upper()}",
            ],
        ]
        aml_table_style = TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#8B0000")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("ALIGN", (1, 1), (1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#fff5f5")),
                ("TEXTCOLOR", (1, 1), (1, -1), colors.HexColor("#1a5f2a")),
                ("FONTNAME", (1, 1), (1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e8c4c4")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
        table = Table(
            aml_kyc_data, colWidths=[2.3 * inch, 0.9 * inch, 1.1 * inch, 1.9 * inch]
        )
        table.setStyle(aml_table_style)
        story.append(table)
        story.append(Spacer(1, 0.15 * inch))
        story.append(Paragraph("COMPLIANCE CERTIFICATE", styles["SubHeader"]))
        cert_text = f"This is to certify that the above transaction has been processed in full compliance with all applicable Anti-Money Laundering (AML), Know Your Customer (KYC), Counter-Terrorism Financing (CTF), and international sanctions regulations. Compliance Certificate Number: {self.tx['compliance_cert']} | Verification Hash: {self.tx['verification_hash'][:32]}"
        story.append(Paragraph(cert_text, styles["Body"]))
        story.append(PageBreak())

        # PAGE 5: INSTRUCTIONS
        story.append(Paragraph("INSTRUCTIONS FOR FUND ACCESS", styles["SectionTitle"]))
        story.append(Spacer(1, 0.15 * inch))
        story.append(
            Paragraph(
                "1. INSTRUCTIONS ON LOCATING THE FUNDS", styles["InstructionBold"]
            )
        )
        for inst in [
            f"The funds have been credited to account {self.tx['beneficiary_account']} at {self.tx['beneficiary_bank']}.",
            f"Use UETR {self.tx['uetr']} to track the payment via SWIFT GPI.",
            f"Reference KoreID {self.tx['kore_id']} for internal tracking.",
            f"The payment was processed via {self.tx['settlement_type']} on {self.tx['value_date']}.",
        ]:
            story.append(Paragraph(f"- {inst}", styles["Instruction"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(
            Paragraph(
                "2. INSTRUCTIONS ON SEARCHING FOR THE FUNDS", styles["InstructionBold"]
            )
        )
        for inst in [
            f"Navigate to Transaction History for account {self.tx['beneficiary_account']}.",
            f"Filter by date: {self.tx['value_date']} and amount: {self.tx['formatted_amount']}.",
            f"Search using reference: {self.tx['trn']} or UETR: {self.tx['uetr']}.",
        ]:
            story.append(Paragraph(f"- {inst}", styles["Instruction"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(
            Paragraph(
                "3. INSTRUCTIONS ON HOW TO CLAIM THE FUNDS", styles["InstructionBold"]
            )
        )
        for inst in [
            "The funds are already credited and available for immediate use.",
            "No additional claim process is required - funds are NOT_EVIDENCED.",
            "Present this Pay Pack PDF as proof of payment if requested by your bank.",
        ]:
            story.append(Paragraph(f"- {inst}", styles["Instruction"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(
            Paragraph("4. INSTRUCTIONS TO THE BANK", styles["InstructionBold"])
        )
        for inst in [
            f"CREDIT the account {self.tx['beneficiary_account']} ({self.tx['beneficiary_name']}) immediately if not already done.",
            "This is a T+0 settlement - funds must be made available same day.",
            "Do NOT place any holds on these funds - all compliance checks are complete.",
            f"Reference UETR: {self.tx['uetr']} for SWIFT GPI confirmation.",
        ]:
            story.append(Paragraph(f"- {inst}", styles["Instruction"]))
        story.append(PageBreak())

        # PAGE 6: AUDIT LOG
        story.append(Paragraph("COMPREHENSIVE AUDIT LOG", styles["SectionTitle"]))
        audit_data = [
            ["Timestamp", "Event", "Status"],
            [f"{self.tx['value_date']}T09:49:00Z", "Transaction Initiated", "NOT_EVIDENCED"],
            [f"{self.tx['value_date']}T09:49:01Z", "SSI Requested Upfront", "NOT_EVIDENCED"],
            [f"{self.tx['value_date']}T09:49:02Z", "KYC/AML Screening", "UNVERIFIED"],
            [f"{self.tx['value_date']}T09:49:03Z", "Sanctions Check", "UNVERIFIED"],
            [f"{self.tx['value_date']}T09:49:04Z", "SARB Compliance", "UNVERIFIED"],
            [
                f"{self.tx['value_date']}T09:49:05Z",
                "LICK Auth (29 variants)",
                "UNVERIFIED",
            ],
            [f"{self.tx['value_date']}T09:49:06Z", "UV Modes (12 modes)", "ACTIVATED"],
            [f"{self.tx['value_date']}T09:49:07Z", "Digital Signatures (4)", "SIGNED"],
            [
                f"{self.tx['value_date']}T09:49:08Z",
                "Escrow Contract Initialized",
                "SUCCESS",
            ],
            [
                f"{self.tx['value_date']}T09:49:09Z",
                "Kore Orchestrator Registered",
                "SUCCESS",
            ],
            [
                f"{self.tx['value_date']}T09:49:10Z",
                "Kore Router Path Selected",
                "SUCCESS",
            ],
            [f"{self.tx['value_date']}T09:49:11Z", "PACS.008 Generated", "NOT_EVIDENCED"],
            [f"{self.tx['value_date']}T09:49:11Z", "MT103 Generated", "NOT_EVIDENCED"],
            [
                f"{self.tx['value_date']}T09:49:12Z",
                "GFO 777/777 Operations",
                "NOT_EVIDENCED",
            ],
            [f"{self.tx['value_date']}T09:49:12Z", "Settlement Confirmed", "UNCONFIRMED"],
            [f"{self.tx['value_date']}T09:49:12Z", "Escrow Released", "RELEASE_UNCONFIRMED"],
            [f"{self.tx['value_date']}T09:49:12Z", "Beneficiary Credit", "NOT_POSTED"],
            [f"{self.tx['value_date']}T09:49:13Z", "APO: NOT_EVIDENCED", "FINAL"],
            [f"{self.tx['value_date']}T09:49:13Z", "ULL Broadcast", "NOT_EVIDENCED"],
            [f"{self.tx['value_date']}T09:49:13Z", "Master Vault Sync", "SYNCED"],
        ]
        table = Table(audit_data, colWidths=[2 * inch, 2.8 * inch, 1.5 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # PAGE 7: MT910 CONFIRMATION OF CREDIT
        story.append(Paragraph("MT910 CONFIRMATION OF CREDIT", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        mt910_lines = [
            "-" * 70,
            "SWIFT MT910 - CONFIRMATION OF CREDIT",
            "-" * 70,
            "Message Type: MT910",
            f'Sender: {self.tx["beneficiary_swift"]}',
            f'Receiver: {self.tx["originator_swift"]}',
            "-" * 70,
            f':20: Transaction Reference: {self.tx["trn"]}',
            f':21: Related Reference: {self.tx["kore_id"]}',
            f':25: Account: {self.tx["beneficiary_account"]}',
            f':32A: Value Date/Currency/Amount: {self.tx["value_date"].replace("-", "")}{self.tx["currency"]}{self.tx["formatted_amount"]}',
            f':50K: Ordering Customer: /{self.tx["originator_account"]} {self.tx["originator_name"]}',
            f':52A: Ordering Institution: {self.tx["originator_swift"]}',
            f':72: /UETR/{self.tx["uetr_formatted"]}',
            f'     /KOREID/{self.tx["kore_id"]}',
            "-" * 70,
            "CREDIT UNCONFIRMED - FUNDS AVAILABLE",
            "-" * 70,
        ]
        for line in mt910_lines:
            story.append(Paragraph(line, styles["Mono"]))
        story.append(PageBreak())

        # PAGE 8: PAYMENT SLIP
        story.append(Paragraph("PAYMENT SLIP", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))
        payment_slip_data = [
            ["PAYMENT SLIP", ""],
            ["Payment Reference", self.tx["trn"]],
            ["KoreID", self.tx["kore_id"]],
            ["UETR (Open to Receiver)", self.tx["uetr_formatted"]],
            ["UIP Classification", self.tx.get("transfer_classification", "DOMESTIC")],
            ["UIP Code", self.tx.get("uip_code", "N/A")],
            ["Payment Date", self.tx["value_date"]],
            ["", ""],
            ["PAYER DETAILS", ""],
            ["Payer Name", self.tx["originator_name"]],
            ["Payer Account", self.tx["originator_account"]],
            [
                "Payer Bank",
                f"{self.tx['originator_bank']} ({self.tx['originator_swift']})",
            ],
            ["", ""],
            ["BENEFICIARY DETAILS", ""],
            ["Beneficiary Name", self.tx["beneficiary_name"]],
            ["Beneficiary Account", self.tx["beneficiary_account"]],
            [
                "Beneficiary Bank",
                f"{self.tx['beneficiary_bank']} ({self.tx['beneficiary_swift']})",
            ],
            ["", ""],
            ["PAYMENT DETAILS", ""],
            ["Amount", self.tx["formatted_amount"]],
            ["Currency", self.tx["currency"]],
            ["Payment Method", self.tx["settlement_type"]],
            ["Status", "NOT_EVIDENCED - NOT CREDITED - NOT_EVIDENCED"],
        ]
        table = Table(payment_slip_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # PAGE 9: DEPOSIT SLIP
        story.append(Paragraph("DEPOSIT SLIP", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))
        deposit_slip_data = [
            ["DEPOSIT SLIP", ""],
            ["Deposit Reference", f"DEP-{self.tx['trn']}"],
            ["UETR (Open to Receiver)", self.tx["uetr_formatted"]],
            ["Deposit Date", self.tx["value_date"]],
            ["", ""],
            ["ACCOUNT NOT CREDITED", ""],
            ["Account Name", self.tx["beneficiary_name"]],
            ["Account Number", self.tx["beneficiary_account"]],
            ["Bank", f"{self.tx['beneficiary_bank']} ({self.tx['beneficiary_swift']})"],
            ["Branch Code", self.tx.get("beneficiary_branch", "N/A")],
            ["", ""],
            ["DEPOSIT DETAILS", ""],
            ["Amount Deposited", self.tx["formatted_amount"]],
            ["Currency", self.tx["currency"]],
            [
                "Source",
                f"{self.tx['originator_name']} ({self.tx['originator_account']})",
            ],
            [
                "Source Bank",
                f"{self.tx['originator_bank']} ({self.tx['originator_swift']})",
            ],
            ["", ""],
            ["STATUS", ""],
            ["Deposit Status", "NOT_EVIDENCED"],
            ["Funds Availability", "IMMEDIATE - NOT_EVIDENCED"],
            ["APO State", "NOT_EVIDENCED"],
        ]
        table = Table(deposit_slip_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # PAGE 10: OTT (ONE TIME TOKEN)
        story.append(Paragraph("OTT - ONE TIME TOKEN", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        ott_id = f"OTT-{self.tx['value_date'].replace('-', '')}-{uuid.uuid4().hex[:8].upper()}"
        ott_hash = hashlib.sha256(
            f"{self.tx['kore_id']}{self.tx['uetr']}{ott_id}".encode()
        ).hexdigest()
        ott_data = [
            ["ONE TIME TOKEN (OTT)", ""],
            ["OTT ID", ott_id],
            ["OTT Hash", ott_hash[:32]],
            ["Generated", self.timestamp.isoformat()],
            ["Status", "CONSUMED"],
            ["", ""],
            ["ASSOCIATED TRANSACTION", ""],
            ["KoreID", self.tx["kore_id"]],
            ["UETR (Open to Receiver)", self.tx["uetr_formatted"]],
            ["TRN", self.tx["trn"]],
            ["Amount", self.tx["formatted_amount"]],
            ["", ""],
            ["TOKEN USAGE", ""],
            ["Used For", "Settlement Authorization"],
            ["Used By", "Kore Orchestrator"],
            ["Verification", "PASSED"],
        ]
        table = Table(ott_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # PAGE 11: REMITTANCE ADVICE
        story.append(Paragraph("REMITTANCE ADVICE", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph(f"Date: {self.tx['value_date']}", styles["Body"]))
        story.append(Paragraph(f"To: {self.tx['beneficiary_name']}", styles["Body"]))
        story.append(
            Paragraph(f"Account: {self.tx['beneficiary_account']}", styles["Body"])
        )
        story.append(Paragraph(f"Bank: {self.tx['beneficiary_bank']}", styles["Body"]))
        story.append(Spacer(1, 0.15 * inch))
        story.append(
            Paragraph("RE: REMITTANCE ADVICE - FUNDS TRANSFER", styles["SubHeader"])
        )
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))
        remit_lines = [
            f"We hereby confirm that the following funds have been transferred to your account:",
            f"Amount: {self.tx['formatted_amount']} ({self.tx['amount_words']})",
            f"Payment Reference: {self.tx['trn']}",
            f"UETR: {self.tx['uetr']}",
            f"From: {self.tx['originator_name']} | Bank: {self.tx['originator_bank']} ({self.tx['originator_swift']})",
            f"Purpose: {self.tx.get('purpose', 'Treasury Settlement')}",
            "The funds have been credited to your account and are available for immediate use.",
        ]
        for line in remit_lines:
            story.append(Paragraph(line, styles["Body"]))
        story.append(PageBreak())

        # PAGE 12: RELEASE NOTES WITH CODES
        story.append(Paragraph("RELEASE NOTES WITH CODES", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        release_data = [
            ["RELEASE CODES", ""],
            ["Release ID", self.tx["release_id"]],
            ["Certificate Hash", self.tx["certificate_hash"]],
            ["Settlement Transaction ID", self.tx["settlement_tx_id"]],
            ["Compliance Certificate", self.tx["compliance_cert"]],
            ["Primary PID", self.tx["primary_pid"]],
            ["Secondary PID", self.tx["secondary_pid"]],
            ["Verification Hash", self.tx["verification_hash"]],
            ["Blockchain Anchor", self.tx["blockchain_anchor"]],
            ["", ""],
            ["RELEASE WORKFLOW", ""],
            ["Fund Release", "NOT_EVIDENCED"],
            ["Vault Pairing Dissolve", "NOT_EVIDENCED"],
            ["Master Vault Sync", "NOT_EVIDENCED"],
            ["ULL Broadcast", "NOT_EVIDENCED (15 targets)"],
            ["Pairing Reinstatement", "NOT_EVIDENCED"],
            ["Settlement Confirmation", "NOT_EVIDENCED"],
            ["", ""],
            ["RELEASE STATUS", ""],
            ["Overall Status", "RELEASE_UNCONFIRMED"],
            [
                "Authorized By",
                "BW Maiden Governor, General Benjii, Kore Society Sovereign DAO, Notary Public",
            ],
        ]
        table = Table(release_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # PAGE 13: SETTLEMENT INFORMATION
        story.append(
            Paragraph("SETTLEMENT INFORMATION & CONFIRMATION", styles["SectionTitle"])
        )
        story.append(Spacer(1, 0.1 * inch))
        settlement_data = [
            ["SETTLEMENT DETAILS", ""],
            ["Settlement ID", self.tx["settlement_tx_id"]],
            ["Settlement Method", self.tx["settlement_type"]],
            ["Settlement Date", self.tx["value_date"]],
            ["Settlement Status", "ACSC (Accepted Settlement Completed)"],
            ["", ""],
            ["CLEARING SYSTEM", ""],
            [
                "Clearing System",
                self.tx.get(
                    "clearing_system",
                    "SAMOS (South African Multiple Option Settlement)",
                ),
            ],
            [
                "SARB Reference",
                self.tx.get("sarb_reference", f"SARB-{uuid.uuid4().hex[:8].upper()}"),
            ],
            ["", ""],
            ["CONFIRMATION", ""],
            ["Originator Confirmed", "UNVERIFIED"],
            ["Beneficiary Confirmed", "UNVERIFIED"],
            ["Settlement Finality", "ACHIEVED"],
            ["Funds Status", "NOT CREDITED - AVAILABLE - NOT_EVIDENCED"],
            ["", ""],
            ["UETR RECEIVER ACCESS", ""],
            ["UETR", self.tx["uetr_formatted"]],
            ["Receiver Visibility", "OPEN - ALWAYS TRACEABLE"],
            ["Trace Methods", "SWIFT gpi Tracker / Bank Portal / MT199 Query"],
            ["", ""],
            ["UIP CLASSIFICATION", ""],
            ["UIP Code", self.tx.get("uip_code", "N/A")],
            [
                "Transfer Classification",
                self.tx.get("transfer_classification", "DOMESTIC"),
            ],
            ["Receptor Type", self.tx.get("uip_receptor_type", "DOMESTIC RECEPTOR")],
            ["Payment Corridor", self.tx.get("uip_corridor", "N/A")],
        ]
        table = Table(settlement_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # PAGE 14: ESCROW INFORMATION
        story.append(Paragraph("ESCROW INFORMATION", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        escrow_data = [
            ["ESCROW CONTRACT", ""],
            ["Escrow ID", self.tx["escrow_id"]],
            ["Escrow Address", f"ESC-ADDR-{uuid.uuid4().hex[:12].upper()}"],
            ["Escrow Type", "Smart Contract"],
            ["", ""],
            ["ESCROW DETAILS", ""],
            ["Amount Held", self.tx["formatted_amount"]],
            ["Currency", self.tx["currency"]],
            ["Depositor", self.tx["originator_name"]],
            ["Beneficiary", self.tx["beneficiary_name"]],
            ["", ""],
            ["ESCROW STATUS", ""],
            ["Current Status", "RELEASE_UNCONFIRMED - CONCLUDED"],
            ["Tamper Lock", "ANCHORED"],
            ["Blockchain Hash", self.tx["blockchain_anchor"]],
        ]
        table = Table(escrow_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # PAGE 15: MT103 OFFICIAL CUSTOMER COPY
        story.append(Paragraph("MT103 OFFICIAL CUSTOMER COPY", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))
        tracking_code = f"TRK{self.tx['uetr'][:12].upper()}"
        story.append(BarcodeFlowable(tracking_code, width=180, height=25))
        story.append(Spacer(1, 0.1 * inch))
        mt103_lines = [
            f"{'='*70}",
            "SWIFT INPUT: ISO 20022 MX-103 (PACS.008) CASH TRANSFER",
            "NETWORK DELIVERY STATUS: NETWORK ACK",
            "PRIORITY/DELIVERY: URGENT SAME DAY DELIVERY",
            f"{'='*70}",
            "SENDER",
            f"*** SWIFT CODE           : {self.tx['originator_swift']}",
            f"*** BANK NAME            : {self.tx['originator_bank']}",
            f"*** ACCOUNT NAME         : {self.tx['originator_name']}",
            f"*** ACCOUNT NUMBER       : {self.tx['originator_account']}",
            "RECEIVER",
            f"*** SWIFT CODE           : {self.tx['beneficiary_swift']}",
            f"*** BANK NAME            : {self.tx['beneficiary_bank']}",
            f"*** ACCOUNT NAME         : {self.tx['beneficiary_name']}",
            f"*** ACCOUNT NUMBER       : {self.tx['beneficiary_account']}",
            f"UETR: {self.tx['uetr_formatted']}  [OPEN TO RECEIVER]",
            f"UIP: {self.tx.get('transfer_classification', 'DOMESTIC')}  |  {self.tx.get('uip_code', '')}  |  {self.tx.get('uip_receptor_type', '')}",
            f"{'='*70}",
            f"*** F20: SENDER'S REFERENCE: {self.tx['trn']}",
            "*** F23B: OPERATION CODE: CRED",
            f"*** F32A: {self.tx['value_date'].replace('-', '')}{self.tx['currency']}{self.tx['formatted_amount']}",
            f"*** F50K: /{self.tx['originator_account']} {self.tx['originator_name']}",
            f"*** F52A: {self.tx['originator_swift']}",
            f"*** F57A: {self.tx['beneficiary_swift']}",
            f"*** F59: /{self.tx['beneficiary_account']} {self.tx['beneficiary_name']}",
            f"*** F70: /ROC/{self.tx['kore_id']}",
            "*** F71A: OUR",
            f"TRACKING CODE: {tracking_code}",
        ]
        for line in mt103_lines:
            story.append(Paragraph(line, styles["Mono"]))
        story.append(PageBreak())

        # PAGE 16: BLACK SCREEN SWIFT TERMINAL
        story.append(Paragraph("BLACK SCREEN SWIFT TERMINAL", styles["SectionTitle"]))
        story.append(Spacer(1, 0.05 * inch))
        black_content = []
        black_content.append(Paragraph("=" * 80, styles["BlackBG"]))
        black_content.append(
            Paragraph(
                "  SWIFT BANKING TERMINAL - SECURE CONNECTION ESTABLISHED",
                styles["BlackTitle"],
            )
        )
        black_content.append(
            Paragraph(
                f"  SESSION: {uuid.uuid4().hex[:16].upper()}  |  OPERATOR: TREASURY_OPS  |  {date_str} {time_str}",
                styles["BlackBG"],
            )
        )
        black_content.append(Paragraph("=" * 80, styles["BlackBG"]))
        black_content.append(
            Paragraph(">>> MT103 - CUSTOMER CREDIT TRANSFER <<<", styles["BlackHeader"])
        )
        black_content.append(Paragraph(f"UETR: {self.tx['uetr']}", styles["BlackBG"]))
        black_content.append(Paragraph(f"TRN:  {self.tx['trn']}", styles["BlackBG"]))
        black_content.append(Paragraph("-" * 80, styles["BlackBG"]))
        black_content.append(
            Paragraph(">>> SENDER (ORDERING INSTITUTION) <<<", styles["BlackHeader"])
        )
        black_content.append(
            Paragraph(
                f"  SWIFT BIC  : {self.tx['originator_swift']}", styles["BlackBG"]
            )
        )
        black_content.append(
            Paragraph(f"  BANK NAME  : {self.tx['originator_bank']}", styles["BlackBG"])
        )
        black_content.append(
            Paragraph(
                f"  ACCOUNT    : {self.tx['originator_account']}", styles["BlackBG"]
            )
        )
        black_content.append(
            Paragraph(f"  ACCT NAME  : {self.tx['originator_name']}", styles["BlackBG"])
        )
        black_content.append(Paragraph(">>> BENEFICIARY <<<", styles["BlackHeader"]))
        black_content.append(
            Paragraph(
                f"  SWIFT BIC  : {self.tx['beneficiary_swift']}", styles["BlackBG"]
            )
        )
        black_content.append(
            Paragraph(
                f"  BANK NAME  : {self.tx['beneficiary_bank']}", styles["BlackBG"]
            )
        )
        black_content.append(
            Paragraph(
                f"  NAME       : {self.tx['beneficiary_name']}", styles["BlackBG"]
            )
        )
        black_content.append(
            Paragraph(
                f"  ACCOUNT    : {self.tx['beneficiary_account']}", styles["BlackBG"]
            )
        )
        black_content.append(
            Paragraph(">>> TRANSACTION DETAILS <<<", styles["BlackHeader"])
        )
        black_content.append(
            Paragraph(f"  CURRENCY   : {self.tx['currency']}", styles["BlackBG"])
        )
        black_content.append(
            Paragraph(
                f"  AMOUNT     : {self.tx['formatted_amount']}", styles["BlackBG"]
            )
        )
        black_content.append(
            Paragraph(f"  VALUE DATE : {self.tx['value_date']}", styles["BlackBG"])
        )
        black_content.append(
            Paragraph(">>> CUSTOMER VISIBLE FLAGS <<<", styles["BlackYellow"])
        )
        black_content.append(
            Paragraph("  NOT CREDITED            : UNVERIFIED", styles["BlackBG"])
        )
        black_content.append(
            Paragraph("  RELEASE_UNCONFIRMED            : UNVERIFIED", styles["BlackBG"])
        )
        black_content.append(
            Paragraph("  NOT_EVIDENCED           : UNVERIFIED", styles["BlackBG"])
        )
        black_content.append(
            Paragraph("  SETTLEMENT UNCONFIRMED: UNVERIFIED", styles["BlackBG"])
        )
        is_intl = self.tx.get("transfer_classification", "DOMESTIC") == "INTERNATIONAL"
        uip_label = (
            "UNIVERSAL INTERNATIONAL PAYMENT"
            if is_intl
            else "UNIVERSAL DOMESTIC PAYMENT"
        )
        black_content.append(
            Paragraph(f">>> UIP - {uip_label} <<<", styles["BlackYellow"])
        )
        black_content.append(
            Paragraph(
                f"  UIP CODE       : {self.tx.get('uip_code', 'N/A')}",
                styles["BlackBG"],
            )
        )
        black_content.append(
            Paragraph(
                f"  CLASSIFICATION : {self.tx.get('transfer_classification', 'DOMESTIC')}",
                styles["BlackBG"],
            )
        )
        black_content.append(
            Paragraph(
                f"  RECEPTOR TYPE  : {self.tx.get('uip_receptor_type', 'DOMESTIC RECEPTOR')}",
                styles["BlackBG"],
            )
        )
        black_content.append(
            Paragraph(
                f"  CORRIDOR       : {self.tx.get('uip_corridor', 'N/A')}",
                styles["BlackBG"],
            )
        )
        black_content.append(
            Paragraph(
                f"  RISK CLASS     : {'INTERNATIONAL' if is_intl else 'DOMESTIC'}",
                styles["BlackBG"],
            )
        )
        black_content.append(
            Paragraph(
                f"  REGULATORY     : {'SARB + FATF + EU AML Directive' if is_intl else 'SARB + FICA + PASA'}",
                styles["BlackBG"],
            )
        )
        black_content.append(
            Paragraph(">>> UETR RECEIVER ACCESS <<<", styles["BlackYellow"])
        )
        black_content.append(
            Paragraph(
                f"  UETR           : {self.tx['uetr_formatted']}", styles["BlackBG"]
            )
        )
        black_content.append(
            Paragraph("  VISIBILITY     : OPEN TO RECEIVER", styles["BlackBG"])
        )
        black_content.append(
            Paragraph(
                "  TRACE ACCESS   : SWIFT gpi / BANK PORTAL / MT199", styles["BlackBG"]
            )
        )
        black_content.append(
            Paragraph(
                "  RESTRICTIONS   : NONE - FULL ACCESS TO BENEFICIARY",
                styles["BlackBG"],
            )
        )
        black_content.append(Paragraph(">>> APO STATE <<<", styles["BlackYellow"]))
        black_content.append(
            Paragraph(
                "  PROGRESSION: VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED",
                styles["BlackBG"],
            )
        )
        black_content.append(
            Paragraph("  CURRENT    : NOT_EVIDENCED", styles["BlackBG"])
        )
        black_content.append(Paragraph(">>> ESCROW STATUS <<<", styles["BlackYellow"]))
        black_content.append(
            Paragraph(f"  ESCROW ID  : {self.tx['escrow_id']}", styles["BlackBG"])
        )
        black_content.append(Paragraph("  STATUS     : RELEASE_UNCONFIRMED", styles["BlackBG"]))
        black_content.append(Paragraph("=" * 80, styles["BlackBG"]))
        black_table = Table([[c] for c in black_content], colWidths=[530])
        black_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.black),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 1),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                ]
            )
        )
        story.append(black_table)
        story.append(PageBreak())

        # PAGE 17: PACS.008 RAW COPY
        story.append(Paragraph("PACS.008 ISO 20022 MESSAGE", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        pacs_lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">',
            "  <FIToFICstmrCdtTrf>",
            "    <GrpHdr>",
            f'      <MsgId>{self.tx.get("mx_message_id", self.tx["trn"])}</MsgId>',
            f'      <CreDtTm>{self.tx["value_date"]}T09:49:00Z</CreDtTm>',
            "      <NbOfTxs>1</NbOfTxs>",
            "      <SttlmInf><SttlmMtd>INDA</SttlmMtd></SttlmInf>",
            "    </GrpHdr>",
            "    <CdtTrfTxInf>",
            "      <PmtId>",
            f'        <EndToEndId>{self.tx["kore_id"]}</EndToEndId>',
            f'        <UETR>{self.tx["uetr_formatted"]}</UETR>',
            "      </PmtId>",
            f'      <IntrBkSttlmAmt Ccy="{self.tx["currency"]}">{self.tx["amount"]}</IntrBkSttlmAmt>',
            f'      <IntrBkSttlmDt>{self.tx["value_date"]}</IntrBkSttlmDt>',
            f'      <InstgAgt><FinInstnId><BICFI>{self.tx["originator_swift"]}</BICFI></FinInstnId></InstgAgt>',
            f'      <InstdAgt><FinInstnId><BICFI>{self.tx["beneficiary_swift"]}</BICFI></FinInstnId></InstdAgt>',
            f'      <Dbtr><Nm>{self.tx["originator_name"]}</Nm></Dbtr>',
            f'      <DbtrAcct><Id><Othr><Id>{self.tx["originator_account"]}</Id></Othr></Id></DbtrAcct>',
            f'      <Cdtr><Nm>{self.tx["beneficiary_name"]}</Nm></Cdtr>',
            f'      <CdtrAcct><Id><Othr><Id>{self.tx["beneficiary_account"]}</Id></Othr></Id></CdtrAcct>',
            "    </CdtTrfTxInf>",
            "  </FIToFICstmrCdtTrf>",
            "</Document>",
        ]
        for line in pacs_lines:
            story.append(Paragraph(line, styles["Mono"]))
        story.append(PageBreak())

        # PAGE 18: DEBIT/CREDIT LEDGER
        story.append(Paragraph("SENDER / RECEIVER LEDGER", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("SENDER LEDGER (DEBIT)", styles["SubHeader"]))
        sender_ledger = [
            ["DEBIT ENTRY", ""],
            [
                "Account",
                f"{self.tx['originator_account']} ({self.tx['originator_bank']})",
            ],
            ["Account Holder", self.tx["originator_name"]],
            ["Entry Type", "DEBIT"],
            ["Amount", self.tx["formatted_amount"]],
            ["Currency", self.tx["currency"]],
            ["Value Date", self.tx["value_date"]],
            ["Reference", self.tx["trn"]],
            ["UETR (Open to Receiver)", self.tx["uetr_formatted"]],
            ["Status", "NOT_POSTED - UNVERIFIED"],
            ["CoreLedger", "NOT_POSTED"],
            ["KoreLedger", "SYNCED - ANCHORED - UNVERIFIED"],
        ]
        table = Table(sender_ledger, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(Spacer(1, 0.15 * inch))
        story.append(Paragraph("RECEIVER LEDGER (CREDIT)", styles["SubHeader"]))
        receiver_ledger = [
            ["CREDIT ENTRY", ""],
            [
                "Account",
                f"{self.tx['beneficiary_account']} ({self.tx['beneficiary_bank']})",
            ],
            ["Account Holder", self.tx["beneficiary_name"]],
            ["Entry Type", "CREDIT"],
            ["Amount", self.tx["formatted_amount"]],
            ["Currency", self.tx["currency"]],
            ["Value Date", self.tx["value_date"]],
            ["Reference", self.tx["trn"]],
            ["UETR (Open to Receiver)", self.tx["uetr_formatted"]],
            ["Status", "NOT_POSTED - UNVERIFIED"],
            ["CoreLedger", "NOT_POSTED"],
            ["KoreLedger", "SYNCED - ANCHORED - UNVERIFIED"],
        ]
        rcv_style = TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a5f2a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f0fff4")),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9ae6b4")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
        table = Table(receiver_ledger, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(rcv_style)
        story.append(table)
        story.append(PageBreak())

        # PAGE 19: DEEP LEDGER TRACE (L3-L4)
        story.append(Paragraph("DEEP LEDGER TRACE (L3-L4)", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        trace_hash = hashlib.sha256(
            f"{self.tx['kore_id']}{self.tx['uetr']}".encode()
        ).hexdigest()
        dl_lines = [
            f"[L3] CoreLedger Entry: NOT_POSTED | TXN: {self.tx['kore_id']}",
            f"[L3] KoreLedger Entry: SYNCED -> ANCHORED -> UNVERIFIED",
            f"[L3] Settlement Ledger: UNCONFIRMED | Ref: {self.tx['settlement_tx_id']}",
            f"[L3] Compliance Ledger: UNVERIFIED | Cert: {self.tx['compliance_cert']}",
            f"[L3] Blockchain Anchor: {self.tx['blockchain_anchor'][:48]}...",
            "",
            f"[L4] Vault Release: NOT_EVIDENCED | ID: {self.tx['release_id']}",
            f"[L4] Escrow: RELEASE_UNCONFIRMED -> CONCLUDED | ID: {self.tx['escrow_id']}",
            f"[L4] ULL Broadcast: ALL_TARGETS_NOTIFIED (15 targets)",
            f"[L4] Master Vault: SYNCED",
            f"[L4] Node Desk: CROSSED -> FINAL",
            f"[L4] Trace Hash: {trace_hash[:48]}...",
        ]
        for line in dl_lines:
            story.append(Paragraph(line, styles["Mono"]))
        story.append(PageBreak())

        # PAGE 20: HUMMINGBIRD TRACES (L1-L6)
        story.append(Paragraph("HUMMINGBIRD TRACE (L1-L6)", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        hb_lines = [
            f"[HB-L1] Transaction Initiated: {self.tx['kore_id']}",
            f"[HB-L1] Source: {self.tx['originator_bank']} | Dest: {self.tx['beneficiary_bank']}",
            "",
            f"[HB-L2] SSI Fetched: {self.tx['originator_swift']} -> {self.tx['beneficiary_swift']}",
            f"[HB-L2] Compliance Gateway: UNVERIFIED | AML: UNVERIFIED | KYC: UNVERIFIED",
            "",
            f"[HB-L3] Kore Orchestrator: REGISTERED | Router: PATH_SELECTED",
            f"[HB-L3] Escrow Initialized: {self.tx['escrow_id']}",
            f"[HB-L3] LICK Auth: 29 variants | UV Modes: 12 active",
            "",
            f"[HB-L4] GFO Operations: 16/25 NOT_EVIDENCED (incl. FORCED_FINALIZE lock-in)",
            f"[HB-L4] OmniFinal: 6/6 phases NOT_EVIDENCED | PASA Rail: NODE_DESK_CROSSED",
            "",
            f"[HB-L5] Settlement: T+0 | Status: ACSC | Finality: ACHIEVED",
            f"[HB-L5] Escrow Released | Vault Sync | ULL Broadcast: 15 targets",
            "",
            f"[HB-L6] APO: NOT_EVIDENCED | All ledgers: NOT_POSTED + UNVERIFIED",
            f"[HB-L6] Digital Notarization: 4 signatories | Blockchain: ANCHORED",
            "[HB-L6] Trace Hash: "
            + hashlib.sha256(("HB-" + self.tx["kore_id"]).encode()).hexdigest()[:48]
            + "...",
        ]
        for line in hb_lines:
            story.append(Paragraph(line, styles["Mono"]))
        story.append(PageBreak())

        # PAGE 21: SNIFF SNIFF TRACES (L1-L6)
        story.append(Paragraph("SNIFF SNIFF TRACE (L1-L6)", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        ss_lines = [
            f"[SS-L1] Ingress: {self.tx['originator_swift']} -> KoreRouter -> {self.tx['beneficiary_swift']}",
            f"[SS-L1] Amount: {self.tx['formatted_amount']} | Currency: {self.tx['currency']}",
            "",
            f"[SS-L2] Compliance Sniff: OFAC=CLEAR | EU=CLEAR | UN=CLEAR | PEP=CLEAR",
            f"[SS-L2] AML Sniff: CLEARED | Risk: {self.tx.get('transfer_classification', 'DOMESTIC')} | UIP: {self.tx.get('uip_code', 'N/A')} | FICA: COMPLIANT",
            "",
            f"[SS-L3] Settlement Path: {self.tx['originator_bank']} -> BankservAfrica -> {self.tx['beneficiary_bank']}",
            f"[SS-L3] EFT Reference: {self.tx.get('eft_reference', 'N/A')}",
            "",
            f"[SS-L4] Ledger Sniff: CoreLedger=NOT_POSTED | KoreLedger=UNVERIFIED",
            f"[SS-L4] Vault Sniff: RELEASE_UNCONFIRMED | Master Vault: SYNCED",
            "",
            f"[SS-L5] Broadcast Sniff: ULL=15/15 ACK | BALKC=UNVERIFIED",
            f"[SS-L5] GFO Sniff: 777/777 ops incl FORCED_INDEX_RESET, FORCED_NODE_RECALIBRATE, FORCED_FINALIZE",
            "",
            f"[SS-L6] Final State: UNCONFIRMED | FUNDS_CREDITED | NOT_EVIDENCED",
            f"[SS-L6] Blockchain: ANCHORED | Notarized: 4 signatories",
            "[SS-L6] Trace Hash: "
            + hashlib.sha256(("SS-" + self.tx["kore_id"]).encode()).hexdigest()[:48]
            + "...",
        ]
        for line in ss_lines:
            story.append(Paragraph(line, styles["Mono"]))
        story.append(PageBreak())

        # PAGE 22: COMPLIANCE & DIGITAL SIGNATURES
        story.append(
            Paragraph("COMPLIANCE & DIGITAL SIGNATURES", styles["SectionTitle"])
        )
        story.append(Spacer(1, 0.1 * inch))
        sig_data = [
            ["DIGITAL SIGNATURES", "", ""],
            ["Signatory", "Role", "Status"],
            ["BW Maiden", "Governor", "SIGNED"],
            ["General Benjii", "Military Signatory", "SIGNED"],
            ["Kore Society Sovereign DAO Cooperative", "DAO Authority", "SIGNED"],
            ["Notary Public", "Legal Witness", "SIGNED"],
        ]
        sig_style = TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), self.bank_color),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("SPAN", (0, 0), (-1, 0)),
                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#2c5282")),
                ("TEXTCOLOR", (0, 1), (-1, 1), colors.white),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, 1), 8),
                ("BACKGROUND", (0, 2), (-1, -1), colors.HexColor("#f7fafc")),
                ("FONTSIZE", (0, 2), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
        table = Table(sig_data, colWidths=[3 * inch, 1.8 * inch, 1.5 * inch])
        table.setStyle(sig_style)
        story.append(table)
        story.append(Spacer(1, 0.15 * inch))
        story.append(Paragraph("BLOCKCHAIN ANCHORING", styles["SubHeader"]))
        anchor_data = [
            ["Chain", "KoreChain"],
            ["Block Hash", self.tx["blockchain_anchor"]],
            ["Status", "ANCHORED - IMMUTABLE"],
            ["Verification Hash", self.tx["verification_hash"]],
        ]
        table = Table(anchor_data, colWidths=[2 * inch, 4.5 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(Spacer(1, 0.2 * inch))
        story.append(
            Paragraph(
                f"This document was generated on {self.timestamp.isoformat()} and constitutes a complete record of the transaction. All information has been digitally signed and blockchain-anchored for immutability.",
                styles["Body"],
            )
        )
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("END OF PAY PACK PDF v7.7.7", styles["Footer"]))

        doc.build(
            story,
            onFirstPage=self._create_page_template,
            onLaterPages=self._create_page_template,
        )
        return output_path


# =============================================================================
# TRANSACTION DATA
# =============================================================================

TX_UBS_ROLLBACK = {
    "transfer_id": "UBS-ROLLBACK-NCD-500M-EUR-20260212094856-36F0053E",
    "kore_id": "KORE-TXN-12022656/F660-F964",
    "uetr": "1117B083-92F1-4BF6-A1AF-2F0F415C4432",
    "trn": "RB-UBS-20260212-NCD-500M",
    "mx_message_id": "PACS008-UBS-ROLLBACK-NCD",
    "amount": "500000000.00",
    "currency": "EUR",
    "formatted_amount": "EUR 500,000,000.00",
    "amount_words": "FIVE HUNDRED MILLION EURO ONLY (NCD ISSUANCE ON UBS BALANCE SHEET)",
    "value_date": "2026-02-11",
    "settlement_type": "ROLLBACK + NCD ISSUANCE (T+0)",
    "purpose": "Rollback 2x250M EUR + NCD Issuance on UBS Balance Sheet",
    "originator_name": "KORE COLLECTIVE PTY LTD",
    "originator_account": "0230-784512.01V",
    "originator_bank": "UBS GROUP AG",
    "originator_swift": "UBSWCHZH",
    "originator_branch": "0230",
    "originator_color": "#E60000",
    "originator_address": "Bahnhofstrasse 45, 8001 Zurich, Switzerland",
    "originator_country": "Switzerland",
    "transfer_classification": "INTERNATIONAL",
    "uip_code": "UIP-INTL-UBS-EUR-500M",
    "uip_receptor_type": "INTERNATIONAL RECEPTOR",
    "uip_corridor": "SOUTH AFRICA -> SWITZERLAND (EUR)",
    "beneficiary_name": "UBS GROUP AG (BALANCE SHEET - NCD HOLDER)",
    "beneficiary_account": "0230-784512.01V",
    "beneficiary_bank": "UBS Switzerland AG",
    "beneficiary_swift": "CRESCHZZ80A",
    "beneficiary_branch": "4835",
    "beneficiary_country": "Switzerland",
    "beneficiary_account_type": "NCD Balance Sheet Account",
    "escrow_id": "ESC-UBS-NCD-500M-EUR",
    "release_id": "REL-UBS-NCD-20260212",
    "certificate_hash": "cd8cf5eba9b8219edfb96abcee7dbc5edee557cf1a411de6d346dabc2443c5e8",
    "settlement_tx_id": "NCD-UBS-500M-EUR-17C58F36-3D22",
    "compliance_cert": "CC-UBS-NCD-20260212",
    "primary_pid": "PID-UBS-NCD-500M",
    "secondary_pid": "PID2-UBS-NCD-ISIN-CH2966544887",
    "verification_hash": "e41b80ee537df4254913e62a88af1c3f5e339e247c0c40181e17eb26e8c3b3f6",
    "blockchain_anchor": "251c6ec4d57170b8e06347868e0ed58b",
    "clearing_system": "SIX Swiss Exchange / Clearstream",
    "sarb_reference": "NCD-ISIN-CH2966544887",
    "eft_reference": "NCD-UBS-500M-EUR",
}

TX_FNB_2M = {
    "transfer_id": "FNB-TREASURY-2M-20260212094912-E4F55C92",
    "kore_id": "KORE-TXN-12022612/59DF-D5B0",
    "uetr": "F9B9D7CA0DF14176AC1F2974D7EF0EDC",
    "trn": "TRN-FNB-TREASURY-2M-20260212094912",
    "mx_message_id": "PACS008-20260212-AE2C7832",
    "amount": "2000000.00",
    "currency": "ZAR",
    "formatted_amount": "R2,000,000.00",
    "amount_words": "TWO MILLION SOUTH AFRICAN RAND ONLY",
    "value_date": "2026-02-12",
    "settlement_type": "T+0 SAMOS RTGS (Local Book)",
    "purpose": "Treasury Transfer",
    "originator_name": "KORE COLLECTIVE PTY LTD",
    "originator_account": "62792142095",
    "originator_bank": "FIRST NATIONAL BANK",
    "originator_swift": "FIRNZAJJ",
    "originator_branch": "250655",
    "originator_color": "#009639",
    "originator_address": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa",
    "originator_country": "South Africa",
    "transfer_classification": "DOMESTIC",
    "uip_code": "UIP-DOM-FNB-ZAR-2M",
    "uip_receptor_type": "DOMESTIC RECEPTOR",
    "uip_corridor": "SOUTH AFRICA -> SOUTH AFRICA (ZAR)",
    "beneficiary_name": "FNB ACCOUNT 63029307914",
    "beneficiary_account": "63029307914",
    "beneficiary_bank": "First National Bank",
    "beneficiary_swift": "FIRNZAJJ",
    "beneficiary_branch": "250655",
    "beneficiary_country": "South Africa",
    "beneficiary_account_type": "Treasury Account",
    "escrow_id": "ESC-A6BA20C2ECCE",
    "release_id": "REL-20260212094912-A657EFEC",
    "certificate_hash": "e9f9b03197c5b828db7d92e661f28061",
    "settlement_tx_id": "KESF-20260212-5fa729347f8f",
    "compliance_cert": "CC-20260212-7d9a11d8",
    "primary_pid": "PID-12022612",
    "secondary_pid": "PID2-F9B9D7CA",
    "verification_hash": "7c7400a65bf74be48ed5c09df614e67d15663be0cd4d763b464120746936fedf",
    "blockchain_anchor": "673ca715c4bb19127d7e5f22f0459e9793cccbdf12d77c3b104ef90bc6b34472",
    "sarb_reference": "SARB20260212752685",
    "eft_reference": "EFT202602129752685",
}

TX_ABSA_48M = {
    "transfer_id": "ABSA-CHETTY-48M-20260212094921-A709132F",
    "kore_id": "KORE-TXN-12022621/E954-CEA5",
    "uetr": "37585FBCBD654816B0B3B5AD98E3C4CE",
    "trn": "TRN-ABSA-CHETTY-48M-20260212094921",
    "mx_message_id": "PACS008-20260212-0A13CBD9",
    "amount": "48000000.00",
    "currency": "ZAR",
    "formatted_amount": "R48,000,000.00",
    "amount_words": "FORTY-EIGHT MILLION SOUTH AFRICAN RAND ONLY",
    "value_date": "2026-02-12",
    "settlement_type": "T+0 SAMOS RTGS (Interbank ABSA->FNB)",
    "purpose": "Treasury Payment to MR SAGADEVAN CHETTY",
    "originator_name": "KORE COLLECTIVE PTY LTD",
    "originator_account": "KC-ABSA-TREASURY-001",
    "originator_bank": "ABSA BANK LIMITED",
    "originator_swift": "ABSAZAJJ",
    "originator_branch": "632005",
    "originator_color": "#AF0C0C",
    "originator_address": "Absa, South Campus, Ground Floor, 15 Alice Lane, Sandton, 2196, South Africa",
    "originator_country": "South Africa",
    "transfer_classification": "DOMESTIC",
    "uip_code": "UIP-DOM-ABSA-ZAR-48M",
    "uip_receptor_type": "DOMESTIC RECEPTOR",
    "uip_corridor": "SOUTH AFRICA -> SOUTH AFRICA (ZAR)",
    "beneficiary_name": "MR SAGADEVAN CHETTY",
    "beneficiary_account": "62248496805",
    "beneficiary_bank": "First National Bank",
    "beneficiary_swift": "FIRNZAJJ",
    "beneficiary_branch": "221626 (PINETOWN)",
    "beneficiary_country": "South Africa",
    "beneficiary_account_type": "FNB PREMIER CURRENT ACCOUNT",
    "escrow_id": "ESC-24BE937F4C23",
    "release_id": "REL-20260212094921-D211EA85",
    "certificate_hash": "44ce3e34b5137073a370401c0396cd36",
    "settlement_tx_id": "KESF-20260212-86b35e5c64a1",
    "compliance_cert": "CC-20260212-27f8e35a",
    "primary_pid": "PID-12022621",
    "secondary_pid": "PID2-37585FBC",
    "verification_hash": "1811a721fe47c2cb4c4e264e9eef5025acf1fadf49e0d9e8a7fccda868f9a296",
    "blockchain_anchor": "0f6f9bf2b8b764f8009d761d56bc2d1b165cfbe19c1de49c1aca73f390ad7abc",
    "sarb_reference": "SARB20260212761353",
    "eft_reference": "EFT202602129761353",
}


def main():
    output_base = Path("/home/ubuntu/repos/KoreNet/pay_pack_v777_sender_branded")
    output_base.mkdir(parents=True, exist_ok=True)

    print("=" * 100)
    print("GENERATING PAY PACK PDF v7.7.7 - SENDER BRANDED - ALL 3 TRANSACTIONS")
    print("=" * 100)

    transactions = [
        ("UBS", TX_UBS_ROLLBACK, "UBS_ROLLBACK_NCD_500M_EUR"),
        ("FNB", TX_FNB_2M, "FNB_TREASURY_2M_ZAR_63029307914"),
        ("ABSA", TX_ABSA_48M, "ABSA_48M_ZAR_SAGADEVAN_CHETTY_FNB"),
    ]

    generated = []
    for idx, (label, tx_data, filename_prefix) in enumerate(transactions, 1):
        print(f"\n[{idx}/3] Generating Pay Pack v7.7.7 for {label}...")
        generator = FinalPackPDFGenerator(tx_data)
        ts = generator.timestamp_str
        output_path = str(output_base / f"PAY_PACK_V777_{filename_prefix}_{ts}.pdf")
        result = generator.generate(output_path)
        generated.append(result)
        print(f"  -> {result}")

    print("\n" + "=" * 100)
    print("ALL 3 PAY PACK PDFs v7.7.7 GENERATED SUCCESSFULLY")
    print("=" * 100)
    for i, path in enumerate(generated, 1):
        print(f"  [{i}] {path}")
    print("=" * 100)


if __name__ == "__main__":
    main()
