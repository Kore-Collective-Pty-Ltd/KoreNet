#!/usr/bin/env python3
"""Generate per-leg INSTRUCTION STATUS packs for the ZAR 7,777,777.77 batch.

These are NOT v7.7.7 settlement pay packs and NOT proof of payment. Each PDF
records the governed INSTRUCTION_RECORDED state: source, destination, routing
(SAMOS -> SARB settlement account FFC, or SWIFT for the Delta leg), the gates
still open, and the evidence manifest. Settlement-style documents remain
prohibited until bank credit evidence lands.
"""

raise RuntimeError(
    "RETIRED: source treasury account removed; instruction status packs cannot be regenerated until a replacement account is re-onboarded and a new reviewed binding is approved."
)

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PACK_DIR = Path(__file__).resolve().parents[1] / "deployments" / "sovereign_evidence" / "paypacks" / "ZAR-7777777-77-BATCH-20261006"

LEGS = [
    {
        "file": "INSTRUCTION_STATUS_PACK_BW_MAIDEN_ZAR7777777.pdf",
        "beneficiary": "Bryan Wayne Maiden",
        "bank": "First National Bank (FIRNZAJJ)",
        "account": "63143136273",
        "rail": "SAMOS_RTGS",
        "routing": "Standard Bank nostro (SBZAZAJJ) acct REMOVED_SOURCE_ACCOUNT -> SAMOS -> FNB settlement account at SARB (SARBZAJP / OMEGA777-NOSTRO-SARBZAJP-ZAR) for further credit to 63143136273",
        "runbook": "RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001",
        "canonical": "a18be9e7-8d07-4fc3-8776-0b4b6d6c6542",
        "uetr": "6f382472-a59b-4f0a-8f7d-7a51fced4620",
    },
    {
        "file": "INSTRUCTION_STATUS_PACK_KORE_CHAIN_ZAR7777777.pdf",
        "beneficiary": "Kore Chain (Pty) Ltd",
        "bank": "First National Bank (FIRNZAJJ)",
        "account": "63193784006",
        "rail": "SAMOS_RTGS",
        "routing": "Standard Bank nostro (SBZAZAJJ) acct REMOVED_SOURCE_ACCOUNT -> SAMOS -> FNB settlement account at SARB (SARBZAJP / OMEGA777-NOSTRO-SARBZAJP-ZAR) for further credit to 63193784006",
        "runbook": "RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001",
        "canonical": "0bd6dc27-03b4-45f0-8236-e55757a8a5f8",
        "uetr": "b2c4d6e8-1a3b-4c5d-9e7f-0a1b2c3d4e5f",
    },
    {
        "file": "INSTRUCTION_STATUS_PACK_DELTA_RESORTS_ZAR7777777.pdf",
        "beneficiary": "Delta Resorts (PVT) LTD",
        "bank": "Bank of Ceylon, Male, Maldives (BCEYMVMV)",
        "account": "6320339633 (USD)",
        "rail": "SWIFT_MT103 + MT202COV",
        "routing": "Standard Bank nostro (SBZAZAJJ) acct REMOVED_SOURCE_ACCOUNT -> SWIFT MT103 + MT202COV cover -> BCEYMVMV for further credit to 6320339633 (bank-side ZAR->USD conversion)",
        "runbook": "RB-INVESTEC-BCEY-DELTA-RESORTS-ZAR7777777-001",
        "canonical": "20fcca0b-3b4a-4c8f-925a-0252586febb9",
        "uetr": "9f1e7c3a-2b4d-4e5f-8a6b-0c1d2e3f4a5b",
    },
    {
        "file": "INSTRUCTION_STATUS_PACK_BHAVIR_RANA_ZAR7777777.pdf",
        "beneficiary": "Bhavir Rana",
        "bank": "RMB Private Bank, div. FirstRand (FIRNZAJJ)",
        "account": "62517810546",
        "rail": "SAMOS_RTGS",
        "routing": "Standard Bank nostro (SBZAZAJJ) acct REMOVED_SOURCE_ACCOUNT -> SAMOS -> FNB settlement account at SARB (SARBZAJP / OMEGA777-NOSTRO-SARBZAJP-ZAR) for further credit to 62517810546",
        "runbook": "RB-INVESTEC-FNB-BHAVIR-RANA-ZAR7777777-001",
        "canonical": "204a1716-673e-4c64-aaa8-41053560e4f8",
        "uetr": "c5d7e9f1-2a4b-4c6d-8e0f-1b2c3d4e5f6a",
    },
]

COMMON_ROWS = [
    ("Amount", "ZAR 7,777,777.77"),
    ("Source", "Standard Bank of South Africa nostro (SBZAZAJJ), acct REMOVED_SOURCE_ACCOUNT (SOV-SBZAZAJJ-NOSTRO-ZAR, PAIR-SBZAZAJJ)"),
    ("State", "LEDGER_DELIVERED (SYNCED_INTERNAL) - internal nostro/GL/subledger posted T+0 via USETTLE"),
    ("Bank instruction sent", "NO - external bank leg still pending; delivered internally on the sovereign ledger"),
    ("Credit evidence", "NONE - no pacs.002 / MT910 / credit advice received"),
    ("Dual approval", "REQUIRED - not yet exercised"),
]

OPEN_GATES = [
    "Operator places the bank instruction at Investec (SAMOS for ZA legs; MT103+MT202COV for Delta).",
    "FNB RTN transport auth: FNB-issued PKCS#12 client certificate, or bank allowlist of egress 102.133.202.254 + AP/ASN number.",
    "SARB participation: SARB_SAMOS_PARTICIPATION_NOT_GRANTED - certification checklist pending.",
    "Delta leg: Bank of Ceylon independent-channel confirmation outstanding; screening waived by owner, not completed; correspondent chain unconfirmed.",
    "Credit evidence (pacs.002/MT910/bank advice) before any settlement document may be generated.",
]


def build(leg: dict) -> Path:
    out = PACK_DIR / "payment_documents" / leg["file"]
    out.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontSize=16, spaceAfter=8)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=11, spaceBefore=10)
    warn = ParagraphStyle("warn", parent=styles["Normal"], fontSize=9, textColor=colors.darkred, spaceAfter=6)
    body = styles["Normal"]

    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    story = [
        Paragraph("KORE COLLECTIVE - INSTRUCTION STATUS PACK", h1),
        Paragraph("NOT A v7.7.7 SETTLEMENT PACK - NOT PROOF OF PAYMENT - NO BANK INSTRUCTION HAS BEEN SENT", warn),
        Spacer(1, 6),
        Paragraph("Leg", h2),
        Table(
            [
                ["Beneficiary", leg["beneficiary"]],
                ["Beneficiary bank", leg["bank"]],
                ["Beneficiary account", leg["account"]],
                ["Rail", leg["rail"]],
                ["Runbook", leg["runbook"]],
                ["Canonical payment ID", leg["canonical"]],
                ["UETR / correlation", leg["uetr"]],
            ],
            colWidths=[45 * mm, 125 * mm],
            style=TableStyle(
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
            ),
        ),
        Paragraph("Recorded state", h2),
        Table(
            COMMON_ROWS,
            colWidths=[45 * mm, 125 * mm],
            style=TableStyle(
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
            ),
        ),
        Paragraph("Routing", h2),
        Paragraph(leg["routing"], body),
        Paragraph("Open gates before settlement", h2),
    ]
    for g in OPEN_GATES:
        story.append(Paragraph("- " + g, body))
    story += [
        Spacer(1, 10),
        Paragraph(
            "This document records the governed instruction state in railsync.canonical_payment and the "
            "owner-directed routing amendment of 2026-10-07. The true v7.7.7 settlement pack (POP, deposit "
            "slip, credit evidence) generates only after confirmed bank credit evidence.",
            ParagraphStyle("foot", parent=body, fontSize=8, textColor=colors.grey),
        ),
    ]
    doc.build(story)
    return out


def main() -> None:
    paths = []
    for leg in LEGS:
        try:
            paths.append(build(leg))
        except PermissionError:
            print("LOCKED (open in viewer, not rewritten):", leg["file"])
    manifest = json.loads((PACK_DIR / "manifest.json").read_text())
    manifest["paymentDocuments"] = {
        "type": "INSTRUCTION_STATUS_PACK",
        "note": "Status packs only; v7.7.7 settlement packs withheld until bank credit evidence.",
        "files": [p.name for p in paths],
    }
    (PACK_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2))
    for p in paths:
        print("wrote", p)


if __name__ == "__main__":
    main()
