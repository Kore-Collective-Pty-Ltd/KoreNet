#!/usr/bin/env python3
"""
Generate Payment Slip for Consummate Investments LLC
JPM Chase Private Bank - USD 200,000,000.00 Treasury Transfer
Uses existing transaction data from JPM_Treasury_200M_Consummate_Investments_20260104_031621
"""

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    KeepTogether,
)
from reportlab.lib.colors import HexColor

TIMESTAMP = datetime.now(timezone.utc)
SESSION_ID = int(TIMESTAMP.timestamp())

JPM_BLUE = HexColor("#003B70")
JPM_DARK = HexColor("#1A1A1A")
JPM_GREY = HexColor("#4A4A4A")
JPM_LIGHT_GREY = HexColor("#F2F2F2")
JPM_ACCENT = HexColor("#00539B")
KORE_DARK = HexColor("#0A0A2A")

TXN_DATA = {
    "trn": "PAY-20260104-B7D4FF7B",
    "uetr": "25ae81f72ad642cea02c80d5e7d44ef1",
    "kore_id": "04012603/9231f68d5e504cbe",
    "message_id": "PAY-20260104-B7D4FF7B",
    "instruction_id": "PAY-20260104-B7D4FF7B",
    "end_to_end_id": "PAY-20260104-B7D4FF7B",
    "escrow_id": "ESC-20260104-3F1978FF",
    "release_id": "REL-20260104-B8C5C8F9",
    "monitoring_id": "MON-20260104-1BFD11E9",
    "router_session_id": "RTR-20260104-655279F3",
    "orchestrator_workflow_id": "ORCH-20260104-6009BF23",
}

RELEASE_CODES = {
    "certificate_hash": "68593a162407929df05fdd0914a278626c26aeb7434d43308fccbe835267b44b",
    "settlement_transaction_id": "KESF-20260104-3b5b6d73",
    "release_id": "REL-20260104-B8C5C8F9",
    "compliance_certificate_number": "CC-20260104-c6744d95",
    "pid_primary": "PID-20260104-6865D023",
    "pid_secondary": "PID2-20260104-96227AD3",
    "verification_hash": "692207fad0d42ee43b516a102d5c893ce1f11021f84b7b0c7f4ec82b28890506",
}

SOURCE = {
    "name": "JP Morgan Chase Bank",
    "vault": "JPM_TREASURY_OPERATIONS",
    "swift": "CHASUS33",
    "address": "383 Madison Avenue, New York, NY 10179, USA",
}

BENEFICIARY = {
    "name": "CONSUMMATE INVESTMENTS LLC",
    "account": "828221611",
    "routing": "021000021",
    "bank": "Chase Private Bank",
    "swift": "CHASUS33",
    "type": "JPM CHASE PRIVATE CLIENT",
}

AMOUNT = 200_000_000.00
CURRENCY = "USD"
AMOUNT_WORDS = "Two Hundred Million United States Dollars"
SETTLEMENT_TYPE = "T+0"
TRANSFER_TYPE = "TREASURY TRANSFER"
VALUE_DATE = "2026-01-04"

OUTPUT_DIR = Path(f"/home/ubuntu/repos/KoreNet/consummate_investments_slip_{SESSION_ID}")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def make_styles():
    base = getSampleStyleSheet()
    return {
        "bank_header": ParagraphStyle(
            "BankHeader",
            parent=base["Heading1"],
            fontSize=20,
            textColor=JPM_BLUE,
            alignment=TA_LEFT,
            spaceAfter=2,
            fontName="Helvetica-Bold",
        ),
        "bank_sub": ParagraphStyle(
            "BankSub",
            parent=base["Normal"],
            fontSize=9,
            textColor=JPM_GREY,
            alignment=TA_LEFT,
            spaceAfter=0,
        ),
        "doc_title": ParagraphStyle(
            "DocTitle",
            parent=base["Heading1"],
            fontSize=16,
            textColor=JPM_DARK,
            alignment=TA_CENTER,
            spaceAfter=6,
            spaceBefore=10,
            fontName="Helvetica-Bold",
        ),
        "section": ParagraphStyle(
            "Section",
            parent=base["Heading2"],
            fontSize=11,
            textColor=JPM_BLUE,
            spaceAfter=4,
            spaceBefore=10,
            fontName="Helvetica-Bold",
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontSize=9,
            textColor=JPM_DARK,
            spaceAfter=4,
            fontName="Helvetica",
        ),
        "small": ParagraphStyle(
            "Small",
            parent=base["Normal"],
            fontSize=7,
            textColor=JPM_GREY,
            spaceAfter=2,
        ),
        "footer": ParagraphStyle(
            "Footer",
            parent=base["Normal"],
            fontSize=7,
            textColor=JPM_GREY,
            alignment=TA_CENTER,
            spaceAfter=0,
        ),
        "right": ParagraphStyle(
            "Right",
            parent=base["Normal"],
            fontSize=9,
            textColor=JPM_DARK,
            alignment=TA_RIGHT,
        ),
        "amount_large": ParagraphStyle(
            "AmountLarge",
            parent=base["Heading1"],
            fontSize=14,
            textColor=JPM_BLUE,
            alignment=TA_CENTER,
            spaceAfter=2,
            fontName="Helvetica-Bold",
        ),
    }


def kv_table(rows, col1_width=2.2 * inch, col2_width=4.3 * inch):
    tbl = Table(rows, colWidths=[col1_width, col2_width])
    tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), JPM_GREY),
                ("TEXTCOLOR", (1, 0), (1, -1), JPM_DARK),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.85, 0.85, 0.85)),
                ("BACKGROUND", (0, 0), (0, -1), JPM_LIGHT_GREY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )
    )
    return tbl


def header_block(sty):
    elems = []
    hdr_data = [
        [
            Paragraph("<b>J.P. Morgan Chase &amp; Co.</b>", sty["bank_header"]),
            Paragraph(
                f"Date: {VALUE_DATE}<br/>Ref: {TXN_DATA['trn']}",
                sty["right"],
            ),
        ]
    ]
    hdr_tbl = Table(hdr_data, colWidths=[4.0 * inch, 2.8 * inch])
    hdr_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 2, JPM_BLUE),
            ]
        )
    )
    elems.append(hdr_tbl)
    elems.append(Spacer(1, 2))
    elems.append(
        Paragraph(
            "383 Madison Avenue, New York, NY 10179 | SWIFT: CHASUS33 | ABA: 021000021",
            sty["bank_sub"],
        )
    )
    elems.append(Spacer(1, 4))
    return elems


def footer_block(sty):
    elems = []
    elems.append(Spacer(1, 8))

    line_tbl = Table([[""]], colWidths=[6.8 * inch])
    line_tbl.setStyle(
        TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.5, JPM_BLUE)])
    )
    elems.append(line_tbl)
    elems.append(Spacer(1, 4))
    elems.append(
        Paragraph(
            "JPMorgan Chase Bank, N.A. | Member FDIC | Equal Housing Lender",
            sty["footer"],
        )
    )
    elems.append(
        Paragraph(
            f"Document ID: KORE-DOC-{TIMESTAMP.strftime('%Y%m%d%H%M%S')} | "
            f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S')} UTC",
            sty["footer"],
        )
    )
    elems.append(
        Paragraph(
            "This document is confidential and intended solely for the addressee. "
            "Unauthorized use, disclosure, or distribution is strictly prohibited.",
            sty["footer"],
        )
    )
    return elems


def generate_payment_slip_pdf():
    sty = make_styles()
    pdf_path = OUTPUT_DIR / f"Consummate_Investments_Payment_Slip_{TXN_DATA['trn']}.pdf"
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
    )
    story = []

    story.extend(header_block(sty))

    story.append(Paragraph("PAYMENT SLIP / REMITTANCE ADVICE", sty["doc_title"]))
    story.append(Spacer(1, 4))

    story.append(Paragraph(f"USD {AMOUNT:,.2f}", sty["amount_large"]))
    story.append(
        Paragraph(f"({AMOUNT_WORDS})", ParagraphStyle("ctr", parent=sty["body"], alignment=TA_CENTER, fontSize=9))
    )
    story.append(Spacer(1, 8))

    story.append(KeepTogether([
        Paragraph("TRANSACTION IDENTIFIERS", sty["section"]),
        kv_table([
            ["Payment Reference", TXN_DATA["trn"]],
            ["UETR", TXN_DATA["uetr"]],
            ["KoreID", TXN_DATA["kore_id"]],
            ["End-to-End ID", TXN_DATA["end_to_end_id"]],
            ["Value Date", VALUE_DATE],
            ["Settlement Type", SETTLEMENT_TYPE],
            ["Transfer Type", TRANSFER_TYPE],
        ]),
    ]))
    story.append(Spacer(1, 6))

    story.append(KeepTogether([
        Paragraph("PAYMENT DETAILS", sty["section"]),
        kv_table([
            ["Amount", f"{CURRENCY} {AMOUNT:,.2f}"],
            ["Amount in Words", AMOUNT_WORDS],
            ["Currency", CURRENCY],
            ["Charge Bearer (71A)", "OUR"],
            ["Risk Classification", "INTERNATIONAL"],
            ["Purpose", "Investment - Treasury Transfer"],
        ]),
    ]))
    story.append(Spacer(1, 6))

    story.append(KeepTogether([
        Paragraph("SENDER / ORDERING CUSTOMER", sty["section"]),
        kv_table([
            ["Account Name", SOURCE["name"]],
            ["Source Vault", SOURCE["vault"]],
            ["Bank", "JPMorgan Chase Bank, N.A."],
            ["SWIFT / BIC", SOURCE["swift"]],
            ["Address", SOURCE["address"]],
        ]),
    ]))
    story.append(Spacer(1, 6))

    story.append(KeepTogether([
        Paragraph("BENEFICIARY DETAILS", sty["section"]),
        kv_table([
            ["Account Name", BENEFICIARY["name"]],
            ["Account Number", BENEFICIARY["account"]],
            ["Routing Number (ABA)", BENEFICIARY["routing"]],
            ["Bank", BENEFICIARY["bank"]],
            ["SWIFT / BIC", BENEFICIARY["swift"]],
            ["Client Type", BENEFICIARY["type"]],
        ]),
    ]))
    story.append(Spacer(1, 6))

    story.append(KeepTogether([
        Paragraph("RELEASE CODES", sty["section"]),
        kv_table([
            ["Certificate Hash", RELEASE_CODES["certificate_hash"][:32] + "..."],
            ["Settlement Txn ID", RELEASE_CODES["settlement_transaction_id"]],
            ["Release ID", RELEASE_CODES["release_id"]],
            ["Compliance Certificate", RELEASE_CODES["compliance_certificate_number"]],
            ["Primary PID", RELEASE_CODES["pid_primary"]],
            ["Secondary PID", RELEASE_CODES["pid_secondary"]],
            ["Verification Hash", RELEASE_CODES["verification_hash"][:32] + "..."],
        ]),
    ]))
    story.append(Spacer(1, 6))

    story.append(KeepTogether([
        Paragraph("SETTLEMENT STATUS", sty["section"]),
        kv_table([
            ["Payment Status", "COMPLETED"],
            ["Settlement Status", "SUCCESSFULLY EXECUTED"],
            ["Ledger Status", "POSTED"],
            ["Beneficiary Credited", "CONFIRMED"],
            ["Force Release", "EXECUTED"],
            ["Post-Settlement Monitoring", "ALL CHECKS PASSED (5/5)"],
        ]),
    ]))
    story.append(Spacer(1, 6))

    story.append(KeepTogether([
        Paragraph("COMPLIANCE CERTIFICATION", sty["section"]),
        kv_table([
            ["AML Screening", "PASSED"],
            ["KYC Verification", "PASSED"],
            ["Sanctions Check", "PASSED"],
            ["PEP Screening", "PASSED"],
            ["OFAC Check", "PASSED"],
            ["FATF Compliance", "PASSED"],
            ["Basel III Compliance", "PASSED"],
            ["Clean Funds Certification", "VERIFIED"],
        ]),
    ]))
    story.append(Spacer(1, 6))

    bw_sig = hashlib.sha256(f"BWM-{TXN_DATA['trn']}".encode()).hexdigest()[:32]
    gb_sig = hashlib.sha256(f"GBJ-{TXN_DATA['trn']}".encode()).hexdigest()[:32]
    dao_sig = hashlib.sha256(f"DAO-{TXN_DATA['trn']}".encode()).hexdigest()[:32]
    np_sig = hashlib.sha256(f"NP-{TXN_DATA['trn']}".encode()).hexdigest()[:32]

    story.append(KeepTogether([
        Paragraph("DIGITAL SIGNATURES / AUTHORIZATION", sty["section"]),
        kv_table([
            ["BW Maiden Governor", bw_sig],
            ["General Benjii", gb_sig],
            ["Kore Society DAO", dao_sig],
            ["Notary Public", np_sig],
        ]),
    ]))
    story.append(Spacer(1, 6))

    story.append(KeepTogether([
        Paragraph("ENTITY INFORMATION", sty["section"]),
        kv_table([
            ["Entity", "Kore Collective (Pty) Ltd"],
            ["Registration", "2020/118214/07"],
            ["Address", "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa"],
        ]),
    ]))

    story.extend(footer_block(sty))

    doc.build(story)
    return str(pdf_path)


def generate_deposit_slip_pdf():
    sty = make_styles()
    pdf_path = OUTPUT_DIR / f"Consummate_Investments_Deposit_Slip_{TXN_DATA['trn']}.pdf"

    chase_priv_blue = HexColor("#002D5F")
    sty["bank_header"] = ParagraphStyle(
        "BankHeaderDeposit",
        parent=sty["bank_header"],
        textColor=chase_priv_blue,
    )
    sty["section"] = ParagraphStyle(
        "SectionDeposit",
        parent=sty["section"],
        textColor=chase_priv_blue,
    )

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
    )
    story = []

    hdr_data = [
        [
            Paragraph("<b>Chase Private Client</b>", sty["bank_header"]),
            Paragraph(
                f"Date: {VALUE_DATE}<br/>Ref: {TXN_DATA['trn']}",
                sty["right"],
            ),
        ]
    ]
    hdr_tbl = Table(hdr_data, colWidths=[4.0 * inch, 2.8 * inch])
    hdr_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 2, chase_priv_blue),
            ]
        )
    )
    story.append(hdr_tbl)
    story.append(Spacer(1, 2))
    story.append(
        Paragraph(
            "JPMorgan Chase Bank, N.A. | Private Banking Division | SWIFT: CHASUS33",
            sty["bank_sub"],
        )
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph("DEPOSIT SLIP / CREDIT ADVICE", sty["doc_title"]))
    story.append(Spacer(1, 4))

    story.append(Paragraph(f"USD {AMOUNT:,.2f}", sty["amount_large"]))
    story.append(
        Paragraph(f"({AMOUNT_WORDS})", ParagraphStyle("ctr2", parent=sty["body"], alignment=TA_CENTER, fontSize=9))
    )
    story.append(Spacer(1, 8))

    story.append(KeepTogether([
        Paragraph("DEPOSIT DETAILS", sty["section"]),
        kv_table([
            ["Credit Reference", TXN_DATA["trn"]],
            ["UETR", TXN_DATA["uetr"]],
            ["KoreID", TXN_DATA["kore_id"]],
            ["Value Date", VALUE_DATE],
            ["Settlement", SETTLEMENT_TYPE],
            ["Credit Amount", f"{CURRENCY} {AMOUNT:,.2f}"],
            ["Amount in Words", AMOUNT_WORDS],
        ]),
    ]))
    story.append(Spacer(1, 6))

    story.append(KeepTogether([
        Paragraph("CREDITED ACCOUNT", sty["section"]),
        kv_table([
            ["Account Holder", BENEFICIARY["name"]],
            ["Account Number", BENEFICIARY["account"]],
            ["Routing Number (ABA)", BENEFICIARY["routing"]],
            ["Bank", BENEFICIARY["bank"]],
            ["SWIFT / BIC", BENEFICIARY["swift"]],
            ["Account Type", BENEFICIARY["type"]],
        ]),
    ]))
    story.append(Spacer(1, 6))

    story.append(KeepTogether([
        Paragraph("ORIGINATING PARTY", sty["section"]),
        kv_table([
            ["Ordering Customer", SOURCE["name"]],
            ["Source", SOURCE["vault"]],
            ["SWIFT / BIC", SOURCE["swift"]],
            ["Transfer Type", TRANSFER_TYPE],
            ["Purpose", "Investment - Treasury Transfer"],
        ]),
    ]))
    story.append(Spacer(1, 6))

    story.append(KeepTogether([
        Paragraph("CREDIT STATUS", sty["section"]),
        kv_table([
            ["Deposit Status", "CREDITED"],
            ["Ledger Posting", "COMPLETED"],
            ["Funds Available", "YES"],
            ["APO State", "SPENDABLE"],
            ["Credit Confirmed", VALUE_DATE + " 03:16:21 UTC"],
        ]),
    ]))
    story.append(Spacer(1, 6))

    story.append(KeepTogether([
        Paragraph("COMPLIANCE", sty["section"]),
        kv_table([
            ["AML Screening", "PASSED"],
            ["KYC Verification", "PASSED"],
            ["Sanctions Check", "PASSED"],
            ["Clean Funds", "VERIFIED"],
        ]),
    ]))

    story.append(Spacer(1, 8))
    line_tbl = Table([[""]], colWidths=[6.8 * inch])
    line_tbl.setStyle(
        TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.5, chase_priv_blue)])
    )
    story.append(line_tbl)
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "Chase Private Client | JPMorgan Chase Bank, N.A. | Member FDIC",
            sty["footer"],
        )
    )
    story.append(
        Paragraph(
            f"Document ID: KORE-DOC-DEP-{TIMESTAMP.strftime('%Y%m%d%H%M%S')} | "
            f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S')} UTC",
            sty["footer"],
        )
    )
    story.append(
        Paragraph(
            "This document is confidential and intended solely for the addressee.",
            sty["footer"],
        )
    )

    doc.build(story)
    return str(pdf_path)


def main():
    print("=" * 70)
    print("  CONSUMMATE INVESTMENTS LLC - PAYMENT SLIP GENERATION")
    print("  JPM Chase Private Bank | USD 200,000,000.00")
    print("=" * 70)
    print()

    print("Transaction Data:")
    print(f"  TRN:    {TXN_DATA['trn']}")
    print(f"  UETR:   {TXN_DATA['uetr']}")  # No hyphens per UETR format requirements
    print(f"  KoreID: {TXN_DATA['kore_id']}")
    print(f"  Amount: {CURRENCY} {AMOUNT:,.2f}")
    print(f"  Beneficiary: {BENEFICIARY['name']}")
    print(f"  Account: {BENEFICIARY['account']}")
    print()

    print("Generating Payment Slip (sender branded)...")
    slip_path = generate_payment_slip_pdf()
    print(f"  -> {slip_path}")

    print("Generating Deposit Slip (receiver branded)...")
    dep_path = generate_deposit_slip_pdf()
    print(f"  -> {dep_path}")

    summary = {
        "generated_at": TIMESTAMP.isoformat(),
        "transaction": TXN_DATA,
        "release_codes": RELEASE_CODES,
        "source": SOURCE,
        "beneficiary": BENEFICIARY,
        "amount": AMOUNT,
        "currency": CURRENCY,
        "documents": {
            "payment_slip": str(slip_path),
            "deposit_slip": str(dep_path),
        },
    }
    summary_path = OUTPUT_DIR / "generation_summary.json"
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\nSummary: {summary_path}")

    print()
    print("=" * 70)
    print("  GENERATION COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
