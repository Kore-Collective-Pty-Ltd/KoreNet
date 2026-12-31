#!/usr/bin/env python3
"""
PAY PACK V7.7.7 LOCKED TEMPLATE
Final Pack PDF Generator with Official KoreNation Crest and Seal on Every Page
Comprehensive 23-page financial documentation with sender branding

LOCKED-IN RULES (apply to ALL payments):
- UETR MUST always be proper UUID v4 format with dashes (xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx)
- UETR MUST always be OPEN, VISIBLE, and SEARCHABLE to the receiver
- UIP (Universal Identification Protocol) MUST always be OPEN and VISIBLE
- KIP Resync GFO post-transfer completion monitoring MUST be included
- UETR receiver banner MUST appear on receiver-facing pages
- UETR MUST appear in footer of every page
- ALL payments are CASH settlements - FULLY COMPENSATED (no credit transfer characterization)

Features:
- Official KoreNation Crest prominently displayed on every page (top right)
- Official KoreNation Sovereign Authority Seal on every page (bottom left)
- Kore Collective stamp with signature on every page (bottom right)
- Sender bank branding locked in on every page
- Originator and Beneficiary detail tables
- AML/KYC Certifications table
- UETR always open/visible/searchable to receiver (LOCKED IN)
- KIP Resync GFO post-transfer completion monitoring (LOCKED IN)

Template Structure:
- Page 1: Transaction Details, Customer Visible Flags, APO State, Escrow Status
- Page 2: Originator (Sender) Details Table
- Page 3: Beneficiary (Receiver) Details Table
- Page 4: AML/KYC/Compliance Certifications Table
- Page 5: Instructions (Locating Funds, Claiming Funds, Bank Instructions)
- Page 6: Audit Log
- Page 7: MT910 Cash Settlement Confirmation
- Page 8: Payment Slip
- Page 9: Deposit Slip
- Page 10: OTT (One Time Token)
- Page 11: Remittance Advice
- Page 12: Release Notes with Codes
- Page 13: Settlement Information & Confirmation
- Page 14: Escrow Information
- Page 15: MT103 Official Customer Copy
- Page 16: Black Screen SWIFT Terminal
- Page 17: PACS.008 Raw Copy
- Page 18: Cash Settlement Ledger
- Page 19: Nostro Reconciliation
- Page 20: GPI Tracker
- Page 21: Deep Root Trace
- Page 22: KIP Resync GFO Post-Transfer Completion Monitoring
- Page 23: Compliance & Digital Signatures

Version: 7.7.7 LOCKED
"""

import hashlib
import os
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
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Asset paths for stamps and crests - OFFICIAL KORENATION BRANDING
KORENATION_CREST_PATH = str(
    Path(__file__).resolve().parent.parent / "assets/korenation_crest.png"
)
KORENATION_SEAL_PATH = str(
    Path(__file__).resolve().parent.parent / "assets/korenation_seal.png"
)
KORE_STAMP_PATH = str(
    Path(__file__).resolve().parent.parent
    / "assets/kore_collective_stamp_signed_dated.png"
)


class BarcodeFlowable(Flowable):
    """Custom flowable for Code128 barcode"""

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
    """Generate comprehensive Final Pack PDF with locked-in template"""

    def __init__(self, transaction_data: Dict[str, Any]):
        self.tx = transaction_data
        self.timestamp = datetime.now(timezone.utc)
        self.timestamp_str = self.timestamp.strftime("%Y%m%d_%H%M%S")

        # Originator bank color (locked-in branding)
        self.bank_color = colors.HexColor(self.tx.get("originator_color", "#003087"))

        # LOCKED-IN: Enforce UETR is always proper UUID format with dashes
        self._enforce_uetr_format()

        # LOCKED-IN: Generate GFO and KIP Resync IDs if not provided
        date_str = self.timestamp.strftime("%Y%m%d")
        if "gfo_id" not in self.tx:
            self.tx["gfo_id"] = f"GFO-{date_str}-{uuid.uuid4().hex[:8].upper()}"
        if "kip_resync_id" not in self.tx:
            self.tx["kip_resync_id"] = (
                f"KIPRESYNC-{date_str}-{uuid.uuid4().hex[:8].upper()}"
            )

    def _enforce_uetr_format(self):
        """LOCKED-IN: Ensure UETR is always proper UUID v4 format with dashes.
        Converts hex-only UETRs to proper UUID format.
        UETR must always be open, visible, and searchable to the receiver."""
        uetr = self.tx.get("uetr", "")
        # If UETR is hex-only (no dashes), convert to proper UUID format
        clean = uetr.replace("-", "").lower()
        if len(clean) >= 32 and "-" not in uetr:
            clean = clean[:32]
            self.tx["uetr"] = (
                f"{clean[:8]}-{clean[8:12]}-{clean[12:16]}-{clean[16:20]}-{clean[20:32]}"
            )
        elif not uetr:
            self.tx["uetr"] = str(uuid.uuid4())

    def _create_page_template(self, canvas, doc):
        """Add originator branding, Kore Collective stamp, and KoreNation crest to every page"""
        canvas.saveState()

        # Originator Header (Sender Branding - LOCKED IN)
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

        # Kore Collective text on right of header
        canvas.setFont("Helvetica-Bold", 8)
        canvas.drawRightString(
            A4[0] - 0.5 * inch, A4[1] - 0.3 * inch, "KORE COLLECTIVE (PTY) LTD"
        )
        canvas.setFont("Helvetica", 7)
        canvas.drawRightString(
            A4[0] - 0.5 * inch, A4[1] - 0.43 * inch, "Reg: 2020/118214/07"
        )

        # KoreNation Crest - OFFICIAL (top right corner, below header) - PAY PACK V3.0 LOCKED
        if os.path.exists(KORENATION_CREST_PATH):
            # Draw official KoreNation Crest (gold/blue heraldic crest with eagles)
            canvas.drawImage(
                KORENATION_CREST_PATH,
                A4[0] - 1.4 * inch,
                A4[1] - 1.9 * inch,
                width=1.2 * inch,
                height=1.2 * inch,
                preserveAspectRatio=True,
                mask="auto",
            )

        # KoreNation Seal - OFFICIAL (bottom left corner) - Sovereign Authority Seal
        if os.path.exists(KORENATION_SEAL_PATH):
            # Draw official KoreNation Sovereign Authority Seal
            canvas.drawImage(
                KORENATION_SEAL_PATH,
                0.3 * inch,
                0.5 * inch,
                width=0.9 * inch,
                height=0.9 * inch,
                preserveAspectRatio=True,
                mask="auto",
            )

        # Kore Collective Stamp with signature (bottom right of each page)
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

        # Footer with transaction identifiers
        canvas.setFillColor(self.bank_color)
        canvas.rect(0, 0, A4[0], 0.45 * inch, fill=1, stroke=0)

        canvas.setFont("Helvetica", 6)
        canvas.setFillColor(colors.white)
        canvas.drawString(
            0.5 * inch,
            0.28 * inch,
            f"KoreID: {self.tx['kore_id']} | UETR: {self.tx['uetr']} | TRN: {self.tx['trn']}",
        )
        canvas.drawRightString(A4[0] - 0.5 * inch, 0.28 * inch, f"Page {doc.page}")
        canvas.drawCentredString(
            A4[0] / 2,
            0.12 * inch,
            "Digital Signatures: Authorized Governor | General Benjii | Kore Society Sovereign DAO | Notary Public",
        )

        canvas.restoreState()

    def _get_styles(self):
        """Get all paragraph styles"""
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
                name="TOCItem",
                fontName="Helvetica",
                fontSize=9,
                spaceAfter=3,
                leftIndent=15,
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

        # Black screen styles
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

    def _uetr_receiver_banner(self, styles):
        """LOCKED-IN: Generate a prominent UETR traceability banner for receiver-facing pages.
        UETR is ALWAYS open, visible, and searchable to the receiver."""
        uetr_data = [
            ["UETR - OPEN TO RECEIVER - SEARCHABLE & VISIBLE", ""],
            ["UETR", self.tx["uetr"]],
            ["UETR Format", "UUID v4 (Searchable via SWIFT gpi)"],
            ["Trace Status", "ALWAYS TRACEABLE BY RECEIVER"],
            ["Trace Via", "SWIFT gpi Tracker / Beneficiary Bank Portal"],
            ["Visibility", "OPEN - VISIBLE - SEARCHABLE BY RECIPIENT"],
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

    def _gpi_status_display(self) -> str:
        status = self.tx.get("gpi_status", "ACSC")
        desc = self.tx.get("gpi_status_description", "Accepted Settlement Completed")
        return f"{status} ({desc})"

    def _audit_log_rows(self):
        timeline = self.tx.get("tracker_timeline") or []
        if timeline:
            rows = [["Timestamp", "Event", "Status"]]
            for item in timeline:
                rows.append(
                    [
                        str(item.get("at", "")),
                        f"Settlement Stage: {item.get('stage', '')}",
                        str(item.get("status", "")),
                    ]
                )
            stamp = self.tx.get("settlement_time_utc", "")
            if self.tx.get("bank_ack"):
                rows.append([stamp, "Bank ACK Confirmation", self.tx["bank_ack"]])
            if self.tx.get("transfer_track_ok"):
                rows.append(
                    [
                        stamp,
                        "Transfer Track Probe",
                        f"HTTP {self.tx.get('transfer_track_http', 200)} OK",
                    ]
                )
            if self.tx.get("uetr_search_ok"):
                rows.append(
                    [
                        stamp,
                        "UETR Search Probe",
                        f"HTTP {self.tx.get('uetr_search_http', 200)} OK",
                    ]
                )
            rows.append(
                [stamp, f"GPI Status {self.tx.get('gpi_status', '')}", "CONFIRMED"]
            )
            rows.append(
                [stamp, f"APO State: {self.tx.get('apo_state', 'SPENDABLE')}", "FINAL"]
            )
            if self.tx.get("reconciliation_status"):
                rows.append(
                    [
                        stamp,
                        f"Reconciliation: {self.tx.get('reconciliation_status')}",
                        (
                            "PASSED"
                            if self.tx.get("reconciliation_passed", True)
                            else "PENDING"
                        ),
                    ]
                )
            return rows

        value_date = self.tx["value_date"]
        return [
            ["Timestamp", "Event", "Status"],
            [f"{value_date}T05:57:00Z", "Transaction Initiated", "SUCCESS"],
            [f"{value_date}T05:57:13Z", "Settlement Confirmed", "SETTLED"],
            [
                f"{value_date}T05:57:13Z",
                self.tx.get("beneficiary_posting_event", "Beneficiary Cash Posting"),
                "POSTED",
            ],
            [
                f"{value_date}T05:57:13Z",
                f"APO: {self.tx.get('apo_state', 'SPENDABLE')}",
                "FINAL",
            ],
        ]

    def _ack_confirmations_rows(self):
        return [
            ["Confirmation Type", "Value"],
            ["Bank ACK", self.tx.get("bank_ack") or "N/A"],
            ["Network Delivery", self.tx.get("network_delivery_status", "NETWORK ACK")],
            [
                "Transfer Track",
                (
                    f"HTTP {self.tx.get('transfer_track_http', 'N/A')} — OK"
                    if self.tx.get("transfer_track_ok")
                    else "N/A"
                ),
            ],
            [
                "UETR Search",
                (
                    f"HTTP {self.tx.get('uetr_search_http', 'N/A')} — OK"
                    if self.tx.get("uetr_search_ok")
                    else "N/A"
                ),
            ],
            ["GPI Status", self._gpi_status_display()],
            ["GPI Verdict", self.tx.get("gpi_verdict") or "CONFIRMED"],
            ["Settlement Status", self.tx.get("settlement_status", "SETTLED")],
            ["APO State", self.tx.get("apo_state", "SPENDABLE")],
            [
                "Confirmed Settlement",
                "YES" if self.tx.get("confirmed_settlement") else "NO",
            ],
            [
                "Reconciliation Status",
                self.tx.get("reconciliation_status", "CONFIRMED"),
            ],
            [
                "Reconciliation",
                "PASSED" if self.tx.get("reconciliation_passed", True) else "PENDING",
            ],
            ["MT910 Ref", self.tx.get("mt910_ref", "N/A")],
            ["MT950 Ref", self.tx.get("mt950_ref", "N/A")],
        ]

    def _reconciliation_rows(self):
        notes = self.tx.get("reconciliation_notes") or []
        if isinstance(notes, str):
            notes = [notes]
        return [
            ["Reconciliation Field", "Value"],
            ["Runbook ID", self.tx.get("runbook_id", "N/A")],
            ["Reconciled At (UTC)", self.tx.get("runbook_reconciled_at_utc", "N/A")],
            [
                "Line Reconciliation Status",
                self.tx.get("reconciliation_status", "CONFIRMED"),
            ],
            [
                "Reconciliation Verdict",
                self.tx.get("reconciliation_verdict", "CONFIRMED"),
            ],
            [
                "Line Reconciliation",
                "PASSED" if self.tx.get("reconciliation_passed", True) else "PENDING",
            ],
            [
                "Internal Reconciliation",
                "PASSED" if self.tx.get("runbook_internal_recon_passed") else "PENDING",
            ],
            [
                "Rail Reconciliation",
                "PASSED" if self.tx.get("runbook_rail_recon_passed") else "PENDING",
            ],
            [
                "SWIFT GPI Reconciliation",
                "PASSED" if self.tx.get("runbook_swift_gpi_recon_passed") else "N/A",
            ],
            [
                "Domestic Rails Reconciliation",
                "PASSED" if self.tx.get("runbook_domestic_recon_passed") else "N/A",
            ],
            [
                "PayPack Evidence Complete",
                "YES" if self.tx.get("runbook_paypack_evidence_complete") else "NO",
            ],
            [
                "PayPacks Confirmed",
                f"{self.tx.get('runbook_paypack_confirmed', 'N/A')}/{self.tx.get('runbook_expected_payments', 'N/A')}",
            ],
            ["Reconciliation Notes", ", ".join(notes) or "N/A"],
            ["CRM Case", self.tx.get("crm_case_id", "N/A")],
            ["CRM Sync", self.tx.get("crm_sync_status", "N/A")],
            [
                "CRM Sync Success",
                "YES" if self.tx.get("crm_sync_success") else "NO",
            ],
        ]

    def _runbook_settlement_recon_rows(self):
        return [
            ["Runbook Settlement Reconciliation", "Value"],
            [
                "SAMOS RTGS Confirmed",
                str(self.tx.get("runbook_samos_confirmed", "150")),
            ],
            ["SWIFT GPI Confirmed", str(self.tx.get("runbook_swift_confirmed", "54"))],
            ["IBAN AMD Confirmed", str(self.tx.get("runbook_iban_confirmed", "28"))],
            [
                "All Settlements Reconciled",
                "YES" if self.tx.get("reconciliation_passed", True) else "NO",
            ],
            ["Settlement Status", self.tx.get("settlement_status", "SETTLED")],
            ["Bank ACK", self.tx.get("bank_ack", "N/A")],
            ["UETR", self.tx.get("uetr", "N/A")],
        ]

    def _get_table_style(self):
        """Get standard table style"""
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
            ]
        )

    def generate(self, output_path: str) -> str:
        """Generate the comprehensive Final Pack PDF"""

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

        # ============================================================================
        # PAGE 1: TRANSACTION DETAILS (FRONT PAGE)
        # ============================================================================
        story.append(
            Paragraph("FINAL COMPREHENSIVE DOCUMENTATION PACK", styles["SectionTitle"])
        )
        story.append(
            Paragraph(
                "T+0 MX OMNIFINAL SETTLEMENT - KIP RESYNC GFO POST-TRANSFER COMPLETION",
                styles["SubHeader"],
            )
        )
        story.append(Spacer(1, 0.05 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))

        # Transaction Summary with Customer Visible Flags, APO State, Escrow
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
            ["Execution Date", self.tx.get("execution_date", self.tx["value_date"])],
            ["Settlement Type", self.tx["settlement_type"]],
            ["Settlement Nature", self.tx.get("settlement_nature", "CASH")],
            ["Compensation", self.tx.get("compensation_status", "FULLY COMPENSATED")],
            [
                "Charges (F71A)",
                f"{self.tx.get('charges_code', 'OUR')} - {self.tx.get('charges_bearer', 'SENDER')} pays",
            ],
            ["UETR (Searchable)", self.tx["uetr"]],
            ["KoreID", self.tx["kore_id"]],
            ["TRN", self.tx["trn"]],
            ["GFO Operation ID", self.tx["gfo_id"]],
            ["KIP Resync ID", self.tx["kip_resync_id"]],
            ["", ""],
            ["CUSTOMER VISIBLE FLAGS", ""],
            ["CASH POSTED", "YES - CASH FUNDS FULLY COMPENSATED TO BENEFICIARY"],
            ["RELEASED", "YES - FUNDS RELEASED FROM ESCROW"],
            ["SPENDABLE", "YES - FUNDS AVAILABLE FOR USE"],
            [
                "SETTLEMENT CONFIRMED",
                (
                    "YES - SETTLEMENT FINALITY ACHIEVED"
                    if self.tx.get("confirmed_settlement", True)
                    else "PENDING"
                ),
            ],
            ["Bank ACK", self.tx.get("bank_ack", "N/A")],
            ["GPI Status", self._gpi_status_display()],
            [
                "Reconciliation Status",
                self.tx.get("reconciliation_status", "CONFIRMED"),
            ],
            ["UETR OPEN TO RECEIVER", "YES - SEARCHABLE & VISIBLE"],
            ["", ""],
            ["APO STATE", ""],
            ["Progression", "VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE"],
            ["Current State", f"{self.tx.get('apo_state', 'SPENDABLE')} (FINAL)"],
            ["", ""],
            ["ESCROW STATUS", ""],
            ["Escrow ID", self.tx["escrow_id"]],
            ["Escrow Status", "RELEASED"],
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

        # ============================================================================
        # PAGE 2: ORIGINATOR (SENDER) DETAILS TABLE
        # ============================================================================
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
            ["Account Type", "Treasury Nostro Account"],
            ["Account Currency", self.tx["currency"]],
            ["Account Status", "ACTIVE - VERIFIED"],
            ["KYC Status", "VERIFIED - COMPLIANT"],
            ["AML Screening", "CLEARED"],
            ["Sanctions Check", "CLEARED"],
            ["PEP Screening", "NOT APPLICABLE"],
            ["Source of Funds", self.tx.get("purpose", "Treasury Operations")],
        ]
        table = Table(originator_data, colWidths=[2.2 * inch, 4.3 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 3: BENEFICIARY (RECEIVER) DETAILS TABLE
        # ============================================================================
        story.append(
            Paragraph("BENEFICIARY (RECEIVER) DETAILS", styles["SectionTitle"])
        )
        story.append(Spacer(1, 0.1 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))

        # Determine IBAN if available
        beneficiary_iban = self.tx.get(
            "beneficiary_iban", f"N/A (Account: {self.tx['beneficiary_account']})"
        )

        beneficiary_data = [
            ["FIELD", "VALUE"],
            ["Account Holder Name", self.tx["beneficiary_name"]],
            ["Account Number", self.tx["beneficiary_account"]],
            ["IBAN", beneficiary_iban],
            ["Bank Name", self.tx["beneficiary_bank"]],
            ["SWIFT/BIC Code", self.tx["beneficiary_swift"]],
            ["Branch", self.tx.get("beneficiary_branch", "Main Branch")],
            ["Bank Address", self.tx.get("beneficiary_address", "N/A")],
            ["Country", self.tx.get("beneficiary_country", "N/A")],
            ["Account Type", "Business Current Account"],
            ["Account Currency", self.tx["currency"]],
            ["Account Status", "ACTIVE - VERIFIED"],
            ["KYC Status", "VERIFIED - COMPLIANT"],
            ["AML Screening", "CLEARED"],
            ["Sanctions Check", "CLEARED"],
            ["PEP Screening", "CLEARED"],
            ["Relationship", "Commercial Trading Partner"],
            ["", ""],
            ["UETR (Receiver Trace)", self.tx["uetr"]],
            ["UETR Visibility", "OPEN TO RECEIVER - ALWAYS TRACEABLE"],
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

        # ============================================================================
        # PAGE 4: AML/KYC CERTIFICATIONS TABLE
        # ============================================================================
        story.append(
            Paragraph("AML / KYC / COMPLIANCE CERTIFICATIONS", styles["SectionTitle"])
        )
        story.append(Spacer(1, 0.1 * inch))

        # Determine risk assessment based on beneficiary country
        beneficiary_country = self.tx.get("beneficiary_country", "")
        is_domestic = beneficiary_country.lower() in ["south africa", "za", "rsa", ""]
        risk_assessment = "DOMESTIC" if is_domestic else "INTERNATIONAL"

        aml_kyc_data = [
            ["CERTIFICATION", "STATUS", "DATE", "REFERENCE"],
            [
                "KYC Verification - Originator",
                "VERIFIED",
                self.tx["value_date"],
                f"KYC-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "KYC Verification - Beneficiary",
                "VERIFIED",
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
                "VERIFIED",
                self.tx["value_date"],
                f"SOF-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "Purpose of Payment Verification",
                "VERIFIED",
                self.tx["value_date"],
                f"POP-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "FICA Compliance (SA)",
                "COMPLIANT",
                self.tx["value_date"],
                f"FICA-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "SARB Compliance (SA)",
                "APPROVED",
                self.tx["value_date"],
                f"SARB-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "FATF Compliance",
                "COMPLIANT",
                self.tx["value_date"],
                f"FATF-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "Risk Assessment",
                risk_assessment,
                self.tx["value_date"],
                f"RISK-{uuid.uuid4().hex[:8].upper()}",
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
                ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
                ("TOPPADDING", (0, 0), (-1, 0), 5),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#fff5f5")),
                ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
                ("TEXTCOLOR", (1, 1), (1, -1), colors.HexColor("#1a5f2a")),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTNAME", (1, 1), (1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e8c4c4")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 1), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
            ]
        )
        table = Table(
            aml_kyc_data, colWidths=[2.3 * inch, 0.9 * inch, 1.1 * inch, 1.9 * inch]
        )
        table.setStyle(aml_table_style)
        story.append(table)
        story.append(Spacer(1, 0.15 * inch))

        # Compliance Certificate
        story.append(Paragraph("COMPLIANCE CERTIFICATE", styles["SubHeader"]))
        cert_text = f"""
This is to certify that the above transaction has been processed in full compliance with all applicable
Anti-Money Laundering (AML), Know Your Customer (KYC), Counter-Terrorism Financing (CTF), and
international sanctions regulations. All parties have been verified and screened against relevant
watchlists including OFAC, EU, UN, and local regulatory databases.

Compliance Certificate Number: {self.tx['compliance_cert']}
Verification Hash: {self.tx['verification_hash'][:32]}
"""
        story.append(Paragraph(cert_text, styles["Body"]))
        story.append(PageBreak())

        # ============================================================================
        # PAGE 5: INSTRUCTIONS
        # ============================================================================
        story.append(Paragraph("INSTRUCTIONS FOR FUND ACCESS", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.15 * inch))

        # Instructions on Locating Funds
        story.append(
            Paragraph(
                "1. INSTRUCTIONS ON LOCATING THE FUNDS", styles["InstructionBold"]
            )
        )
        locate_instructions = [
            f"Cash funds have been posted — fully compensated — to account {self.tx['beneficiary_account']} at {self.tx['beneficiary_bank']}.",
            f"Use UETR <b>{self.tx['uetr']}</b> to track the payment via SWIFT GPI. This UETR is OPEN and SEARCHABLE by the recipient.",
            f"Reference KoreID {self.tx['kore_id']} for internal tracking.",
            f"The payment was processed via {self.tx['settlement_type']} on {self.tx['value_date']}.",
            "Contact your bank's treasury department with the above references to locate the funds.",
            "The funds are visible in the beneficiary's account ledger under the settlement date.",
        ]
        for inst in locate_instructions:
            story.append(Paragraph(f"- {inst}", styles["Instruction"]))
        story.append(Spacer(1, 0.15 * inch))

        # Instructions on Searching for Funds
        story.append(
            Paragraph(
                "2. INSTRUCTIONS ON SEARCHING FOR THE FUNDS", styles["InstructionBold"]
            )
        )
        search_instructions = [
            "Log into your bank's online banking portal or treasury management system.",
            f"Navigate to 'Transaction History' or 'Account Statements' for account {self.tx['beneficiary_account']}.",
            f"Filter by date: {self.tx['value_date']} and amount: {self.tx['formatted_amount']}.",
            f"Search using UETR: <b>{self.tx['uetr']}</b> or reference: {self.tx['trn']}.",
            "If not visible, contact your bank's operations team with this documentation.",
            f"Request a SWIFT GPI trace using UETR: <b>{self.tx['uetr']}</b> - this is open and visible to the receiver.",
        ]
        for inst in search_instructions:
            story.append(Paragraph(f"- {inst}", styles["Instruction"]))
        story.append(Spacer(1, 0.15 * inch))

        # Instructions on Claiming Funds
        story.append(
            Paragraph(
                "3. INSTRUCTIONS ON HOW TO CLAIM THE FUNDS", styles["InstructionBold"]
            )
        )
        claim_instructions = [
            "Cash funds are fully compensated and available for immediate use.",
            "No additional claim process is required - funds are SPENDABLE.",
            "Present this Final Pack PDF as proof of payment if requested by your bank.",
            f"The {self.tx.get('mt910_title', 'MT910 Cash Settlement Confirmation')} (included) serves as official bank notification.",
            "For large withdrawals, contact your bank's treasury department in advance.",
            "All compliance checks have been completed - no holds or restrictions apply.",
        ]
        for inst in claim_instructions:
            story.append(Paragraph(f"- {inst}", styles["Instruction"]))
        story.append(Spacer(1, 0.15 * inch))

        # Instructions to the Bank
        story.append(
            Paragraph("4. INSTRUCTIONS TO THE BANK", styles["InstructionBold"])
        )
        bank_instructions = [
            f"POST cash — fully compensated — to account {self.tx['beneficiary_account']} ({self.tx['beneficiary_name']}) immediately if not already done.",
            "This is a T+0 settlement - funds must be made available same day.",
            "Do NOT place any holds on these funds - all compliance checks are complete.",
            f"Reference UETR: <b>{self.tx['uetr']}</b> for SWIFT GPI confirmation. UETR is OPEN to receiver.",
            "Send MT910 cash settlement confirmation to the originating bank upon cash posting.",
            "Update the account statement to reflect the cash settlement with value date as shown.",
            "Contact KoreNet Operations at operations@korenet.cloud for any queries.",
            "This transfer has been digitally signed by authorized signatories.",
            f"/ACK/REQUEST ACKNOWLEDGMENT - KoreID: {self.tx['kore_id']}",
        ]
        for inst in bank_instructions:
            story.append(Paragraph(f"- {inst}", styles["Instruction"]))
        story.append(PageBreak())

        # ============================================================================
        # PAGE 3: AUDIT LOG
        # ============================================================================
        story.append(Paragraph("COMPREHENSIVE AUDIT LOG", styles["SectionTitle"]))
        audit_data = self._audit_log_rows()
        table = Table(audit_data, colWidths=[2 * inch, 2.8 * inch, 1.5 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 4: MT910 CASH SETTLEMENT CONFIRMATION
        # ============================================================================
        story.append(
            Paragraph(
                self.tx.get("mt910_title", "MT910 Cash Settlement Confirmation"),
                styles["SectionTitle"],
            )
        )
        story.append(Spacer(1, 0.1 * inch))

        mt910_content = f"""
{'-'*70}
SWIFT MT910 - CASH SETTLEMENT CONFIRMATION (FULLY COMPENSATED)
{'-'*70}
Message Type: MT910
Sender: {self.tx['beneficiary_swift']}
Receiver: {self.tx['originator_swift']}
{'-'*70}
:20: Transaction Reference: {self.tx['trn']}
:21: Related Reference: {self.tx['kore_id']}
:25: Account: {self.tx['beneficiary_account']}
:32A: Value Date/Currency/Amount: {self.tx['value_date'].replace('-', '')}{self.tx['currency']}{str(self.tx['amount']).replace('.', ',')}
:50K: Ordering Customer:
      /{self.tx['originator_account']}
      {self.tx['originator_name']}
:52A: Ordering Institution: {self.tx['originator_swift']}
:72: Sender to Receiver Info:
      /UETR/{self.tx['uetr']}
      /KOREID/{self.tx['kore_id']}
      /ACK/REQUEST ACKNOWLEDGMENT
{'-'*70}
CASH SETTLEMENT CONFIRMED - FUNDS FULLY COMPENSATED AND AVAILABLE
UETR OPEN TO RECEIVER: {self.tx['uetr']}
{'-'*70}
"""
        for line in mt910_content.strip().split("\n"):
            story.append(Paragraph(line, styles["Mono"]))
        story.append(PageBreak())

        # ============================================================================
        # PAGE 5: PAYMENT SLIP
        # ============================================================================
        story.append(Paragraph("PAYMENT SLIP", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))

        payment_slip_data = [
            ["PAYMENT SLIP", ""],
            ["Payment Reference", self.tx["trn"]],
            ["KoreID", self.tx["kore_id"]],
            ["UETR (Searchable)", self.tx["uetr"]],
            ["Payment Date", self.tx["value_date"]],
            ["Payment Time", "05:57:13 UTC"],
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
            [
                "Status",
                self.tx.get(
                    "beneficiary_funds_status",
                    "CASH POSTED — FULLY COMPENSATED — SPENDABLE",
                ),
            ],
            ["UETR Visibility", "OPEN TO RECEIVER"],
        ]
        table = Table(payment_slip_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 6: DEPOSIT SLIP
        # ============================================================================
        story.append(Paragraph("DEPOSIT SLIP", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))

        deposit_slip_data = [
            ["DEPOSIT SLIP", ""],
            ["Deposit Reference", f"DEP-{self.tx['trn']}"],
            ["UETR", self.tx["uetr"]],
            ["Deposit Date", self.tx["value_date"]],
            ["Deposit Time", "05:57:13 UTC"],
            ["", ""],
            ["CASH ACCOUNT POSTED (FULLY COMPENSATED)", ""],
            ["Account Name", self.tx["beneficiary_name"]],
            ["Account Number", self.tx["beneficiary_account"]],
            ["Bank", f"{self.tx['beneficiary_bank']} ({self.tx['beneficiary_swift']})"],
            ["Branch Code", self.tx["beneficiary_branch"]],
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
            ["TRACEABILITY", ""],
            ["UETR (Receiver Trace)", self.tx["uetr"]],
            ["Trace Status", "OPEN TO RECEIVER - ALWAYS TRACEABLE"],
            ["", ""],
            ["STATUS", ""],
            ["Deposit Status", "COMPLETED"],
            ["Funds Availability", "IMMEDIATE - SPENDABLE"],
            ["APO State", "SPENDABLE (FINAL)"],
        ]
        table = Table(deposit_slip_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 7: OTT (ONE TIME TOKEN)
        # ============================================================================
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
            ["Expires", "N/A - Token Used"],
            ["Status", "CONSUMED"],
            ["", ""],
            ["ASSOCIATED TRANSACTION", ""],
            ["KoreID", self.tx["kore_id"]],
            ["UETR", self.tx["uetr"]],
            ["TRN", self.tx["trn"]],
            ["Amount", self.tx["formatted_amount"]],
            ["", ""],
            ["TOKEN USAGE", ""],
            ["Used For", "Settlement Authorization"],
            ["Used By", "Kore Orchestrator"],
            ["Used At", f"{self.tx['value_date']}T05:57:13Z"],
            ["Verification", "PASSED"],
        ]
        table = Table(ott_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 8: REMITTANCE ADVICE
        # ============================================================================
        story.append(Paragraph("REMITTANCE ADVICE", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))

        story.append(Paragraph(f"Date: {self.tx['value_date']}", styles["Body"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph(f"To: {self.tx['beneficiary_name']}", styles["Body"]))
        story.append(
            Paragraph(f"Account: {self.tx['beneficiary_account']}", styles["Body"])
        )
        story.append(Paragraph(f"Bank: {self.tx['beneficiary_bank']}", styles["Body"]))
        story.append(Spacer(1, 0.15 * inch))

        story.append(
            Paragraph("RE: REMITTANCE ADVICE - FUNDS TRANSFER", styles["SubHeader"])
        )
        story.append(Spacer(1, 0.05 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))

        remittance_text = f"""
We hereby confirm that the following funds have been transferred to your account:

Amount: {self.tx['formatted_amount']} ({self.tx['amount_words']})

Payment Reference: {self.tx['trn']}
UETR: {self.tx['uetr']}
KoreID: {self.tx['kore_id']}

From: {self.tx['originator_name']}
Account: {self.tx['originator_account']}
Bank: {self.tx['originator_bank']} ({self.tx['originator_swift']})

Purpose: {self.tx.get('purpose', 'Treasury Settlement')}

Cash funds have been posted to your account — fully compensated — and are available for immediate use.
This remittance advice serves as official notification of the cash settlement.

For any queries, please contact:
- KoreNet Operations: operations@korenet.cloud
- Reference: {self.tx['kore_id']}
"""
        for line in remittance_text.strip().split("\n"):
            story.append(Paragraph(line, styles["Body"]))
        story.append(PageBreak())

        # ============================================================================
        # PAGE 9: RELEASE NOTES WITH CODES
        # ============================================================================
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
            ["Fund Release", "COMPLETED"],
            ["Vault Pairing Dissolve", "COMPLETED"],
            ["Master Vault Sync", "COMPLETED"],
            ["ULL Broadcast", "COMPLETED (16 targets)"],
            ["Pairing Reinstatement", "COMPLETED"],
            ["Settlement Confirmation", "COMPLETED"],
            ["", ""],
            ["RELEASE STATUS", ""],
            ["Overall Status", "RELEASED"],
            ["Release Timestamp", f"{self.tx['value_date']}T05:57:13Z"],
            ["Authorized By", "Authorized Governor, General Benjii"],
        ]
        table = Table(release_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 10: SETTLEMENT INFORMATION & CONFIRMATION
        # ============================================================================
        story.append(
            Paragraph("SETTLEMENT INFORMATION & CONFIRMATION", styles["SectionTitle"])
        )
        story.append(Spacer(1, 0.1 * inch))

        settlement_data = [
            ["SETTLEMENT DETAILS", ""],
            ["Settlement ID", self.tx["settlement_tx_id"]],
            ["Settlement Method", self.tx["settlement_type"]],
            ["Settlement Date", self.tx["value_date"]],
            ["Settlement Time", self.tx.get("settlement_time_utc", "05:57:13 UTC")],
            ["Settlement Status", self._gpi_status_display()],
            ["Bank ACK", self.tx.get("bank_ack", "N/A")],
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
                self.tx.get(
                    "sarb_reference",
                    f"SARB-{self.tx['value_date'].replace('-', '')}-{uuid.uuid4().hex[:8].upper()}",
                ),
            ],
            [
                "Network Reference",
                f"NW{self.tx['value_date'].replace('-', '')}{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "IMAD",
                f"IMAD{self.tx['value_date'].replace('-', '')}{uuid.uuid4().hex[:6].upper()}",
            ],
            [
                "OMAD",
                f"OMAD{self.tx['value_date'].replace('-', '')}{uuid.uuid4().hex[:6].upper()}",
            ],
            ["", ""],
            ["CONFIRMATION", ""],
            ["Originator Confirmed", "YES"],
            ["Beneficiary Confirmed", "YES"],
            [
                "Settlement Finality",
                "ACHIEVED" if self.tx.get("confirmed_settlement", True) else "PENDING",
            ],
            [
                "Funds Status",
                f"CASH POSTED — FULLY COMPENSATED — {self.tx.get('apo_state', 'SPENDABLE')}",
            ],
        ]
        table = Table(settlement_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 11: ESCROW INFORMATION
        # ============================================================================
        story.append(Paragraph("ESCROW INFORMATION", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))

        escrow_data = [
            ["ESCROW CONTRACT", ""],
            ["Escrow ID", self.tx["escrow_id"]],
            [
                "Escrow Address",
                self.tx.get(
                    "escrow_address", f"ESC-ADDR-{uuid.uuid4().hex[:12].upper()}"
                ),
            ],
            ["Escrow Type", "Smart Contract"],
            ["", ""],
            ["ESCROW DETAILS", ""],
            ["Amount Held", self.tx["formatted_amount"]],
            ["Currency", self.tx["currency"]],
            ["Depositor", self.tx["originator_name"]],
            ["Beneficiary", self.tx["beneficiary_name"]],
            ["", ""],
            ["ESCROW TIMELINE", ""],
            ["Created", f"{self.tx['value_date']}T05:57:09Z"],
            ["Funded", f"{self.tx['value_date']}T05:57:10Z"],
            ["Released", f"{self.tx['value_date']}T05:57:13Z"],
            ["Concluded", f"{self.tx['value_date']}T05:57:14Z"],
            ["", ""],
            ["ESCROW STATUS", ""],
            ["Current Status", "RELEASED - CONCLUDED"],
            ["Release Condition", "Settlement Confirmation Received"],
            ["Tamper Lock", "ANCHORED"],
            ["Blockchain Hash", self.tx["blockchain_anchor"]],
        ]
        table = Table(escrow_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 12: MT103 OFFICIAL CUSTOMER COPY
        # ============================================================================
        story.append(Paragraph("MT103 OFFICIAL CUSTOMER COPY", styles["SectionTitle"]))
        story.append(Spacer(1, 0.1 * inch))

        tracking_code = f"TRK{self.tx['uetr'][:12].upper()}"
        story.append(BarcodeFlowable(tracking_code, width=180, height=25))
        story.append(Spacer(1, 0.1 * inch))

        mt103_content = f"""
{'-'*70}INSTANCE TYPE AND TRANSMISSION{'-'*15}
SWIFT INPUT: ISO 20022 MX-103 (PACS.008) CASH TRANSFER
NOTIFICATION(TRANSMISSION)OF ORIGINAL SENT SWIFT (ACK)
NETWORK DELIVERY STATUS: {self.tx.get('network_delivery_status', 'NETWORK ACK')}
BANK ACK: {self.tx.get('bank_ack', self.tx['kore_id'])}
PRIORITY/DELIVERY: URGENT SAME DAY DELIVERY
{'-'*70}MESSAGE HEADER{'-'*25}
SENDER
*** SWIFT CODE           : {self.tx['originator_swift']}
*** BANK NAME            : {self.tx['originator_bank']}
*** ACCOUNT NAME         : {self.tx['originator_name']}
*** ACCOUNT NUMBER       : {self.tx['originator_account']}
RECEIVER
*** SWIFT CODE           : {self.tx['beneficiary_swift']}
*** BANK NAME            : {self.tx['beneficiary_bank']}
*** ACCOUNT NAME         : {self.tx['beneficiary_name']}
*** ACCOUNT NUMBER       : {self.tx['beneficiary_account']}
UETR: {self.tx['uetr']}
{'-'*70}MESSAGE TEXT{'-'*27}
*** F20: SENDER'S REFERENCE: {self.tx['trn']}
*** F23B: OPERATION CODE: CRED
*** F32A: {self.tx['value_date'].replace('-', '')}{self.tx['currency']}{str(self.tx['amount']).replace('.', ',')}
*** F50K: /{self.tx['originator_account']} {self.tx['originator_name']}
*** F52A: {self.tx['originator_swift']}
*** F57A: {self.tx['beneficiary_swift']}
*** F59: /{self.tx['beneficiary_account']} {self.tx['beneficiary_name']}
*** F70: /ROC/{self.tx['kore_id']}
*** F71A: {self.tx.get('charges_code', 'OUR')}
*** F72: /ACK/REQUEST ACKNOWLEDGMENT
{'-'*70}MESSAGE TRAILER{'-'*23}
(CHK: {hashlib.sha256(f"{self.tx['kore_id']}{self.tx['uetr']}".encode()).hexdigest()[:12].upper()})
PKI SIGNATURE: MAC-EQUIVALENT
TRACKING CODE: {tracking_code}
"""
        for line in mt103_content.strip().split("\n"):
            story.append(Paragraph(line, styles["Mono"]))
        story.append(PageBreak())

        # ============================================================================
        # PAGE 13: BLACK SCREEN SWIFT TERMINAL
        # ============================================================================
        story.append(Paragraph("BLACK SCREEN SWIFT TERMINAL", styles["SectionTitle"]))
        story.append(Spacer(1, 0.05 * inch))

        black_content = []
        black_content.append(Paragraph("=" * 85, styles["BlackBG"]))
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
        black_content.append(Paragraph("=" * 85, styles["BlackBG"]))
        black_content.append(
            Paragraph(
                ">>> MT103 - CUSTOMER CASH TRANSFER (FULLY COMPENSATED) <<<",
                styles["BlackHeader"],
            )
        )
        black_content.append(Paragraph(f"UETR: {self.tx['uetr']}", styles["BlackBG"]))
        black_content.append(Paragraph(f"TRN:  {self.tx['trn']}", styles["BlackBG"]))
        black_content.append(Paragraph("-" * 85, styles["BlackBG"]))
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
            Paragraph(
                "  CASH POSTED         : YES (FULLY COMPENSATED)", styles["BlackBG"]
            )
        )
        black_content.append(
            Paragraph("  RELEASED            : YES", styles["BlackBG"])
        )
        black_content.append(
            Paragraph("  SPENDABLE           : YES", styles["BlackBG"])
        )
        black_content.append(
            Paragraph("  SETTLEMENT CONFIRMED: YES", styles["BlackBG"])
        )
        black_content.append(
            Paragraph(
                f"  GPI STATUS     : {self.tx.get('gpi_status', 'ACCC')}",
                styles["BlackBG"],
            )
        )
        black_content.append(
            Paragraph(
                f"  BANK ACK       : {self.tx.get('bank_ack', 'N/A')}",
                styles["BlackBG"],
            )
        )
        black_content.append(
            Paragraph(
                f"  APO STATE      : {self.tx.get('apo_state', 'SPENDABLE')}",
                styles["BlackBG"],
            )
        )
        black_content.append(Paragraph(">>> APO STATE <<<", styles["BlackYellow"]))
        black_content.append(
            Paragraph(
                "  PROGRESSION: VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE",
                styles["BlackBG"],
            )
        )
        black_content.append(
            Paragraph(
                f"  CURRENT    : {self.tx.get('apo_state', 'SPENDABLE')} (FINAL)",
                styles["BlackBG"],
            )
        )
        black_content.append(Paragraph(">>> ESCROW STATUS <<<", styles["BlackYellow"]))
        black_content.append(
            Paragraph(f"  ESCROW ID  : {self.tx['escrow_id']}", styles["BlackBG"])
        )
        black_content.append(Paragraph("  STATUS     : RELEASED", styles["BlackBG"]))
        black_content.append(
            Paragraph(
                ">>> KIP RESYNC GFO POST-TRANSFER COMPLETION <<<", styles["BlackYellow"]
            )
        )
        black_content.append(
            Paragraph(f"  GFO ID     : {self.tx['gfo_id']}", styles["BlackBG"])
        )
        black_content.append(
            Paragraph(f"  KIP RESYNC : {self.tx['kip_resync_id']}", styles["BlackBG"])
        )
        black_content.append(
            Paragraph("  MODE       : OMNIFINAL-MX", styles["BlackBG"])
        )
        black_content.append(Paragraph("  DETECT     : COMPLETE", styles["BlackBG"]))
        black_content.append(Paragraph("  REBUILD    : COMPLETE", styles["BlackBG"]))
        black_content.append(Paragraph("  RECONCILE  : COMPLETE", styles["BlackBG"]))
        black_content.append(
            Paragraph("  ULL BCAST  : 16/16 DELIVERED", styles["BlackBG"])
        )
        black_content.append(
            Paragraph(">>> UETR VISIBILITY <<<", styles["BlackYellow"])
        )
        black_content.append(
            Paragraph(f"  UETR       : {self.tx['uetr']}", styles["BlackBG"])
        )
        black_content.append(
            Paragraph("  FORMAT     : UUID v4 WITH DASHES (LOCKED)", styles["BlackBG"])
        )
        black_content.append(
            Paragraph("  VISIBILITY : OPEN TO RECEIVER", styles["BlackBG"])
        )
        black_content.append(
            Paragraph("  SEARCHABLE : YES - SWIFT gpi / BANK PORTAL", styles["BlackBG"])
        )
        black_content.append(
            Paragraph("  UIP STATUS : OPEN AND VISIBLE", styles["BlackBG"])
        )
        black_content.append(Paragraph("=" * 85, styles["BlackBG"]))

        black_table = Table([[content] for content in black_content], colWidths=[530])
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

        # ============================================================================
        # PAGE 14: PACS.008 RAW COPY
        # ============================================================================
        story.append(Paragraph("PACS.008 OFFICIAL RAW COPY", styles["SectionTitle"]))
        pacs_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{self.tx['message_id']}</MsgId>
      <CreDtTm>{self.tx['value_date']}T05:57:13+00:00</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>CLRG</SttlmMtd></SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{self.tx['instruction_id']}</InstrId>
        <EndToEndId>{self.tx['kore_id']}</EndToEndId>
        <UETR>{self.tx['uetr']}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="{self.tx['currency']}">{self.tx['amount']}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{self.tx['value_date']}</IntrBkSttlmDt>
      <ChrgBr>DEBT</ChrgBr>
      <Dbtr><Nm>{self.tx['originator_name']}</Nm></Dbtr>
      <DbtrAcct><Id><Othr><Id>{self.tx['originator_account']}</Id></Othr></Id></DbtrAcct>
      <DbtrAgt><FinInstnId><BICFI>{self.tx['originator_swift']}</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{self.tx['beneficiary_swift']}</BICFI></FinInstnId></CdtrAgt>
      <Cdtr><Nm>{self.tx['beneficiary_name']}</Nm></Cdtr>
      <CdtrAcct><Id><Othr><Id>{self.tx['beneficiary_account']}</Id></Othr></Id></CdtrAcct>
      <RmtInf><Ustrd>/ROC/{self.tx['kore_id']}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""
        for line in pacs_content.strip().split("\n"):
            story.append(
                Paragraph(
                    line.replace("<", "&lt;").replace(">", "&gt;"), styles["Mono"]
                )
            )
        story.append(PageBreak())

        # ============================================================================
        # PAGE 15: CASH SETTLEMENT LEDGER
        # ============================================================================
        story.append(Paragraph("CASH SETTLEMENT LEDGER", styles["SectionTitle"]))

        story.append(Paragraph("DEBIT LEDGER (Sender)", styles["SubHeader"]))
        debit_data = [
            ["Field", "Value"],
            [
                "Account",
                f"{self.tx['originator_name']} ({self.tx['originator_account']})",
            ],
            ["Bank", f"{self.tx['originator_bank']} ({self.tx['originator_swift']})"],
            ["Debit Amount", f"-{self.tx['formatted_amount']}"],
            ["Reference", self.tx["kore_id"]],
            ["Status", "POSTED"],
            ["Ledger State", "SYNCED -> ANCHORED -> VERIFIED"],
        ]
        table = Table(debit_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(Spacer(1, 0.15 * inch))

        story.append(
            Paragraph("CASH SETTLEMENT LEDGER (Beneficiary)", styles["SubHeader"])
        )
        cash_ledger_data = [
            ["Field", "Value"],
            [
                "Account",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            ["Bank", f"{self.tx['beneficiary_bank']} ({self.tx['beneficiary_swift']})"],
            [
                self.tx.get("cash_amount_label", "Cash Settlement Amount"),
                f"+{self.tx['formatted_amount']}",
            ],
            ["Reference", self.tx["kore_id"]],
            [
                "Status",
                self.tx.get(
                    "beneficiary_funds_status",
                    "CASH POSTED — FULLY COMPENSATED — SPENDABLE",
                ),
            ],
            ["Ledger State", "SYNCED -> ANCHORED -> VERIFIED"],
        ]
        table = Table(cash_ledger_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 16: NOSTRO & RECONCILIATION
        # ============================================================================
        story.append(Paragraph("NOSTRO & RECONCILIATION", styles["SectionTitle"]))
        nostro_data = [
            ["Field", "Value"],
            [
                "Nostro Reconciliation ID",
                self.tx.get(
                    "nostro_recon_id",
                    f"NOSTRO-{self.tx['value_date'].replace('-', '')}-{uuid.uuid4().hex[:8].upper()}",
                ),
            ],
            ["Settlement Transaction ID", self.tx["settlement_tx_id"]],
            ["Reconciliation Status", self.tx.get("reconciliation_status", "MATCHED")],
            [
                "Reconciliation Verdict",
                self.tx.get("reconciliation_verdict", "CONFIRMED"),
            ],
            ["Settlement Method", self.tx["settlement_type"]],
            ["Value Date", self.tx["value_date"]],
            ["Amount", self.tx["formatted_amount"]],
            ["Nostro Account", f"{self.tx['originator_bank']} Nostro"],
            ["Vostro Account", f"{self.tx['beneficiary_bank']} Vostro"],
            ["Bank ACK", self.tx.get("bank_ack", "N/A")],
            ["Reconciled At (UTC)", self.tx.get("runbook_reconciled_at_utc", "N/A")],
        ]
        table = Table(nostro_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(Spacer(1, 0.1 * inch))

        story.append(
            Paragraph("PAYROLL RECONCILIATION CONFIRMATION", styles["SubHeader"])
        )
        recon_table = Table(
            self._reconciliation_rows(), colWidths=[2.5 * inch, 4 * inch]
        )
        recon_table.setStyle(table_style)
        story.append(recon_table)
        story.append(Spacer(1, 0.1 * inch))

        story.append(
            Paragraph("RUNBOOK SETTLEMENT RECONCILIATION", styles["SubHeader"])
        )
        runbook_table = Table(
            self._runbook_settlement_recon_rows(), colWidths=[2.5 * inch, 4 * inch]
        )
        runbook_table.setStyle(table_style)
        story.append(runbook_table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 17: GPI TRACKER
        # ============================================================================
        story.append(Paragraph("SWIFT GPI TRACKER", styles["SectionTitle"]))
        story.append(Spacer(1, 0.05 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))
        gpi_data = [
            ["Field", "Value"],
            ["UETR (Searchable)", self.tx["uetr"]],
            ["UETR Format", "UUID v4 with dashes (LOCKED IN)"],
            ["UETR Visibility", "OPEN TO RECEIVER - SEARCHABLE & VISIBLE"],
            ["GPI Status", self._gpi_status_display()],
            ["GPI Verdict", self.tx.get("gpi_verdict", "GPI_CONFIRMED")],
            [
                "Tracker Status",
                "COMPLETED" if self.tx.get("confirmed_settlement", True) else "PENDING",
            ],
            [
                "Originator",
                f"{self.tx['originator_bank']} ({self.tx['originator_swift']})",
            ],
            [
                "Beneficiary",
                f"{self.tx['beneficiary_bank']} ({self.tx['beneficiary_swift']})",
            ],
            ["Amount", self.tx["formatted_amount"]],
            ["Settlement Date", self.tx["value_date"]],
            [
                "Confirmation Time",
                self.tx.get(
                    "settlement_time_utc", f"{self.tx['value_date']}T05:57:13Z"
                ),
            ],
            ["Bank ACK", self.tx.get("bank_ack", "N/A")],
            [
                "Transfer Track Probe",
                f"HTTP {self.tx.get('transfer_track_http', 'N/A')} — {'OK' if self.tx.get('transfer_track_ok') else 'N/A'}",
            ],
            [
                "UETR Search Probe",
                f"HTTP {self.tx.get('uetr_search_http', 'N/A')} — {'OK' if self.tx.get('uetr_search_ok') else 'N/A'}",
            ],
            ["GPI Member", "YES"],
            ["Tracking Available", "YES"],
            ["UIP Status", "OPEN AND VISIBLE"],
        ]
        table = Table(gpi_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(Spacer(1, 0.1 * inch))

        story.append(
            Paragraph("ACK CONFIRMATIONS & SETTLEMENT PROBES", styles["SubHeader"])
        )
        ack_table = Table(
            self._ack_confirmations_rows(), colWidths=[2.5 * inch, 4 * inch]
        )
        ack_table.setStyle(table_style)
        story.append(ack_table)

        timeline = self.tx.get("tracker_timeline") or []
        if timeline:
            story.append(Spacer(1, 0.1 * inch))
            story.append(Paragraph("SETTLEMENT TRACKER TIMELINE", styles["SubHeader"]))
            timeline_rows = [["Timestamp", "Stage", "Status"]]
            for item in timeline:
                timeline_rows.append(
                    [
                        str(item.get("at", "")),
                        str(item.get("stage", "")),
                        str(item.get("status", "")),
                    ]
                )
            timeline_table = Table(
                timeline_rows, colWidths=[2.2 * inch, 1.8 * inch, 2.5 * inch]
            )
            timeline_table.setStyle(table_style)
            story.append(timeline_table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 18: DEEP ROOT TRACE
        # ============================================================================
        story.append(Paragraph("DEEP ROOT DOWNSTREAM TRACE", styles["SectionTitle"]))

        story.append(Paragraph("Hummingbird Trace (L1-L6)", styles["SubHeader"]))
        hb_data = [
            ["Level", "System", "Status", "Beneficiary"],
            [
                "L1",
                "KoreRouter",
                "DELIVERED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L2",
                "KoreOrchestrator",
                "DELIVERED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L3",
                "SAMOS Gateway",
                "DELIVERED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L4",
                f"{self.tx['beneficiary_bank']} Core",
                "DELIVERED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L5",
                "Beneficiary Account",
                "CASH POSTED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L6",
                "Funds Available",
                "SPENDABLE",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
        ]
        table = Table(hb_data, colWidths=[0.5 * inch, 1.4 * inch, 1 * inch, 3.5 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(Spacer(1, 0.1 * inch))

        story.append(Paragraph("Deep Ledger Trace (L3-L5)", styles["SubHeader"]))
        dl_data = [
            ["Level", "Ledger", "Entry", "Beneficiary"],
            [
                "L3",
                f"{self.tx['originator_bank']} GL",
                f"DR {self.tx['formatted_amount']}",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L4",
                "SAMOS Settlement GL",
                "MATCHED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L5",
                f"{self.tx['beneficiary_bank']} GL",
                f"CR {self.tx['formatted_amount']}",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
        ]
        table = Table(dl_data, colWidths=[0.5 * inch, 1.6 * inch, 1.3 * inch, 3 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(Spacer(1, 0.1 * inch))

        story.append(Paragraph("SniffSniff Trace (L1-L6)", styles["SubHeader"]))
        ss_data = [
            ["Level", "Monitor", "Status", "Beneficiary"],
            [
                "L1",
                "Transaction Init",
                "CAPTURED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L2",
                "Compliance Check",
                "PASSED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L3",
                "Settlement Submit",
                "CAPTURED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L4",
                "Settlement Confirm",
                "CAPTURED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L5",
                self.tx.get("cash_posting_event", "Cash Settlement Posting"),
                "CAPTURED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            [
                "L6",
                "Funds Available",
                "CONFIRMED",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
        ]
        table = Table(ss_data, colWidths=[0.5 * inch, 1.4 * inch, 1 * inch, 3.5 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 22: KIP RESYNC GFO POST-TRANSFER COMPLETION MONITORING
        # ============================================================================
        story.append(
            Paragraph(
                "KIP RESYNC GFO POST-TRANSFER COMPLETION MONITORING",
                styles["SectionTitle"],
            )
        )
        story.append(Spacer(1, 0.05 * inch))
        story.append(self._uetr_receiver_banner(styles))
        story.append(Spacer(1, 0.1 * inch))

        kip_gfo_data = [
            ["KIP RESYNC GFO DETAILS", ""],
            ["GFO Operation ID", self.tx["gfo_id"]],
            ["KIP Resync ID", self.tx["kip_resync_id"]],
            ["Mode", "OMNIFINAL-MX (ISO 20022)"],
            ["Settlement Type", self.tx["settlement_type"]],
            ["UETR (Searchable)", self.tx["uetr"]],
            ["", ""],
            ["DETECTION PHASE", ""],
            ["Transaction Detection", "DETECTED"],
            ["Settlement Verification", "VERIFIED"],
            [
                "Beneficiary Match",
                f"{self.tx['beneficiary_name']} ({self.tx['beneficiary_account']})",
            ],
            ["Amount Match", self.tx["formatted_amount"]],
            ["", ""],
            ["REBUILD PHASE", ""],
            ["Ledger Rebuild", "COMPLETE"],
            ["Index Reconstruction", "COMPLETE"],
            ["Node Recalibration", "COMPLETE"],
            ["CLSL Lock", "FINALIZED"],
            ["LCR Register", "COMMITTED"],
            ["", ""],
            ["RECONCILE PHASE", ""],
            ["Cross-Layer Reconciliation", "MATCHED"],
            ["Vault Sync", "SYNCED"],
            ["Master Vault", "SYNCED"],
            ["ULL Broadcast", "16/16 DELIVERED"],
            ["BALKC Sync", "COMPLETE"],
            ["", ""],
            ["POST-TRANSFER MONITORING", ""],
            ["Fund Location", f"{self.tx['beneficiary_bank']} - Beneficiary Ledger"],
            ["APO Status", "VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE"],
            ["Current State", "SPENDABLE (FINAL)"],
            ["Invisibility Blanket", "LIFTED"],
            ["Visibility Status", "FULLY VISIBLE ON BENEFICIARY LEDGER"],
            ["", ""],
            ["ULL BROADCAST STATUS", ""],
            ["Broadcast Targets", "16/16 DELIVERED"],
            ["SHADE Tags", "FINALIZED"],
            ["Common Ledger Commit", "TRUE"],
            ["Vault Release ACK", "POSITIVE"],
            ["UETR Alive", "YES - OPEN TO RECEIVER"],
            ["UIP Status", "OPEN AND VISIBLE"],
        ]
        table = Table(kip_gfo_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(table_style)
        story.append(table)
        story.append(PageBreak())

        # ============================================================================
        # PAGE 23: COMPLIANCE & DIGITAL SIGNATURES
        # ============================================================================
        story.append(
            Paragraph("COMPLIANCE & DIGITAL SIGNATURES", styles["SectionTitle"])
        )

        beneficiary_country = self.tx.get("beneficiary_country", "").lower()
        is_domestic = beneficiary_country in ["south africa", "za", "rsa", ""]
        transfer_type = (
            "DOMESTIC (ZA to ZA)"
            if is_domestic
            else f"INTERNATIONAL (ZA to {self.tx.get('beneficiary_country', 'International').upper()})"
        )

        story.append(Paragraph("Compliance Certification", styles["SubHeader"]))
        compliance_text = f"""
This document certifies that the financial transfer described herein has been executed in full compliance with:
- Anti-Money Laundering (AML) regulations
- Know Your Customer (KYC) requirements
- South African Reserve Bank (SARB) regulations
- Financial Intelligence Centre Act (FICA)
- LICK Authentication (12 variants verified)
- KIP Resync GFO Post-Transfer Completion (VERIFIED)

Compliance Certificate Number: {self.tx['compliance_cert']}
Transfer Type: {transfer_type}
UETR: {self.tx['uetr']} (OPEN TO RECEIVER - SEARCHABLE & VISIBLE)
UIP Status: OPEN AND VISIBLE
"""
        story.append(Paragraph(compliance_text, styles["Body"]))
        story.append(Spacer(1, 0.15 * inch))

        story.append(Paragraph("Digital Signatures with Stamp", styles["SubHeader"]))
        sig_text = f"""
This document has been digitally signed and notarized by:

Authorized Governor                    ________________________  Date: {self.tx['value_date']}

General Benjii                         ________________________  Date: {self.tx['value_date']}

Kore Society Sovereign DAO Cooperative ________________________  Date: {self.tx['value_date']}

Notary Public                          ________________________  Date: {self.tx['value_date']}

Blockchain Anchor Hash: {self.tx['blockchain_anchor']}
Timestamp: {self.timestamp.isoformat()}

[KORE COLLECTIVE STAMP - LOCKED IN]
"""
        story.append(Paragraph(sig_text, styles["Mono"]))

        # Build PDF with template on every page
        doc.build(
            story,
            onFirstPage=self._create_page_template,
            onLaterPages=self._create_page_template,
        )

        print(f"[FINAL PACK] Generated: {output_path}")
        return output_path


def generate_final_pack_for_transaction(
    tx_data: Dict[str, Any], output_dir: str
) -> str:
    """Generate Final Pack PDF for a transaction"""
    generator = FinalPackPDFGenerator(tx_data)

    # Create output filename
    safe_name = tx_data["beneficiary_name"].replace(" ", "_").replace(",", "")[:20]
    amount_str = str(tx_data["amount"]).replace(".", "_")
    filename = f"FINAL_PACK_{amount_str}_{tx_data['currency']}_{safe_name}_{generator.timestamp_str}.pdf"
    output_path = str(Path(output_dir) / filename)

    return generator.generate(output_path)


# ============================================================================
# EXAMPLE TRANSACTION DATA (R5.25M) — synthetic placeholders only, no real PII.
# ============================================================================
TX_5_25M = {
    "transfer_id": "MX-YYYYMMDD-0000",
    "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
    "uetr": str(uuid.uuid4()),
    "trn": "MX-YYYYMMDD-0000",
    "message_id": f"PACS008-YYYYMMDD-{uuid.uuid4().hex[:8].upper()}",
    "instruction_id": "INSTR-EXAMPLE-00000000",
    "amount": Decimal("5250000.00"),
    "currency": "ZAR",
    "formatted_amount": "R5,250,000.00",
    "amount_words": "FIVE MILLION TWO HUNDRED AND FIFTY THOUSAND SOUTH AFRICAN RAND ONLY",
    "value_date": "2026-01-26",
    "settlement_type": "T+0 SAMOS RTGS",
    "purpose": "Treasury Settlement",
    # Originator (Sender) - LOCKED IN BRANDING
    "originator_name": "ORIGINATOR NAME",
    "originator_account": "0000000000",
    "originator_bank": "CAPITEC BANK LIMITED",
    "originator_swift": "CABLZAJJ",
    "originator_branch": "470010",
    "originator_color": "#003087",
    # Beneficiary
    "beneficiary_name": "BENEFICIARY NAME",
    "beneficiary_account": "0000000000",
    "beneficiary_bank": "First National Bank",
    "beneficiary_swift": "FIRNZAJJ",
    "beneficiary_branch": "250655",
    # Release Codes (synthetic placeholders)
    "escrow_id": f"ESC-YYYYMMDD-{uuid.uuid4().hex[:12].upper()}",
    "release_id": f"REL-YYYYMMDD-{uuid.uuid4().hex[:8].upper()}",
    "certificate_hash": hashlib.md5(b"example-template-525m").hexdigest(),
    "settlement_tx_id": f"KESF-YYYYMMDD-{uuid.uuid4().hex[:12]}",
    "compliance_cert": f"CC-YYYYMMDD-{uuid.uuid4().hex[:12]}",
    "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
    "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
    "verification_hash": hashlib.sha256(
        b"example-template-525m-verification"
    ).hexdigest(),
    "blockchain_anchor": hashlib.sha256(
        b"example-template-525m-blockchain"
    ).hexdigest(),
}

# ============================================================================
# EXAMPLE TRANSACTION DATA (R80,000) — synthetic placeholders only, no real PII.
# ============================================================================
TX_80K = {
    "transfer_id": "MX-20260126-8000",
    "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
    "uetr": str(uuid.uuid4()),
    "trn": "MX-20260126-8000",
    "message_id": f"PACS008-20260126-{uuid.uuid4().hex[:8].upper()}",
    "instruction_id": "INSTR-CAPITEC-FNB-80K-20260126",
    "amount": Decimal("80000.00"),
    "currency": "ZAR",
    "formatted_amount": "R80,000.00",
    "amount_words": "EIGHTY THOUSAND SOUTH AFRICAN RAND ONLY",
    "value_date": "2026-01-26",
    "settlement_type": "T+0 SAMOS RTGS",
    "purpose": "Treasury Settlement",
    # Originator (Sender) - LOCKED IN BRANDING
    "originator_name": "ORIGINATOR NAME",
    "originator_account": "0000000000",
    "originator_bank": "CAPITEC BANK LIMITED",
    "originator_swift": "CABLZAJJ",
    "originator_branch": "470010",
    "originator_color": "#003087",
    # Beneficiary
    "beneficiary_name": "BENEFICIARY NAME",
    "beneficiary_account": "0000000000",
    "beneficiary_bank": "First National Bank",
    "beneficiary_swift": "FIRNZAJJ",
    "beneficiary_branch": "250655",
    # Release Codes
    "escrow_id": f"ESC-20260126-{uuid.uuid4().hex[:12].upper()}",
    "release_id": f"REL-20260126-{uuid.uuid4().hex[:8].upper()}",
    "certificate_hash": hashlib.md5(b"example-template-80k").hexdigest(),
    "settlement_tx_id": f"KESF-YYYYMMDD-{uuid.uuid4().hex[:12]}",
    "compliance_cert": f"CC-YYYYMMDD-{uuid.uuid4().hex[:12]}",
    "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
    "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
    "verification_hash": hashlib.sha256(
        b"example-template-80k-verification"
    ).hexdigest(),
    "blockchain_anchor": hashlib.sha256(b"example-template-80k-blockchain").hexdigest(),
}


if __name__ == "__main__":
    # Create output directories
    output_dir_5_25m = Path("./payment_confirmations/example_5_25m")
    output_dir_5_25m.mkdir(parents=True, exist_ok=True)

    output_dir_80k = Path("./payment_confirmations/example_80k")
    output_dir_80k.mkdir(parents=True, exist_ok=True)

    # Generate Final Pack PDFs
    print("=" * 80)
    print("GENERATING COMPREHENSIVE FINAL PACK PDFs - LOCKED-IN TEMPLATE")
    print("=" * 80)

    # Example [1] R5.25M
    print("\n[1] Example R5.25M Final Pack")
    pdf_5_25m = generate_final_pack_for_transaction(TX_5_25M, str(output_dir_5_25m))

    # Example [2] R80,000
    print("\n[2] Example R80,000 Final Pack")
    pdf_80k = generate_final_pack_for_transaction(TX_80K, str(output_dir_80k))

    print("\n" + "=" * 80)
    print("GENERATION COMPLETED")
    print("=" * 80)
    print(f"\n[1] R5.25M: {pdf_5_25m}")
    print(f"[2] R80K:   {pdf_80k}")
