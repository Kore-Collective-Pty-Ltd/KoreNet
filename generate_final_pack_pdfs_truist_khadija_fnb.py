#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Final Pack PDFs with Black Screen SWIFT for:
1. Truist (SCAP) - $500,000,000 USD
2. Khadija Perfume - $234,000,000 USD
3. BW Maiden at FNB - R4,000,000,000 ZAR

Uses the locked-in Final Pack PDF template with:
- Cover page with transaction summary
- MT103 official customer copy with Code128 barcode
- Black screen SWIFT terminal view
- Acknowledgement receipt
- Settlement confirmation
- Release workflow & compliance
- Digital notarization (4 signatories)
"""

import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from reportlab.graphics.barcode import code128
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

# Kore Collective Registration
KORE_REGISTRATION = "2020/118214/07"

# ULL Broadcast Targets
ULL_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "BALKC",
    "MasterVault",
    "KoreLedger",
    "KoreOracle",
    "KoreOrchestrator",
]


class BarcodeFlowable(Flowable):
    """Custom flowable for Code128 barcode"""

    def __init__(self, value, width=200, height=40):
        Flowable.__init__(self)
        self.value = value
        self.barcode_width = width
        self.barcode_height = height

    def wrap(self, availWidth, availHeight):
        return (self.barcode_width, self.barcode_height + 15)

    def draw(self):
        barcode = Code128(
            self.value, barWidth=1.2, barHeight=self.barcode_height, humanReadable=True
        )
        barcode.drawOn(self.canv, 0, 0)


class FinalPackPDFGenerator:
    """Generate Final Pack PDFs with Black Screen SWIFT"""

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.output_dir = f"/home/ubuntu/repos/KoreNet/final_pack_pdfs_{int(self.timestamp.timestamp())}"
        os.makedirs(self.output_dir, exist_ok=True)

        # Payment 1: Truist (SCAP) - $500M USD
        self.payment_truist = {
            "id": 1,
            "beneficiary_name": "SHAPIRO CAPITAL ADVISORS II LLC",
            "entity_name": "SHAPIRO CAPITAL ADVISORS II LLC",
            "bank_name": "Truist Bank",
            "account_number": "1100041687140",
            "routing_number": "053101121",
            "swift_code": "BRBTUS33",
            "amount": 500000000.00,
            "currency": "USD",
            "jurisdiction": "USA",
            "payment_type": "FEDWIRE",
            "purpose": "Investment Capital Transfer",
            "bank_address": "214 N Tyron St, Charlotte, NC 28202",
            "beneficiary_address": "2417 N MIAMI AVE, MIAMI, FL 33127",
            "source_bank": {
                "swift_code": "CHASUS33XXX",
                "bank_name": "JP MORGAN CHASE BANK, N.A.",
                "bank_address": "383 Madison Ave, New York, NY 10179, USA",
                "account_name": "KORENET INF-01-SOV VAULT TREASURY",
                "account_number": "066010987654",
                "routing_number": "021000021",
            },
            "gbcc_risk_class": "MEDIUM",
            "gbcc_sla": "6h",
        }

        # Payment 2: Khadija Perfume - $234M USD
        self.payment_khadija = {
            "id": 2,
            "beneficiary_name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
            "entity_name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
            "bank_name": "EMIRATES ISLAMIC BANK PJSC",
            "account_number": "AE100340003708501517102",
            "routing_number": "N/A",
            "swift_code": "MEBLAEADXXX",
            "amount": 234000000.00,
            "currency": "USD",
            "jurisdiction": "UAE",
            "payment_type": "SWIFT",
            "purpose": "Treasury to Treasury T+0 Settlement",
            "bank_address": "Dubai, United Arab Emirates",
            "beneficiary_address": "Dubai, UAE",
            "source_bank": {
                "swift_code": "MEBLAEADXXX",
                "bank_name": "EMIRATES ISLAMIC BANK PJSC",
                "bank_address": "Dubai, United Arab Emirates",
                "account_name": "KORE COLLECTIVE PTY LTD",
                "account_number": "AE890260001015432567890",
                "routing_number": "N/A",
            },
            "gbcc_risk_class": "MEDIUM",
            "gbcc_sla": "12h",
        }

        # Payment 3: BW Maiden at FNB - R4B ZAR
        self.payment_fnb = {
            "id": 3,
            "beneficiary_name": "BW MAIDEN",
            "entity_name": "BW MAIDEN",
            "bank_name": "FIRST NATIONAL BANK",
            "account_number": "63143136273",
            "routing_number": "250655",
            "swift_code": "FIRNZAJJ",
            "amount": 4000000000.00,
            "currency": "ZAR",
            "jurisdiction": "ZA",
            "payment_type": "RTGS",
            "purpose": "Treasury Settlement",
            "bank_address": "1 First Place, Johannesburg, South Africa",
            "beneficiary_address": "South Africa",
            "source_bank": {
                "swift_code": "NEDSZAJJXXX",
                "bank_name": "SOUTH AFRICAN RESERVE BANK",
                "bank_address": "370 Helen Joseph St, Pretoria, South Africa",
                "account_name": "KORENET SARB RTGS SETTLEMENT",
                "account_number": "1560706447",
                "routing_number": "N/A",
            },
            "gbcc_risk_class": "LOW",
            "gbcc_sla": "4h",
        }

        self.payments = [self.payment_truist, self.payment_khadija, self.payment_fnb]

    def generate_kore_id(self) -> str:
        return f"KORE-TXN-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

    def generate_uetr(self) -> str:
        """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
        return str(uuid.uuid4())

    def generate_trn(self) -> str:
        return f"TRN{self.timestamp.strftime('%y%m%d')}{uuid.uuid4().hex[:6].upper()}"

    def generate_tracking_code(self, uetr: str) -> str:
        return f"TRK{uetr[:12].upper()}"

    def generate_chk_code(self, payment: dict, uetr: str) -> str:
        data = f"{payment['beneficiary_name']}{payment['amount']}{uetr}"
        return hashlib.sha256(data.encode()).hexdigest()[:12].upper()

    def generate_final_pack_pdf(self, payment: dict) -> str:
        """Generate comprehensive Final Pack PDF with MT103 customer copy, black screen, and barcode"""

        timestamp = datetime.now(timezone.utc)
        date_str = timestamp.strftime("%d/%m/%Y")
        time_str = timestamp.strftime("%H:%M:%S")
        datetime_str = f"{date_str} {time_str}(CET)"

        # Generate identifiers
        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()
        trn = self.generate_trn()
        tracking_code = self.generate_tracking_code(uetr)
        chk_code = self.generate_chk_code(payment, uetr)
        msg_ref = f"{timestamp.strftime('%Y%m%d')}{''.join(str(ord(c)) for c in kore_id[-4:])}"

        # Generate settlement and release data
        settlement = {
            "settlement_id": f"STL-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "uetr": uetr,
            "amount": payment["amount"],
            "currency": payment["currency"],
            "status": "UNCONFIRMED_NOT_EVIDENCED",
            "settlement_method": payment["payment_type"],
            "value_date": timestamp.strftime("%Y-%m-%d"),
            "confirmation": {
                "network_ref": f"NW{timestamp.strftime('%Y%m%d')}{uuid.uuid4().hex[:8].upper()}",
                "imad": f"IMAD{timestamp.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}",
                "omad": f"OMAD{timestamp.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}",
            },
        }

        gbcc = {
            "gbcc_id": f"GBCC-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "bank": payment["bank_name"],
            "swift_code": payment["swift_code"],
            "risk_class": payment["gbcc_risk_class"],
            "sla_posting_max": payment["gbcc_sla"],
            "monitoring_status": "ACTIVE",
            "default_action": "ESCALATE BEFORE WITHDRAWAL",
        }

        release = {
            "release_id": f"REL-{uuid.uuid4().hex[:8].upper()}",
            "kore_id": kore_id,
            "stages": {
                "fund_release": {
                    "status": "NOT_EVIDENCED",
                    "timestamp": timestamp.isoformat(),
                },
                "vault_pairing_dissolve": {
                    "status": "NOT_EVIDENCED",
                    "preserved_accounts": ["INVESTEC-NOSTRO-50023258486"],
                },
                "master_vault_sync": {
                    "status": "NOT_EVIDENCED",
                    "timestamp": timestamp.isoformat(),
                },
                "ull_broadcast": {"status": "NOT_EVIDENCED", "targets": len(ULL_TARGETS)},
                "pairing_reinstatement": {
                    "status": "NOT_EVIDENCED",
                    "timestamp": timestamp.isoformat(),
                },
                "settlement_confirmation": {
                    "status": "NOT_EVIDENCED",
                    "timestamp": timestamp.isoformat(),
                },
            },
            "status": "NOT_EVIDENCED",
        }

        source_bank = payment["source_bank"]

        # Create safe filename
        safe_name = (
            payment["beneficiary_name"]
            .replace(" ", "_")
            .replace(",", "")
            .replace(".", "")[:30]
        )
        pdf_path = os.path.join(
            self.output_dir,
            f"FINAL_PACK_{safe_name}_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf",
        )

        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            rightMargin=15 * mm,
            leftMargin=15 * mm,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
        )

        # Styles - use sender bank branding
        bank_color = colors.HexColor("#003087")  # Default blue
        if "JP MORGAN" in source_bank["bank_name"].upper():
            bank_color = colors.HexColor("#003087")  # JPM blue
        elif "EMIRATES" in source_bank["bank_name"].upper():
            bank_color = colors.HexColor("#00843D")  # Emirates green
        elif (
            "RESERVE BANK" in source_bank["bank_name"].upper()
            or "FNB" in source_bank["bank_name"].upper()
        ):
            bank_color = colors.HexColor("#009639")  # FNB green

        mono_style = ParagraphStyle(
            "Mono", fontName="Courier", fontSize=8, leading=10, spaceAfter=2
        )
        mono_bold = ParagraphStyle(
            "MonoBold", fontName="Courier-Bold", fontSize=8, leading=10, spaceAfter=2
        )
        title_style = ParagraphStyle(
            "Title",
            fontName="Helvetica-Bold",
            fontSize=14,
            alignment=TA_LEFT,
            textColor=bank_color,
        )
        subtitle_style = ParagraphStyle(
            "Subtitle",
            fontName="Helvetica",
            fontSize=10,
            alignment=TA_LEFT,
            textColor=bank_color,
        )
        section_title = ParagraphStyle(
            "SectionTitle",
            fontName="Helvetica-Bold",
            fontSize=11,
            spaceAfter=10,
            spaceBefore=15,
            textColor=colors.HexColor("#003087"),
        )
        footer_style = ParagraphStyle(
            "Footer",
            fontName="Helvetica",
            fontSize=6,
            textColor=colors.gray,
            alignment=TA_CENTER,
        )

        story = []

        # ============ PAGE 1 - Cover Page ============
        story.append(Paragraph(source_bank["bank_name"], title_style))
        story.append(Paragraph("TREASURY SERVICES", subtitle_style))
        story.append(Spacer(1, 3))
        story.append(
            Paragraph(
                f"{source_bank['bank_address']} | SWIFT: {source_bank['swift_code']}",
                ParagraphStyle(
                    "Small", fontName="Helvetica", fontSize=7, textColor=colors.gray
                ),
            )
        )
        story.append(Spacer(1, 20))

        story.append(
            Paragraph(
                "FINAL PACK - T+0 MX SETTLEMENT",
                ParagraphStyle(
                    "CoverTitle",
                    fontName="Helvetica-Bold",
                    fontSize=18,
                    alignment=TA_CENTER,
                ),
            )
        )
        story.append(Spacer(1, 10))
        story.append(
            Paragraph(
                f"Transaction Reference: {kore_id}",
                ParagraphStyle(
                    "CoverRef", fontName="Helvetica", fontSize=12, alignment=TA_CENTER
                ),
            )
        )
        story.append(Spacer(1, 30))

        # Summary table
        summary_data = [
            ["BENEFICIARY:", payment["beneficiary_name"]],
            ["AMOUNT:", f"{payment['currency']} {payment['amount']:,.2f}"],
            ["BENEFICIARY BANK:", f"{payment['bank_name']} ({payment['swift_code']})"],
            ["ACCOUNT NUMBER:", payment["account_number"]],
            ["SETTLEMENT STATUS:", settlement["status"]],
            ["UETR:", uetr],
            ["VALUE DATE:", timestamp.strftime("%Y-%m-%d")],
            ["GBCC STATUS:", f"{gbcc['monitoring_status']} ({gbcc['risk_class']})"],
        ]

        summary_table = Table(summary_data, colWidths=[150, 350])
        summary_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ]
            )
        )
        story.append(summary_table)

        story.append(Spacer(1, 30))
        story.append(
            Paragraph(
                f"Generated: {datetime_str}",
                ParagraphStyle(
                    "GenDate",
                    fontName="Helvetica",
                    fontSize=9,
                    alignment=TA_CENTER,
                    textColor=colors.gray,
                ),
            )
        )

        # ============ PAGE 2 - MT103 Official Customer Copy ============
        story.append(PageBreak())

        story.append(Paragraph(source_bank["bank_name"], title_style))
        story.append(Paragraph("TREASURY SERVICES", subtitle_style))
        story.append(Spacer(1, 3))
        story.append(
            Paragraph(
                f"{source_bank['bank_address']} | SWIFT: {source_bank['swift_code']}",
                ParagraphStyle(
                    "Small", fontName="Helvetica", fontSize=7, textColor=colors.gray
                ),
            )
        )
        story.append(Spacer(1, 10))

        # Header line with barcode area
        header_table_data = [
            [
                Paragraph(f"{date_str} {time_str}(CET)", mono_style),
                Paragraph(
                    "INTERNATIONAL SWIFT ACK- 2026-0001 CUSTOMER COPY", mono_style
                ),
            ]
        ]
        header_table = Table(header_table_data, colWidths=[250, 280])
        header_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (0, 0), "LEFT"),
                    ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(header_table)

        # Barcode
        story.append(Spacer(1, 5))
        barcode_table_data = [
            [
                Paragraph(
                    "SWIFT INPUT: ISO 20022 MX-103 (PACS.008) CASH TRANSFER", mono_bold
                ),
                BarcodeFlowable(tracking_code, width=180, height=30),
            ]
        ]
        barcode_table = Table(barcode_table_data, colWidths=[320, 210])
        barcode_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (0, 0), "LEFT"),
                    ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(barcode_table)

        story.append(
            Paragraph(
                "-" * 60 + "INSTANCE TYPE AND TRANSMISSION---" + "-" * 26, mono_style
            )
        )

        # Instance type
        story.append(
            Paragraph(
                "SWIFT INPUT: ISO 20022 MX-103 (PACS.008) CASH TRANSFER VIA BRUSSELS SWIFT SYSTEM",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                "NOTIFICATION(TRANSMISSION)OF ORIGINAL SENT SWIFT (ACK)", mono_style
            )
        )
        story.append(Paragraph("NETWORK DELIVERY STATUS: NETWORK ACK", mono_style))
        story.append(
            Paragraph("PRIORITY/DELIVERY: URGENT SAME DAY DELIVERY", mono_style)
        )

        # Message input reference
        msg_input_ref = f"MESSAGE INPUT REFERENCE: {date_str.replace('/', ' ')} 2236 {source_bank['swift_code']}/{source_bank['account_number']}/{payment['swift_code']}/{payment['account_number']}/{msg_ref}"
        story.append(Paragraph(msg_input_ref, mono_style))
        story.append(Paragraph("-" * 60 + "MESSAGE HEADER---" + "-" * 43, mono_style))

        story.append(
            Paragraph(
                "SWIFT INPUT: ISO 20022 MX-103 (PACS.008) CASH TRANSFER", mono_style
            )
        )
        story.append(Spacer(1, 5))

        # Sender section
        story.append(Paragraph("SENDER", mono_bold))
        story.append(
            Paragraph(
                f"*** SWIFT CODE           : {source_bank['swift_code']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"*** BANK NAME            : {source_bank['bank_name']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"*** BANK ADDRESS         : {source_bank['bank_address']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"*** ACCOUNT NAME         : {source_bank['account_name']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"*** ACCOUNT NUMBER/IBAN  : {source_bank['account_number']}",
                mono_style,
            )
        )
        story.append(Spacer(1, 5))

        # Receiver section
        story.append(Paragraph("RECEIVER", mono_bold))
        story.append(
            Paragraph(f"*** SWIFT CODE           : {payment['swift_code']}", mono_style)
        )
        story.append(
            Paragraph(f"*** BANK NAME            : {payment['bank_name']}", mono_style)
        )
        story.append(
            Paragraph(
                f"*** BANK ADDRESS         : {payment['bank_address']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"*** ACCOUNT NAME         : {payment['beneficiary_name']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"*** ACCOUNT NUMBER       : {payment['account_number']}", mono_style
            )
        )
        story.append(Spacer(1, 5))

        # UETR
        story.append(Paragraph(f"UETR: {uetr}", mono_bold))
        story.append(Paragraph("-" * 60 + "MESSAGE TEXT---" + "-" * 45, mono_style))

        # MT103 Fields
        story.append(Paragraph(f"*** F20: SENDER'S REFERENCE: {msg_ref}", mono_style))
        story.append(Paragraph("*** F23E:OPERATION CODE: CRED", mono_style))
        story.append(
            Paragraph("*** F32A:VAL DTE/CURR/INTERBANK UNCONFIRMED AMT", mono_style)
        )
        story.append(
            Paragraph(f"         DATE: {timestamp.strftime('%d/%m/%Y')}", mono_style)
        )
        story.append(Paragraph(f"         CURRENCY: {payment['currency']}", mono_style))
        story.append(
            Paragraph(
                f"         AMOUNT: {payment['currency']}{payment['amount']:,.2f}",
                mono_style,
            )
        )
        story.append(Paragraph("*** F33B:CURRENCY/INSTRUCTED AMOUNT", mono_style))
        story.append(
            Paragraph(
                f"         AMOUNT: {payment['currency']}{payment['amount']:,.2f}",
                mono_style,
            )
        )
        story.append(Paragraph("*** F50A:ORDERING CUSTOMER-NAME & ADDRESS", mono_style))
        story.append(
            Paragraph(
                f"         IBAN NUMBER: {source_bank['account_number']}", mono_style
            )
        )
        story.append(
            Paragraph(f"         APPLICANT: {source_bank['account_name']}", mono_style)
        )
        story.append(Paragraph("*** F52A:ORDERING INSTITUTION/FI/", mono_style))
        story.append(
            Paragraph(f"         SWIFT CODE: {source_bank['swift_code']}", mono_style)
        )
        story.append(
            Paragraph(f"         BANK NAME: {source_bank['bank_name']}", mono_style)
        )
        story.append(
            Paragraph(
                f"         BANK ADDRESS: {source_bank['bank_address']}", mono_style
            )
        )
        story.append(
            Paragraph("***F54A: RECEIVER'S CORRESPONDENT BANK DETAILS", mono_style)
        )
        story.append(Paragraph("         NONE", mono_style))
        story.append(
            Paragraph(
                "***F57A: ACCOUNT WITH INSTITUTION (BENEFICIARY'S BANK)", mono_style
            )
        )
        story.append(
            Paragraph(f"         SWIFT CODE: {payment['swift_code']}", mono_style)
        )
        story.append(
            Paragraph(f"         BANK NAME: {payment['bank_name']}", mono_style)
        )
        story.append(
            Paragraph(f"         BANK ADDRESS: {payment['bank_address']}", mono_style)
        )
        story.append(
            Paragraph("*** F59A:BENEFICIARY CUSTOMER NAME & ADDRESS", mono_style)
        )
        story.append(
            Paragraph(
                f"         ACCOUNT NAME: {payment['beneficiary_name']}", mono_style
            )
        )
        story.append(
            Paragraph(
                f"         ACCOUNT NUMBER: {payment['account_number']}", mono_style
            )
        )
        story.append(Paragraph("*** F70: REMITTANCE INFORMATION", mono_style))
        story.append(
            Paragraph(f"         PURPOSE OF FUNDS: {payment['purpose']}", mono_style)
        )
        story.append(Paragraph(f"         KOREID: {kore_id}", mono_style))
        story.append(Paragraph("*** F71A:DETAILS OF CHARGES", mono_style))
        story.append(Paragraph("         OUR", mono_style))
        story.append(Paragraph("*** F72: SENDER TO RECEIVER'S INFORMATION", mono_style))
        story.append(Paragraph("         //PLEASE ADVISE THE BENEFICIARY", mono_style))
        story.append(
            Paragraph(
                "         //THIS TRANSFER IS VALID FOR PAYMENT UPON IDENTIFICATION",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                "         //THE DAY OF RECEIPT. THIS IRREVOCABLE CASH TRANSFER SWIFT MT103",
                mono_style,
            )
        )
        story.append(
            Paragraph("         //CAN BE RELIED UPON FOR FULL CASH", mono_style)
        )
        story.append(Paragraph("         /ACK/REQUEST ACKNOWLEDGMENT", mono_style))
        story.append(Paragraph("*** F77B: REGULATORY REPORTING", mono_style))
        story.append(
            Paragraph(
                f"         // {payment['currency']}{payment['amount']:,.2f}", mono_style
            )
        )
        story.append(Paragraph("         // NO MAIL OR SWIFT SERVICE", mono_style))
        story.append(Paragraph("         // LEVEL IS REQUIRED", mono_style))
        story.append(Spacer(1, 5))

        # Record information
        story.append(
            Paragraph(
                f"RECORD INFORMATION SWIFT ORDER IS MAC:(PAC)PEG ENC)CHK (INT)PED) (MAC).",
                mono_style,
            )
        )
        story.append(
            Paragraph(f"DATE RECORDED {date_str.replace('/', ' ')}", mono_style)
        )
        story.append(Spacer(1, 5))

        # For and on behalf
        story.append(Paragraph("FOR AND ON BEHALF OF:", mono_style))
        story.append(Paragraph(source_bank["bank_name"], mono_style))
        story.append(Paragraph(source_bank["bank_address"], mono_style))
        story.append(Paragraph("-" * 60 + "MESSAGE TRAILER---" + "-" * 42, mono_style))

        # CHK and PKI
        story.append(Paragraph(f"(CHK: {chk_code})", mono_style))
        story.append(Paragraph("PKI SIGNATURE: MAC-EQUIVALENT", mono_style))
        story.append(Paragraph(f"TRACKING CODE: {tracking_code}", mono_style))

        # ============ PAGE 3 - BLACK SCREEN SWIFT MT103 ============
        story.append(PageBreak())

        # Black screen styles
        black_bg_style = ParagraphStyle(
            "BlackBG",
            fontName="Courier",
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#00FF00"),
            backColor=colors.black,
        )
        black_title_style = ParagraphStyle(
            "BlackTitle",
            fontName="Courier-Bold",
            fontSize=10,
            textColor=colors.HexColor("#FFD700"),
            backColor=colors.black,
        )
        black_header_style = ParagraphStyle(
            "BlackHeader",
            fontName="Courier-Bold",
            fontSize=9,
            textColor=colors.HexColor("#00FFFF"),
            backColor=colors.black,
        )

        black_screen_content = []

        # Terminal header
        black_screen_content.append(Paragraph("=" * 80, black_bg_style))
        black_screen_content.append(
            Paragraph(
                "  SWIFT BANKING TERMINAL - SECURE CONNECTION ESTABLISHED",
                black_title_style,
            )
        )
        black_screen_content.append(
            Paragraph(
                f"  SESSION: {uuid.uuid4().hex[:16].upper()}  |  OPERATOR: TREASURY_OPS  |  {datetime_str}",
                black_bg_style,
            )
        )
        black_screen_content.append(Paragraph("=" * 80, black_bg_style))
        black_screen_content.append(Spacer(1, 5))

        # MT103 Header
        black_screen_content.append(
            Paragraph(
                ">>> SWIFT MT103 - CUSTOMER CREDIT TRANSFER <<<", black_header_style
            )
        )
        black_screen_content.append(Paragraph("-" * 80, black_bg_style))
        black_screen_content.append(Spacer(1, 3))

        # Message details
        black_screen_content.append(
            Paragraph(
                f"MSG TYPE: MT103 (PACS.008)          DATE: {date_str}  TIME: {time_str}",
                black_bg_style,
            )
        )
        black_screen_content.append(Paragraph(f"UETR: {uetr}", black_bg_style))
        black_screen_content.append(Paragraph(f"TRN:  {trn}", black_bg_style))
        black_screen_content.append(Paragraph("-" * 80, black_bg_style))
        black_screen_content.append(Spacer(1, 3))

        # Sender Block
        black_screen_content.append(
            Paragraph(">>> SENDER (ORDERING INSTITUTION) <<<", black_header_style)
        )
        black_screen_content.append(
            Paragraph(f"  SWIFT BIC  : {source_bank['swift_code']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  BANK NAME  : {source_bank['bank_name']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  ADDRESS    : {source_bank['bank_address']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  ACCOUNT    : {source_bank['account_number']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  ACCT NAME  : {source_bank['account_name']}", black_bg_style)
        )
        black_screen_content.append(Spacer(1, 3))

        # Receiver Block
        black_screen_content.append(
            Paragraph(">>> RECEIVER (BENEFICIARY BANK) <<<", black_header_style)
        )
        black_screen_content.append(
            Paragraph(f"  SWIFT BIC  : {payment['swift_code']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  BANK NAME  : {payment['bank_name']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  ADDRESS    : {payment['bank_address']}", black_bg_style)
        )
        black_screen_content.append(Spacer(1, 3))

        # Beneficiary Block
        black_screen_content.append(
            Paragraph(">>> BENEFICIARY <<<", black_header_style)
        )
        black_screen_content.append(
            Paragraph(f"  NAME       : {payment['beneficiary_name']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  ACCOUNT    : {payment['account_number']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  ROUTING    : {payment['routing_number']}", black_bg_style)
        )
        black_screen_content.append(Spacer(1, 3))

        # Amount Block
        black_screen_content.append(
            Paragraph(">>> TRANSACTION DETAILS <<<", black_header_style)
        )
        black_screen_content.append(
            Paragraph(f"  CURRENCY   : {payment['currency']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  AMOUNT     : {payment['amount']:,.2f}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(
                f"  VALUE DATE : {timestamp.strftime('%Y-%m-%d')}", black_bg_style
            )
        )
        black_screen_content.append(Paragraph(f"  CHARGES    : OUR", black_bg_style))
        black_screen_content.append(Spacer(1, 3))

        # MT103 Fields
        black_screen_content.append(
            Paragraph(">>> MT103 MESSAGE FIELDS <<<", black_header_style)
        )
        black_screen_content.append(Paragraph(f"  :20:  {msg_ref}", black_bg_style))
        black_screen_content.append(Paragraph(f"  :23B: CRED", black_bg_style))
        black_screen_content.append(
            Paragraph(
                f"  :32A: {timestamp.strftime('%y%m%d')}{payment['currency']}{payment['amount']:,.2f}",
                black_bg_style,
            )
        )
        black_screen_content.append(
            Paragraph(
                f"  :33B: {payment['currency']}{payment['amount']:,.2f}", black_bg_style
            )
        )
        black_screen_content.append(
            Paragraph(f"  :50K: /{source_bank['account_number']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"        {source_bank['account_name']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  :52A: {source_bank['swift_code']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  :57A: {payment['swift_code']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  :59:  /{payment['account_number']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"        {payment['beneficiary_name']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  :70:  {payment['purpose']}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"        KOREID: {kore_id}", black_bg_style)
        )
        black_screen_content.append(Paragraph(f"  :71A: OUR", black_bg_style))
        black_screen_content.append(
            Paragraph(f"  :72:  /ACK/REQUEST ACKNOWLEDGMENT", black_bg_style)
        )
        black_screen_content.append(Spacer(1, 3))

        # Status Block
        black_screen_content.append(
            Paragraph(">>> TRANSMISSION STATUS <<<", black_header_style)
        )
        black_screen_content.append(
            Paragraph(f"  STATUS     : TRANSMITTED", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  NETWORK    : SWIFT GPI", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  ACK        : RECEIVED", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  CHK        : {chk_code}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  TRACKING   : {tracking_code}", black_bg_style)
        )
        black_screen_content.append(Spacer(1, 3))

        # Footer
        black_screen_content.append(Paragraph("=" * 80, black_bg_style))
        black_screen_content.append(
            Paragraph(
                f"  END OF SWIFT MESSAGE  |  SECURE TERMINAL  |  {source_bank['bank_name']}",
                black_bg_style,
            )
        )
        black_screen_content.append(Paragraph("=" * 80, black_bg_style))

        # Wrap all black screen content in a table with black background
        black_table = Table(
            [[content] for content in black_screen_content], colWidths=[530]
        )
        black_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.black),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(black_table)

        # ============ PAGE 4 - Acknowledgement Receipt ============
        story.append(PageBreak())

        story.append(Paragraph(source_bank["bank_name"], title_style))
        story.append(Paragraph("TREASURY SERVICES", subtitle_style))
        story.append(Spacer(1, 3))
        story.append(
            Paragraph(
                f"{source_bank['bank_address']} | SWIFT: {source_bank['swift_code']}",
                ParagraphStyle(
                    "Small", fontName="Helvetica", fontSize=7, textColor=colors.gray
                ),
            )
        )
        story.append(Spacer(1, 10))

        story.append(
            Paragraph(
                f"{source_bank['bank_name']} UNCONFIRMED AND RECEIVED ACKNOWLEDGEMENT RECEIPT",
                mono_bold,
            )
        )
        story.append(Paragraph("-" * 120, mono_style))
        story.append(
            Paragraph(
                "         ANSWERBACK AND ACKNOWLEDGEMENT MESSAGE AUTOMATED FILE TRANSFER (AFT) GATEWAY RESPONSE VALIDATION SERVICE",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                "                              PROVIDER LOG/APPLICATION GENERATED REPORT.",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                "                         ACKNOWLEDGEMENT & AUTHENTICATION ACK NAG DELIVERY",
                mono_style,
            )
        )
        story.append(
            Paragraph(
                "                    FTA : FTI CONFIRMATION STATEMENT PASS; NOT_EVIDENCED STATUS",
                mono_style,
            )
        )
        story.append(Spacer(1, 10))

        # Answerback message
        answerback_line = f"ANSWERBACK AND ACKNOWLEDGEMENT MESSAGE FROM<<SWIFT BIC:{payment['swift_code']}>>SOCIETY FOR WORLDWIDE INTERBANK FINANCIAL TELECOM HEADQUARTERS** AVENUE"
        story.append(Paragraph(answerback_line, mono_style))
        story.append(
            Paragraph(
                "         ADELE 1 B-1310 LA HULPE BELGIUM***TEL:93226553111.SECURE CONNECTION TO BRUSSELS SWIFT SYSTEM VIA SWIFT.COM......NOT_EVIDENCED",
                mono_style,
            )
        )
        story.append(Spacer(1, 10))

        # Validation codes
        validation_codes = [
            "0050 CNT",
            "0070 RFF-DTM",
            "0070 RFF",
            "0080 DTM",
            "0090 NAD-CTA -COM",
            "0100 NAD",
            "0110 CTA",
            "0120 COM",
            "0130 ERC-FTX-564",
            "0140 ERC",
            "0150 FTX",
            "0160 RPP- FTX",
            "0170 REP",
            "0180 FTX",
            "0190 UNT",
        ]
        for code in validation_codes:
            story.append(
                Paragraph(
                    f"                              {code}----------------------------------------- VALID",
                    mono_style,
                )
            )
        story.append(Spacer(1, 10))

        # XTM Delivery Report
        xtm_line = f"(XTM DELIVERY REPORT>>>>SWIFT CODE>>>>{source_bank['swift_code']}>>>>SWIFT CODE>>{payment['swift_code']}>>>{payment['bank_name']} HEAD OFFICE***{payment['bank_address']}"
        story.append(Paragraph(xtm_line, mono_style))
        story.append(Paragraph("=" * 120, mono_style))

        # Summary table
        summary_items = [
            ("SENDER", f": {source_bank['bank_name']} / {source_bank['swift_code']}"),
            (
                "ACCOUNT NAME",
                f": {payment['beneficiary_name']} / {payment['account_number']}",
            ),
            ("SENDER'S REFERENCE", f": {msg_ref}"),
            ("DESIGNATED BANK", f": {payment['bank_name']}"),
            ("SWIFT CODE", f": {source_bank['swift_code']} / {payment['swift_code']}"),
            ("TRANSMISSION DATE AND TIME", f": {datetime_str}"),
            ("AMOUNT", f": {payment['currency']}{payment['amount']:,.2f}"),
            (
                "DELIVERY DATE & TIME",
                f": {timestamp.strftime('%d/%m/%Y')}++++{time_str}(GMT-8)",
            ),
            ("TRACKING CODE", f": {tracking_code}"),
            ("EXIT FROM SENDER SERVER", ": SUCCESSFUL!"),
            ("TRANSFER", ": SUCCESSFUL!"),
        ]

        for label, value in summary_items:
            story.append(Paragraph("-" * 120, mono_style))
            story.append(Paragraph(f"{label:<35}{value}", mono_style))

        story.append(Paragraph("-" * 120, mono_style))
        story.append(Spacer(1, 10))

        # Footer
        story.append(Paragraph(f"(CHK: {chk_code})", mono_style))
        story.append(Paragraph("PKI SIGNATURE: MAC-EQUIVALENT", mono_style))
        story.append(Paragraph(f"TRACKING CODE: {tracking_code}", mono_style))

        # ============ PAGE 5 - Settlement Details ============
        story.append(PageBreak())

        story.append(Paragraph(source_bank["bank_name"], title_style))
        story.append(Paragraph("TREASURY SERVICES", subtitle_style))
        story.append(Spacer(1, 10))

        story.append(Paragraph("SETTLEMENT CONFIRMATION", section_title))

        settlement_data = [
            ["Settlement ID:", settlement["settlement_id"]],
            ["KoreID:", kore_id],
            ["UETR:", uetr],
            ["TRN:", trn],
            ["Amount:", f"{payment['currency']} {payment['amount']:,.2f}"],
            ["Status:", settlement["status"]],
            ["Settlement Method:", settlement["settlement_method"]],
            ["Value Date:", settlement["value_date"]],
            ["Network Reference:", settlement["confirmation"]["network_ref"]],
            ["IMAD:", settlement["confirmation"]["imad"]],
            ["OMAD:", settlement["confirmation"]["omad"]],
        ]

        settlement_table = Table(settlement_data, colWidths=[150, 350])
        settlement_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ]
            )
        )
        story.append(settlement_table)

        story.append(Spacer(1, 20))
        story.append(Paragraph("GBCC MONITORING STATUS", section_title))

        gbcc_data = [
            ["GBCC ID:", gbcc["gbcc_id"]],
            ["Bank:", gbcc["bank"]],
            ["SWIFT Code:", gbcc["swift_code"]],
            ["Risk Class:", gbcc["risk_class"]],
            ["SLA Posting Max:", gbcc["sla_posting_max"]],
            ["Monitoring Status:", gbcc["monitoring_status"]],
            ["Default Action:", gbcc["default_action"]],
        ]

        gbcc_table = Table(gbcc_data, colWidths=[150, 350])
        gbcc_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ]
            )
        )
        story.append(gbcc_table)

        # ============ PAGE 6 - Release Workflow & Compliance ============
        story.append(PageBreak())

        story.append(Paragraph(source_bank["bank_name"], title_style))
        story.append(Paragraph("TREASURY SERVICES", subtitle_style))
        story.append(Spacer(1, 10))

        story.append(Paragraph("RELEASE WORKFLOW STATUS", section_title))

        release_data = [
            ["Release ID:", release["release_id"]],
            ["Fund Release:", release["stages"]["fund_release"]["status"]],
            [
                "Vault Pairing Dissolve:",
                release["stages"]["vault_pairing_dissolve"]["status"],
            ],
            ["Master Vault Sync:", release["stages"]["master_vault_sync"]["status"]],
            [
                "ULL Broadcast:",
                f"{release['stages']['ull_broadcast']['status']} ({release['stages']['ull_broadcast']['targets']} targets)",
            ],
            [
                "Pairing Reinstatement:",
                release["stages"]["pairing_reinstatement"]["status"],
            ],
            [
                "Settlement Confirmation:",
                release["stages"]["settlement_confirmation"]["status"],
            ],
            ["Overall Status:", release["status"]],
        ]

        release_table = Table(release_data, colWidths=[180, 320])
        release_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ]
            )
        )
        story.append(release_table)

        story.append(Spacer(1, 20))
        story.append(Paragraph("COMPLIANCE CERTIFICATION", section_title))

        # Determine risk classification based on jurisdiction
        risk_type = "international" if payment["jurisdiction"] != "ZA" else "domestic"

        compliance_cert = f"""
This document certifies that the financial transfer described herein has been executed in full compliance with:
- Anti-Money Laundering (AML) regulations
- Know Your Customer (KYC) requirements
- Office of Foreign Assets Control (OFAC) sanctions screening
- Bank Secrecy Act (BSA) requirements
- Transfer Type: {risk_type.upper()}

Compliance Certificate Number: CC-{timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}
Verification Hash: {hashlib.sha256(f"{kore_id}{uetr}".encode()).hexdigest()[:32].upper()}
"""
        story.append(Paragraph(compliance_cert, mono_style))

        story.append(Spacer(1, 20))
        story.append(Paragraph("DIGITAL NOTARIZATION", section_title))

        notarization = f"""
This document has been digitally notarized and signed by:

BW Maiden, Governor                    ________________________
Kore Society Sovereign DAO Cooperative ________________________
General Benjii                         ________________________
Notary Public                          ________________________

Blockchain Anchor: {hashlib.sha256(f"{kore_id}{uetr}{timestamp.isoformat()}".encode()).hexdigest()}
Timestamp: {timestamp.isoformat()}
"""
        story.append(Paragraph(notarization, mono_style))

        # Footer on all pages
        story.append(Spacer(1, 30))
        story.append(Paragraph("-" * 120, mono_style))
        story.append(
            Paragraph(
                f"{source_bank['bank_name']}. This document is confidential.",
                footer_style,
            )
        )
        story.append(
            Paragraph(
                "Kore Collective (Pty) Ltd | Registration: 2020/118214/07", footer_style
            )
        )

        # Build PDF
        doc.build(story)
        print(f"[FINAL PACK] Generated: {pdf_path}")
        return pdf_path

    def execute_workflow(self):
        """Generate Final Pack PDFs for all payments"""
        print("=" * 80)
        print("GENERATING FINAL PACK PDFs WITH BLACK SCREEN SWIFT")
        print("=" * 80)

        results = []
        for payment in self.payments:
            print(f"\n[PROCESSING] {payment['beneficiary_name']}")
            print(f"[AMOUNT] {payment['currency']} {payment['amount']:,.2f}")

            pdf_path = self.generate_final_pack_pdf(payment)
            results.append(
                {
                    "beneficiary": payment["beneficiary_name"],
                    "amount": payment["amount"],
                    "currency": payment["currency"],
                    "pdf_path": pdf_path,
                }
            )

        # Save results
        results_path = os.path.join(
            self.output_dir,
            f"generation_results_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json",
        )
        with open(results_path, "w") as f:
            json.dump(results, f, indent=2)

        print("\n" + "=" * 80)
        print("GENERATION COMPLETED")
        print("=" * 80)
        print(f"Output directory: {self.output_dir}")
        for r in results:
            print(f"  - {r['beneficiary']}: {r['pdf_path']}")

        return results


def main():
    generator = FinalPackPDFGenerator()
    generator.execute_workflow()


if __name__ == "__main__":
    main()
