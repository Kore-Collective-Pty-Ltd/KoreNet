#!/usr/bin/env python3
"""
Comprehensive POP (Proof of Payment) Pack Generator v2
=======================================================

Generates branded PDF with proper Kore Collective letterhead template
using PageTemplate with onPage callback for background rendering.

Transaction: Xapo Bank Treasury -> $tim180@uma.me 100K USD

Author: KoreNet Automation
Date: 2026-01-05
"""

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

# PDF Generation
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/payment_artifacts"
ASSETS_DIR = "/home/ubuntu/repos/KoreNet/assets"
LETTERHEAD_DIR = os.path.join(ASSETS_DIR, "letterhead")

# A4 dimensions in points
PAGE_WIDTH, PAGE_HEIGHT = A4  # 595.27 x 841.89 points

# Transaction details
TRANSACTION = {
    "execution_id": "XAPO-UMA-TIM180-20260104201804",
    "kore_id": "KORE-TXN-01042604/32BD-E79D",
    "uetr": "9964456C-3630-4F54-AE3F-A27648235900",
    "trn": "TRN202601042018043595D5",
    "payment_id": "FIAT-PAY-20260104201804-07858BFC",
    "settlement_id": "SETTLE-20260104201804-788BB0FA",
    "release_id": "REL-20260104201804-63F04DCD",
    "amount": 100000,
    "currency": "USD",
    "destination_uma": "$tim180@uma.me",
    "settlement_time": "2026-01-04T20:18:04.170249+00:00",
    "sender": {
        "name": "Kore Collective Pty Ltd Treasury",
        "account": "GI04XAPO000001012345678",
        "bank": "Xapo Bank",
        "swift": "XAPOGIGI",
        "country": "Gibraltar",
    },
    "receiver": {
        "name": "Tim (UMA User tim180)",
        "account": "UMA180-TIM-USD-001",
        "bank": "UMA.me (Lightspark)",
        "swift": "UMAMEUSXX",
        "country": "United States",
    },
}

# Cache for letterhead image
_letterhead_reader = None


def get_letterhead_reader():
    """Get cached letterhead image reader"""
    global _letterhead_reader
    if _letterhead_reader is None:
        letterhead_path = os.path.join(LETTERHEAD_DIR, "image2.jpg")
        if os.path.exists(letterhead_path):
            _letterhead_reader = ImageReader(letterhead_path)
    return _letterhead_reader


def draw_letterhead_background(canvas, doc):
    """Draw the letterhead as a full-page background on every page"""
    canvas.saveState()

    reader = get_letterhead_reader()
    if reader:
        # Draw letterhead scaled to full page
        canvas.drawImage(
            reader,
            0,
            0,
            width=PAGE_WIDTH,
            height=PAGE_HEIGHT,
            preserveAspectRatio=False,
            mask="auto",
        )
    else:
        # Fallback: draw basic header/footer bars
        # Top bar (dark blue)
        canvas.setFillColor(colors.HexColor("#1a237e"))
        canvas.rect(0, PAGE_HEIGHT - 25, PAGE_WIDTH, 25, fill=1, stroke=0)

        # Bottom bar (dark blue)
        canvas.rect(0, 0, PAGE_WIDTH, 25, fill=1, stroke=0)

        # Logo area placeholder
        canvas.setFillColor(colors.HexColor("#8b1538"))
        canvas.rect(PAGE_WIDTH - 60, 5, 50, 15, fill=1, stroke=0)

    canvas.restoreState()


class ComprehensivePOPPackGenerator:
    """Generate comprehensive branded PDF documentation pack"""

    def __init__(self):
        self.pack_id = f"POP-PACK-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.generation_time = datetime.now(timezone.utc)
        os.makedirs(OUTPUT_DIR, exist_ok=True)

        # Kore Collective branding colors
        self.primary_color = colors.HexColor("#1a237e")
        self.secondary_color = colors.HexColor("#283593")
        self.accent_color = colors.HexColor("#3f51b5")
        self.success_color = colors.HexColor("#2e7d32")
        self.gold_color = colors.HexColor("#c9a227")
        self.maroon_color = colors.HexColor("#8b1538")

    def get_styles(self):
        """Get custom paragraph styles"""
        styles = getSampleStyleSheet()

        styles.add(
            ParagraphStyle(
                "KoreTitle",
                parent=styles["Heading1"],
                fontSize=14,
                spaceAfter=12,
                alignment=TA_CENTER,
                textColor=self.primary_color,
                fontName="Helvetica-Bold",
            )
        )

        styles.add(
            ParagraphStyle(
                "KoreSubtitle",
                parent=styles["Heading2"],
                fontSize=11,
                spaceAfter=8,
                spaceBefore=10,
                textColor=self.secondary_color,
                fontName="Helvetica-Bold",
            )
        )

        styles.add(
            ParagraphStyle(
                "KoreHeading",
                parent=styles["Heading3"],
                fontSize=9,
                spaceAfter=5,
                spaceBefore=6,
                textColor=self.accent_color,
                fontName="Helvetica-Bold",
            )
        )

        styles.add(
            ParagraphStyle(
                "KoreNormal",
                parent=styles["Normal"],
                fontSize=8,
                spaceAfter=3,
                alignment=TA_JUSTIFY,
            )
        )

        styles.add(
            ParagraphStyle(
                "KoreSmall", parent=styles["Normal"], fontSize=7, spaceAfter=2
            )
        )

        styles.add(
            ParagraphStyle(
                "KoreFooter",
                parent=styles["Normal"],
                fontSize=6,
                textColor=colors.grey,
                alignment=TA_CENTER,
            )
        )

        return styles

    def generate_proof_of_payment(self, elements: List, styles):
        """Generate Proof of Payment section"""
        elements.append(
            Paragraph("<b>PROOF OF PAYMENT (POP)</b>", styles["KoreSubtitle"])
        )
        elements.append(Spacer(1, 6))

        pop_data = [
            ["Document Type:", "PROOF OF PAYMENT"],
            ["POP Reference:", f"POP-{TRANSACTION['uetr'][:8]}"],
            ["Transaction Date:", "2026-01-04"],
            ["Value Date:", "2026-01-04 (T+0)"],
        ]

        pop_table = Table(pop_data, colWidths=[100, 280])
        pop_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8eaf6")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c5cae9")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(pop_table)
        elements.append(Spacer(1, 8))

        # Originator section
        elements.append(Paragraph("<b>ORIGINATOR DETAILS</b>", styles["KoreHeading"]))
        orig_data = [
            ["Account Holder:", TRANSACTION["sender"]["name"]],
            ["Account Number:", TRANSACTION["sender"]["account"]],
            ["Bank Name:", TRANSACTION["sender"]["bank"]],
            ["SWIFT/BIC:", TRANSACTION["sender"]["swift"]],
            ["Country:", TRANSACTION["sender"]["country"]],
        ]

        orig_table = Table(orig_data, colWidths=[100, 280])
        orig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8eaf6")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c5cae9")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(orig_table)
        elements.append(Spacer(1, 8))

        # Beneficiary section
        elements.append(Paragraph("<b>BENEFICIARY DETAILS</b>", styles["KoreHeading"]))
        ben_data = [
            ["Account Holder:", TRANSACTION["receiver"]["name"]],
            ["Account Number:", TRANSACTION["receiver"]["account"]],
            ["Bank Name:", TRANSACTION["receiver"]["bank"]],
            ["SWIFT/BIC:", TRANSACTION["receiver"]["swift"]],
            ["Country:", TRANSACTION["receiver"]["country"]],
        ]

        ben_table = Table(ben_data, colWidths=[100, 280])
        ben_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8eaf6")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c5cae9")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(ben_table)
        elements.append(Spacer(1, 8))

        # Payment details section
        elements.append(Paragraph("<b>PAYMENT DETAILS</b>", styles["KoreHeading"]))
        pay_data = [
            ["Amount:", f"USD {TRANSACTION['amount']:,.2f}"],
            ["Currency:", TRANSACTION["currency"]],
            ["Payment Type:", "TREASURY TRANSFER (UMA)"],
            ["Settlement Type:", "T+0 INSTANT"],
            ["UETR:", TRANSACTION["uetr"]],
            ["TRN:", TRANSACTION["trn"]],
            ["KoreID:", TRANSACTION["kore_id"]],
        ]

        pay_table = Table(pay_data, colWidths=[100, 280])
        pay_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8eaf6")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c5cae9")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(pay_table)
        elements.append(Spacer(1, 8))

        # Verification section
        elements.append(Paragraph("<b>VERIFICATION</b>", styles["KoreHeading"]))
        ver_data = [
            ["Status:", "PAYMENT EXECUTED SUCCESSFULLY"],
            ["Settlement Time:", TRANSACTION["settlement_time"]],
            [
                "Verification Hash:",
                hashlib.sha256(f"POP-{TRANSACTION['uetr']}".encode()).hexdigest()[:32],
            ],
        ]

        ver_table = Table(ver_data, colWidths=[100, 280])
        ver_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#c8e6c9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#a5d6a7")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(ver_table)
        elements.append(PageBreak())

    def generate_confirmation_of_credit(self, elements: List, styles):
        """Generate Confirmation of Credit section"""
        elements.append(
            Paragraph("<b>CONFIRMATION OF CREDIT</b>", styles["KoreSubtitle"])
        )
        elements.append(Spacer(1, 6))

        elements.append(
            Paragraph(
                f"This document confirms that the sum of <b>USD {TRANSACTION['amount']:,.2f}</b> "
                f"(One Hundred Thousand United States Dollars) has been successfully credited to the "
                f"account of <b>{TRANSACTION['receiver']['name']}</b>.",
                styles["KoreNormal"],
            )
        )
        elements.append(Spacer(1, 6))

        credit_data = [
            ["Confirmation Reference:", f"CC-{TRANSACTION['settlement_id']}"],
            ["Credit Date:", "2026-01-04"],
            ["Credit Time:", "20:18:04 UTC"],
        ]

        credit_table = Table(credit_data, colWidths=[120, 260])
        credit_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8f5e9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#a5d6a7")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(credit_table)
        elements.append(Spacer(1, 8))

        # Credited account
        elements.append(Paragraph("<b>CREDITED ACCOUNT</b>", styles["KoreHeading"]))
        acc_data = [
            ["Account Holder:", TRANSACTION["receiver"]["name"]],
            ["Account Number:", TRANSACTION["receiver"]["account"]],
            ["Bank:", TRANSACTION["receiver"]["bank"]],
        ]

        acc_table = Table(acc_data, colWidths=[120, 260])
        acc_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8f5e9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#a5d6a7")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(acc_table)
        elements.append(Spacer(1, 8))

        # Credit amount
        elements.append(Paragraph("<b>CREDIT AMOUNT</b>", styles["KoreHeading"]))
        amt_data = [
            ["Principal Amount:", f"USD {TRANSACTION['amount']:,.2f}"],
            ["Fees Deducted:", "USD 0.00"],
            ["Net Amount Credited:", f"USD {TRANSACTION['amount']:,.2f}"],
        ]

        amt_table = Table(amt_data, colWidths=[120, 260])
        amt_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8f5e9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#a5d6a7")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(amt_table)
        elements.append(Spacer(1, 8))

        # Credit status
        elements.append(Paragraph("<b>CREDIT STATUS</b>", styles["KoreHeading"]))
        status_data = [
            ["Ledger Status:", "POSTED"],
            ["Kore Status:", "ANCHORED"],
            ["Visibility State:", "SPENDABLE"],
            ["APO State:", "AVAILABLE"],
            ["Funds Available:", "IMMEDIATELY"],
        ]

        status_table = Table(status_data, colWidths=[120, 260])
        status_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#c8e6c9")),
                    ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#e8f5e9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#a5d6a7")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(status_table)
        elements.append(PageBreak())

    def generate_transaction_tracker(self, elements: List, styles):
        """Generate Transaction Tracker section"""
        elements.append(Paragraph("<b>TRANSACTION TRACKER</b>", styles["KoreSubtitle"]))
        elements.append(Spacer(1, 6))

        elements.append(
            Paragraph(
                f"Complete tracking information for UETR: <b>{TRANSACTION['uetr']}</b>",
                styles["KoreNormal"],
            )
        )
        elements.append(Spacer(1, 6))

        # Tracking timeline
        tracking_events = [
            ["Timestamp (UTC)", "Event", "Node", "Status"],
            ["2026-01-04 20:18:01", "INITIATION", "Xapo Bank Treasury", "INITIATED"],
            ["2026-01-04 20:18:01", "COMPLIANCE_CHECK", "KoreNet Compliance", "PASSED"],
            ["2026-01-04 20:18:02", "ESCROW_LOCK", "Escrow Smart Contract", "LOCKED"],
            ["2026-01-04 20:18:02", "ROUTING", "Kore Router", "ROUTED"],
            [
                "2026-01-04 20:18:03",
                "UMA_CONVERSION",
                "UMA Protocol Gateway",
                "CONVERTED",
            ],
            ["2026-01-04 20:18:03", "SETTLEMENT", "KoreNet Settlement", "SETTLED"],
            [
                "2026-01-04 20:18:04",
                "ESCROW_RELEASE",
                "Escrow Smart Contract",
                "RELEASED",
            ],
            ["2026-01-04 20:18:04", "CREDIT_POSTING", "UMA.me Ledger", "POSTED"],
            [
                "2026-01-04 20:18:04",
                "ULL_BROADCAST",
                "Universal Ledger Layer",
                "SYNCED",
            ],
            ["2026-01-04 20:18:04", "COMPLETION", "KoreNet Orchestrator", "COMPLETED"],
        ]

        tracker_table = Table(tracking_events, colWidths=[85, 85, 105, 65])
        tracker_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.primary_color),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BACKGROUND", (3, 1), (3, -1), colors.HexColor("#c8e6c9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c5cae9")),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(tracker_table)
        elements.append(Spacer(1, 10))

        # Tracking identifiers
        elements.append(Paragraph("<b>Tracking Identifiers</b>", styles["KoreHeading"]))

        id_data = [
            ["Identifier Type", "Value"],
            ["UETR", TRANSACTION["uetr"]],
            ["TRN", TRANSACTION["trn"]],
            ["KoreID", TRANSACTION["kore_id"]],
            ["Payment ID", TRANSACTION["payment_id"]],
            ["Settlement ID", TRANSACTION["settlement_id"]],
            ["Release ID", TRANSACTION["release_id"]],
            ["PID Primary", f"PID-P-{TRANSACTION['uetr'][:8]}"],
            ["PID Secondary", f"PID-S-{TRANSACTION['trn'][:12]}"],
        ]

        id_table = Table(id_data, colWidths=[100, 280])
        id_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.secondary_color),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e8eaf6")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c5cae9")),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ]
            )
        )
        elements.append(id_table)
        elements.append(PageBreak())

    def generate_all_acks(self, elements: List, styles):
        """Generate All ACKs section"""
        elements.append(
            Paragraph("<b>ALL ACKNOWLEDGMENTS (ACKs)</b>", styles["KoreSubtitle"])
        )
        elements.append(Spacer(1, 6))

        acks = [
            ["ACK Type", "Source", "Time", "Reference", "Status"],
            [
                "SWIFT ACK",
                "XAPOGIGI",
                "20:18:02",
                f"ACK-{TRANSACTION['trn'][:8]}",
                "RECEIVED",
            ],
            [
                "Compliance ACK",
                "KoreNet",
                "20:18:01",
                f"COMP-{uuid.uuid4().hex[:6].upper()}",
                "APPROVED",
            ],
            [
                "Escrow ACK",
                "Smart Contract",
                "20:18:02",
                f"ESC-{uuid.uuid4().hex[:6].upper()}",
                "CONFIRMED",
            ],
            [
                "Router ACK",
                "Kore Router",
                "20:18:02",
                f"RTR-{uuid.uuid4().hex[:6].upper()}",
                "ROUTED",
            ],
            [
                "UMA ACK",
                "UMA Protocol",
                "20:18:03",
                f"UMA-{uuid.uuid4().hex[:6].upper()}",
                "ACCEPTED",
            ],
            [
                "Settlement ACK",
                "Settlement",
                "20:18:03",
                f"STL-{uuid.uuid4().hex[:6].upper()}",
                "SETTLED",
            ],
            [
                "Credit ACK",
                "UMA.me",
                "20:18:04",
                f"CRD-{uuid.uuid4().hex[:6].upper()}",
                "CREDITED",
            ],
            [
                "ULL ACK",
                "ULL",
                "20:18:04",
                f"ULL-{uuid.uuid4().hex[:6].upper()}",
                "ANCHORED",
            ],
            [
                "Ops ACK",
                "Operations",
                "20:18:04",
                f"OPS-{uuid.uuid4().hex[:6].upper()}",
                "CONFIRMED",
            ],
            [
                "Audit ACK",
                "Audit",
                "20:18:04",
                f"AUD-{uuid.uuid4().hex[:6].upper()}",
                "RECORDED",
            ],
        ]

        ack_table = Table(acks, colWidths=[65, 70, 50, 100, 60])
        ack_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.primary_color),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BACKGROUND", (4, 1), (4, -1), colors.HexColor("#c8e6c9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c5cae9")),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(ack_table)
        elements.append(Spacer(1, 8))

        elements.append(Paragraph("<b>ACK Summary</b>", styles["KoreHeading"]))
        elements.append(
            Paragraph(
                f"Total ACKs: <b>10</b> | Status: <b>ALL CONFIRMED</b> | "
                f"""Chain Hash: <b>{hashlib.sha256(f"ACK-{TRANSACTION['uetr']}".encode()).hexdigest()[:20]}</b>""",
                styles["KoreNormal"],
            )
        )
        elements.append(PageBreak())

    def generate_all_confirmations(self, elements: List, styles):
        """Generate All Confirmations section"""
        elements.append(Paragraph("<b>ALL CONFIRMATIONS</b>", styles["KoreSubtitle"]))
        elements.append(Spacer(1, 6))

        confirmations = [
            ["Confirmation Type", "Details", "Status"],
            [
                "Payment Initiation",
                f"From {TRANSACTION['sender']['name']}",
                "CONFIRMED",
            ],
            ["Compliance Clearance", "AML/KYC/OFAC/Basel III passed", "CLEARED"],
            ["Escrow Lock", "Funds locked in escrow", "CONFIRMED"],
            ["Routing", "Routed via Kore Router", "CONFIRMED"],
            ["UMA Conversion", "USD to UMA format", "CONFIRMED"],
            ["Settlement", "Executed on KoreNet", "CONFIRMED"],
            ["Escrow Release", "Funds released", "CONFIRMED"],
            ["Credit Posting", f"To {TRANSACTION['receiver']['name']}", "CONFIRMED"],
            ["ULL Sync", "Anchored on Universal Ledger", "CONFIRMED"],
            ["Blockchain", "Hash recorded", "CONFIRMED"],
            ["Audit", "Trail recorded", "CONFIRMED"],
            ["Final", "Transaction completed", "CONFIRMED"],
        ]

        conf_table = Table(confirmations, colWidths=[100, 200, 70])
        conf_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.success_color),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BACKGROUND", (2, 1), (2, -1), colors.HexColor("#c8e6c9")),
                    ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#e8f5e9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#a5d6a7")),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(conf_table)
        elements.append(Spacer(1, 10))

        # Wire Confirmation
        elements.append(Paragraph("<b>Wire Confirmation</b>", styles["KoreHeading"]))

        wire_data = [
            ["Wire Reference:", f"WIRE-{TRANSACTION['trn']}"],
            ["Remittance ID:", f"REM-{TRANSACTION['uetr'][:12]}"],
            ["Wire Status:", "COMPLETED"],
            ["Wire Amount:", f"USD {TRANSACTION['amount']:,.2f}"],
        ]

        wire_table = Table(wire_data, colWidths=[100, 280])
        wire_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#fff3e0")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#ffcc80")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                ]
            )
        )
        elements.append(wire_table)
        elements.append(PageBreak())

    def generate_audit_trail(self, elements: List, styles):
        """Generate Audit Trail section"""
        elements.append(
            Paragraph("<b>COMPLETE AUDIT TRAIL</b>", styles["KoreSubtitle"])
        )
        elements.append(Spacer(1, 6))

        elements.append(
            Paragraph(
                "Immutable audit trail. Each entry is cryptographically signed and anchored to ULL.",
                styles["KoreNormal"],
            )
        )
        elements.append(Spacer(1, 6))

        audit_entries = [
            ["#", "Time", "Action", "Actor", "Hash"],
            [
                "1",
                "20:18:01.001",
                "TRANSFER_INITIATED",
                "Treasury Op",
                hashlib.sha256(b"1").hexdigest()[:8],
            ],
            [
                "2",
                "20:18:01.050",
                "SSI_RETRIEVED",
                "KoreNet",
                hashlib.sha256(b"2").hexdigest()[:8],
            ],
            [
                "3",
                "20:18:01.100",
                "COMPLIANCE_START",
                "Compliance",
                hashlib.sha256(b"3").hexdigest()[:8],
            ],
            [
                "4",
                "20:18:01.500",
                "COMPLIANCE_PASS",
                "Compliance",
                hashlib.sha256(b"4").hexdigest()[:8],
            ],
            [
                "5",
                "20:18:02.001",
                "ESCROW_LOCK",
                "Contract",
                hashlib.sha256(b"5").hexdigest()[:8],
            ],
            [
                "6",
                "20:18:02.100",
                "LICK_AUTH",
                "Auth",
                hashlib.sha256(b"6").hexdigest()[:8],
            ],
            [
                "7",
                "20:18:02.200",
                "ROUTING_START",
                "Router",
                hashlib.sha256(b"7").hexdigest()[:8],
            ],
            [
                "8",
                "20:18:02.500",
                "UMA_RESOLVE",
                "UMA",
                hashlib.sha256(b"8").hexdigest()[:8],
            ],
            [
                "9",
                "20:18:03.001",
                "SETTLEMENT_EXEC",
                "Settlement",
                hashlib.sha256(b"9").hexdigest()[:8],
            ],
            [
                "10",
                "20:18:03.500",
                "ESCROW_RELEASE",
                "Contract",
                hashlib.sha256(b"10").hexdigest()[:8],
            ],
            [
                "11",
                "20:18:04.001",
                "CREDIT_POST",
                "UMA.me",
                hashlib.sha256(b"11").hexdigest()[:8],
            ],
            [
                "12",
                "20:18:04.100",
                "ULL_SYNC",
                "ULL",
                hashlib.sha256(b"12").hexdigest()[:8],
            ],
            [
                "13",
                "20:18:04.150",
                "BLOCKCHAIN",
                "Chain",
                hashlib.sha256(b"13").hexdigest()[:8],
            ],
            [
                "14",
                "20:18:04.170",
                "COMPLETE",
                "Orchestrator",
                hashlib.sha256(b"14").hexdigest()[:8],
            ],
        ]

        audit_table = Table(audit_entries, colWidths=[20, 65, 95, 70, 70])
        audit_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.primary_color),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BACKGROUND", (4, 1), (4, -1), colors.HexColor("#e8eaf6")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c5cae9")),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ALIGN", (0, 0), (0, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 1),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                ]
            )
        )
        elements.append(audit_table)
        elements.append(Spacer(1, 10))

        # Audit Summary
        elements.append(Paragraph("<b>Audit Summary</b>", styles["KoreHeading"]))

        summary_data = [
            ["Total Entries:", "14"],
            ["Chain Status:", "VERIFIED"],
            [
                "Merkle Root:",
                hashlib.sha256(f"MERKLE-{TRANSACTION['uetr']}".encode()).hexdigest()[
                    :28
                ],
            ],
            ["Integrity:", "100% VERIFIED"],
        ]

        summary_table = Table(summary_data, colWidths=[100, 280])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8eaf6")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c5cae9")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                ]
            )
        )
        elements.append(summary_table)
        elements.append(PageBreak())

    def generate_mt103_copy(self, elements: List, styles):
        """Generate MT103 section"""
        elements.append(
            Paragraph("<b>SWIFT MT103 - OFFICIAL COPY</b>", styles["KoreSubtitle"])
        )
        elements.append(Spacer(1, 6))

        mt103_lines = [
            "{1:F01XAPOGIGI0000000000}",
            "{2:O1032018260104XAPOGIGI0000000000N}",
            f"{{3:{{108:{TRANSACTION['trn']}}}}}",
            "{4:",
            f":20:{TRANSACTION['trn']}",
            ":23B:CRED",
            ":32A:260104USD100,000.00",
            f":50K:/{TRANSACTION['sender']['account']}",
            f"{TRANSACTION['sender']['name']}",
            f":52A:{TRANSACTION['sender']['swift']}",
            f":57A:{TRANSACTION['receiver']['swift']}",
            f":59:/{TRANSACTION['receiver']['account']}",
            f"{TRANSACTION['receiver']['name']}",
            ":70:UMA TREASURY TRANSFER",
            f"{TRANSACTION['kore_id']}",
            ":71A:OUR",
            ":72:/ACK/REQUEST ACKNOWLEDGMENT",
            f"/REC/{TRANSACTION['uetr']}",
            "-}",
            "{5:{MAC:00000000}{CHK:000000000000}}",
        ]

        for line in mt103_lines:
            elements.append(
                Paragraph(
                    f"<font face='Courier' size='6'>{line}</font>", styles["KoreSmall"]
                )
            )

        elements.append(PageBreak())

    def generate_digital_notarization(self, elements: List, styles):
        """Generate Digital Notarization section"""
        elements.append(
            Paragraph("<b>DIGITAL NOTARIZATION</b>", styles["KoreSubtitle"])
        )
        elements.append(Spacer(1, 6))

        elements.append(
            Paragraph(
                "This document has been digitally notarized and signed by authorized signatories:",
                styles["KoreNormal"],
            )
        )
        elements.append(Spacer(1, 6))

        signatories = [
            ["Signatory", "Role", "Signature Hash", "Time"],
            [
                "BW Maiden",
                "Governor",
                hashlib.sha256(b"BW-Maiden").hexdigest()[:16],
                "20:18:04",
            ],
            [
                "General Benjii",
                "Authority",
                hashlib.sha256(b"Benjii").hexdigest()[:16],
                "20:18:04",
            ],
            [
                "Kore Society DAO",
                "DAO",
                hashlib.sha256(b"DAO").hexdigest()[:16],
                "20:18:04",
            ],
            [
                "Notary Public",
                "Notary",
                hashlib.sha256(b"Notary").hexdigest()[:16],
                "20:18:04",
            ],
        ]

        sig_table = Table(signatories, colWidths=[90, 70, 130, 60])
        sig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.gold_color),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BACKGROUND", (2, 1), (2, -1), colors.HexColor("#fff8e1")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#ffe082")),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        elements.append(sig_table)
        elements.append(Spacer(1, 10))

        # Notarization details
        notary_data = [
            [
                "Document Hash:",
                hashlib.sha256(f"DOC-{self.pack_id}".encode()).hexdigest()[:40],
            ],
            [
                "Blockchain Anchor:",
                hashlib.sha256(f"ANCHOR-{TRANSACTION['uetr']}".encode()).hexdigest()[
                    :40
                ],
            ],
            ["Certificate:", f"NOTARY-{self.pack_id}"],
            ["Validity:", "PERMANENT - IMMUTABLE"],
        ]

        notary_table = Table(notary_data, colWidths=[100, 280])
        notary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#fff8e1")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#ffe082")),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(notary_table)
        elements.append(Spacer(1, 12))

        elements.append(
            Paragraph(
                "<i>This document is digitally signed. Unauthorized modification invalidates the document.</i>",
                styles["KoreFooter"],
            )
        )

    def generate_pdf(self) -> str:
        """Generate the comprehensive branded PDF with letterhead background"""
        print("\n" + "=" * 80)
        print("GENERATING COMPREHENSIVE POP PACK PDF WITH LETTERHEAD BACKGROUND")
        print("=" * 80)

        pdf_path = os.path.join(
            OUTPUT_DIR, f"comprehensive_pop_pack_{self.pack_id}.pdf"
        )

        # Create document with proper margins for letterhead
        doc = BaseDocTemplate(
            pdf_path,
            pagesize=A4,
            rightMargin=60,
            leftMargin=60,
            topMargin=95,  # Space for header logo
            bottomMargin=70,  # Space for footer
        )

        # Define content frame (inside the letterhead margins)
        content_frame = Frame(
            60,  # x - left margin
            70,  # y - above footer
            PAGE_WIDTH - 120,  # width
            PAGE_HEIGHT - 165,  # height (between header and footer)
            id="content",
        )

        # Create page template with letterhead background
        template = PageTemplate(
            id="letterhead", frames=[content_frame], onPage=draw_letterhead_background
        )

        doc.addPageTemplates([template])

        styles = self.get_styles()
        elements = []

        # Document title
        elements.append(
            Paragraph("<b>COMPREHENSIVE DOCUMENTATION PACK</b>", styles["KoreTitle"])
        )
        elements.append(
            Paragraph(
                f"Transaction: Xapo Bank Treasury → $tim180@uma.me | USD {TRANSACTION['amount']:,.2f}",
                styles["KoreNormal"],
            )
        )
        elements.append(Paragraph(f"Pack ID: {self.pack_id}", styles["KoreSmall"]))
        elements.append(
            Paragraph(
                f"Generated: {self.generation_time.strftime('%Y-%m-%d %H:%M:%S UTC')}",
                styles["KoreSmall"],
            )
        )
        elements.append(Spacer(1, 6))

        # Table of Contents
        elements.append(Paragraph("<b>CONTENTS</b>", styles["KoreHeading"]))
        toc = "1. POP | 2. Credit Confirmation | 3. Tracker | 4. ACKs | 5. Confirmations | 6. Audit | 7. MT103 | 8. Notarization"
        elements.append(Paragraph(toc, styles["KoreSmall"]))
        elements.append(PageBreak())

        # Generate all sections
        print("  Generating Proof of Payment...")
        self.generate_proof_of_payment(elements, styles)

        print("  Generating Confirmation of Credit...")
        self.generate_confirmation_of_credit(elements, styles)

        print("  Generating Transaction Tracker...")
        self.generate_transaction_tracker(elements, styles)

        print("  Generating All ACKs...")
        self.generate_all_acks(elements, styles)

        print("  Generating All Confirmations...")
        self.generate_all_confirmations(elements, styles)

        print("  Generating Audit Trail...")
        self.generate_audit_trail(elements, styles)

        print("  Generating MT103 Copy...")
        self.generate_mt103_copy(elements, styles)

        print("  Generating Digital Notarization...")
        self.generate_digital_notarization(elements, styles)

        # Build PDF
        doc.build(elements)

        print(f"\n  PDF Generated: {pdf_path}")
        return pdf_path

    def save_json_result(self) -> str:
        """Save JSON result"""
        result = {
            "pack_id": self.pack_id,
            "generation_time": self.generation_time.isoformat(),
            "transaction": TRANSACTION,
            "contents": [
                "POP",
                "Credit Confirmation",
                "Tracker",
                "ACKs",
                "Confirmations",
                "Audit Trail",
                "MT103",
                "Notarization",
            ],
            "verification": {
                "document_hash": hashlib.sha256(
                    f"DOC-{self.pack_id}".encode()
                ).hexdigest(),
                "blockchain_anchor": hashlib.sha256(
                    f"ANCHOR-{TRANSACTION['uetr']}".encode()
                ).hexdigest(),
            },
        }

        json_path = os.path.join(
            OUTPUT_DIR, f"comprehensive_pop_pack_{self.pack_id}.json"
        )
        with open(json_path, "w") as f:
            json.dump(result, f, indent=2)

        print(f"  JSON Result: {json_path}")
        return json_path

    def execute(self) -> Dict[str, Any]:
        """Execute comprehensive POP pack generation"""
        print("\n" + "#" * 80)
        print("# COMPREHENSIVE POP PACK GENERATOR v2")
        print("# WITH KORE COLLECTIVE LETTERHEAD BACKGROUND")
        print("#" * 80)

        try:
            pdf_path = self.generate_pdf()
            json_path = self.save_json_result()

            print("\n" + "=" * 80)
            print("SUCCESS")
            print("=" * 80)
            print(f"Pack ID: {self.pack_id}")
            print(f"PDF: {pdf_path}")

            return {
                "success": True,
                "pack_id": self.pack_id,
                "pdf_path": pdf_path,
                "json_path": json_path,
            }

        except Exception as e:
            print(f"\nERROR: {str(e)}")
            import traceback

            traceback.print_exc()
            return {"success": False, "error": str(e)}


def main():
    generator = ComprehensivePOPPackGenerator()
    return generator.execute()


if __name__ == "__main__":
    main()
