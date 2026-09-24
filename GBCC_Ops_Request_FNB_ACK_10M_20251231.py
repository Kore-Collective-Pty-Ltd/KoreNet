#!/usr/bin/env python3
"""
GBCC Operations Request to FNB Operations
==========================================

Request acknowledgment (ACK) for the R10,000,000 ZAR treasury transfer
from FNB Treasury to aWANPROP (63101403002).

Original Transfer Details (from execution_results_20251230_144125.json):
- KoreID: KORE-TXN-30122514/B3D69001
- UETR: 325E6EB0-3EB8-4B6D-BF84-F55361FE3BBA
- TRN: TRN202512301441259C4128
- Amount: ZAR 10,000,000.00
- Settlement: T+0 INTERNAL BOOK
"""

import json
import hashlib
import hmac
import uuid
import os
from datetime import datetime, timezone
from pathlib import Path

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        PageBreak,
        Preformatted,
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

# Configuration
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = Path(__file__).parent / f"GBCC_Ops_Request_FNB_ACK_{TIMESTAMP}"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# LICK Protocol
LICK_SECRET = os.getenv("KORE_LICK_HMAC_KEY")

# Original Transfer Details (VERIFIED from execution_results_20251230_144125.json)
ORIGINAL_TRANSFER = {
    "kore_id": "KORE-TXN-30122514/B3D69001",
    "uetr": "325E6EB0-3EB8-4B6D-BF84-F55361FE3BBA",
    "trn": "TRN202512301441259C4128",
    "transfer_reference": "FNB-BOOK-20251230-C00D78A1",
    "amount": 10000000.00,
    "currency": "ZAR",
    "value_date": "2025-12-30",
    "execution_time": "2025-12-30T14:41:25.207896+00:00",
    "settlement_time": "2025-12-30T14:41:26.116035+00:00",
    "settlement_id": "SET-26A9EB90",
    "escrow_id": "KESF-20251230-E10A699E",
    "release_id": "REL-20251230144125-C23BFC",
    "compliance_cert": "CC-20251230-DB9BDF36",
    "source": {
        "account_number": "62792142095",
        "account_name": "Kore Collective Pty Ltd - FNB Treasury",
        "bank_name": "First National Bank",
        "swift_code": "FIRNZAJJ",
        "branch_code": "250655",
    },
    "destination": {
        "account_number": "63101403002",
        "account_name": "aWANPROP",
        "bank_name": "First National Bank",
        "swift_code": "FIRNZAJJ",
        "branch_code": "250655",
    },
}


def generate_lick_signature(data: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    return hmac.new(LICK_SECRET.encode(), data.encode(), hashlib.sha256).hexdigest()


def generate_mt199_message() -> str:
    """Generate SWIFT MT199 free-format message for ACK request"""
    now = datetime.now(timezone.utc)
    msg_ref = f"GBCC-ACK-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

    mt199 = f"""{{{1}:F01FIRNZAJJAXXX0000000000}}{{{2}:I199FIRNZAJJXXXXN}}{{3:{{108:{ORIGINAL_TRANSFER['uetr']}}}}}{{{4}:
:20:{msg_ref}
:21:{ORIGINAL_TRANSFER['transfer_reference']}
:79:GBCC OPERATIONS REQUEST - ACKNOWLEDGMENT REQUEST

TO: FNB OPERATIONS DEPARTMENT
FROM: GLOBAL BANKING CONTROL CENTER (GBCC)
DATE: {now.strftime('%Y-%m-%d %H:%M:%S')} UTC

RE: REQUEST FOR POSTING ACKNOWLEDGMENT
TRANSFER REFERENCE: {ORIGINAL_TRANSFER['transfer_reference']}

DEAR FNB OPERATIONS TEAM,

WE HEREBY REQUEST FORMAL ACKNOWLEDGMENT OF THE
FOLLOWING TREASURY TRANSFER:

TRANSACTION DETAILS:
--------------------
KOREID: {ORIGINAL_TRANSFER['kore_id']}
UETR: {ORIGINAL_TRANSFER['uetr']}
TRN: {ORIGINAL_TRANSFER['trn']}
AMOUNT: ZAR {ORIGINAL_TRANSFER['amount']:,.2f}
VALUE DATE: {ORIGINAL_TRANSFER['value_date']}
SETTLEMENT TIME: {ORIGINAL_TRANSFER['settlement_time']}

ORDERING CUSTOMER:
------------------
ACCOUNT: {ORIGINAL_TRANSFER['source']['account_number']}
NAME: {ORIGINAL_TRANSFER['source']['account_name']}
BANK: {ORIGINAL_TRANSFER['source']['bank_name']}
SWIFT: {ORIGINAL_TRANSFER['source']['swift_code']}

BENEFICIARY:
------------
ACCOUNT: {ORIGINAL_TRANSFER['destination']['account_number']}
NAME: {ORIGINAL_TRANSFER['destination']['account_name']}
BANK: {ORIGINAL_TRANSFER['destination']['bank_name']}
SWIFT: {ORIGINAL_TRANSFER['destination']['swift_code']}

REQUESTED ACKNOWLEDGMENT:
-------------------------
1. DEBIT CONFIRMATION (MT900 EQUIVALENT)
2. CREDIT CONFIRMATION (MT910 EQUIVALENT)
3. POSTING STATUS CONFIRMATION
4. BANK INTERNAL REFERENCE NUMBER

PLEASE RESPOND WITH ACKNOWLEDGMENT WITHIN 24 HOURS.

CONTACT: GBCC@KORENET.CLOUD
REFERENCE: {msg_ref}

REGARDS,
GLOBAL BANKING CONTROL CENTER
KORE COLLECTIVE PTY LTD
-}}{{{5}:}}"""

    return mt199, msg_ref


def generate_ops_ticket() -> dict:
    """Generate internal operations ticket for FNB"""
    now = datetime.now(timezone.utc)
    ticket_id = (
        f"GBCC-TKT-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    )

    ticket = {
        "ticket_id": ticket_id,
        "ticket_type": "ACK_REQUEST",
        "priority": "HIGH",
        "status": "OPEN",
        "created_at": now.isoformat(),
        "created_by": "GBCC",
        "assigned_to": "FNB Operations Department",
        "subject": f"ACK Request: R10,000,000 ZAR Treasury Transfer - {ORIGINAL_TRANSFER['kore_id']}",
        "description": f"""
GLOBAL BANKING CONTROL CENTER (GBCC) OPERATIONS REQUEST
========================================================

REQUEST TYPE: Posting Acknowledgment Request
PRIORITY: HIGH
RESPONSE SLA: 24 Hours

ORIGINAL TRANSFER DETAILS
-------------------------
KoreID: {ORIGINAL_TRANSFER['kore_id']}
UETR: {ORIGINAL_TRANSFER['uetr']}
TRN: {ORIGINAL_TRANSFER['trn']}
Transfer Reference: {ORIGINAL_TRANSFER['transfer_reference']}
Amount: ZAR {ORIGINAL_TRANSFER['amount']:,.2f}
Value Date: {ORIGINAL_TRANSFER['value_date']}
Execution Time: {ORIGINAL_TRANSFER['execution_time']}
Settlement Time: {ORIGINAL_TRANSFER['settlement_time']}
Settlement ID: {ORIGINAL_TRANSFER['settlement_id']}

SOURCE ACCOUNT
--------------
Account Number: {ORIGINAL_TRANSFER['source']['account_number']}
Account Name: {ORIGINAL_TRANSFER['source']['account_name']}
Bank: {ORIGINAL_TRANSFER['source']['bank_name']}
SWIFT/BIC: {ORIGINAL_TRANSFER['source']['swift_code']}
Branch Code: {ORIGINAL_TRANSFER['source']['branch_code']}

BENEFICIARY ACCOUNT
-------------------
Account Number: {ORIGINAL_TRANSFER['destination']['account_number']}
Account Name: {ORIGINAL_TRANSFER['destination']['account_name']}
Bank: {ORIGINAL_TRANSFER['destination']['bank_name']}
SWIFT/BIC: {ORIGINAL_TRANSFER['destination']['swift_code']}
Branch Code: {ORIGINAL_TRANSFER['destination']['branch_code']}

COMPLIANCE INFORMATION
----------------------
Compliance Certificate: {ORIGINAL_TRANSFER['compliance_cert']}
Escrow ID: {ORIGINAL_TRANSFER['escrow_id']}
Release ID: {ORIGINAL_TRANSFER['release_id']}

REQUESTED ACKNOWLEDGMENT
------------------------
Please provide formal acknowledgment including:
1. Debit confirmation from source account (MT900 equivalent)
2. Credit confirmation to beneficiary account (MT910 equivalent)
3. Posting status confirmation with timestamps
4. FNB internal reference number for the transaction
5. Any additional bank-side identifiers

RESPONSE ROUTING
----------------
Please respond to: GBCC@korenet.cloud
CC: treasury@korecollective.co.za
Reference this ticket ID: {ticket_id}

AUTHORIZATION
-------------
This request is authorized by GBCC under emergency treasury disbursement
authorization (up to 5M USD equivalent without additional approval).
Transfer amount R10,000,000 ZAR is within authorized threshold.

Requesting Entity: Global Banking Control Center (GBCC)
Requesting Officer: Bryan Maiden, Governor
Organization: Kore Collective Pty Ltd (Reg: 2020/118214/07)
""",
        "transfer_reference": {
            "kore_id": ORIGINAL_TRANSFER["kore_id"],
            "uetr": ORIGINAL_TRANSFER["uetr"],
            "trn": ORIGINAL_TRANSFER["trn"],
            "amount": ORIGINAL_TRANSFER["amount"],
            "currency": "ZAR",
        },
        "requested_response": [
            "MT900 Debit Confirmation",
            "MT910 Credit Confirmation",
            "Posting Status",
            "Bank Internal Reference",
        ],
        "response_sla_hours": 24,
        "contact_email": "GBCC@korenet.cloud",
        "cc_email": "treasury@korecollective.co.za",
    }

    return ticket


def generate_pdf_ops_request(mt199_msg: str, msg_ref: str, ticket: dict):
    """Generate PDF documentation for the ops request"""
    if not REPORTLAB_AVAILABLE:
        print("[PDF] ReportLab not available")
        return None

    pdf_path = OUTPUT_DIR / f"GBCC_Ops_Request_FNB_ACK_10M_{TIMESTAMP}.pdf"

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        fontSize=16,
        spaceAfter=12,
        alignment=TA_CENTER,
    )
    header_style = ParagraphStyle(
        "Header", parent=styles["Heading2"], fontSize=12, spaceAfter=8, spaceBefore=12
    )
    normal_style = ParagraphStyle(
        "Normal", parent=styles["Normal"], fontSize=9, spaceAfter=4
    )
    mono_style = ParagraphStyle(
        "Mono", parent=styles["Normal"], fontSize=7, fontName="Courier", spaceAfter=2
    )

    # Cover Page
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(Paragraph("Registration No: 2020/118214/07", normal_style))
    story.append(Spacer(1, 20))
    story.append(Paragraph("GLOBAL BANKING CONTROL CENTER (GBCC)", title_style))
    story.append(Paragraph("OPERATIONS REQUEST", header_style))
    story.append(Spacer(1, 20))

    # Request Summary
    story.append(Paragraph("REQUEST SUMMARY", header_style))
    summary_data = [
        ["Request Type", "Acknowledgment Request (ACK)"],
        ["Ticket ID", ticket["ticket_id"]],
        ["MT199 Reference", msg_ref],
        ["Priority", "HIGH"],
        ["Response SLA", "24 Hours"],
        ["Recipient", "FNB Operations Department"],
        ["Transfer Amount", f"ZAR {ORIGINAL_TRANSFER['amount']:,.2f}"],
        ["KoreID", ORIGINAL_TRANSFER["kore_id"]],
        ["UETR", ORIGINAL_TRANSFER["uetr"]],
    ]

    summary_table = Table(summary_data, colWidths=[2 * inch, 4.5 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(summary_table)

    # Original Transfer Details
    story.append(PageBreak())
    story.append(Paragraph("ORIGINAL TRANSFER DETAILS", header_style))

    transfer_data = [
        ["KoreID", ORIGINAL_TRANSFER["kore_id"]],
        ["UETR", ORIGINAL_TRANSFER["uetr"]],
        ["TRN", ORIGINAL_TRANSFER["trn"]],
        ["Transfer Reference", ORIGINAL_TRANSFER["transfer_reference"]],
        ["Amount", f"ZAR {ORIGINAL_TRANSFER['amount']:,.2f}"],
        ["Value Date", ORIGINAL_TRANSFER["value_date"]],
        ["Execution Time", ORIGINAL_TRANSFER["execution_time"]],
        ["Settlement Time", ORIGINAL_TRANSFER["settlement_time"]],
        ["Settlement ID", ORIGINAL_TRANSFER["settlement_id"]],
        ["Escrow ID", ORIGINAL_TRANSFER["escrow_id"]],
        ["Release ID", ORIGINAL_TRANSFER["release_id"]],
        ["Compliance Cert", ORIGINAL_TRANSFER["compliance_cert"]],
    ]

    transfer_table = Table(transfer_data, colWidths=[2 * inch, 4.5 * inch])
    transfer_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(transfer_table)

    # Account Details
    story.append(Spacer(1, 15))
    story.append(Paragraph("SOURCE ACCOUNT", header_style))
    source_data = [
        ["Account Number", ORIGINAL_TRANSFER["source"]["account_number"]],
        ["Account Name", ORIGINAL_TRANSFER["source"]["account_name"]],
        ["Bank", ORIGINAL_TRANSFER["source"]["bank_name"]],
        ["SWIFT/BIC", ORIGINAL_TRANSFER["source"]["swift_code"]],
        ["Branch Code", ORIGINAL_TRANSFER["source"]["branch_code"]],
    ]
    source_table = Table(source_data, colWidths=[2 * inch, 4.5 * inch])
    source_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(source_table)

    story.append(Spacer(1, 10))
    story.append(Paragraph("BENEFICIARY ACCOUNT", header_style))
    dest_data = [
        ["Account Number", ORIGINAL_TRANSFER["destination"]["account_number"]],
        ["Account Name", ORIGINAL_TRANSFER["destination"]["account_name"]],
        ["Bank", ORIGINAL_TRANSFER["destination"]["bank_name"]],
        ["SWIFT/BIC", ORIGINAL_TRANSFER["destination"]["swift_code"]],
        ["Branch Code", ORIGINAL_TRANSFER["destination"]["branch_code"]],
    ]
    dest_table = Table(dest_data, colWidths=[2 * inch, 4.5 * inch])
    dest_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(dest_table)

    # Requested Acknowledgments
    story.append(PageBreak())
    story.append(Paragraph("REQUESTED ACKNOWLEDGMENTS", header_style))
    story.append(Paragraph("Please provide the following confirmations:", normal_style))
    story.append(Spacer(1, 10))

    ack_data = [
        ["1", "MT900 Equivalent", "Debit confirmation from source account"],
        ["2", "MT910 Equivalent", "Credit confirmation to beneficiary account"],
        ["3", "Posting Status", "Confirmation with timestamps"],
        ["4", "Bank Reference", "FNB internal reference number"],
    ]
    ack_table = Table(ack_data, colWidths=[0.3 * inch, 1.5 * inch, 4.7 * inch])
    ack_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(ack_table)

    # Authorization
    story.append(Spacer(1, 20))
    story.append(Paragraph("AUTHORIZATION", header_style))
    story.append(
        Paragraph(
            "This request is authorized by the Global Banking Control Center (GBCC) under emergency treasury disbursement authorization. The transfer amount of R10,000,000 ZAR is within the authorized threshold of 5M USD equivalent.",
            normal_style,
        )
    )
    story.append(Spacer(1, 10))

    auth_data = [
        ["Requesting Entity", "Global Banking Control Center (GBCC)"],
        ["Requesting Officer", "Bryan Maiden, Governor"],
        ["Organization", "Kore Collective Pty Ltd"],
        ["Registration", "2020/118214/07"],
        ["Contact", "GBCC@korenet.cloud"],
    ]
    auth_table = Table(auth_data, colWidths=[2 * inch, 4.5 * inch])
    auth_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(auth_table)

    # Digital Signatures
    story.append(PageBreak())
    story.append(Paragraph("DIGITAL SIGNATURES", header_style))

    sig_data = [
        ["1. BW Maiden", "Governor", "AUTHORIZED"],
        ["2. General Benjii", "Authorized Signatory", "AUTHORIZED"],
        ["3. Kore Society Sovereign DAO", "DAO Authority", "AUTHORIZED"],
        ["4. Notary Public", "Digital Notarization", "AUTHORIZED"],
    ]
    sig_table = Table(sig_data, colWidths=[2.5 * inch, 2 * inch, 2 * inch])
    sig_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(sig_table)

    # LICK Signature
    now = datetime.now(timezone.utc)
    lick_data = f"{ticket['ticket_id']}:{msg_ref}:{ORIGINAL_TRANSFER['kore_id']}:{now.isoformat()}"
    lick_sig = generate_lick_signature(lick_data)

    story.append(Spacer(1, 20))
    story.append(Paragraph("LICK AUTHENTICATION", header_style))
    story.append(Paragraph(f"Timestamp: {now.isoformat()}", normal_style))
    story.append(Paragraph(f"LICK Signature: {lick_sig}", mono_style))

    doc.build(story)
    return str(pdf_path)


def main():
    """Main execution function"""
    print("=" * 80)
    print("GBCC OPERATIONS REQUEST TO FNB")
    print("REQUEST FOR ACKNOWLEDGMENT - R10,000,000 ZAR TRANSFER")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print("=" * 80)

    # Generate MT199 Message
    print("\n[1] Generating MT199 Free-Format Message...")
    mt199_msg, msg_ref = generate_mt199_message()
    print(f"    MT199 Reference: {msg_ref}")

    # Save MT199
    mt199_file = OUTPUT_DIR / f"MT199_ACK_Request_{TIMESTAMP}.txt"
    with open(mt199_file, "w") as f:
        f.write(mt199_msg)
    print(f"    Saved: {mt199_file}")

    # Generate Ops Ticket
    print("\n[2] Generating Operations Ticket...")
    ticket = generate_ops_ticket()
    print(f"    Ticket ID: {ticket['ticket_id']}")

    # Save Ticket
    ticket_file = OUTPUT_DIR / f"ops_ticket_{TIMESTAMP}.json"
    with open(ticket_file, "w") as f:
        json.dump(ticket, f, indent=2)
    print(f"    Saved: {ticket_file}")

    # Generate PDF
    print("\n[3] Generating PDF Documentation...")
    pdf_path = generate_pdf_ops_request(mt199_msg, msg_ref, ticket)
    if pdf_path:
        print(f"    PDF: {pdf_path}")

    # Summary
    print("\n" + "=" * 80)
    print("GBCC OPS REQUEST GENERATED")
    print("=" * 80)
    print(f"Ticket ID: {ticket['ticket_id']}")
    print(f"MT199 Reference: {msg_ref}")
    print(f"Transfer KoreID: {ORIGINAL_TRANSFER['kore_id']}")
    print(f"Transfer UETR: {ORIGINAL_TRANSFER['uetr']}")
    print(f"Amount: ZAR {ORIGINAL_TRANSFER['amount']:,.2f}")
    print(f"Recipient: FNB Operations Department")
    print(f"Response SLA: 24 Hours")
    print("=" * 80)

    return {
        "ticket": ticket,
        "mt199_reference": msg_ref,
        "mt199_file": str(mt199_file),
        "ticket_file": str(ticket_file),
        "pdf_file": pdf_path,
        "status": "GENERATED - READY TO SEND",
    }


if __name__ == "__main__":
    result = main()
    print(f"\nGBCC Ops Request generated. Files saved to: {OUTPUT_DIR}")
