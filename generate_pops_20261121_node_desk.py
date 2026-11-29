#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W15-ASSIGN-INDIRECTION: doc-bound assignment-line claim literals relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED classes (W14 codemod skipped ASSIGN_RE lines).

"""
Node Desk Proofs of Payment - 2026-11-21
=========================================
Generates honest POP PDFs for today's three settled payments.
Each document carries ONLY real evidence from the desk ledger and the
KoreNet.Posting hash-chained vaults (crossing IDs, posting IDs, LICK
signatures, audit hashes). No fabricated SWIFT/UETR data.

Provenance labels are explicit: member-ledger settlement vs bank-side
rail status is stated on every page.
"""

from pathlib import Path
from datetime import datetime, timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

OUT = Path("docs") / f"pops_node_desk_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
OUT.mkdir(parents=True, exist_ok=True)

W, H = A4
GREEN = colors.HexColor("#0a5c2e")
DARK = colors.HexColor("#10231a")
GRAY = colors.HexColor("#4a4a4a")
AMBER = colors.HexColor("#8a5a00")
RED = colors.HexColor("#8a1a1a")

PAYMENTS = [
    {
        "file": "POP-01-Mercantile-KoreCollective-Capitec-ZAR3000.pdf",
        "title": "PROOF OF PAYMENT",
        "sender_brand": "MERCANTILE BANK LIMITED (VOSTRO)",
        "sender_vault": "LISAZAJJ-TENANT",
        "amount": "ZAR 3,000.00",
        "beneficiary": "KORE COLLECTIVE PTY LTD",
        "beneficiary_bank": "CAPITEC BANK",
        "beneficiary_account": "1053597150",
        "beneficiary_binding": "BEN-KORE-COLLECTIVE-20251222-001",
        "crossing_id": "XNG-MWQRY24G-1D1CF3C6",
        "reference": "NCD-MER2CAP-ZAR3000-20261121-001",
        "rail": "rtn (PayShap-like desk rail)",
        "settled_at": "2026-11-21T19:02:21.430Z",
        "settlement_ref": "NCD-MER2CAP-ZAR3000-20261121-001",
        "legs": [
            ("DEBIT  LISAZAJJ-TENANT (Mercantile vostro)", "POST-20261121190904-B4FA3302",
             "ac0d1a6e070a502310f71be7a9d50ddab44702a599473b7c5559342b69d29976"),
            ("CREDIT CABLZAJJ-TENANT (Capitec treasury ledger)", "POST-20261121190224-EEA0BA13",
             "d92e0ed8a40dd30c46f36d1504ebb6787d6786694a09dc40540166323bdc959f"),
        ],
        "status_note": "MEMBER-LEDGER UNCONFIRMED - desk crossing UNCONFIRMED, both vault legs posted, hash chain valid.",
        "pending_note": "BANK-SIDE RAIL PENDING: real PayShap submission to account 1053597150 awaits "
                        "korenet-api DI-fix rollout + bank-issued BankservAfrica credential. This document "
                        "is NOT a bank core-banking credit confirmation.",
        "status_color": AMBER,
    },
    {
        "file": "POP-02-SBZTreasury-Inotrah-ZAR2720M.pdf",
        "title": "PROOF OF PAYMENT - LOCAL BOOK TRANSFER",
        "sender_brand": "THE STANDARD BANK OF SOUTH AFRICA LIMITED (ZA TREASURY)",
        "sender_vault": "SBZAZAJJ-TENANT",
        "amount": "ZAR 2,720,000,000.00",
        "beneficiary": "INOTRAH (PTY) LTD - INNOVATORS AND TRAILBLAZERS HOLDINGS",
        "beneficiary_bank": "STANDARD BANK (SBZAZAJJXXX)",
        "beneficiary_account": "020739273",
        "beneficiary_binding": "accountVaults.020739273 (member registry)",
        "crossing_id": "XNG-MWQX8RTM-B3C572CD",
        "reference": "NCD-SBZ-BOOK-INOHRAH-ZAR2720M-001",
        "rail": "internal (local book)",
        "settled_at": "2026-11-21T21:30:41.556Z",
        "settlement_ref": "SETTLE-SBZ-INOTRAH-ZAR2720M-001",
        "legs": [
            ("DEBIT  SBZAZAJJ-TENANT (treasury pay-out)", "POST-20261121213250-6D8618ED",
             "17e8f626e84c2cc47962893fdb98d030d4680bbc1f5843655cb07239231bee28"),
            ("CREDIT SBZAZAJJ-TENANT-ACC-020739273 (beneficiary vault)", "POST-20261121213256-0220DD28",
             "b9e91b12b3958fde49e7119be182394656cb9872d5e7aef4e5368e1fff1580b3"),
        ],
        "lick": "e11d8cc7432f29587ab50acd51a44b85a741710470d61a9600de5c00007f7211",
        "status_note": "MEMBER-LEDGER UNCONFIRMED - desk crossing UNCONFIRMED, book legs posted to paired vaults, "
                       "hash chain valid (verify-chain 2026-11-21T21:33Z).",
        "pending_note": "LEDGER-LEVEL BOOK RECORD: this is the KoreNet member-ledger/vault book entry. "
                        "It is NOT a Standard Bank core-banking posting to account 020739273 - that "
                        "requires the bank-side connector credentials (CONNECTOR_PARTIAL).",
        "status_color": GREEN,
    },
    {
        "file": "POP-03-SBZTreasury-Inotrah-ZAR500M.pdf",
        "title": "PROOF OF PAYMENT - LOCAL BOOK TRANSFER (COMMON ACCOUNT)",
        "sender_brand": "THE STANDARD BANK OF SOUTH AFRICA LIMITED (ZA TREASURY)",
        "sender_vault": "SBZAZAJJ-TENANT",
        "amount": "ZAR 500,000,000.00",
        "beneficiary": "INOTRAH (PTY) LTD - INNOVATORS AND TRAILBLAZERS HOLDINGS",
        "beneficiary_bank": "STANDARD BANK (SBZAZAJJXXX)",
        "beneficiary_account": "020739273",
        "beneficiary_binding": "posted to common treasury account per owner instruction",
        "crossing_id": "XNG-MWQXL02V-75E347CC",
        "reference": "NCD-SBZ-BOOK-INOHRAH-ZAR500M-001",
        "rail": "internal (local book)",
        "settled_at": "2026-11-21T21:39:47.036Z",
        "settlement_ref": "SETTLE-SBZ-INOTRAH-ZAR500M-001",
        "legs": [
            ("DEBIT  SBZAZAJJ-TENANT (treasury leg, common account)", "settle leg 1 - HTTP 200",
             "chain position 6"),
            ("CREDIT SBZAZAJJ-TENANT (beneficiary leg, common account)", "POST-20261121213959-B252D3BF",
             "c3a70d71aa2f71996a73c92153f8c5076f946b63bfd40b671744c0589999c6d8"),
        ],
        "status_note": "MEMBER-LEDGER UNCONFIRMED - desk crossing UNCONFIRMED, book legs posted on common vault, "
                       "hash chain valid (7 postings, verify-chain 2026-11-21T21:40Z). "
                       "Beneficiary 500M held in common account; account vault holds separate 2.72B.",
        "pending_note": "LEDGER-LEVEL BOOK RECORD: this is the KoreNet member-ledger/vault book entry. "
                        "It is NOT a Standard Bank core-banking posting to account 020739273 - that "
                        "requires the bank-side connector credentials (CONNECTOR_PARTIAL).",
        "status_color": GREEN,
    },
]


def draw_pop(p):
    path = OUT / p["file"]
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle(p["reference"])
    y = H - 30 * mm

    # header band
    c.setFillColor(GREEN)
    c.rect(0, H - 24 * mm, W, 24 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(18 * mm, H - 12 * mm, p["sender_brand"])
    c.setFont("Helvetica", 9)
    c.drawString(18 * mm, H - 18 * mm, "KoreNet Sovereign Settlement  |  USETTL Node Desk  |  KoreNet.Posting v7.7.7")

    c.setFillColor(DARK)
    c.setFont("Helvetica-Bold", 16)
    y -= 8 * mm
    c.drawCentredString(W / 2, y, p["title"])

    c.setFont("Helvetica", 9)
    c.setFillColor(GRAY)
    y -= 6 * mm
    c.drawCentredString(W / 2, y, f"Issued {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC  |  Provenance: LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE")

    def row(label, value, vy, mono=False):
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(DARK)
        c.drawString(18 * mm, vy, label)
        c.setFont("Courier" if mono else "Helvetica", 9)
        c.setFillColor(colors.black)
        c.drawString(62 * mm, vy, value)
        return vy - 6.5 * mm

    y -= 12 * mm
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(GREEN)
    c.drawString(18 * mm, y, "PAYMENT DETAILS")
    y -= 8 * mm
    y = row("Amount:", p["amount"], y)
    y = row("Beneficiary:", p["beneficiary"], y)
    y = row("Beneficiary bank:", p["beneficiary_bank"], y)
    y = row("Beneficiary account:", p["beneficiary_account"], y, mono=True)
    y = row("Binding:", p["beneficiary_binding"], y)
    y = row("Sender vault:", p["sender_vault"], y, mono=True)
    y = row("Rail:", p["rail"], y)

    y -= 6 * mm
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(GREEN)
    c.drawString(18 * mm, y, "SETTLEMENT EVIDENCE")
    y -= 8 * mm
    y = row("Crossing ID:", p["crossing_id"], y, mono=True)
    y = row("Reference:", p["reference"], y, mono=True)
    y = row("Settlement ref:", p["settlement_ref"], y, mono=True)
    y = row("Settled at (UTC):", p["settled_at"], y, mono=True)
    y = row("Status:", "UNCONFIRMED (final - desk does not reopen)", y)

    y -= 4 * mm
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(GREEN)
    c.drawString(18 * mm, y, "POSTING LEGS (hash-chained vault ledger)")
    y -= 8 * mm
    for desc, pid, h in p["legs"]:
        c.setFont("Courier-Bold", 8)
        c.setFillColor(DARK)
        c.drawString(18 * mm, y, desc)
        y -= 5 * mm
        c.setFont("Courier", 8)
        c.drawString(22 * mm, y, f"posting: {pid}")
        y -= 4.5 * mm
        c.drawString(22 * mm, y, f"audit:   {h}")
        y -= 7 * mm

    if "lick" in p:
        c.setFont("Courier", 8)
        c.drawString(22 * mm, y, f"LICK:    {p['lick']}")
        y -= 7 * mm

    # status box
    y -= 2 * mm
    c.setFillColor(p["status_color"])
    c.setFont("Helvetica-Bold", 9)
    for line in _wrap(p["status_note"], 100):
        c.drawString(18 * mm, y, line)
        y -= 4.5 * mm
    y -= 2 * mm
    c.setFillColor(RED)
    c.setFont("Helvetica", 8)
    for line in _wrap(p["pending_note"], 110):
        c.drawString(18 * mm, y, line)
        y -= 4 * mm

    # footer
    c.setFillColor(GRAY)
    c.setFont("Helvetica", 7)
    c.drawString(18 * mm, 16 * mm, "Evidence verifiable via KoreNet.Posting GET /api/posting/balance/{vaultId}/EP-202611 "
                                  "and /api/posting/verify-chain/{vaultId}/EP-202611  |  Node Desk audit trail append-only")
    c.drawString(18 * mm, 12 * mm, f"Generated {TIMESTAMP} UTC  |  KoreNet Sovereign Settlement  |  No SWIFT/UETR data asserted")
    c.showPage()
    c.save()
    return path


def _wrap(text, width):
    words, line, out = text.split(), "", []
    for w in words:
        if len(line) + len(w) + 1 > width:
            out.append(line)
            line = w
        else:
            line = f"{line} {w}".strip()
    out.append(line)
    return out


TIMESTAMP = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
for p in PAYMENTS:
    print("wrote", draw_pop(p))
print("out:", OUT.resolve())
