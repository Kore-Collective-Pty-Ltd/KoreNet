#!/usr/bin/env python3
"""
ALLOC-178 Vault Pay Pack — Joy Hughes / 5066060 Manitoba Ltd. — USD 2,000,000,000
Joint escrow at Goldman Sachs (KoreNet sovereign nostro delivery chain).

Produces a comprehensive vault + payment pack reflecting the REAL state:
  - Internal escrowed position (ESCROWED_INTERNAL) — NOT a bank settlement
  - GS nostro / custody account coordinates PENDING issuance
  - All positions UNVERIFIED_AT_BANK until bank-originated evidence arrives

Output: deliverables/csrb-allocations/alloc178-vault-paypack-<UTC ts>/
  - ALLOC178_VAULT_PAY_PACK.pdf
  - execution_summary.json
"""

import json
import os
import sys
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------- estate data
TS = datetime.now(timezone.utc)
ALLOC_ID = "ALLOC-178"
AMOUNT_USD = 2_000_000_000
ESCROW_ID = "0xbdcad35b669c7aada7e1e425b98497e5866cfb71a69dcc811fc922965dbdc029"
ESCROW_UUID = "bdcad35b-669c-7aad-a7e1-e425b98497e5"
ESCROW_CONTRACT_HASH = "0x" + __import__("hashlib").sha256(
    b"ESCROW-CONTRACT-ALLOC-178-DUAL-ACCOUNT-GS"
).hexdigest()
UETR = "KORE-INT-UETR-ALLOC178-ESCROW-20261002"
HOLD_ID = "HOLD-JOINT-ESCROW-ALLOC-178-2026-10-02"

VAULTS = [
    ("CSRB-USD-ALLOC-178", "CSRB allocation vault (source)", "Joy Hughes", "5066060 Manitoba Ltd.", "0.00 — fully disbursed"),
    ("OMEGA777-NOSTRO-CITIUS33-USD", "KoreNet corporate treasury sovereign nostro at Citibank (acct 10958274)", "KoreNet Sovereign Treasury", "KoreNet Custody", "0.00"),
    ("OMEGA777-NOSTRO-CITIUS33-GS-USD", "Goldman Sachs nostro held at Citibank — clearing nostro", "Goldman Sachs Bank USA", "KoreNet Custody", "0.00"),
    ("OMEGA777-NOSTRO-GSLTUS33-USD", "KoreNet sovereign nostro at Goldman Sachs — Joy's receiving vault", "Joy Hughes", "5066060 Manitoba Ltd.", "0.00 — swept to escrow"),
    ("OMEGA777-NOSTRO-GS-MIRROR-USD", "GS nostro position on KoreNet books (vostro mirror, observe-only)", "Goldman Sachs Bank USA", "KoreNet Custody", "0.00"),
    ("CSRB-USD-ALLOC-178-ESCROW", "Joint escrow vault — KoreNet x 5066060 Manitoba Ltd.", "joint-escrow-alloc-178", "KoreNet Custody", "2,000,000,000.00 USD HELD"),
]

JOURNAL = [
    ("ALLOC178-RESTATE-001", "LEDGER-ALLOC178-CSRB-USD", "CREDIT", "2,000,000,000.00", "2,000,000,000.00", "ALLOC-178 restated to $2B per CSRB register v1.12"),
    ("ALLOC178-DISB-001-D", "LEDGER-ALLOC178-CSRB-USD", "DEBIT", "2,000,000,000.00", "0.00", "Disbursement -> Joy nostro vault"),
    ("ALLOC178-DISB-001-C", "LEDGER-GSLTUS33-NOSTRO-USD", "CREDIT", "2,000,000,000.00", "2,000,000,000.00", "Credit — KoreNet nostro at GS (Joy's vault)"),
    ("ALLOC178-ESCROW-001-D", "LEDGER-GSLTUS33-NOSTRO-USD", "DEBIT", "2,000,000,000.00", "0.00", "Move to joint escrow"),
    ("ALLOC178-ESCROW-001-C", "LEDGER-ALLOC178-ESCROW-USD", "CREDIT", "2,000,000,000.00", "2,000,000,000.00", "Held in joint escrow vault"),
]

PAIRINGS = [
    ("PAIR-OMG777-CITI-TREAS-001", "OMEGA777-NOSTRO-CITIUS33-USD", "KoreNet corptreas nostro at Citi", "NOSTRO-CORPTREAS-AT-CITI-USD-001"),
    ("PAIR-OMG777-CITIXGS-001", "OMEGA777-NOSTRO-CITIUS33-GS-USD", "GS nostro held at Citi", "NOSTRO-GS-AT-CITI-USD-001"),
    ("PAIR-OMEGA777-GS-NOSTRO-001", "OMEGA777-NOSTRO-GSLTUS33-USD", "KoreNet nostro at GS (Joy's vault)", "NOSTRO-KORENET-AT-GS-USD-001"),
    ("PAIR-OMG777-GSXGS-MIRROR-001", "OMEGA777-NOSTRO-GS-MIRROR-USD", "GS nostro mirror (observe-only)", "NOSTRO-GS-USD-001"),
    ("PAIR-OMG777-JOYXGS-CITI-001", "OMEGA777-NOSTRO-GSLTUS33-USD", "Joy vault <-> GS nostro at Citi", "NOSTRO-GS-AT-CITI-USD-001"),
    ("PAIR-ESCROW-ALLOC-178-001", "CSRB-USD-ALLOC-178-ESCROW", "Joint escrow pairing", "—"),
]


def styles():
    s = getSampleStyleSheet()
    return s, {
        "brand": ParagraphStyle("brand", parent=s["Heading1"], fontSize=22,
                                textColor=colors.HexColor("#1a237e"), alignment=TA_CENTER,
                                spaceAfter=4, fontName="Helvetica-Bold"),
        "sub": ParagraphStyle("sub", parent=s["Normal"], fontSize=11,
                              textColor=colors.HexColor("#0d47a1"), alignment=TA_CENTER,
                              spaceAfter=16),
        "title": ParagraphStyle("title", parent=s["Heading2"], fontSize=15,
                                alignment=TA_CENTER, spaceBefore=8, spaceAfter=14,
                                fontName="Helvetica-Bold"),
        "h": ParagraphStyle("h", parent=s["Heading3"], fontSize=12.5,
                            textColor=colors.HexColor("#1a237e"), spaceBefore=14,
                            spaceAfter=8, fontName="Helvetica-Bold"),
        "b": ParagraphStyle("b", parent=s["Normal"], fontSize=9.5, leading=13,
                            alignment=TA_LEFT),
        "warn": ParagraphStyle("warn", parent=s["Normal"], fontSize=9.5, leading=13,
                               textColor=colors.HexColor("#b71c1c"), fontName="Helvetica-Bold"),
        "mono": ParagraphStyle("mono", parent=s["Normal"], fontSize=8,
                               fontName="Courier", leading=11),
    }


def tbl(data, widths, header=True):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#90a4ae")),
        ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7fa")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a237e")),
               ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
               ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8)]
    t.setStyle(TableStyle(st))
    return t


def build_pdf(out_pdf):
    s, st = styles()
    doc = SimpleDocTemplate(out_pdf, pagesize=A4,
                            leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                            topMargin=0.7 * inch, bottomMargin=0.7 * inch,
                            title="ALLOC-178 Vault Pay Pack — Joy Hughes — USD 2B")
    story = []

    # ── Cover ────────────────────────────────────────────────────────────────
    story += [
        Paragraph("KORE NATION — KORENET SOVEREIGN TREASURY", st["brand"]),
        Paragraph("Kore Collective Pty Ltd | Reg 2020/118214/07 | 70 Kruger St, President Park AH, Midrand 1605, South Africa", st["sub"]),
        Spacer(1, 10),
        Paragraph("VAULT PAY PACK — JOINT ESCROW CERTIFICATE", st["title"]),
        Paragraph("CSRB Allocation ALLOC-178 — Joy Hughes — USD 2,000,000,000", st["b"]),
        Spacer(1, 6),
        tbl([
            ["Field", "Value"],
            ["Pack Reference", "ALLOC178-VAULT-PAYPACK-" + TS.strftime("%Y%m%d%H%M%S")],
            ["Generated (UTC)", TS.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Allocation", "ALLOC-178 — CSRB register v1.12"],
            ["Beneficiary", "Joy Hughes (sole director, 5066060 Manitoba Ltd.)"],
            ["Custodian", "5066060 Manitoba Ltd. — Resolution of Sole Director, Articles of Revival (Manitoba)"],
            ["Amount", "USD 2,000,000,000.00"],
            ["Joint Escrow ID", ESCROW_ID],
            ["Escrow Contract Hash", ESCROW_CONTRACT_HASH],
            ["Internal UETR", UETR],
            ["Treasury Hold", HOLD_ID],
            ["Status", "ESCROWED_INTERNAL — internal escrow, no external bank settlement"],
            ["Evidence State", "UNVERIFIED_AT_BANK — GS nostro + custody accounts pending issuance"],
        ], [1.7 * inch, 4.9 * inch]),
        Spacer(1, 12),
        Paragraph(
            "IMPORTANT: This pack certifies an INTERNAL KoreNet ledger position only. "
            "The USD 2,000,000,000 is held in a joint escrow vault on the KoreNet ledger. "
            "No funds have been transmitted to or confirmed by Goldman Sachs or Citibank. "
            "External delivery awaits bank-issued nostro/custody account coordinates and "
            "bank-originated evidence (credit advice / ack).",
            st["warn"]),
        PageBreak(),
    ]

    # ── Vault register ───────────────────────────────────────────────────────
    story += [
        Paragraph("1. VAULT REGISTER — OMEGA777 NOSTRO ESTATE (USD)", st["h"]),
        tbl([["Vault ID", "Role / Description", "Owner", "Custodian", "Balance (USD)"]]
            + [list(v) for v in VAULTS],
            [1.55 * inch, 2.1 * inch, 1.15 * inch, 1.05 * inch, 0.95 * inch]),
        Spacer(1, 8),
        Paragraph("All nostro vaults carry evidence_state UNVERIFIED_AT_BANK and run "
                  "FAIL_CLOSED pending bank-issued account coordinates.", st["b"]),
        PageBreak(),
    ]

    # ── Disbursement journal ─────────────────────────────────────────────────
    story += [
        Paragraph("2. DISBURSEMENT & ESCROW JOURNAL — DOUBLE-ENTRY (ledger.ledger_entries)", st["h"]),
        Paragraph("Consolidates to KORENET-MASTER-USD common ledger.", st["b"]),
        Spacer(1, 4),
        tbl([["Entry ID", "Ledger Leg", "Type", "Amount (USD)", "Bal After (USD)", "Description"]]
            + [list(j) for j in JOURNAL],
            [1.25 * inch, 1.55 * inch, 0.55 * inch, 0.9 * inch, 0.85 * inch, 1.7 * inch]),
        PageBreak(),
    ]

    # ── Pairings ─────────────────────────────────────────────────────────────
    story += [
        Paragraph("3. VAULT PAIRINGS (BankAccountPairings)", st["h"]),
        tbl([["Pairing ID", "Vault", "Meaning", "Nostro Ref"]]
            + [list(p) for p in PAIRINGS],
            [1.9 * inch, 1.7 * inch, 1.75 * inch, 1.45 * inch]),
        Spacer(1, 10),
        Paragraph("4. DELIVERY CHAIN (pending GS issuance)", st["h"]),
        tbl([
            ["Leg", "Path", "Rail", "Required Evidence", "Status"],
            ["1", "CITIUS33_USD_CORRIDOR -> KoreNet nostro @ GSLTUS33", "FEDWIRE / SWIFT / FedACH",
             "GS credit advice (camt.054 / MT910)", "BLOCKED — nostro account not yet issued"],
            ["2", "KoreNet nostro @ GS -> 5066060 Manitoba Ltd. custody account @ GS",
             "GS BOOK TRANSFER", "GS book-transfer confirmation", "BLOCKED — custody account not yet issued"],
        ], [0.4 * inch, 2.1 * inch, 1.15 * inch, 1.6 * inch, 1.55 * inch]),
        PageBreak(),
    ]

    # ── Escrow certificate + payment record ──────────────────────────────────
    story += [
        Paragraph("5. JOINT ESCROW RECORD (EscrowSettlements)", st["h"]),
        tbl([
            ["Field", "Value"],
            ["EscrowId", ESCROW_ID],
            ["Amount", "USD 2,000,000,000.00"],
            ["FinalStatus", "ESCROWED_INTERNAL"],
            ["VaultDebitSucceeded", "true (internal vault transfer completed)"],
            ["SwiftDispatchSucceeded", "false — no external dispatch attempted"],
            ["BankCreditConfirmed", "false — no bank-originated credit evidence"],
            ["BankInstructionReference", "INTERNAL-JOINT-ESCROW-ALLOC-178 (internal ref, not bank-issued)"],
            ["Treasury Signatory", "Bryan Maiden (Sovereign Treasury) — OWNER-DIRECTIVE-2026-10-02"],
            ["Joint Signatory", "Joy Hughes (5066060 Manitoba Ltd.) — PENDING-JOINT-SIGNATORY"],
            ["Purpose", "JOINT-ESCROW ALLOC-178 — Joy Hughes / 5066060 Manitoba Ltd. x KoreNet Sovereign Treasury"],
        ], [1.7 * inch, 4.9 * inch]),
        Spacer(1, 10),
        Paragraph("6. VISIBLE SUBLEDGER (customer-facing)", st["h"]),
        tbl([
            ["Field", "Value"],
            ["payment_id", ESCROW_UUID],
            ["current_state", "ESCROWED_INTERNAL"],
            ["visibility_state", "VISIBLE"],
            ["is_customer_visible", "true"],
            ["hold_code", "JOINT_ESCROW"],
            ["hold_reason", "2B USD held in CSRB-USD-ALLOC-178-ESCROW pending GS nostro issuance"],
        ], [1.7 * inch, 4.9 * inch]),
        PageBreak(),
    ]

    # ── Governance / audit ───────────────────────────────────────────────────
    story += [
        Paragraph("7. GOVERNANCE & AUDIT", st["h"]),
        tbl([
            ["Item", "Detail"],
            ["Owner directive", "2026-10-02 — dual-account GS structure, corptreas nostro at Citi, joint escrow"],
            ["Materialisation", "Scripts/omega777_gs_nostro_estate.js — idempotent, per-unit transactions, korenet_fabric"],
            ["Config", "config/vaults/omega777-goldman-sachs-nostro-pairing.yaml; omega777-citibank-treasury-nostro-pairing.yaml; goldman-sachs-treasury-vault-pairing.yaml"],
            ["Beneficiary record", "config/accounts/beneficiaries/goldman-sachs-5066060-manitoba-joy-hughes.yaml"],
            ["Authorisers", "CEO Bryan Maiden / CFO Zaheer Sheikh"],
            ["Commits", "044a4c9ea4, 042f12a839, 30e9fa65f2 (feat/platform-ubi-integration-20260918)"],
        ], [1.7 * inch, 4.9 * inch]),
        Spacer(1, 10),
        Paragraph("8. OUTSTANDING — BANK-SIDE REQUIREMENTS", st["h"]),
        tbl([
            ["Requirement", "Owner", "Status"],
            ["KoreNet nostro account coordinates at GS", "Goldman Sachs", "PENDING ISSUANCE"],
            ["5066060 Manitoba Ltd. custody account coordinates at GS", "Goldman Sachs", "PENDING ISSUANCE"],
            ["GS nostro mirror reference (NOSTRO-GS-USD-001)", "Goldman Sachs", "PENDING"],
            ["Joint signatory execution (Joy Hughes)", "Beneficiary", "PENDING"],
            ["Bank-originated credit evidence (camt.054/MT910)", "Goldman Sachs / Citi", "PENDING — required before BankCreditConfirmed"],
        ], [2.6 * inch, 1.5 * inch, 2.5 * inch]),
        Spacer(1, 14),
        Paragraph("END OF VAULT PAY PACK — ALLOC-178 / JOINT ESCROW / USD 2,000,000,000",
                  st["title"]),
        Paragraph("Internal ledger documentation only. Not evidence of external bank settlement.",
                  st["sub"]),
    ]

    doc.build(story)
    return out_pdf


def main():
    out_dir = os.path.join(
        "deliverables", "csrb-allocations",
        "alloc178-vault-paypack-" + TS.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(out_dir, exist_ok=True)

    pdf_path = os.path.join(out_dir, "ALLOC178_VAULT_PAY_PACK.pdf")
    build_pdf(pdf_path)

    summary = {
        "pack": "ALLOC178_VAULT_PAY_PACK",
        "generated_utc": TS.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "allocation_id": ALLOC_ID,
        "amount_usd": AMOUNT_USD,
        "escrow_id": ESCROW_ID,
        "escrow_uuid": ESCROW_UUID,
        "escrow_contract_hash": ESCROW_CONTRACT_HASH,
        "uetr_internal": UETR,
        "treasury_hold": HOLD_ID,
        "status": "ESCROWED_INTERNAL",
        "evidence_state": "INTERNAL_LEDGER_ONLY_UNVERIFIED_AT_BANK",
        "bank_credit_confirmed": False,
        "external_settlement": "NONE — no bank instruction transmitted; accounts pending issuance at Goldman Sachs",
        "vaults": [v[0] for v in VAULTS],
        "escrow_vault_balance_usd": 2_000_000_000,
        "journal_entries": [j[0] for j in JOURNAL],
        "pairings": [p[0] for p in PAIRINGS],
        "pdf": pdf_path,
    }
    summary_path = os.path.join(out_dir, "execution_summary.json")
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)

    print("=" * 78)
    print("ALLOC-178 VAULT PAY PACK GENERATED")
    print("  PDF:", pdf_path)
    print("  Summary:", summary_path)
    print("=" * 78)
    return True


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
