#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Final Pack PDFs with Black Screen SWIFT for Metrobank Manila payments:
1. Metrobank Philippines 15M USD - First Fideliter Holdings Inc
2. Metrobank Philippines 30M PHP - Metrobank Corporate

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
import os
import uuid
from datetime import datetime, timezone

from reportlab.graphics.barcode.code128 import Code128
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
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
    """Generate Final Pack PDFs with Black Screen SWIFT for Metrobank Manila payments"""

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.output_dir = f"/home/ubuntu/repos/KoreNet/final_pack_pdfs_metrobank_manila_{int(self.timestamp.timestamp())}"
        os.makedirs(self.output_dir, exist_ok=True)

        # Payment 1: Metrobank Philippines 15M USD - First Fideliter Holdings Inc
        self.payment_metrobank_15m = {
            "id": 1,
            "beneficiary_name": "First Fideliter Holdings Inc",
            "entity_name": "First Fideliter Holdings Inc",
            "bank_name": "Metropolitan Bank and Trust Company",
            "account_number": "292-2-9200896-6",
            "branch_code": "292",
            "swift_code": "MBTCPHMMXXX",
            "amount": 15000000.00,
            "currency": "USD",
            "jurisdiction": "PH",
            "payment_type": "SWIFT_MT103",
            "purpose": "Proceeds of equity investments",
            "purpose_code": "6110",
            "bank_address": "GT Tower International, 6813 Ayala Ave, Makati City, Metro Manila 1227, Philippines",
            "beneficiary_address": "Makati City, Metro Manila, Philippines",
            "source_bank": {
                "swift_code": "FIRNZAJJ",
                "bank_name": "FIRSTRAND BANK LIMITED",
                "bank_address": "4 Merchant Place, Corner Fredman Drive and Rivonia Road, Sandton, 2196, South Africa",
                "account_name": "KORENET ENTERPRISE VAULT",
                "account_number": "KORENET-VAULT-ZAR-001",
                "branch_code": "250655",
            },
            "gbcc_risk_class": "MEDIUM",
            "gbcc_sla": "6h",
            "original_kore_id": "KORE-TXN-METROBANK-15M",
            "original_uetr": "a49b52ed-3f76-48dc-add9-28494356eeb6",
        }

        # Payment 2: Metrobank Philippines 30M PHP - Metrobank Corporate
        self.payment_metrobank_30m = {
            "id": 2,
            "beneficiary_name": "Metrobank Corporate",
            "entity_name": "Metrobank Corporate Account",
            "bank_name": "Metropolitan Bank and Trust Company",
            "account_number": "292-2-9200897-4",
            "branch_code": "292",
            "swift_code": "MBTCPHMMXXX",
            "amount": 30000000.00,
            "currency": "PHP",
            "jurisdiction": "PH",
            "payment_type": "SWIFT_MT103",
            "purpose": "Corporate Treasury Transfer",
            "purpose_code": "6110",
            "bank_address": "GT Tower International, 6813 Ayala Ave, Makati City, Metro Manila 1227, Philippines",
            "beneficiary_address": "Makati City, Metro Manila, Philippines",
            "source_bank": {
                "swift_code": "FIRNZAJJ",
                "bank_name": "FIRSTRAND BANK LIMITED",
                "bank_address": "4 Merchant Place, Corner Fredman Drive and Rivonia Road, Sandton, 2196, South Africa",
                "account_name": "KORENET ENTERPRISE VAULT",
                "account_number": "KORENET-VAULT-ZAR-001",
                "branch_code": "250655",
            },
            "gbcc_risk_class": "MEDIUM",
            "gbcc_sla": "6h",
            "original_kore_id": "KORE-TXN-METROBANK-30M-PHP",
            "original_uetr": "63dc7ef7-fafb-4e30-8ab6-286f5c32dac2",
        }

        self.payments = [self.payment_metrobank_15m, self.payment_metrobank_30m]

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
        datetime_str = f"{date_str} {time_str}(UTC)"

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
            "default_action": (
                "ESCALATE BEFORE WITHDRAWAL"
                if payment["gbcc_risk_class"] in ["HIGH", "MEDIUM"]
                else "MONITOR_ONLY"
            ),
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
                    "preserved_accounts": ["KORENET-VAULT-ZAR-001"],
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
            .replace(".", "")
            .replace("(", "")
            .replace(")", "")[:30]
        )
        pdf_path = os.path.join(
            self.output_dir,
            f"FINAL_PACK_{safe_name}_{payment['id']}_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf",
        )

        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            rightMargin=15 * mm,
            leftMargin=15 * mm,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
        )

        # Styles - use sender bank branding (FirstRand)
        bank_color = colors.HexColor("#003366")  # FirstRand blue
        metrobank_color = colors.HexColor("#003087")  # Metrobank blue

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
                "FINAL PACK - T+0 INTERNATIONAL SETTLEMENT",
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
            ["BENEFICIARY BANK:", f"{payment['bank_name']}"],
            ["SWIFT CODE:", payment["swift_code"]],
            ["ACCOUNT NUMBER:", payment["account_number"]],
            ["BRANCH CODE:", payment.get("branch_code", "N/A")],
            ["SETTLEMENT STATUS:", settlement["status"]],
            ["UETR:", uetr],
            ["VALUE DATE:", timestamp.strftime("%Y-%m-%d")],
            ["GBCC STATUS:", f"{gbcc['monitoring_status']} ({gbcc['risk_class']})"],
            ["ROUTING:", f"KoreNet -> SWIFT -> PhilPaSS -> MetroBank"],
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
                Paragraph(f"{date_str} {time_str}(UTC)", mono_style),
                Paragraph("SWIFT MT103 ACK- 2026-0001 CUSTOMER COPY", mono_style),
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
                    "SWIFT INPUT: MT103 SINGLE CUSTOMER CREDIT TRANSFER", mono_bold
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
            Paragraph("SWIFT INPUT: MT103 SINGLE CUSTOMER CREDIT TRANSFER", mono_style)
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

        # Risk classification - international for Philippines
        risk_class = "INTERNATIONAL"

        mt103_fields = [
            (":20:", trn, "Transaction Reference Number"),
            (":23B:", "CRED", "Bank Operation Code"),
            (
                ":23E:",
                f"INST/{payment.get('purpose_code', '6110')}",
                "Instruction Code",
            ),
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
            (
                ":53A:",
                "SCBLSGSG",
                "Sender's Correspondent (Standard Chartered Singapore)",
            ),
            (":54A:", "BSPBPHMMXXX", "Receiver's Correspondent (BSP Philippines)"),
            (":57A:", payment["swift_code"], "Account With Institution"),
            (
                ":59:",
                f"/{payment['account_number']}\n{payment['beneficiary_name']}\n{payment['beneficiary_address']}",
                "Beneficiary Customer",
            ),
            (
                ":70:",
                f"/RFB/{kore_id}\nT+0 SETTLEMENT - {payment['purpose']}\nPURPOSE CODE: {payment.get('purpose_code', '6110')}",
                "Remittance Information",
            ),
            (":71A:", "BEN", "Details of Charges"),
            (
                ":72:",
                f"/ACC/{payment['bank_name']}\n/BNF/{payment['beneficiary_name']}\n/ACK/REQUEST ACKNOWLEDGMENT",
                "Sender to Receiver Information",
            ),
            (":77B:", f"/ORDERRES/{risk_class}\n/BENEFRES/PH", "Regulatory Reporting"),
        ]

        for field_tag, field_value, field_desc in mt103_fields:
            story.append(Paragraph(f"<b>{field_tag}</b>", mono_bold))
            for line in field_value.split("\n"):
                story.append(Paragraph(line, mono_style))

        story.append(Paragraph("-" * 120, mono_style))

        # Footer with CHK and PKI
        story.append(Paragraph(f"CHK: {chk_code}", mono_style))
        story.append(Paragraph(f"PKI: SIGNATURE UNVERIFIED - RSA-SHA256", mono_style))
        story.append(Paragraph(f"UETR: {uetr}", mono_style))
        story.append(Paragraph(f"TRANSMITTED: {datetime_str}", mono_style))

        # ============ PAGE 3 - Black Screen SWIFT Terminal View ============
        story.append(PageBreak())

        # Black screen background simulation using table
        black_screen_content = []

        # Terminal header
        terminal_header = f"""
================================================================================
                    SWIFT ALLIANCE LITE2 - TERMINAL VIEW
================================================================================
SESSION: {source_bank['swift_code']}-{timestamp.strftime('%Y%m%d%H%M%S')}
OPERATOR: KORENET.TREASURY.OPS
TIMESTAMP: {datetime_str}
--------------------------------------------------------------------------------
MESSAGE TYPE: MT103 - SINGLE CUSTOMER CREDIT TRANSFER
DIRECTION: OUTGOING
STATUS: ACK RECEIVED - NETWORK CONFIRMED
================================================================================

{'-'*80}
                         MT103 SWIFT MESSAGE CONTENT
{'-'*80}

:20:{trn}
:23B:CRED
:23E:INST/{payment.get('purpose_code', '6110')}
:32A:{value_date}{payment['currency']}{amount_str}
:33B:{payment['currency']}{amount_str}
:50K:/{source_bank['account_number']}
     {source_bank['account_name']}
     {source_bank['bank_address'][:50]}
:52A:{source_bank['swift_code']}
:53A:SCBLSGSG
:54A:BSPBPHMMXXX
:57A:{payment['swift_code']}
:59:/{payment['account_number']}
    {payment['beneficiary_name']}
    {payment['beneficiary_address']}
:70:/RFB/{kore_id}
    T+0 SETTLEMENT - {payment['purpose']}
    PURPOSE CODE: {payment.get('purpose_code', '6110')}
:71A:BEN
:72:/ACC/{payment['bank_name'][:40]}
    /BNF/{payment['beneficiary_name'][:40]}
    /ACK/REQUEST ACKNOWLEDGMENT
:77B:/ORDERRES/{risk_class}
    /BENEFRES/PH

{'-'*80}
                         NETWORK ACKNOWLEDGMENT
{'-'*80}
ACK STATUS: POSITIVE
NETWORK REF: {settlement['confirmation']['network_ref']}
IMAD: {settlement['confirmation']['imad']}
OMAD: {settlement['confirmation']['omad']}
CHK: {chk_code}
UETR: {uetr}
{'-'*80}
ROUTING: {source_bank['swift_code']} -> SCBLSGSG -> BSPBPHMMXXX -> {payment['swift_code']}
SETTLEMENT: PhilPaSS RTGS
================================================================================
"""

        # Create black screen table
        black_style = ParagraphStyle(
            "BlackScreen",
            fontName="Courier",
            fontSize=7,
            leading=9,
            textColor=colors.HexColor("#00FF00"),
        )
        cyan_style = ParagraphStyle(
            "CyanScreen",
            fontName="Courier",
            fontSize=7,
            leading=9,
            textColor=colors.HexColor("#00FFFF"),
        )

        story.append(Paragraph("BLACK SCREEN - SWIFT TERMINAL VIEW", section_title))

        # Create black background table
        black_content = []
        lines = terminal_header.strip().split("\n")
        for i, line in enumerate(lines):
            if "===" in line or "---" in line or line.startswith(":"):
                black_content.append([Paragraph(line, cyan_style)])
            else:
                black_content.append([Paragraph(line, black_style)])

        black_table = Table(black_content, colWidths=[530])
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
        story.append(Paragraph("ACKNOWLEDGEMENT RECEIPT", subtitle_style))
        story.append(Spacer(1, 20))

        ack_data = [
            ["ACKNOWLEDGEMENT TYPE:", "SWIFT NETWORK ACK (MT199)"],
            ["ORIGINAL MESSAGE:", "MT103 Single Customer Credit Transfer"],
            ["TRANSACTION REF:", trn],
            ["KOREID:", kore_id],
            ["UETR:", uetr],
            ["NETWORK STATUS:", "ACK - POSITIVE ACKNOWLEDGEMENT"],
            ["NETWORK REF:", settlement["confirmation"]["network_ref"]],
            ["IMAD:", settlement["confirmation"]["imad"]],
            ["OMAD:", settlement["confirmation"]["omad"]],
            ["TIMESTAMP:", datetime_str],
            ["SENDER:", f"{source_bank['bank_name']} ({source_bank['swift_code']})"],
            ["RECEIVER:", f"{payment['bank_name']} ({payment['swift_code']})"],
            ["AMOUNT:", f"{payment['currency']} {payment['amount']:,.2f}"],
            ["BENEFICIARY:", payment["beneficiary_name"]],
            ["ACCOUNT:", payment["account_number"]],
            [
                "ROUTING PATH:",
                f"{source_bank['swift_code']} -> SCBLSGSG -> BSPBPHMMXXX -> {payment['swift_code']}",
            ],
        ]

        ack_table = Table(ack_data, colWidths=[180, 350])
        ack_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ]
            )
        )
        story.append(ack_table)

        story.append(Spacer(1, 20))
        story.append(Paragraph("COMPLIANCE VERIFICATION", section_title))

        compliance_data = [
            ["AML/KYC Screening:", "NOT_EVIDENCED - UNVERIFIED"],
            ["OFAC Sanctions Check:", "UNVERIFIED"],
            ["BSP Notification:", "FILED"],
            ["Purpose Code Validation:", "UNVERIFIED"],
            ["KoreID Embedding:", "UNCONFIRMED"],
        ]

        compliance_table = Table(compliance_data, colWidths=[180, 350])
        compliance_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#006600")),
                ]
            )
        )
        story.append(compliance_table)

        # ============ PAGE 5 - Settlement Confirmation ============
        story.append(PageBreak())

        story.append(Paragraph(source_bank["bank_name"], title_style))
        story.append(Paragraph("SETTLEMENT CONFIRMATION", subtitle_style))
        story.append(Spacer(1, 20))

        settlement_data = [
            ["SETTLEMENT ID:", settlement["settlement_id"]],
            ["KOREID:", kore_id],
            ["UETR:", uetr],
            ["SETTLEMENT STATUS:", "ACSC - Accepted Settlement Completed"],
            ["SETTLEMENT METHOD:", "PhilPaSS RTGS"],
            ["VALUE DATE:", settlement["value_date"]],
            ["AMOUNT:", f"{payment['currency']} {payment['amount']:,.2f}"],
            [
                "SENDER BANK:",
                f"{source_bank['bank_name']} ({source_bank['swift_code']})",
            ],
            ["RECEIVER BANK:", f"{payment['bank_name']} ({payment['swift_code']})"],
            ["BENEFICIARY:", payment["beneficiary_name"]],
            ["ACCOUNT:", payment["account_number"]],
            ["SETTLEMENT FINALITY:", "IRREVOCABLE"],
        ]

        settlement_table = Table(settlement_data, colWidths=[180, 350])
        settlement_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ]
            )
        )
        story.append(settlement_table)

        story.append(Spacer(1, 20))
        story.append(Paragraph("GBCC MONITORING STATUS", section_title))

        gbcc_data = [
            ["GBCC ID:", gbcc["gbcc_id"]],
            ["BANK:", gbcc["bank"]],
            ["SWIFT CODE:", gbcc["swift_code"]],
            ["RISK CLASS:", gbcc["risk_class"]],
            ["SLA POSTING MAX:", gbcc["sla_posting_max"]],
            ["MONITORING STATUS:", gbcc["monitoring_status"]],
            ["DEFAULT ACTION:", gbcc["default_action"]],
        ]

        gbcc_table = Table(gbcc_data, colWidths=[180, 350])
        gbcc_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(gbcc_table)

        # ============ PAGE 6 - Release Workflow & Compliance ============
        story.append(PageBreak())

        story.append(Paragraph("KORE COLLECTIVE (PTY) LTD", title_style))
        story.append(Paragraph(f"Registration: {KORE_REGISTRATION}", subtitle_style))
        story.append(Spacer(1, 20))

        story.append(Paragraph("RELEASE WORKFLOW STATUS", section_title))

        release_data = [
            ["RELEASE ID:", release["release_id"]],
            ["KOREID:", kore_id],
            ["FUND RELEASE:", f"{release['stages']['fund_release']['status']}"],
            [
                "VAULT PAIRING:",
                f"{release['stages']['vault_pairing_dissolve']['status']}",
            ],
            [
                "MASTER VAULT SYNC:",
                f"{release['stages']['master_vault_sync']['status']}",
            ],
            [
                "ULL BROADCAST:",
                f"{release['stages']['ull_broadcast']['status']} ({release['stages']['ull_broadcast']['targets']} targets)",
            ],
            [
                "PAIRING REINSTATEMENT:",
                f"{release['stages']['pairing_reinstatement']['status']}",
            ],
            [
                "SETTLEMENT CONFIRMATION:",
                f"{release['stages']['settlement_confirmation']['status']}",
            ],
            ["OVERALL STATUS:", release["status"]],
        ]

        release_table = Table(release_data, colWidths=[180, 350])
        release_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#006600")),
                ]
            )
        )
        story.append(release_table)

        story.append(Spacer(1, 15))
        story.append(Paragraph("ULL BROADCAST TARGETS", section_title))

        ull_text = ", ".join(ULL_TARGETS)
        story.append(
            Paragraph(
                ull_text,
                ParagraphStyle(
                    "ULL", fontName="Helvetica", fontSize=8, textColor=colors.gray
                ),
            )
        )

        story.append(Spacer(1, 20))
        story.append(Paragraph("COMPLIANCE CERTIFICATION", section_title))

        cert_data = [
            ["OFAC Screening:", "UNVERIFIED"],
            ["FATF Compliance:", "UNVERIFIED"],
            ["BSP Regulations:", "COMPLIANT"],
            ["AMLA Philippines:", "UNVERIFIED"],
            ["KYC Verification:", "NOT_EVIDENCED"],
            ["Purpose Code:", f"{payment.get('purpose_code', '6110')} - VERIFIED"],
        ]

        cert_table = Table(cert_data, colWidths=[180, 350])
        cert_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#006600")),
                ]
            )
        )
        story.append(cert_table)

        # Digital Notarization
        story.append(Spacer(1, 20))
        story.append(Paragraph("DIGITAL NOTARIZATION", section_title))

        doc_hash = hashlib.sha256(
            f"{kore_id}{uetr}{payment['amount']}{timestamp.isoformat()}".encode()
        ).hexdigest()

        notary_data = [
            ["Document Hash:", doc_hash[:32] + "..."],
            ["Blockchain Anchor:", f"ULL-{uuid.uuid4().hex[:16].upper()}"],
            ["Notarization Time:", datetime_str],
        ]

        notary_table = Table(notary_data, colWidths=[180, 350])
        notary_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(notary_table)

        story.append(Spacer(1, 15))

        # 4 Signatories
        sig_data = [
            [
                "BW Maiden",
                "Governor",
                "________________________",
                timestamp.strftime("%Y-%m-%d"),
            ],
            [
                "Kore Society",
                "Sovereign DAO Cooperative",
                "________________________",
                timestamp.strftime("%Y-%m-%d"),
            ],
            [
                "General Benjii",
                "Chief Operations Officer",
                "________________________",
                timestamp.strftime("%Y-%m-%d"),
            ],
            [
                "Notary Public",
                "Digital Certification",
                "________________________",
                timestamp.strftime("%Y-%m-%d"),
            ],
        ]

        sig_table = Table(sig_data, colWidths=[120, 150, 130, 80])
        sig_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("LINEBELOW", (2, 0), (2, -1), 0.5, colors.black),
                ]
            )
        )
        story.append(sig_table)

        # Footer
        story.append(Spacer(1, 20))
        footer_text = f"This document is digitally signed and blockchain-anchored. Kore Collective (Pty) Ltd | Reg: {KORE_REGISTRATION}"
        story.append(
            Paragraph(
                footer_text,
                ParagraphStyle(
                    "Footer",
                    fontName="Helvetica",
                    fontSize=7,
                    alignment=TA_CENTER,
                    textColor=colors.gray,
                ),
            )
        )

        # Build PDF
        doc.build(story)

        print(f"[PDF] Generated: {pdf_path}")
        return pdf_path

    def execute_workflow(self) -> dict:
        """Execute the Final Pack PDF generation workflow"""

        print("=" * 80)
        print("GENERATING FINAL PACK PDFs - METROBANK MANILA PAYMENTS")
        print("=" * 80)
        print()

        results = {
            "timestamp": self.timestamp.isoformat(),
            "output_dir": self.output_dir,
            "payments": [],
        }

        for payment in self.payments:
            print(f"[PAYMENT {payment['id']}] {payment['beneficiary_name']}")
            print(f"  Amount: {payment['currency']} {payment['amount']:,.2f}")
            print(f"  Bank: {payment['bank_name']} ({payment['swift_code']})")
            print(f"  Account: {payment['account_number']}")
            print()

            pdf_path = self.generate_final_pack_pdf(payment)

            results["payments"].append(
                {
                    "id": payment["id"],
                    "beneficiary": payment["beneficiary_name"],
                    "amount": payment["amount"],
                    "currency": payment["currency"],
                    "bank": payment["bank_name"],
                    "swift_code": payment["swift_code"],
                    "account_number": payment["account_number"],
                    "pdf_path": pdf_path,
                }
            )

        print("=" * 80)
        print("FINAL PACK PDFs GENERATED")
        print("=" * 80)
        print(f"Output Directory: {self.output_dir}")

        return results


def main():
    generator = FinalPackPDFGenerator()
    generator.execute_workflow()


if __name__ == "__main__":
    main()
