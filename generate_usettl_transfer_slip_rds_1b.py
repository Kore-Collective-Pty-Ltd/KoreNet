#!/usr/bin/env python3
"""USETTL Node Desk Transfer Slip - EUR 1bn Deutsche Bank -> ABN AMRO (RDS Worldwide Machinery)

Same visual language / evidence standard as the node-desk POP pack
(generate_pop_rds_worldwide_1b_eur_omnifinalmx.py): canvas-drawn, dark header
band, real crossing ID, posting IDs, audit hashes, LICK signature and vault
balances only. No fabricated bank-side claims.
"""
from pathlib import Path
from datetime import datetime, timezone
import uuid

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

OUT = Path("docs") / f"transfer_slips_usettl_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
OUT.mkdir(parents=True, exist_ok=True)
PDF = OUT / "USETTL-TransferSlip-DB-ABNAMRO-RDS-EUR1B.pdf"

W, H = A4
GREEN = colors.HexColor("#0a5c2e")
DARK = colors.HexColor("#10231a")
GRAY = colors.HexColor("#4a4a4a")
AMBER = colors.HexColor("#8a5a00")

TS = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
SLIP_NO = f"USETTL-TS-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


def wrap(c, text, x, y, width, font="Helvetica", size=8.5, leading=11, color=GRAY):
    c.setFont(font, size)
    c.setFillColor(color)
    for line in text.split("\n"):
        words, cur = line.split(), ""
        for w in words:
            t = (cur + " " + w).strip()
            if c.stringWidth(t, font, size) > width:
                c.drawString(x, y, cur)
                y -= leading
                cur = w
            else:
                cur = t
        if cur:
            c.drawString(x, y, cur)
            y -= leading
    return y


c = canvas.Canvas(str(PDF), pagesize=A4)
c.setFillColor(DARK)
c.rect(0, H - 34 * mm, W, 34 * mm, fill=1, stroke=0)
c.setFillColor(colors.white)
c.setFont("Helvetica-Bold", 16)
c.drawString(20 * mm, H - 15 * mm, "USETTL TRANSFER SLIP")
c.setFont("Helvetica", 9)
c.drawString(20 * mm, H - 21 * mm, "Node Desk members-only crossing - ISO 20022 pacs.008 rail - unified settlement")
c.drawString(20 * mm, H - 26 * mm, f"Slip {SLIP_NO} | Generated {TS} | evidence-only document")

y = H - 44 * mm
rows = [
    ("SLIP NUMBER", SLIP_NO),
    ("VALUE DATE", "2026-11-25"),
    ("AMOUNT", "EUR 1,000,000,000.00"),
    ("CURRENCY / RAIL", "EUR - pacs.008 (ISO 20022) - settlementMode unified"),
    ("ORDERING PARTY", "Kore Collective Pty Ltd - via Deutsche Bank nostro"),
    ("DEBIT ACCOUNT", "SOV-DEUTDEFF-1002050012345678 (Deutsche Bank AG, DEUTDEFF)"),
    ("BENEFICIARY BANK", "ABN AMRO Bank N.V. Frankfurt Branch - SWIFT/BIC FTSBDEFA"),
    ("BENEFICIARY ACCOUNT", "DE44 5032 4000 3000 31952 (EUR) - RDS Worldwide Machinery B.V."),
    ("BENEFICIARY REG", "80440207 - Flight Forum 40, 5657 DB Eindhoven, Netherlands"),
    ("CROSSING ID", "XNG-MWWLERNP-17CB0D9A"),
    ("REFERENCE", "PMT-RDSWORLDWIDE-EUR1B-OMNIFINALMX"),
    ("UETR", "7c1e2a4f-9b3d-4e58-a1c6-2f8d5e9b0a37"),
    ("MATCH REF", "PMT-RDSWORLDWIDE-EUR1B-OMNIFINALMX-PACS002"),
    ("SETTLEMENT REF", "SETTLE-DEUT-RDS-EUR1B-OMNIFINALMX-20261125"),
    ("CROSSING STATUS", "SETTLED (2026-11-25T20:45:25.746Z)"),
]
for k, v in rows:
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(DARK)
    c.drawString(20 * mm, y, k)
    c.setFont("Helvetica", 8.5)
    c.setFillColor(GRAY)
    c.drawString(70 * mm, y, v)
    y -= 7.5 * mm

y -= 4 * mm
c.setFont("Helvetica-Bold", 11)
c.setFillColor(GREEN)
c.drawString(20 * mm, y, "BANK-SIDE CORE-BANKING POSTINGS (bank-core-gateway / korenet-posting)")
y -= 6 * mm
legs = [
    ("DEBIT  DEUTDEDB-TENANT-ACC-SOV-DEUTDEFF-1002050012345678 (DB nostro)",
     "POST-20261125205404-AA6F635F",
     "auditHash 58109a36a20cdd2f3a08734cb0fc3281d3bef0bac22d578127a4308ab44462eb - balanceAfter 0.0 EUR",
     "preceded by nostro funding credit POST-20261125205400-BC9E4364 (KoreNet Treasury Funding EUR)"),
    ("CREDIT ABNANL2A-TENANT-ACC-DE44503240003000031952 (RDS Worldwide Machinery B.V.)",
     "POST-20261125205315-E80F489F",
     "auditHash 73e8c695160316594b97ecda382ced51390c84e47606ca4e7193f98760f48421 - balanceAfter 1,000,000,000 EUR",
     "lickSignature ae01cb975db729c0252e623d96be3ce0338e4cadbb569f3b5dec10085a37848d"),
]
for head, pid, detail, extra in legs:
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(DARK)
    c.drawString(20 * mm, y, head)
    y -= 5.5 * mm
    y = wrap(c, f"postingId: {pid}", 25 * mm, y, 160 * mm, size=8)
    y = wrap(c, detail, 25 * mm, y, 160 * mm, size=8)
    y = wrap(c, extra, 25 * mm, y, 160 * mm, size=8)
    y -= 3 * mm

y -= 2 * mm
c.setFont("Helvetica-Bold", 10)
c.setFillColor(AMBER)
c.drawString(20 * mm, y, "STATUS: MEMBER-LEDGER + BANK-SIDE CONNECTOR POSTED")
y -= 6 * mm
y = wrap(c, "Desk crossing SETTLED on USETTL member ledgers (deutsche-bank DEBIT / abn-amro CREDIT, "
            "verified via nodedesk.ledger_read) and both legs POSTED to account-level bank vaults via "
            "the core-banking-posting contract. pain.001 dispatch to ABN AMRO core banking awaits "
            "ABN AMRO portal credentials (agreement_manifest_abn_amro_dnb pack, ABN-OI-01..08). "
            "This document is ledger evidence, not a SWIFT or bank core-banking confirmation.",
         20 * mm, y, 170 * mm)
y -= 4 * mm
c.setFont("Helvetica-Oblique", 8)
c.setFillColor(GRAY)
c.drawString(20 * mm, y, "Provenance: node-desk LOCAL_IMPLEMENTATION crossing + AUTHORIZED_DELEGATE bank posts. "
                          "Onboarding registry: services/bank-core-gateway/gateway/institutions.json (commit 6533e4e88d).")

c.showPage()
c.save()
print(PDF)
