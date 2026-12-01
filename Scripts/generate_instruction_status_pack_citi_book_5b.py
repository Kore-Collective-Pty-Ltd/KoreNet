#!/usr/bin/env python3
"""Generate the INSTRUCTION STATUS pack for RB-CITI-BOOK-KORECOLL-NEMSL-US5B-001.

Records the governed INSTRUCTION_RECORDED state for the USD 5,000,000,000.00
same-bank Citibank book transfer. This is NOT proof of payment and NOT a
settlement pack — bank placement is a manual operator action at Citibank and
settlement documents remain prohibited until Citi debit/credit advice lands.
"""

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PACK_DIR = (
    Path(__file__).resolve().parents[1]
    / "deployments"
    / "sovereign_evidence"
    / "paypacks"
    / "CITI-BOOK-KORECOLL-NEMSL-US5B-001-20261120"
)

LEG = {
    "file": "INSTRUCTION_STATUS_PACK_CITI_BOOK_KORECOLL_TO_NEMSL_USD5B.pdf",
    "beneficiary": "NEMSL — Nature Environmental Management and Solutions Private Limited",
    "bank": "Citibank, N.A. New York (CITIUS33)",
    "account": "85225684935 (Operational)",
    "rail": "BOOK_TRANSFER (same-bank internal at Citibank NY)",
    "routing": (
        "Kore Collective Pty Ltd Operational acct 418767302989 -> internal Citibank "
        "book transfer -> NEMSL Operational acct 85225684935. No external rail leaves "
        "the bank; placement is a manual operator action at Citibank "
        "(Relationship Manager: Michael Berkowitz)."
    ),
    "runbook": "RB-CITI-BOOK-KORECOLL-NEMSL-US5B-001",
    "canonical": "2768C42A-5D6B-4ADE-A8D2-DD2C8856287E",
    "uetr": "cb3591cc-dfea-47d7-9793-438e8d1b49d6",
}

COMMON_ROWS = [
    ("Amount", "USD 5,000,000,000.00"),
    (
        "Source",
        "Kore Collective Pty Ltd — Operational acct 418767302989 (CITIBANK-KORE-SOVEREIGN-PERPETUAL, CITIUS33_CORRIDOR)",
    ),
    ("Destination", "NEMSL — Operational acct 85225684935"),
    (
        "State",
        "INSTRUCTION_RECORDED — recorded in railsync.canonical_payment, idempotent on envelope UETR",
    ),
    (
        "Bank instruction sent",
        "NO — KoreNet transmits nothing; authorised operator places the book transfer inside Citibank",
    ),
    ("Credit evidence", "NONE — no Citi statement line / debit+credit advice received"),
    (
        "Dual approval",
        "EXERCISED — bryan-maiden + bryan-maiden-genesis RS256 envelopes, correlation cb3591cc-dfea-47d7-9793-438e8d1b49d6",
    ),
]

OPEN_GATES = [
    "Operator places the USD 5B book transfer at Citibank (RM Michael Berkowitz / book-transfer desk).",
    "Citi debit advice on 418767302989 and credit advice on 85225684935 received and reconciled.",
    "Only then may settlement documents and post-transfer statements be generated.",
]


def build() -> Path:
    out = PACK_DIR / "payment_documents" / LEG["file"]
    out.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontSize=16, spaceAfter=8)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=11, spaceBefore=10)
    warn = ParagraphStyle(
        "warn",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.darkred,
        spaceAfter=6,
    )
    body = styles["Normal"]

    tbl_style = TableStyle(
        [
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 8),
            ("FONT", (1, 0), (1, -1), "Helvetica", 8),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]
    )

    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    story = [
        Paragraph("KORE COLLECTIVE - INSTRUCTION STATUS PACK", h1),
        Paragraph(
            "NOT A SETTLEMENT PACK - NOT PROOF OF PAYMENT - NO BANK INSTRUCTION HAS BEEN SENT",
            warn,
        ),
        Spacer(1, 6),
        Paragraph("Leg", h2),
        Table(
            [
                ["Sender", "Kore Collective Pty Ltd (2020/118214/07)"],
                ["Beneficiary", LEG["beneficiary"]],
                ["Bank", LEG["bank"]],
                ["Beneficiary account", LEG["account"]],
                ["Rail", LEG["rail"]],
                ["Runbook", LEG["runbook"]],
                ["Canonical payment ID", LEG["canonical"]],
                ["UETR / correlation", LEG["uetr"]],
            ],
            colWidths=[45 * mm, 125 * mm],
            style=tbl_style,
        ),
        Paragraph("Recorded state", h2),
        Table(COMMON_ROWS, colWidths=[45 * mm, 125 * mm], style=tbl_style),
        Paragraph("Routing", h2),
        Paragraph(LEG["routing"], body),
        Paragraph("Open gates before settlement", h2),
    ]
    for g in OPEN_GATES:
        story.append(Paragraph("- " + g, body))
    story += [
        Spacer(1, 10),
        Paragraph(
            "This document records the governed instruction state in railsync.canonical_payment "
            "(finality_state=INSTRUCTION_RECORDED, executed 2026-11-20T18:26:08Z under dual RS256 "
            "approval). Settlement-style documents (POP, debit/credit advice, post-transfer "
            "statements) generate only after confirmed Citibank credit evidence.",
            ParagraphStyle("foot", parent=body, fontSize=8, textColor=colors.grey),
        ),
    ]
    doc.build(story)
    return out


def main() -> None:
    pdf = build()
    manifest = {
        "type": "INSTRUCTION_STATUS_PACK",
        "runbookId": LEG["runbook"],
        "canonicalPaymentId": LEG["canonical"],
        "uetr": LEG["uetr"],
        "note": "Status pack only; settlement packs withheld until Citi debit/credit advice evidence.",
        "files": [pdf.name],
    }
    (PACK_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print("wrote", pdf)


if __name__ == "__main__":
    main()
