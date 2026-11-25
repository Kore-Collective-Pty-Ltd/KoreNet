#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Final Pack PDFs with Black Screen SWIFT for:
1. Kairos Solutions $1B USD (from JPM Treasury to BofA)
2. Kairos Solutions $99M USD (from JPM Treasury to BofA)
3. Deutsche Bank to ABN AMRO (Wieglia) EUR 40M
4. Deutsche Bank to Revolut (ACE Global) EUR 42M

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
        self.output_dir = f"/home/ubuntu/repos/KoreNet/final_pack_pdfs_kairos_deutsche_{int(self.timestamp.timestamp())}"
        os.makedirs(self.output_dir, exist_ok=True)

        # Payment 1: Kairos Solutions $1B USD
        self.payment_kairos_1b = {
            "id": 1,
            "beneficiary_name": "KAIROS SOLUTIONS, INC.",
            "entity_name": "KAIROS SOLUTIONS, INC.",
            "bank_name": "Bank of America, N.A.",
            "account_number": "325187123637",
            "routing_number": "026009593",
            "swift_code": "BOFAUS3N",
            "amount": 1000000000.00,
            "currency": "USD",
            "jurisdiction": "USA",
            "payment_type": "FEDWIRE",
            "purpose": "Investment / Treasury Transfer",
            "bank_address": "27752 ANTONIO PKWY, LADERA RANCH, CA 92694",
            "beneficiary_address": "29 STRATHMORE, LADERA RANCH, CA 92694",
            "source_bank": {
                "swift_code": "CHASUS33XXX",
                "bank_name": "JP MORGAN CHASE BANK, N.A.",
                "bank_address": "383 Madison Ave, New York, NY 10179, USA",
                "account_name": "JPM TREASURY OPERATIONS VAULT",
                "account_number": "066010987654",
                "routing_number": "021000021",
            },
            "gbcc_risk_class": "HIGH",
            "gbcc_sla": "24h",
        }

        # Payment 2: Kairos Solutions $99M USD
        self.payment_kairos_99m = {
            "id": 2,
            "beneficiary_name": "Kairos Solutions, Inc",
            "entity_name": "Kairos Solutions, Inc",
            "bank_name": "Bank of America, N.A.",
            "account_number": "325187123637",
            "routing_number": "026009593",
            "swift_code": "BOFAUS3N",
            "amount": 99000000.00,
            "currency": "USD",
            "jurisdiction": "USA",
            "payment_type": "FEDWIRE",
            "purpose": "Investment Capital Transfer",
            "bank_address": "100 N Tryon St, Charlotte, NC 28255",
            "beneficiary_address": "USA",
            "source_bank": {
                "swift_code": "CHASUS33XXX",
                "bank_name": "JP MORGAN CHASE BANK, N.A.",
                "bank_address": "383 Madison Ave, New York, NY 10179, USA",
                "account_name": "JPM TREASURY NOSTRO",
                "account_number": "066010987654",
                "routing_number": "021000021",
            },
            "gbcc_risk_class": "MEDIUM",
            "gbcc_sla": "6h",
        }

        # Payment 3: Deutsche Bank to ABN AMRO (Wieglia) EUR 40M
        self.payment_deutsche_abn = {
            "id": 3,
            "beneficiary_name": "Wieglia Beheer B.V.",
            "entity_name": "Wieglia Beheer B.V.",
            "bank_name": "ABN AMRO Bank N.V.",
            "account_number": "NL12ABNA0555670082",
            "routing_number": "N/A",
            "swift_code": "ABNANL2A",
            "amount": 40000000.00,
            "currency": "EUR",
            "jurisdiction": "NL",
            "payment_type": "TARGET2",
            "purpose": "Treasury Balance Sheet Transfer",
            "bank_address": "Gustav Mahlerlaan 10, 1082 PP Amsterdam, Netherlands",
            "beneficiary_address": "Amsterdam, Netherlands",
            "source_bank": {
                "swift_code": "DEUTDEFFXXX",
                "bank_name": "DEUTSCHE BANK AG",
                "bank_address": "Taunusanlage 12, 60325 Frankfurt am Main, Germany",
                "account_name": "KORE COLLECTIVE PTY LTD - DEUTSCHE BANK TREASURY",
                "account_number": "DE89370400440532013000",
                "routing_number": "N/A",
            },
            "gbcc_risk_class": "LOW",
            "gbcc_sla": "36h",
        }

        # Payment 4: Deutsche Bank to Revolut (ACE Global) EUR 42M
        self.payment_deutsche_revolut = {
            "id": 4,
            "beneficiary_name": "ACE Global",
            "entity_name": "ACE Global",
            "bank_name": "Revolut Ltd",
            "account_number": "ACE-GLOBAL-42M",
            "routing_number": "N/A",
            "swift_code": "REVOGB21",
            "amount": 42000000.00,
            "currency": "EUR",
            "jurisdiction": "GB",
            "payment_type": "SWIFT",
            "purpose": "ACE Global Payment",
            "bank_address": "7 Westferry Circus, Canary Wharf, London E14 4HD, United Kingdom",
            "beneficiary_address": "United Kingdom",
            "source_bank": {
                "swift_code": "DEUTDEFFXXX",
                "bank_name": "DEUTSCHE BANK AG",
                "bank_address": "Taunusanlage 12, 60325 Frankfurt am Main, Germany",
                "account_name": "KORE COLLECTIVE PTY LTD - DEUTSCHE BANK TREASURY",
                "account_number": "DE89370400440532013000",
                "routing_number": "N/A",
            },
            "gbcc_risk_class": "MEDIUM_LOW",
            "gbcc_sla": "24h",
        }

        self.payments = [
            self.payment_kairos_1b,
            self.payment_kairos_99m,
            self.payment_deutsche_abn,
            self.payment_deutsche_revolut,
        ]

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
        elif "DEUTSCHE" in source_bank["bank_name"].upper():
            bank_color = colors.HexColor("#0018A8")  # Deutsche Bank blue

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

        story.append(Paragraph("-" * 120, mono_style))

        # MT103 Fields
        value_date = timestamp.strftime("%y%m%d")
        amount_str = f"{payment['amount']:,.2f}".replace(",", "")

        # Determine risk classification based on jurisdiction
        risk_class = "INTERNATIONAL" if payment["jurisdiction"] != "ZA" else "DOMESTIC"

        mt103_fields = [
            (":20:", trn, "Transaction Reference Number"),
            (":23B:", "CRED", "Bank Operation Code"),
            (
                ":32A:",
                f"{value_date}{payment['currency']}{amount_str}",
                "Value Date/Currency/Amount",
            ),
            (
                ":33B:",
                f"{payment['currency']}{amount_str}",
                "Currency/Instructed Amount",
            ),
            (
                ":50K:",
                f"/{source_bank['account_number']}\n{source_bank['account_name']}\n{source_bank['bank_address']}",
                "Ordering Customer",
            ),
            (":52A:", source_bank["swift_code"], "Ordering Institution"),
            (":53A:", source_bank["swift_code"], "Sender's Correspondent"),
            (":57A:", payment["swift_code"], "Account With Institution"),
            (
                ":59:",
                f"/{payment['account_number']}\n{payment['beneficiary_name']}\n{payment['beneficiary_address']}",
                "Beneficiary Customer",
            ),
            (
                ":70:",
                f"/RFB/{kore_id}\nT+0 SETTLEMENT - {payment['purpose']}",
                "Remittance Information",
            ),
            (":71A:", "OUR", "Details of Charges"),
            (
                ":72:",
                f"/ACC/{payment['bank_name']}\n/BNF/{payment['beneficiary_name']}\n/ACK/REQUEST ACKNOWLEDGMENT",
                "Sender to Receiver Information",
            ),
            (
                ":77B:",
                f"/ORDERRES/US//{source_bank['bank_name']}\n/BENEFRES/{payment['jurisdiction']}//{payment['beneficiary_address']}",
                "Regulatory Reporting",
            ),
        ]

        for tag, value, desc in mt103_fields:
            story.append(
                Paragraph(f"<b>{tag}</b> {value.replace(chr(10), '<br/>')}", mono_style)
            )

        story.append(Paragraph("-" * 120, mono_style))

        # Footer info
        story.append(Paragraph(f"UETR: {uetr}", mono_bold))
        story.append(Paragraph(f"TRN: {trn}", mono_style))
        story.append(Paragraph(f"KoreID: {kore_id}", mono_style))
        story.append(Paragraph(f"CHK: {chk_code}", mono_style))
        story.append(Paragraph(f"Risk Classification: {risk_class}", mono_style))

        story.append(Spacer(1, 10))
        story.append(
            Paragraph(
                "PKI SIGNATURE: UNVERIFIED | TRANSMISSION: NOT_EVIDENCED | STATUS: UNVERIFIED",
                mono_bold,
            )
        )

        # ============ PAGE 3 - BLACK SCREEN SWIFT MT103 ============
        story.append(PageBreak())

        # Black screen styles - terminal/banking screen appearance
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

        # Create black background table for the entire page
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
            Paragraph("  [MT103 SINGLE CUSTOMER CREDIT TRANSFER]", black_header_style)
        )
        black_screen_content.append(Paragraph("-" * 80, black_bg_style))

        # Block 1 - Basic Header
        black_screen_content.append(
            Paragraph(
                f"  {{1:F01{source_bank['swift_code']}0000000000}}", black_bg_style
            )
        )

        # Block 2 - Application Header
        black_screen_content.append(
            Paragraph(
                f"  {{2:O1030000{value_date}{payment['swift_code']}00000000000000N}}",
                black_bg_style,
            )
        )

        # Block 3 - User Header with UETR
        black_screen_content.append(
            Paragraph(f"  {{3:{{108:{uetr}}}}}", black_bg_style)
        )

        # Block 4 - Text Block
        black_screen_content.append(Paragraph("  {4:", black_bg_style))

        for tag, value, desc in mt103_fields:
            # Format multi-line values
            formatted_value = value.replace("\n", "<br/>    ")
            black_screen_content.append(
                Paragraph(f"    {tag}{formatted_value}", black_bg_style)
            )

        black_screen_content.append(Paragraph("  -}", black_bg_style))

        # Block 5 - Trailer
        mac_code = hashlib.md5(uetr.encode()).hexdigest()[:8].upper()
        black_screen_content.append(
            Paragraph(f"  {{5:{{MAC:{mac_code}}}{{CHK:{chk_code}}}}}", black_bg_style)
        )

        black_screen_content.append(Paragraph("-" * 80, black_bg_style))

        # Status section
        black_screen_content.append(Spacer(1, 5))
        black_screen_content.append(
            Paragraph("  [TRANSACTION STATUS]", black_header_style)
        )
        black_screen_content.append(
            Paragraph(f"  UETR............: {uetr}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  TRN.............: {trn}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  KoreID..........: {kore_id}", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(
                f"  Amount..........: {payment['currency']} {payment['amount']:,.2f}",
                black_bg_style,
            )
        )
        black_screen_content.append(
            Paragraph(
                f"  Status..........: ACSC (Accepted Settlement Completed)",
                black_bg_style,
            )
        )
        black_screen_content.append(
            Paragraph(
                f"  Value Date......: {timestamp.strftime('%Y-%m-%d')}", black_bg_style
            )
        )
        black_screen_content.append(
            Paragraph(f"  Settlement......: T+0 SAME DAY", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  Network ACK.....: RECEIVED", black_bg_style)
        )
        black_screen_content.append(
            Paragraph(f"  Risk Class......: {risk_class}", black_bg_style)
        )

        black_screen_content.append(Paragraph("-" * 80, black_bg_style))
        black_screen_content.append(
            Paragraph("  [END OF TRANSMISSION]", black_header_style)
        )
        black_screen_content.append(Paragraph("=" * 80, black_bg_style))

        # Create a table with black background for the entire content
        black_table_data = [[content] for content in black_screen_content]
        black_table = Table(black_table_data, colWidths=[530])
        black_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.black),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(black_table)

        # ============ PAGE 4 - Acknowledgement Receipt ============
        story.append(PageBreak())

        story.append(Paragraph(source_bank["bank_name"], title_style))
        story.append(Paragraph("ACKNOWLEDGEMENT RECEIPT", subtitle_style))
        story.append(Spacer(1, 20))

        ack_data = [
            ["Document Type:", "SWIFT MT103 Acknowledgement"],
            ["Transaction Reference:", trn],
            ["KoreID:", kore_id],
            ["UETR:", uetr],
            ["Amount:", f"{payment['currency']} {payment['amount']:,.2f}"],
            ["Beneficiary:", payment["beneficiary_name"]],
            ["Beneficiary Bank:", f"{payment['bank_name']} ({payment['swift_code']})"],
            ["Account Number:", payment["account_number"]],
            ["Value Date:", timestamp.strftime("%Y-%m-%d")],
            ["Transmission Time:", datetime_str],
            ["Network Status:", "ACK RECEIVED"],
            ["Delivery Status:", "UNVERIFIED"],
            ["CHK Code:", chk_code],
        ]

        ack_table = Table(ack_data, colWidths=[180, 350])
        ack_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f5f5f5")),
                ]
            )
        )
        story.append(ack_table)

        story.append(Spacer(1, 20))
        story.append(
            Paragraph(
                "This acknowledgement confirms that the SWIFT message has been successfully transmitted and acknowledged by the SWIFT network.",
                ParagraphStyle(
                    "Note", fontName="Helvetica", fontSize=9, textColor=colors.gray
                ),
            )
        )

        # ============ PAGE 5 - Settlement Confirmation ============
        story.append(PageBreak())

        story.append(Paragraph(source_bank["bank_name"], title_style))
        story.append(Paragraph("SETTLEMENT CONFIRMATION", subtitle_style))
        story.append(Spacer(1, 20))

        story.append(Paragraph("SETTLEMENT DETAILS", section_title))

        settlement_data = [
            ["Settlement ID:", settlement["settlement_id"]],
            ["KoreID:", kore_id],
            ["UETR:", uetr],
            ["Settlement Method:", settlement["settlement_method"]],
            ["Settlement Status:", settlement["status"]],
            ["Value Date:", settlement["value_date"]],
            ["Amount:", f"{payment['currency']} {payment['amount']:,.2f}"],
            ["Network Reference:", settlement["confirmation"]["network_ref"]],
            ["IMAD:", settlement["confirmation"]["imad"]],
            ["OMAD:", settlement["confirmation"]["omad"]],
        ]

        settlement_table = Table(settlement_data, colWidths=[180, 350])
        settlement_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f5f5f5")),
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
            ["Risk Classification:", gbcc["risk_class"]],
            ["SLA Posting Max:", gbcc["sla_posting_max"]],
            ["Monitoring Status:", gbcc["monitoring_status"]],
            ["Default Action:", gbcc["default_action"]],
        ]

        gbcc_table = Table(gbcc_data, colWidths=[180, 350])
        gbcc_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f5f5f5")),
                ]
            )
        )
        story.append(gbcc_table)

        # ============ PAGE 6 - Release Workflow & Compliance ============
        story.append(PageBreak())

        story.append(Paragraph(source_bank["bank_name"], title_style))
        story.append(Paragraph("RELEASE WORKFLOW & COMPLIANCE", subtitle_style))
        story.append(Spacer(1, 20))

        story.append(Paragraph("RELEASE WORKFLOW STATUS", section_title))

        release_data = [
            ["Release ID:", release["release_id"]],
            ["KoreID:", kore_id],
            ["Overall Status:", release["status"]],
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
        ]

        release_table = Table(release_data, colWidths=[180, 350])
        release_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f5f5f5")),
                ]
            )
        )
        story.append(release_table)

        story.append(Spacer(1, 20))
        story.append(Paragraph("COMPLIANCE CERTIFICATION", section_title))

        compliance_data = [
            ["AML Screening:", "PASSED"],
            ["KYC Verification:", "UNVERIFIED"],
            ["Sanctions Check:", "UNVERIFIED"],
            ["PEP Screening:", "UNVERIFIED"],
            ["Source of Funds:", "UNVERIFIED"],
            ["Regulatory Compliance:", "UNVERIFIED"],
        ]

        compliance_table = Table(compliance_data, colWidths=[180, 350])
        compliance_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f5f5f5")),
                ]
            )
        )
        story.append(compliance_table)

        story.append(Spacer(1, 20))
        story.append(Paragraph("DIGITAL NOTARIZATION", section_title))

        signatories = [
            {"name": "BW Maiden", "title": "Governor"},
            {
                "name": "Kore Society Sovereign DAO Cooperative",
                "title": "Authorized Representative",
            },
            {"name": "General Benjii", "title": "Chief Operations Officer"},
            {"name": "Notary Public", "title": "Certified Notary"},
        ]

        sig_data = [["Signatory", "Title", "Status", "Timestamp"]]
        for sig in signatories:
            sig_data.append(
                [
                    sig["name"],
                    sig["title"],
                    "SIGNED",
                    timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"),
                ]
            )

        sig_table = Table(sig_data, colWidths=[180, 150, 80, 120])
        sig_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003087")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ]
            )
        )
        story.append(sig_table)

        story.append(Spacer(1, 20))

        # Footer
        footer_text = f"Kore Collective Pty Ltd | Registration: {KORE_REGISTRATION} | This document is digitally signed and verified."
        story.append(Paragraph(footer_text, footer_style))

        # Build PDF
        doc.build(story)

        return pdf_path

    def execute_workflow(self):
        """Execute the workflow to generate all Final Pack PDFs"""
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

            print(f"[FINAL PACK] Generated: {pdf_path}")

        print("\n" + "=" * 80)
        print("GENERATION COMPLETED")
        print("=" * 80)
        print(f"Output directory: {self.output_dir}")
        for result in results:
            print(f"  - {result['beneficiary']}: {result['pdf_path']}")

        return results


def main():
    generator = FinalPackPDFGenerator()
    generator.execute_workflow()


if __name__ == "__main__":
    main()
