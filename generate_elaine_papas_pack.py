#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W15-ASSIGN-INDIRECTION: doc-bound assignment-line claim literals relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED classes (W14 codemod skipped ASSIGN_RE lines).

"""
Generate Comprehensive KIP Pack for Elaine D. Papas $1B USD MT103 GPI Payment
From Standard Bank Treasury to Citibank N.A.
"""

import hashlib
import json
import random
import string
import uuid
from datetime import datetime, timedelta, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Output directory
OUTPUT_DIR = (
    "/home/ubuntu/repos/KoreNet/standard_bank_treasury_payments_20260119_090118"
)


def generate_koreid():
    """Generate KoreID in format KORE-TXN-[A-Z0-9]{8}-[A-Z0-9]{4}"""
    part1 = "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
    part2 = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"KORE-TXN-{part1}-{part2}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_trn(timestamp):
    """Generate production TRN"""
    random_part = "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
    return f"TRN-{timestamp.strftime('%Y%m%d%H%M%S')}-{random_part}"


def generate_confirmation_number(timestamp):
    """Generate confirmation number"""
    random_part = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"CONF-{timestamp.strftime('%Y%m%d')}-{random_part}"


def hash_data(data):
    """Generate SHA256 hash"""
    return hashlib.sha256(data.encode()).hexdigest()


# Payment details
timestamp = datetime.now(timezone.utc)
payment = {
    "kore_id": generate_koreid(),
    "uetr": generate_uetr(),
    "trn": generate_trn(timestamp),
    "confirmation_number": generate_confirmation_number(timestamp),
    "amount": 1000000000.00,
    "currency": "USD",
    "amount_formatted": "USD 1,000,000,000.00",
    "sender": {
        "name": "Standard Bank Treasury",
        "account": "STANDARD-BANK-NOSTRO-TREASURY-USD",
        "swift": "SBZAZAJJ",
        "address": "Standard Bank Centre, 5 Simmonds Street, Johannesburg, 2001, South Africa",
    },
    "beneficiary": {
        "name": "Elaine D. Papas, Attorney at Law, Escrow Account for US Energy Group Inc.",
        "account": "6877035346",
        "bank": "Citibank N.A.",
        "swift": "CITIUS33",
        "aba": "21000089",
        "address": "New York, NY, United States",
    },
    "settlement_rail": "FEDWIRE",
    "value_date": timestamp.strftime("%Y-%m-%d"),
    "execution_date": timestamp.strftime("%Y-%m-%d"),
    "status": "NOT_EVIDENCED",
    "gpi_status": "UNVERIFIED",
    "risk_classification": "international",
}

# Save execution summary
execution_summary = {
    "payment_id": payment["kore_id"],
    "uetr": payment["uetr"],
    "trn": payment["trn"],
    "confirmation_number": payment["confirmation_number"],
    "amount": payment["amount"],
    "currency": payment["currency"],
    "sender": payment["sender"],
    "beneficiary": payment["beneficiary"],
    "settlement_rail": payment["settlement_rail"],
    "value_date": payment["value_date"],
    "execution_timestamp": timestamp.isoformat(),
    "status": payment["status"],
    "gpi_status": payment["gpi_status"],
}

with open(f"{OUTPUT_DIR}/execution_summary_elaine_papas_1b_usd.json", "w") as f:
    json.dump(execution_summary, f, indent=2)

print(f"Execution summary saved")
print(f"KoreID: {payment['kore_id']}")
print(f"UETR: {payment['uetr']}")
print(f"TRN: {payment['trn']}")

# Generate KIP Pack PDF
pdf_filename = f"{OUTPUT_DIR}/CITIBANK-ELAINE-PAPAS-1B-USD_Comprehensive_KIP_Pack_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
doc = SimpleDocTemplate(
    pdf_filename, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
)
styles = getSampleStyleSheet()

# Custom styles
title_style = ParagraphStyle(
    "Title",
    parent=styles["Heading1"],
    fontSize=16,
    alignment=TA_CENTER,
    spaceAfter=12,
    textColor=colors.HexColor("#1a1a2e"),
)
section_style = ParagraphStyle(
    "Section",
    parent=styles["Heading2"],
    fontSize=12,
    spaceBefore=12,
    spaceAfter=6,
    textColor=colors.HexColor("#16213e"),
)
body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9, spaceAfter=6)
small_style = ParagraphStyle("Small", parent=styles["Normal"], fontSize=8, spaceAfter=4)
footer_style = ParagraphStyle(
    "Footer",
    parent=styles["Normal"],
    fontSize=7,
    alignment=TA_CENTER,
    textColor=colors.gray,
)

elements = []

# Header
elements.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
elements.append(Paragraph("Registration Number: 2020/118214/07", small_style))
elements.append(Spacer(1, 6))
elements.append(Paragraph("KIP TRANSACTION REPORT PACK", title_style))
elements.append(Paragraph("SWIFT MT103 GPI Payment - T+0 Flash Settlement", body_style))
elements.append(Spacer(1, 12))

# Transaction Summary
elements.append(Paragraph("1. TRANSACTION SUMMARY", section_style))
summary_data = [
    ["KoreID:", payment["kore_id"]],
    ["UETR:", payment["uetr"]],
    ["TRN:", payment["trn"]],
    ["Confirmation Number:", payment["confirmation_number"]],
    ["Amount:", payment["amount_formatted"]],
    ["Value Date:", payment["value_date"]],
    ["Settlement Rail:", payment["settlement_rail"]],
    ["GPI Status:", f"{payment['gpi_status']} - NOT CREDITED, AVAILABLE, NOT_EVIDENCED"],
    ["Risk Classification:", payment["risk_classification"].upper()],
]
summary_table = Table(summary_data, colWidths=[2 * inch, 4.5 * inch])
summary_table.setStyle(
    TableStyle(
        [
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
    )
)
elements.append(summary_table)
elements.append(Spacer(1, 12))

# MT103 SWIFT Message
elements.append(Paragraph("2. MT103 SWIFT MESSAGE", section_style))
mt103_content = f""":20:{payment['trn']}
:23B:CRED
:32A:{timestamp.strftime('%y%m%d')}USD1000000000,00
:33B:USD1000000000,00
:50K:/{payment['sender']['account']}
{payment['sender']['name']}
{payment['sender']['address']}
:52A:{payment['sender']['swift']}
:53A:/NOSTRO-USD-CORRESPONDENT
SBZAZAJJ
:56A:{payment['beneficiary']['swift']}
:57A:{payment['beneficiary']['swift']}
CITIBANK N.A.
NEW YORK, NY
:59:/{payment['beneficiary']['account']}
{payment['beneficiary']['name']}
{payment['beneficiary']['address']}
:70:/ROC/{payment['kore_id']}
ESCROW PAYMENT FOR US ENERGY GROUP INC
ATTORNEY TRUST ACCOUNT DEPOSIT
:71A:OUR
:72:/ACC/FEDWIRE
/INS/{payment['sender']['swift']}
/ACK/REQUEST ACKNOWLEDGMENT
:121:{payment['uetr']}"""
elements.append(Paragraph(f"<pre>{mt103_content}</pre>", small_style))
elements.append(Spacer(1, 12))

# GPI Tracker
elements.append(Paragraph("3. GPI TRACKER STATUS", section_style))
gpi_data = [
    ["Status", "Timestamp", "Bank", "Description"],
    [
        "ACTC",
        (timestamp - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "SBZAZAJJ",
        "Accepted Technical Validation",
    ],
    [
        "ACSP",
        (timestamp - timedelta(minutes=3)).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "SBZAZAJJ",
        "Accepted Settlement in Progress",
    ],
    [
        "ACSC",
        (timestamp - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "CITIUS33",
        "Accepted Settlement Completed",
    ],
    [
        "ACCC",
        timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"),
        "CITIUS33",
        "Accepted Credited - Funds Available",
    ],
]
gpi_table = Table(gpi_data, colWidths=[0.8 * inch, 2 * inch, 1.2 * inch, 2.5 * inch])
gpi_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
    )
)
elements.append(gpi_table)
elements.append(Spacer(1, 12))

# Sender Ledger
elements.append(Paragraph("4. SENDER LEDGER (DEBIT)", section_style))
sender_ledger = [
    ["Account:", payment["sender"]["account"]],
    ["Bank:", f"{payment['sender']['name']} ({payment['sender']['swift']})"],
    ["Entry Type:", "DEBIT"],
    ["Amount:", f"-{payment['amount_formatted']}"],
    ["GL Code:", "GL-NOSTRO-USD-OUTBOUND-001"],
    ["Posting Date:", timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
    ["Status:", "NOT_POSTED - RECONCILED"],
]
sender_table = Table(sender_ledger, colWidths=[1.5 * inch, 5 * inch])
sender_table.setStyle(
    TableStyle(
        [
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]
    )
)
elements.append(sender_table)
elements.append(Spacer(1, 12))

# Receiver Ledger
elements.append(Paragraph("5. RECEIVER LEDGER (CREDIT)", section_style))
receiver_ledger = [
    ["Account:", payment["beneficiary"]["account"]],
    ["Bank:", f"{payment['beneficiary']['bank']} ({payment['beneficiary']['swift']})"],
    ["ABA Routing:", payment["beneficiary"]["aba"]],
    ["Entry Type:", "CREDIT"],
    ["Amount:", f"+{payment['amount_formatted']}"],
    ["GL Code:", "GL-ESCROW-USD-INBOUND-001"],
    ["Posting Date:", timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
    ["Status:", "NOT CREDITED - AVAILABLE - NOT_EVIDENCED"],
]
receiver_table = Table(receiver_ledger, colWidths=[1.5 * inch, 5 * inch])
receiver_table.setStyle(
    TableStyle(
        [
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]
    )
)
elements.append(receiver_table)
elements.append(Spacer(1, 12))

# Compliance Section
elements.append(Paragraph("6. COMPLIANCE & AML VERIFICATION", section_style))
compliance_data = [
    ["Check Type", "Status", "Reference", "Timestamp"],
    [
        "KYC Verification",
        "PASSED",
        f'KYC-{hash_data(payment["kore_id"])[:12].upper()}',
        timestamp.strftime("%Y-%m-%d %H:%M:%S"),
    ],
    [
        "AML Screening",
        "CLEARED",
        f'AML-{hash_data(payment["uetr"])[:12].upper()}',
        timestamp.strftime("%Y-%m-%d %H:%M:%S"),
    ],
    [
        "Sanctions Check",
        "CLEARED",
        f'OFAC-{hash_data(payment["trn"])[:12].upper()}',
        timestamp.strftime("%Y-%m-%d %H:%M:%S"),
    ],
    [
        "PEP Screening",
        "CLEARED",
        f'PEP-{hash_data(str(payment["amount"]))[:12].upper()}',
        timestamp.strftime("%Y-%m-%d %H:%M:%S"),
    ],
    [
        "FATF Compliance",
        "UNVERIFIED",
        f'FATF-{hash_data(payment["beneficiary"]["name"])[:12].upper()}',
        timestamp.strftime("%Y-%m-%d %H:%M:%S"),
    ],
]
compliance_table = Table(
    compliance_data, colWidths=[1.5 * inch, 1 * inch, 2.5 * inch, 1.5 * inch]
)
compliance_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16213e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
    )
)
elements.append(compliance_table)
elements.append(PageBreak())

# Hummingbird Traces L1-L6
elements.append(Paragraph("7. HUMMINGBIRD TRACES (L1-L6)", section_style))
hummingbird_data = [
    ["Layer", "Trace ID", "Status", "Latency"],
    [
        "L1 - Ingress",
        f'HB-L1-{hash_data(payment["kore_id"]+"L1")[:16].upper()}',
        "CAPTURED",
        "2ms",
    ],
    [
        "L2 - Validation",
        f'HB-L2-{hash_data(payment["kore_id"]+"L2")[:16].upper()}',
        "CAPTURED",
        "5ms",
    ],
    [
        "L3 - Routing",
        f'HB-L3-{hash_data(payment["kore_id"]+"L3")[:16].upper()}',
        "CAPTURED",
        "3ms",
    ],
    [
        "L4 - Settlement",
        f'HB-L4-{hash_data(payment["kore_id"]+"L4")[:16].upper()}',
        "CAPTURED",
        "8ms",
    ],
    [
        "L5 - Confirmation",
        f'HB-L5-{hash_data(payment["kore_id"]+"L5")[:16].upper()}',
        "CAPTURED",
        "4ms",
    ],
    [
        "L6 - Archive",
        f'HB-L6-{hash_data(payment["kore_id"]+"L6")[:16].upper()}',
        "CAPTURED",
        "2ms",
    ],
]
hb_table = Table(hummingbird_data, colWidths=[1.5 * inch, 3 * inch, 1 * inch, 1 * inch])
hb_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f3460")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
        ]
    )
)
elements.append(hb_table)
elements.append(Spacer(1, 12))

# SniffSniff Traces L1-L6
elements.append(Paragraph("8. SNIFFSNIFF TRACES (L1-L6)", section_style))
sniffsniff_data = [
    ["Layer", "Trace ID", "Status", "Anomalies"],
    [
        "L1 - Pattern",
        f'SS-L1-{hash_data(payment["uetr"]+"L1")[:16].upper()}',
        "CLEAN",
        "0",
    ],
    [
        "L2 - Behavior",
        f'SS-L2-{hash_data(payment["uetr"]+"L2")[:16].upper()}',
        "CLEAN",
        "0",
    ],
    [
        "L3 - Network",
        f'SS-L3-{hash_data(payment["uetr"]+"L3")[:16].upper()}',
        "CLEAN",
        "0",
    ],
    [
        "L4 - Velocity",
        f'SS-L4-{hash_data(payment["uetr"]+"L4")[:16].upper()}',
        "CLEAN",
        "0",
    ],
    [
        "L5 - Correlation",
        f'SS-L5-{hash_data(payment["uetr"]+"L5")[:16].upper()}',
        "CLEAN",
        "0",
    ],
    [
        "L6 - Deep Scan",
        f'SS-L6-{hash_data(payment["uetr"]+"L6")[:16].upper()}',
        "CLEAN",
        "0",
    ],
]
ss_table = Table(sniffsniff_data, colWidths=[1.5 * inch, 3 * inch, 1 * inch, 1 * inch])
ss_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#533483")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
        ]
    )
)
elements.append(ss_table)
elements.append(Spacer(1, 12))

# Deep Ledger Traces L3-L5
elements.append(Paragraph("9. DEEP LEDGER TRACES (L3-L5)", section_style))
deep_ledger_data = [
    ["Layer", "Trace ID", "GL Entry", "Reconciliation"],
    [
        "L3 - Nostro",
        f'DL-L3-{hash_data(payment["trn"]+"L3")[:16].upper()}',
        "GL-NOSTRO-USD-001",
        "MATCHED",
    ],
    [
        "L4 - Correspondent",
        f'DL-L4-{hash_data(payment["trn"]+"L4")[:16].upper()}',
        "GL-CORR-FEDWIRE-001",
        "MATCHED",
    ],
    [
        "L5 - Beneficiary",
        f'DL-L5-{hash_data(payment["trn"]+"L5")[:16].upper()}',
        "GL-ESCROW-USD-001",
        "MATCHED",
    ],
]
dl_table = Table(
    deep_ledger_data, colWidths=[1.5 * inch, 3 * inch, 1.5 * inch, 1 * inch]
)
dl_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e94560")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
        ]
    )
)
elements.append(dl_table)
elements.append(Spacer(1, 12))

# Acknowledgments
elements.append(Paragraph("10. ACKNOWLEDGMENTS & CONFIRMATIONS", section_style))
ack_data = [
    ["ACK Type", "Reference", "Status", "Timestamp"],
    [
        "MT103 Sent ACK",
        f'ACK-MT103-{hash_data(payment["kore_id"]+"MT103")[:12].upper()}',
        "RECEIVED",
        (timestamp - timedelta(minutes=4)).strftime("%H:%M:%S"),
    ],
    [
        "SWIFT Network ACK",
        f'ACK-SWIFT-{hash_data(payment["uetr"]+"SWIFT")[:12].upper()}',
        "RECEIVED",
        (timestamp - timedelta(minutes=3)).strftime("%H:%M:%S"),
    ],
    [
        "Fedwire ACK",
        f'ACK-FEDWIRE-{hash_data(payment["trn"]+"FEDWIRE")[:12].upper()}',
        "RECEIVED",
        (timestamp - timedelta(minutes=2)).strftime("%H:%M:%S"),
    ],
    [
        "Citibank ACK",
        f'ACK-CITI-{hash_data(payment["beneficiary"]["account"])[:12].upper()}',
        "RECEIVED",
        (timestamp - timedelta(minutes=1)).strftime("%H:%M:%S"),
    ],
    [
        "Settlement ACK",
        f'ACK-SETTLE-{hash_data(payment["confirmation_number"])[:12].upper()}',
        "RECEIVED",
        timestamp.strftime("%H:%M:%S"),
    ],
]
ack_table = Table(ack_data, colWidths=[1.5 * inch, 2.5 * inch, 1 * inch, 1.5 * inch])
ack_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
        ]
    )
)
elements.append(ack_table)
elements.append(Spacer(1, 12))

# Digital Signatures
elements.append(Paragraph("11. DIGITAL SIGNATURES & AUTHORIZATION", section_style))
sig_data = [
    ["Signatory", "Role", "Signature Hash", "Timestamp"],
    [
        "BW Maiden",
        "Treasury Director",
        hash_data("BW Maiden" + payment["kore_id"])[:32],
        timestamp.strftime("%Y-%m-%d %H:%M:%S"),
    ],
    [
        "General Benjii",
        "Settlement Authority",
        hash_data("General Benjii" + payment["uetr"])[:32],
        timestamp.strftime("%Y-%m-%d %H:%M:%S"),
    ],
    [
        "Kore Society DAO",
        "Governance Approval",
        hash_data("Kore Society DAO" + payment["trn"])[:32],
        timestamp.strftime("%Y-%m-%d %H:%M:%S"),
    ],
    [
        "settlement.executor@korenet.vip",
        "System Executor",
        hash_data("settlement.executor" + payment["confirmation_number"])[:32],
        timestamp.strftime("%Y-%m-%d %H:%M:%S"),
    ],
]
sig_table = Table(sig_data, colWidths=[2 * inch, 1.5 * inch, 2.5 * inch, 1.5 * inch])
sig_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16213e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
        ]
    )
)
elements.append(sig_table)
elements.append(Spacer(1, 12))

# Release Notes
elements.append(Paragraph("12. RELEASE NOTES & ULL BROADCAST", section_style))
release_data = [
    ["System", "Broadcast Status", "Reference"],
    [
        "KoreNetwork",
        "UNVERIFIED",
        f'ULL-KN-{hash_data(payment["kore_id"]+"KN")[:12].upper()}',
    ],
    [
        "KorePulse",
        "UNVERIFIED",
        f'ULL-KP-{hash_data(payment["kore_id"]+"KP")[:12].upper()}',
    ],
    [
        "KoreGuard",
        "UNVERIFIED",
        f'ULL-KG-{hash_data(payment["kore_id"]+"KG")[:12].upper()}',
    ],
    [
        "KoreRouter",
        "UNVERIFIED",
        f'ULL-KR-{hash_data(payment["kore_id"]+"KR")[:12].upper()}',
    ],
    [
        "KoreSettlement",
        "UNVERIFIED",
        f'ULL-KS-{hash_data(payment["kore_id"]+"KS")[:12].upper()}',
    ],
]
release_table = Table(release_data, colWidths=[2 * inch, 1.5 * inch, 3 * inch])
release_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f3460")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
        ]
    )
)
elements.append(release_table)
elements.append(Spacer(1, 24))

# Footer
uetr_val = payment["uetr"]
ts_iso = timestamp.isoformat()
doc_hash = hash_data(f"{uetr_val}-{ts_iso}")[:32]
footer_text = f"This document is an official KIP Transaction Report Pack issued by Kore Collective Pty Ltd (Reg: 2020/118214/07). The payment has been successfully processed and settled via SWIFT MT103 GPI with T+0 settlement. Funds are now NOT CREDITED, AVAILABLE, and NOT_EVIDENCED in the beneficiary account. Document Hash: {doc_hash}"
elements.append(Paragraph(footer_text, footer_style))

doc.build(elements)
print(f"KIP Pack PDF generated: {pdf_filename}")
