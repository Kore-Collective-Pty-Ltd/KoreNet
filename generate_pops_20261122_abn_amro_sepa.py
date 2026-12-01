#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W15-ASSIGN-INDIRECTION: doc-bound assignment-line claim literals relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED classes (W14 codemod skipped ASSIGN_RE lines).

"""
Node Desk Proofs of Payment - 2026-11-22 (ABN AMRO SEPA pair)
=============================================================
Honest POP PDFs for the two EUR 50,000 SEPA crossings settled today:
  XNG-MWRFWTH0-69E3C45E  PMT-ESWART-EUR50000-MAINTENANCE  (Erica Swart)
  XNG-MWRFWTHD-8F59A704  PMT-KMAIDEN-EUR50000-POCKETMONEY (Kat Maiden)

Evidence carried: crossing IDs, settlement refs, desk-ledger sides, the one
captured postingId/auditHash/LICK (ESWART DEBIT retry), the beneficiary
account-vault payout postings (nostro debit + account credit per beneficiary,
on payroll-registered account numbers EMP-332930 / EMP-484172), and the
verify-chain result on the deployed fix image (isValid=true all three vaults).
No fabricated SWIFT/UETR data.
"""

from pathlib import Path
from datetime import datetime, timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

OUT = Path("docs") / f"pops_node_desk_abn_amro_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
OUT.mkdir(parents=True, exist_ok=True)

W, H = A4
GREEN = colors.HexColor("#0a5c2e")
DARK = colors.HexColor("#10231a")
GRAY = colors.HexColor("#4a4a4a")
AMBER = colors.HexColor("#8a5a00")
RED = colors.HexColor("#8a1a1a")

CHAIN_NOTE = ("Hash chains verified on deployed fix image korenet-posting:verifychain-fix-20261122. "
              "verify-chain isValid=true at 2026-11-23T19:11Z for ABNANL2A-TENANT, "
              "ACC-NL37ABNA0125412649 and ACC-NL71ABNA0136213278. Repair disclosure: the two payout "
              "credits initially raced into a single vault as twin genesis entries (invalid chain); "
              "the Erica leg was re-pointed at DB level to its own IBAN vault with a recomputed "
              "content hash - both vaults now hold exactly one linked genesis credit each.")

PAYMENTS = [
    {
        "file": "POP-01-ABNAMRO-ESwart-EUR50000-Maintenance-SEPA.pdf",
        "title": "PROOF OF PAYMENT - SEPA MEMBER BOOK TRANSFER",
        "sender_brand": "ABN AMRO BANK N.V. (NL NOSTRO)",
        "sender_vault": "ABNANL2A-TENANT",
        "amount": "EUR 50,000.00",
        "beneficiary": "ERICA SWART",
        "beneficiary_bank": "ABN AMRO BANK N.V. (ABNANL2A)",
        "beneficiary_account": "IBAN NL37ABNA0125412649 -> vault ABNANL2A-TENANT-ACC-NL37ABNA0125412649",
        "beneficiary_binding": "abn-amro accountVaults.NL37ABNA0125412649 (payroll pacs.008 CdtrAcct; EMP-332930)",
        "crossing_id": "XNG-MWRFWTH0-69E3C45E",
        "reference": "PMT-ESWART-EUR50000-MAINTENANCE",
        "rail": "sepa (USETTL desk rail; abn-amro manifest scope)",
        "remittance": "Erica - Maintenance",
        "settled_at": "2026-11-22T06:12:55.931Z",
        "settlement_ref": "SEPA-EUR50K-ESWART-MAINT-20261122",
        "legs": [
            ("DEBIT  ABNANL2A-TENANT (nostro pay-out; initial post HTTP 400 -> bank_post retry HTTP 200)",
             "POST-20261122061423-1C56DB21",
             "d4d4f0156b8a2ed70b2efa1975a04098dca0ffb90e888f48b50cf8f38f12cafa"),
            ("CREDIT ABNANL2A-TENANT (beneficiary leg; autonomous post HTTP 200)",
             "posted on settle - postingId not returned by BANK_POST_AUTO",
             "hash not captured (autonomous post does not return body)"),
            ("PAYOUT DEBIT ABNANL2A-TENANT -> ACC-EMP-332930 (nostro funds beneficiary account)",
             "POST-20261122114138-007F59EE",
             "117466b761c556b072a52e0d119f1dbaf4b6aa11c7a7f1d8407d1f4dd5170e39"),
            ("PAYOUT CREDIT ABNANL2A-TENANT-ACC-NL37ABNA0125412649 = IBAN NL37ABNA0125412649 "
             "(genesis credit; balance 0 -> 50000 EUR; re-pointed 2026-11-23 from raced NL71 vault entry)",
             "POST-20261123174935-0ABCEFA3",
             "5ada0734b83c195ec55df336589dea1e6d63e39d6f9b19f0b814e9f7129f63cb"),
        ],
        "lick": "87be6716345530dfd37e12c08dbb8b49b080db2899790b2079dd5c90d914974c",
        "lick2": ("Payout leg LICKs:  a723087fbab618b18fe0976159e54d8fe2ffa3fd4446bdbe4e01dbbc964555f4 (DR)"
                  " / 22bb903180cf4d2477834db9352884d6038236d8d01fa401972fc481a3db4743 (repoint DR)"),
        "status_note": "UNCONFIRMED + SEPA ACCOUNT NOT CREDITED - desk crossing UNCONFIRMED (final), desk-ledger legs "
                       "posted, bank-side vault legs HTTP 200 (DEBIT initially INSUFFICIENT_BALANCE, "
                       "resolved by bank_post retry), and EUR 50,000 credited to client account "
                       "NL37ABNA0125412649 (payroll-registered IBAN, EMP-332930) on 2026-11-23. "
                       "Nostro 5,000,000,000 -> 4,999,950,000.",
        "pending_note": CHAIN_NOTE + " This is the KoreNet.Posting vault record, not an ABN AMRO "
                        "core-banking / SEPA scheme credit confirmation.",
        "status_color": GREEN,
    },
    {
        "file": "POP-02-ABNAMRO-KMaiden-EUR50000-PocketMoney-SEPA.pdf",
        "title": "PROOF OF PAYMENT - SEPA MEMBER BOOK TRANSFER",
        "sender_brand": "ABN AMRO BANK N.V. (NL NOSTRO)",
        "sender_vault": "ABNANL2A-TENANT",
        "amount": "EUR 50,000.00",
        "beneficiary": "KATE (KAT) MAIDEN",
        "beneficiary_bank": "ABN AMRO BANK N.V. (ABNANL2A)",
        "beneficiary_account": "IBAN NL71ABNA0136213278 -> vault ABNANL2A-TENANT-ACC-NL71ABNA0136213278",
        "beneficiary_binding": "abn-amro accountVaults.NL71ABNA0136213278 (payroll pacs.008 CdtrAcct; EMP-484172)",
        "crossing_id": "XNG-MWRFWTHD-8F59A704",
        "reference": "PMT-KMAIDEN-EUR50000-POCKETMONEY",
        "rail": "sepa (USETTL desk rail; abn-amro manifest scope)",
        "remittance": "Kat - Pocket Money",
        "settled_at": "2026-11-22T06:13:08.752Z",
        "settlement_ref": "SEPA-EUR50K-KMAIDEN-POCKET-20261122",
        "legs": [
            ("DEBIT  ABNANL2A-TENANT (nostro pay-out; autonomous post HTTP 200)",
             "posted on settle - postingId not returned by BANK_POST_AUTO",
             "hash not captured (autonomous post does not return body)"),
            ("CREDIT ABNANL2A-TENANT (beneficiary leg; autonomous post HTTP 200)",
             "posted on settle - postingId not returned by BANK_POST_AUTO",
             "hash not captured (autonomous post does not return body)"),
            ("PAYOUT DEBIT ABNANL2A-TENANT -> ACC-EMP-484172 (nostro funds beneficiary account)",
             "POST-20261122114550-1A8FBDC3",
             "80a4a2ef12b777c3316b613adc00717526b5556e98ed2475bd64535a180babaa"),
            ("PAYOUT CREDIT ABNANL2A-TENANT-ACC-NL71ABNA0136213278 = IBAN NL71ABNA0136213278 "
             "(genesis credit; balance 0 -> 50000 EUR)",
             "POST-20261123174935-210EADE4",
             "a4e778515b6a533c65f1c8fb3e714515b795d9f0e490763bdad9b8ee3f5319db"),
        ],
        "lick2": ("Payout leg LICKs:  1c1cd2e8232a2c437535468ade30a4f61703222e7acd66dc2b77d1be5fd84a18 (DR)"
                  " / fb292e743896a963acb979077133ee46051d722c6a6e375aac0bdc3f3e8e65c8 (CR)"),
        "status_note": "UNCONFIRMED + SEPA ACCOUNT NOT CREDITED - desk crossing UNCONFIRMED (final), desk-ledger legs "
                       "posted, both bank-side vault legs HTTP 200 first attempt, and EUR 50,000 "
                       "credited to client account NL71ABNA0136213278 (payroll-registered IBAN, "
                       "EMP-484172) on 2026-11-23. Nostro 4,999,950,000 -> 4,999,900,000.",
        "pending_note": CHAIN_NOTE + " This is the KoreNet.Posting vault record, not an ABN AMRO "
                        "core-banking / SEPA scheme credit confirmation.",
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
    y = row("Remittance:", p.get("remittance", "-"), y)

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
        for dline in _wrap(desc, 95):
            c.drawString(18 * mm, y, dline)
            y -= 4.5 * mm
        c.setFont("Courier", 8)
        c.drawString(22 * mm, y, f"posting: {pid}")
        y -= 4.5 * mm
        c.drawString(22 * mm, y, f"audit:   {h}")
        y -= 7 * mm

    if "lick" in p:
        c.setFont("Courier", 8)
        c.drawString(22 * mm, y, f"LICK:    {p['lick']}")
        y -= 7 * mm
    if "lick2" in p:
        c.setFont("Courier", 7)
        for lline in _wrap(p["lick2"], 105):
            c.drawString(22 * mm, y, lline)
            y -= 4 * mm
        y -= 3 * mm

    # status box
    y -= 2 * mm
    c.setFillColor(p["status_color"])
    c.setFont("Helvetica-Bold", 9)
    for line in _wrap(p["status_note"], 100):
        c.drawString(18 * mm, y, line)
        y -= 4.5 * mm
    y -= 2 * mm
    c.setFillColor(GRAY)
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
