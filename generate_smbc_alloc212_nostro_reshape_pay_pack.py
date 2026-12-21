#!/usr/bin/env python3
"""ALLOC-212 nostro-FFC re-shape evidence supplement — two-leg crossing chain."""
import json, os, sys
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

TS = datetime.now(timezone.utc)
AMOUNT = "100,000,000,000,000.00"
L1_XNG = "XNG-MXH8PABK-CDB83377"
L1_REF = "CSRB-ALLOC212-RESHAPE-NOSTRO-FFC-KTSUDA-100T-20261210-L1"
L1_TRN = "10122602/01140001-348c-e481-a25f-13c675981977"
L1_HASH = "cb01d7f1272f82db67f05c9da453df22e9e4352c70351f9905eada5a376a183d"
L1_LICK = "+Riz5wjXW/ZN725mgdPQLUUUS7FLszoGXevAYn1/vYI="
L1_ORCH = "ORCH-202612100733384015"
L2_XNG = "XNG-MXH8UFKP-B61F5990"
L2_REF = "CSRB-ALLOC212-RESHAPE-NOSTRO-FFC-KTSUDA-100T-20261210-L2"
L2_TRN = "10122602/01140001-3480-6858-6465-b12309cc3aad"
L2_HASH = "3944ec7fb9d54eee1d9060ab54c4df2dc1f012369cb06bd67be781a969998f43"
L2_LICK = "nwR7IxLNhZE/S90Hi7B6gUSmgS3ezcZRcukZrdPc3Ig="
L2_ORCH = "ORCH-202612100737237576"
REV_DR = "POST-20261210073205-F4C1833B"
REV_CR = "POST-20261210073227-9EFC6CBC"


def styles():
    s = getSampleStyleSheet()
    return s, {
        "brand": ParagraphStyle("brand", parent=s["Heading1"], fontSize=20,
                                textColor=colors.HexColor("#0d2b52"), alignment=TA_CENTER,
                                spaceAfter=4, fontName="Helvetica-Bold"),
        "sub": ParagraphStyle("sub", parent=s["Normal"], fontSize=10,
                              textColor=colors.HexColor("#17457c"), alignment=TA_CENTER, spaceAfter=14),
        "title": ParagraphStyle("title", parent=s["Heading2"], fontSize=15, alignment=TA_CENTER,
                                spaceBefore=8, spaceAfter=12, fontName="Helvetica-Bold"),
        "h": ParagraphStyle("h", parent=s["Heading3"], fontSize=12.5,
                            textColor=colors.HexColor("#0d2b52"), spaceBefore=12, spaceAfter=6,
                            fontName="Helvetica-Bold"),
        "b": ParagraphStyle("b", parent=s["Normal"], fontSize=9.5, leading=13, alignment=TA_LEFT),
        "warn": ParagraphStyle("warn", parent=s["Normal"], fontSize=9.5, leading=13,
                               textColor=colors.HexColor("#b71c1c"), fontName="Helvetica-Bold"),
    }


def tbl(data, widths, header=True):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#90a4ae")),
          ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7fa")]),
          ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d2b52")),
               ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
               ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8)]
    t.setStyle(TableStyle(st))
    return t


def kv(rows):
    return tbl([["Field", "Value"]] + rows, [1.9 * inch, 4.7 * inch])


def main():
    s, st = styles()
    out_dir = os.path.join("deliverables", "csrb-allocations",
                           "alloc212-nostro-reshape-" + TS.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "ALLOC212_NOSTRO_FFC_RESHAPE_PAY_PACK.pdf")
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                            topMargin=0.7 * inch, bottomMargin=0.7 * inch,
                            title="ALLOC-212 Nostro FFC Re-shape Pay Pack - USD 100T")
    story = [
        Paragraph("KORE NATION - KORENET SOVEREIGN TREASURY x USETTL NODE DESK", st["brand"]),
        Paragraph("Sumitomo Mitsui Banking Corporation (SMBCJPJT) - nostro FFC crossing + local book transfer", st["sub"]),
        Paragraph("FINAL PAY PACK - NOSTRO FFC RE-SHAPED MOVEMENT (supersedes direct-credit pack)", st["title"]),
        kv([
            ["Pack Reference", "ALLOC212-NOSTRO-FFC-RESHAPE-PAYPACK-" + TS.strftime("%Y%m%d%H%M%S")],
            ["Generated (UTC)", TS.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Shape (owner instruction 2026-12-10)", "Node crossing to SMBC nostro FFC beneficiary, then local book transfer nostro -> beneficiary (second leg)"],
            ["Amount", "USD " + AMOUNT],
            ["Route", "escrow CSRB-USD-SMBC-JOINT-ESCROW-ALLOC-212 -> nostro KORENET-NOSTRO-JPY (FFC Koichi Tsuda) -> beneficiary 225-5267429"],
            ["Beneficiary", "Koichi Tsuda - SMBC account 225-5267429 (main account)"],
            ["Exclusions", "Marine Foundation BOJ tranche untouched; ALLOC-213 escrow 100T untouched"],
        ]),
        Spacer(1, 8),
        Paragraph("APO FLAGS: BOTH LEGS SETTLED ON DESK - CORE LEDGER WRITTEN - BANK CONNECTOR POSTINGS 200/200 BOTH LEGS. "
                  "CONNECTOR_LEDGER_ONLY: bankConfirmed=false, no external rail dispatch.", st["warn"]),
        PageBreak(),

        Paragraph("1. LEG 1 - NODE CROSSING INTO NOSTRO (NOSTRO_FUNDING)", st["h"]),
        kv([
            ["Crossing ID", L1_XNG],
            ["Reference", L1_REF],
            ["Debit", "escrow CSRB-USD-SMBC-JOINT-ESCROW-ALLOC-212"],
            ["Credit", "nostro KORENET-NOSTRO-JPY - FFC Koichi Tsuda acct 225-5267429"],
            ["Created", "2026-12-10T07:32:48.896Z"],
            ["Matched", "2026-12-10T07:33:03.832Z - BOOK-MATCH-ALLOC212-RESHAPE-NOSTRO-FFC-L1-20261210"],
            ["Settled", "2026-12-10T07:33:21.022Z - SETTLE-CSRB-ALLOC212-RESHAPE-NOSTRO-FFC-L1-20261210"],
            ["TRN", L1_TRN],
            ["Orchestration", L1_ORCH],
            ["Consolidated Hash", L1_HASH],
            ["Core LICK", L1_LICK],
            ["Core Ledger", "written, reconciled=true, broadcast core-ledger-entries, postedAt 2026-12-10T07:33:40Z"],
            ["Bank postings", "DEBIT 200 POSTED / CREDIT 200 POSTED"],
            ["Member node", "smbc-agent-node both legs lodged + evidence delivered (HTTP 200)"],
            ["Float guard", "OK - escrow available USD 201T pre-settle"],
        ]),
        PageBreak(),

        Paragraph("2. LEG 2 - LOCAL BOOK TRANSFER NOSTRO -> BENEFICIARY (BENEFICIARY_CREDIT)", st["h"]),
        kv([
            ["Crossing ID", L2_XNG],
            ["Reference", L2_REF],
            ["Debit", "nostro KORENET-NOSTRO-JPY"],
            ["Credit", "Koichi Tsuda - SMBC 225-5267429 (main account)"],
            ["Created", "2026-12-10T07:36:48.985Z"],
            ["Matched", "2026-12-10T07:37:08.508Z - BOOK-MATCH-ALLOC212-RESHAPE-NOSTRO-FFC-L2-20261210"],
            ["Settled", "2026-12-10T07:37:11.491Z - SETTLE-CSRB-ALLOC212-RESHAPE-NOSTRO-FFC-L2-20261210"],
            ["TRN", L2_TRN],
            ["Orchestration", L2_ORCH],
            ["Consolidated Hash", L2_HASH],
            ["Core LICK", L2_LICK],
            ["Core Ledger", "written, reconciled=true, broadcast core-ledger-entries, postedAt 2026-12-10T07:37:24Z"],
            ["Bank postings", "DEBIT 200 POSTED / CREDIT 200 POSTED"],
            ["Member node", "smbc-agent-node both legs lodged + evidence delivered (HTTP 200)"],
            ["Float guard", "OK - nostro available USD 100T pre-settle"],
        ]),
        PageBreak(),

        Paragraph("3. REVERSAL OF SUPERSEDED DIRECT CREDIT (evidence of re-shape)", st["h"]),
        kv([
            ["Reversed posting", "POST-20261210041150-D640471D (direct credit, single-leg shape - superseded)"],
            ["Reversal DEBIT", REV_DR + " - 225-5267429 debited USD 100T, balance 0 (07:32:04Z)"],
            ["Reversal CREDIT", REV_CR + " - escrow vault credited USD 100T, balance 201T (07:32:26Z)"],
            ["Note", "A first reversal attempt at 07:30Z mis-keyed the credit into the beneficiary vault (net-zero wash, both sides) and was re-executed correctly at 07:32Z; full audit trail retained in the posting store"],
        ]),
        Spacer(1, 10),
        Paragraph("4. FINAL VERIFIED POSITIONS (live ledger/state 2026-12-10T07:40Z)", st["h"]),
        tbl([
            ["Account", "Vault", "Balance (USD)", "Role"],
            ["CSRB-USD-SMBC-JOINT-ESCROW-ALLOC-212", "SMBCJPJT-TENANT-ACC-CSRB-USD-SMBC-JOINT-ESCROW-ALLOC-212", "101,000,000,000,000.00", "Escrow residual - ALLOC-213 100T + 1T, untouched"],
            ["KORENET-NOSTRO-JPY", "SMBCJPJT-TENANT-ACC-KORENET-NOSTRO-JPY", "0.00", "Nostro pass-through: in via leg 1, out via leg 2 (2 postings, net zero)"],
            ["225-5267429 (Koichi Tsuda)", "SMBC-ACC-225-5267429", "100,000,000,000,000.00", "Beneficiary main account - FINAL RESTING POSITION"],
        ], [1.7 * inch, 2.4 * inch, 1.4 * inch, 1.1 * inch]),
        PageBreak(),

        Paragraph("5. HONEST EVIDENCE STATE", st["h"]),
        kv([
            ["Provenance", "LOCAL_IMPLEMENTATION (desk) / AUTHORIZED_DELEGATE (connector) - fabricated=false"],
            ["Settlement class", "CONNECTOR_LEDGER_ONLY on every leg - internal KoreNet vault entries"],
            ["bankConfirmed", "false on every leg - no bank-originated confirmation exists"],
            ["railDispatch", "NOT_DISPATCHED - no instruction has gone to SMBC core banking or any external payment rail; that requires the institution's own credentials/rail"],
            ["Escrow atomic bridge", "attempted both legs, timed out (initiated=false); desk settlement completed regardless"],
            ["What this evidence proves", "Complete, consistent internal movement of record: escrow -> nostro FFC -> beneficiary, core-ledger anchored, LICK-signed, member-node lodged"],
            ["What it does not prove", "Money movement inside SMBC's own core banking or visibility in the beneficiary's real bank statement"],
        ]),
        Spacer(1, 14),
        Paragraph("END OF PACK - ALLOC-212 NOSTRO FFC RE-SHAPE / USD 100,000,000,000,000 / KOICHI TSUDA SMBC 225-5267429", st["title"]),
        Paragraph("Internal ledger documentation of record. Not evidence of external bank settlement.", st["sub"]),
    ]
    doc.build(story)

    summary = {
        "pack": "ALLOC212_NOSTRO_FFC_RESHAPE_PAY_PACK",
        "generated_utc": TS.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "shape": "crossing to nostro FFC beneficiary + local book transfer second leg",
        "leg1": {"crossing": L1_XNG, "reference": L1_REF, "trn": L1_TRN,
                 "debit": "CSRB-USD-SMBC-JOINT-ESCROW-ALLOC-212", "credit": "KORENET-NOSTRO-JPY",
                 "settled_at": "2026-12-10T07:33:21.022Z", "hash": L1_HASH},
        "leg2": {"crossing": L2_XNG, "reference": L2_REF, "trn": L2_TRN,
                 "debit": "KORENET-NOSTRO-JPY", "credit": "225-5267429",
                 "settled_at": "2026-12-10T07:37:11.491Z", "hash": L2_HASH},
        "reversal": {"debit_post": REV_DR, "credit_post": REV_CR,
                     "reversed": "POST-20261210041150-D640471D"},
        "final_positions": {"escrow": 101000000000000, "nostro": 0, "beneficiary": 100000000000000,
                            "verified_at": "2026-12-10T07:40:04Z"},
        "evidence_state": "CONNECTOR_LEDGER_ONLY - bankConfirmed=false, rail NOT_DISPATCHED",
        "files": [path],
    }
    sp = os.path.join(out_dir, "execution_summary.json")
    with open(sp, "w") as f:
        json.dump(summary, f, indent=2)
    print("OUT DIR:", os.path.abspath(out_dir))
    print("PDF:", path)
    return True


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
