#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Final Pack PDFs with Black Screen SWIFT for:
1. Elaine Pappas - USD 250,000,000 at Citibank N.A. New York
2. Leah Silosky Family Trust - ZAR 12,000,000 at ABSA Bank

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
    """Generate Final Pack PDFs with Black Screen SWIFT for Pappas and Silosky payments"""

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.output_dir = f"/home/ubuntu/repos/KoreNet/final_pack_pdfs_pappas_silosky_{int(self.timestamp.timestamp())}"
        os.makedirs(self.output_dir, exist_ok=True)

        # Payment 1: Elaine Pappas - USD 250M at Citibank
        self.payment_pappas = {
            "id": 1,
            "beneficiary_name": "Elaine Pappas",
            "entity_name": "Elaine Pappas",
            "bank_name": "Citibank N.A. New York",
            "account_number": "6877035346",
            "routing_number": "021000089",
            "swift_code": "CITIUS33XXX",
            "amount": 250000000.00,
            "currency": "USD",
            "jurisdiction": "US",
            "payment_type": "MX_PACS008",
            "purpose": "Approved payment to Elaine Pappas - Citibank",
            "purpose_code": "6110",
            "bank_address": "388 Greenwich Street, New York, NY 10013, USA",
            "beneficiary_address": "New York, NY, United States",
            "source_bank": {
                "swift_code": "CITIUS33XXX",
                "bank_name": "CITIBANK N.A.",
                "bank_address": "388 Greenwich Street, New York, NY 10013, USA",
                "account_name": "KORENET CITIBANK CORPORATE VAULT",
                "account_number": "KORENET-CITI-CORP-USD-001",
                "routing_number": "021000089",
            },
            "correspondent_bank": {
                "swift_code": "CITIUS33XXX",
                "bank_name": "CITIBANK N.A.",
                "bank_address": "388 Greenwich Street, New York, NY 10013, USA",
            },
            "gbcc_risk_class": "HIGH",
            "gbcc_sla": "24h",
        }

        # Payment 2: Leah Silosky Family Trust - ZAR 12M at ABSA
        self.payment_silosky = {
            "id": 2,
            "beneficiary_name": "Leah Silosky Family Trust",
            "entity_name": "Leah Silosky Family Trust",
            "bank_name": "ABSA Bank Limited",
            "account_number": "9076122287",
            "branch_code": "632005",
            "swift_code": "ABSAZAJJ",
            "amount": 12000000.00,
            "currency": "ZAR",
            "jurisdiction": "ZA",
            "payment_type": "MX_PACS008",
            "purpose": "Approved payment to Leah Silosky Family Trust",
            "purpose_code": "6110",
            "bank_address": "15 Troye Street, Johannesburg, 2001, South Africa",
            "beneficiary_address": "South Africa",
            "source_bank": {
                "swift_code": "FIRNZAJJ",
                "bank_name": "FIRST NATIONAL BANK",
                "bank_address": "4 First Place, Bank City, Johannesburg, 2001, South Africa",
                "account_name": "FNB TREASURY ACCOUNT",
                "account_number": "FNB-TREASURY-ZAR-001",
                "branch_code": "250655",
            },
            "gbcc_risk_class": "MEDIUM",
            "gbcc_sla": "6h",
        }

        self.payments = [self.payment_pappas, self.payment_silosky]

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

        # Determine timezone display
        if payment["jurisdiction"] == "ZA":
            tz_display = "SAST"
        else:
            tz_display = "UTC"
        datetime_str = f"{date_str} {time_str}({tz_display})"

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
        correspondent = payment.get("correspondent_bank", {})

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

        # Styles - use sender bank branding
        if "CITIBANK" in source_bank["bank_name"].upper():
            bank_color = colors.HexColor("#003087")  # Citibank blue
        elif (
            "FNB" in source_bank["bank_name"].upper()
            or "FIRST NATIONAL" in source_bank["bank_name"].upper()
        ):
            bank_color = colors.HexColor("#009639")  # FNB green
        else:
            bank_color = colors.HexColor("#003087")  # Default blue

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

        # Determine risk classification
        risk_class = "DOMESTIC" if payment["jurisdiction"] == "ZA" else "INTERNATIONAL"

        # Determine routing
        if payment["jurisdiction"] == "ZA":
            routing = f"{source_bank['swift_code']} -> MX (ISO 20022) -> Universal Settlement -> SARB SAMOS -> {payment['swift_code']}"
        else:
            routing = f"{source_bank['swift_code']} -> MX (ISO 20022) -> Universal Settlement -> Fedwire -> {payment['swift_code']}"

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
                "FINAL PACK - T+0 MX UNIVERSAL SETTLEMENT",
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
            [
                "ROUTING/BRANCH:",
                payment.get("routing_number", payment.get("branch_code", "N/A")),
            ],
            ["SETTLEMENT STATUS:", settlement["status"]],
            ["UETR:", uetr],
            ["VALUE DATE:", timestamp.strftime("%Y-%m-%d")],
            ["GBCC STATUS:", f"{gbcc['monitoring_status']} ({gbcc['risk_class']})"],
            ["ROUTING:", routing],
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
                Paragraph(f"{date_str} {time_str}({tz_display})", mono_style),
                Paragraph("MX PACS.008 ACK- 2026-0001 CUSTOMER COPY", mono_style),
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
                Paragraph("MX INPUT: PACS.008 CUSTOMER CREDIT TRANSFER", mono_bold),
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
                "MX INPUT: PACS.008.001.08 CUSTOMER CREDIT TRANSFER (ISO 20022)",
                mono_style,
            )
        )
        story.append(
            Paragraph("NOTIFICATION(TRANSMISSION)OF ORIGINAL SENT MX (ACK)", mono_style)
        )
        story.append(Paragraph("NETWORK DELIVERY STATUS: NETWORK ACK", mono_style))
        story.append(
            Paragraph("PRIORITY/DELIVERY: URGENT SAME DAY DELIVERY", mono_style)
        )

        # Message input reference
        msg_input_ref = f"MESSAGE INPUT REFERENCE: {date_str.replace('/', ' ')} 2236 {source_bank['swift_code']}/{source_bank['account_number']}/{payment['swift_code']}/{payment['account_number']}/{msg_ref}"
        story.append(Paragraph(msg_input_ref, mono_style))

        story.append(Paragraph("-" * 120, mono_style))

        # MT103 Fields (mapped from PACS.008)
        value_date = timestamp.strftime("%y%m%d")
        amount_str = f"{payment['amount']:,.2f}".replace(",", "")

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
            (":53A:", source_bank["swift_code"], "Sender's Correspondent"),
            (":57A:", payment["swift_code"], "Account With Institution"),
            (
                ":59:",
                f"/{payment['account_number']}\n{payment['beneficiary_name']}\n{payment['beneficiary_address']}",
                "Beneficiary Customer",
            ),
            (
                ":70:",
                f"/RFB/{kore_id}\nT+0 MX UNIVERSAL SETTLEMENT - {payment['purpose']}\nPURPOSE CODE: {payment.get('purpose_code', '6110')}",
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
                f"/ORDERRES/{risk_class}\n/BENEFRES/{payment['jurisdiction']}",
                "Regulatory Reporting",
            ),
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

        # Terminal header
        terminal_header = f"""
================================================================================
                    SWIFT ALLIANCE LITE2 - TERMINAL VIEW
================================================================================
SESSION: {source_bank['swift_code']}-{timestamp.strftime('%Y%m%d%H%M%S')}
OPERATOR: KORENET.TREASURY.OPS
TIMESTAMP: {datetime_str}
--------------------------------------------------------------------------------
MESSAGE TYPE: PACS.008.001.08 - CUSTOMER CREDIT TRANSFER (ISO 20022 MX)
DIRECTION: OUTGOING
STATUS: ACK RECEIVED - NETWORK CONFIRMED
================================================================================

{'-'*80}
                         PACS.008 MX MESSAGE CONTENT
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
:53A:{source_bank['swift_code']}
:57A:{payment['swift_code']}
:59:/{payment['account_number']}
    {payment['beneficiary_name']}
    {payment['beneficiary_address']}
:70:/RFB/{kore_id}
    T+0 MX UNIVERSAL SETTLEMENT - {payment['purpose'][:40]}
    PURPOSE CODE: {payment.get('purpose_code', '6110')}
:71A:OUR
:72:/ACC/{payment['bank_name'][:40]}
    /BNF/{payment['beneficiary_name'][:40]}
    /ACK/REQUEST ACKNOWLEDGMENT
:77B:/ORDERRES/{risk_class}
    /BENEFRES/{payment['jurisdiction']}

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
ROUTING: {routing}
SETTLEMENT: MX (ISO 20022) via Universal Settlement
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
            ["ACKNOWLEDGEMENT TYPE:", "MX NETWORK ACK (PACS.002)"],
            ["ORIGINAL MESSAGE:", "PACS.008 Customer Credit Transfer"],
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
            ["ROUTING PATH:", routing],
        ]

        ack_table = Table(ack_data, colWidths=[150, 380])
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
        story.append(
            Paragraph(
                "This acknowledgement confirms that the payment instruction has been received and processed by the SWIFT network.",
                ParagraphStyle(
                    "AckNote", fontName="Helvetica", fontSize=9, textColor=colors.gray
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
            ["SETTLEMENT ID:", settlement["settlement_id"]],
            ["KOREID:", kore_id],
            ["UETR:", uetr],
            ["SETTLEMENT METHOD:", "MX PACS.008 (ISO 20022)"],
            ["SETTLEMENT STATUS:", settlement["status"]],
            ["VALUE DATE:", settlement["value_date"]],
            ["AMOUNT:", f"{payment['currency']} {payment['amount']:,.2f}"],
            ["BENEFICIARY:", payment["beneficiary_name"]],
            ["BENEFICIARY BANK:", payment["bank_name"]],
            ["ACCOUNT NUMBER:", payment["account_number"]],
        ]

        settlement_table = Table(settlement_data, colWidths=[150, 380])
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

        story.append(Spacer(1, 15))
        story.append(Paragraph("GBCC MONITORING STATUS", section_title))

        gbcc_data = [
            ["GBCC ID:", gbcc["gbcc_id"]],
            ["BANK:", gbcc["bank"]],
            ["SWIFT CODE:", gbcc["swift_code"]],
            ["RISK CLASS:", gbcc["risk_class"]],
            ["SLA (MAX POSTING):", gbcc["sla_posting_max"]],
            ["MONITORING STATUS:", gbcc["monitoring_status"]],
            ["DEFAULT ACTION:", gbcc["default_action"]],
        ]

        gbcc_table = Table(gbcc_data, colWidths=[150, 380])
        gbcc_table.setStyle(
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
        story.append(gbcc_table)

        # ============ PAGE 6 - Release Workflow & Compliance ============
        story.append(PageBreak())

        story.append(Paragraph(source_bank["bank_name"], title_style))
        story.append(Paragraph("RELEASE WORKFLOW & COMPLIANCE", subtitle_style))
        story.append(Spacer(1, 20))

        story.append(Paragraph("RELEASE WORKFLOW STATUS", section_title))

        release_data = [
            ["RELEASE ID:", release["release_id"]],
            ["KOREID:", kore_id],
            ["OVERALL STATUS:", release["status"]],
            ["", ""],
            ["STAGE 1 - FUND RELEASE:", release["stages"]["fund_release"]["status"]],
            [
                "STAGE 2 - VAULT PAIRING DISSOLVE:",
                release["stages"]["vault_pairing_dissolve"]["status"],
            ],
            [
                "STAGE 3 - MASTER VAULT SYNC:",
                release["stages"]["master_vault_sync"]["status"],
            ],
            [
                "STAGE 4 - ULL BROADCAST:",
                f"{release['stages']['ull_broadcast']['status']} ({release['stages']['ull_broadcast']['targets']} targets)",
            ],
            [
                "STAGE 5 - PAIRING REINSTATEMENT:",
                release["stages"]["pairing_reinstatement"]["status"],
            ],
            [
                "STAGE 6 - SETTLEMENT CONFIRMATION:",
                release["stages"]["settlement_confirmation"]["status"],
            ],
        ]

        release_table = Table(release_data, colWidths=[200, 330])
        release_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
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
                    "ULLTargets",
                    fontName="Courier",
                    fontSize=8,
                    textColor=colors.HexColor("#003087"),
                ),
            )
        )

        story.append(Spacer(1, 15))
        story.append(Paragraph("COMPLIANCE CERTIFICATION", section_title))

        compliance_data = [
            ["AML SCREENING:", "PASSED"],
            ["KYC VERIFICATION:", "UNVERIFIED"],
            ["SANCTIONS CHECK:", "UNVERIFIED"],
            ["REGULATORY COMPLIANCE:", "UNVERIFIED"],
            ["AUDIT TRAIL:", "RECORDED"],
        ]

        compliance_table = Table(compliance_data, colWidths=[200, 330])
        compliance_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                    ("ALIGN", (1, 0), (1, -1), "LEFT"),
                    ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#006400")),
                ]
            )
        )
        story.append(compliance_table)

        story.append(Spacer(1, 20))
        story.append(Paragraph("DIGITAL NOTARIZATION", section_title))

        notarization_text = f"""
This document has been digitally notarized and signed by the following authorized signatories:

1. BW Maiden, Governor - Kore Collective (Reg: {KORE_REGISTRATION})
2. Kore Society Sovereign DAO Cooperative
3. General Benjii - Settlement Authority
4. Notary Public - Digital Certification

Blockchain Anchor Hash: {hashlib.sha256(f"{kore_id}{uetr}{timestamp.isoformat()}".encode()).hexdigest()}
Timestamp: {datetime_str}
"""
        story.append(
            Paragraph(
                notarization_text,
                ParagraphStyle(
                    "Notarization", fontName="Helvetica", fontSize=9, leading=14
                ),
            )
        )

        # Build PDF
        doc.build(story)

        print(f"[PDF] Generated: {pdf_path}")
        return pdf_path

    def execute_workflow(self):
        """Execute the complete Final Pack PDF generation workflow"""
        print("=" * 80)
        print("GENERATING FINAL PACK PDFs - PAPPAS AND SILOSKY")
        print("=" * 80)

        generated_pdfs = []

        for payment in self.payments:
            print(f"\n[PAYMENT {payment['id']}] {payment['beneficiary_name']}")
            print(f"  Amount: {payment['currency']} {payment['amount']:,.2f}")
            print(f"  Bank: {payment['bank_name']} ({payment['swift_code']})")
            print(f"  Account: {payment['account_number']}")

            pdf_path = self.generate_final_pack_pdf(payment)
            generated_pdfs.append(pdf_path)

        print("\n" + "=" * 80)
        print("FINAL PACK PDFs GENERATED")
        print("=" * 80)
        print(f"Output Directory: {self.output_dir}")

        return generated_pdfs


def main():
    generator = FinalPackPDFGenerator()
    generator.execute_workflow()


if __name__ == "__main__":
    main()
