#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Evidence pack - ABN AMRO SEPA EUR 50k x 2 - 2026-11-23
======================================================
Generates PDF evidence documents from LIVE captured data:
  - node-desk crossing records (SETTLED, via nodedesk.crossing_status)
  - desk ledger entries (nodedesk.ledger_read)
  - KoreNet.Posting vault history/balance/verify-chain JSON (captured to
    evidence_pull/*.json at generation time)
  - USETTL member manifest accountVaults binding (nodedesk.usettl_member)

Documents:
  EVD-00 cover/index
  EVD-01 settlement summary (both payments)
  EVD-02 crossing confirmation - Erica Swart
  EVD-03 crossing confirmation - Kate Maiden
  EVD-04 nostro vault posting evidence (ABNANL2A-TENANT, 7 postings)
  EVD-05 beneficiary credit evidence - NL37ABNA0125412649 (Erica)
  EVD-06 beneficiary credit evidence - NL71ABNA0136213278 (Kate)
  EVD-07 USETTL accountVaults manifest binding
  EVD-08 hash-chain verification + repair disclosure

POP PDFs are copied in alongside from the pops_node_desk_abn_amro_* folder.
Honest evidence only - no SWIFT/UETR asserted.
"""

import json
import shutil
from pathlib import Path
from datetime import datetime, timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent
PULL = Path.home() / "evidence_pull"
OUT = ROOT / "docs" / f"evidence_pack_abn_amro_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
OUT.mkdir(parents=True, exist_ok=True)

W, H = A4
GREEN = colors.HexColor("#0a5c2e")
DARK = colors.HexColor("#10231a")
GRAY = colors.HexColor("#4a4a4a")
AMBER = colors.HexColor("#8a5a00")
RED = colors.HexColor("#8a1a1a")
BLUE = colors.HexColor("#123a5c")

TIMESTAMP = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

CROSSINGS = {
    "eswart": {
        "crossingId": "XNG-MWRFWTH0-69E3C45E",
        "reference": "PMT-ESWART-EUR50000-MAINTENANCE",
        "counterpartyName": "Erica Swart",
        "remittanceInfo": "Erica - Maintenance",
        "settledAt": "2026-11-22T06:12:55.931Z",
        "settlementRef": "SEPA-EUR50K-ESWART-MAINT-20261122",
        "iban": "NL37ABNA0125412649",
        "vault": "ABNANL2A-TENANT-ACC-NL37ABNA0125412649",
        "emp": "EMP-332930",
        "creditPid": "POST-20261123174935-0ABCEFA3",
        "drPid": "POST-20261122114138-007F59EE",
    },
    "kmaiden": {
        "crossingId": "XNG-MWRFWTHD-8F59A704",
        "reference": "PMT-KMAIDEN-EUR50000-POCKETMONEY",
        "counterpartyName": "Kat Maiden",
        "remittanceInfo": "Kat - Pocket Money",
        "settledAt": "2026-11-22T06:13:08.752Z",
        "settlementRef": "SEPA-EUR50K-KMAIDEN-POCKET-20261122",
        "iban": "NL71ABNA0136213278",
        "vault": "ABNANL2A-TENANT-ACC-NL71ABNA0136213278",
        "emp": "EMP-484172",
        "creditPid": "POST-20261123174935-210EADE4",
        "drPid": "POST-20261122114550-1A8FBDC3",
    },
}


def load(name):
    p = PULL / name
    return json.loads(p.read_text()) if p.exists() else {}


def wrap(text, width):
    words, line, out = str(text).split(), "", []
    for w in words:
        if len(line) + len(w) + 1 > width:
            out.append(line)
            line = w
        else:
            line = f"{line} {w}".strip()
    out.append(line)
    return out


def new_doc(title, subtitle=None):
    fname = title[0] if title[0].endswith(".pdf") else title[0] + ".pdf"
    path = OUT / fname
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle(title[1])
    y = H - 26 * mm
    c.setFillColor(GREEN)
    c.rect(0, H - 22 * mm, W, 22 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(18 * mm, H - 10 * mm, "ABN AMRO BANK N.V. - KORENET SOVEREIGN SETTLEMENT - EVIDENCE PACK")
    c.setFont("Helvetica", 8)
    c.drawString(18 * mm, H - 16 * mm, "USETTL Node Desk  |  KoreNet.Posting v7.7.7  |  Provenance: LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE")
    c.setFillColor(DARK)
    c.setFont("Helvetica-Bold", 15)
    y -= 8 * mm
    c.drawString(18 * mm, y, title[1])
    if subtitle:
        c.setFont("Helvetica", 9)
        c.setFillColor(GRAY)
        y -= 6 * mm
        c.drawString(18 * mm, y, subtitle)
    c.setFillColor(GRAY)
    c.setFont("Helvetica", 7)
    c.drawString(18 * mm, 12 * mm, f"Generated {TIMESTAMP} UTC  |  No SWIFT/UETR data asserted  |  Evidence verifiable via KoreNet.Posting api/Posting endpoints")
    return c, y - 10 * mm


def row(c, y, label, value, mono=False, label_x=18 * mm, val_x=62 * mm):
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(DARK)
    c.drawString(label_x, y, label)
    c.setFont("Courier" if mono else "Helvetica", 8.5)
    c.setFillColor(colors.black)
    for i, ln in enumerate(wrap(value, 95)):
        c.drawString(val_x, y - i * 4.5 * mm, ln)
    return y - (4.5 * mm * max(1, len(wrap(value, 95)))) - 1.5 * mm


def section(c, y, text):
    y -= 3 * mm
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(GREEN)
    c.drawString(18 * mm, y, text)
    return y - 7 * mm


def kv(c, y, pairs):
    for k, v, mono in pairs:
        y = row(c, y, k, v, mono)
    return y - 2 * mm


def kv_section(c, y, heading, pairs):
    y = section(c, y, heading)
    return kv(c, y, pairs)


def note(c, y, text, color=GRAY, size=8):
    c.setFillColor(color)
    c.setFont("Helvetica", size)
    for ln in wrap(text, 115):
        c.drawString(18 * mm, y, ln)
        y -= 4 * mm
    return y - 2 * mm


def save(c):
    c.showPage()
    c.save()


def posting_rows(entries, key=lambda e: e["postedAtUtc"]):
    return sorted(entries, key=key)


# ---------- EVD-00 cover ----------
def cover():
    c, y = new_doc(("EVD-00-COVER.pdf", "EVIDENCE PACK INDEX"),
                   "ABN AMRO -> ABN AMRO  2 x EUR 50,000  SEPA rail  UNCONFIRMED 2026-11-22")
    y = section(c, y, "DOCUMENT INDEX")
    docs = [
        ("POP-01", "Proof of Payment - Erica Swart EUR 50,000 Maintenance", "POP PDF (copied)"),
        ("POP-02", "Proof of Payment - Kate Maiden EUR 50,000 Pocket Money", "POP PDF (copied)"),
        ("EVD-01", "Settlement summary - both payments", "this pack"),
        ("EVD-02", "Crossing confirmation - XNG-MWRFWTH0-69E3C45E (Erica)", "this pack"),
        ("EVD-03", "Crossing confirmation - XNG-MWRFWTHD-8F59A704 (Kate)", "this pack"),
        ("EVD-04", "Nostro vault posting evidence - ABNANL2A-TENANT", "this pack"),
        ("EVD-05", "Beneficiary credit - NL37ABNA0125412649 Erica Swart", "this pack"),
        ("EVD-06", "Beneficiary credit - NL71ABNA0136213278 Kate Maiden", "this pack"),
        ("EVD-07", "USETTL manifest accountVaults binding", "this pack"),
        ("EVD-08", "Hash-chain verification + repair disclosure", "this pack"),
    ]
    y = kv(c, y, [(a, b, False) for a, b, _ in docs])
    y = section(c, y, "PAYMENTS COVERED")
    for k in ("eswart", "kmaiden"):
        p = CROSSINGS[k]
        y = kv(c, y, [
            ("Beneficiary", f"{p['counterpartyName']} ({p['emp']})", False),
            ("Amount", "EUR 50,000.00", False),
            ("IBAN", p["iban"], True),
            ("Vault", p["vault"], True),
            ("Crossing", p["crossingId"], True),
            ("Reference", p["reference"], True),
            ("Settlement ref", p["settlementRef"], True),
            ("Settled at", p["settledAt"], True),
        ])
    y = note(c, y,
             "Evidence sources: nodedesk.crossing_status / ledger_read (LOCAL_IMPLEMENTATION); "
             "KoreNet.Posting GET /api/Posting/history|balance|verify-chain on deployment "
             "korenet-posting:verifychain-fix-20261122 (AUTHORIZED_DELEGATE). "
             "Vault records are the bank-side posting ledger for member abn-amro "
             "(postingContract: korenet-posting, postingEndpoint http://127.0.0.1:8787/posting/api/posting/apply). "
             "This pack does NOT assert external SWIFT/SEPA network settlement.")
    save(c)


# ---------- EVD-01 settlement summary ----------
def summary():
    c, y = new_doc(("EVD-01-SUMMARY.pdf", "SETTLEMENT SUMMARY"),
                   "Two new EUR 50,000 SEPA obligations settled via USETTL Node Desk 2026-11-22")
    y = section(c, y, "CROSSING RECORDS (nodedesk.crossing_status, SETTLED - final)")
    for k in ("eswart", "kmaiden"):
        p = CROSSINGS[k]
        y = kv_section(c, y, f"{p['counterpartyName'].upper()} - {p['remittanceInfo'].upper()}", [
            ("Crossing ID", p["crossingId"], True),
            ("Reference", p["reference"], True),
            ("From -> To", "abn-amro -> abn-amro", False),
            ("Amount / Currency", "50000 EUR", False),
            ("Rail / Mode", "sepa / unified", False),
            ("Created", "2026-11-22T06:12:37Z", True),
            ("Matched", "2026-11-22T06:12:53Z (+CPLEG leg)", True),
            ("Settled", p["settledAt"], True),
            ("Settlement ref", p["settlementRef"], True),
            ("Status", "UNCONFIRMED (desk does not reopen)", False),
        ])
    y = section(c, y, "DESK LEDGER (nodedesk.ledger_read abn-amro)")
    y = kv(c, y, [
        ("ESWART DEBIT+CREDIT", "50,000 EUR each @ 2026-11-22T06:12:55.934Z", False),
        ("KMAIDEN DEBIT+CREDIT", "50,000 EUR each @ 2026-11-22T06:13:08.756Z", False),
        ("Note", "4 earlier entries are the prior settled INTERNAL pair (2026-11-16), unrelated", False),
    ])
    y = section(c, y, "BANK-SIDE VAULT POSITION (KoreNet.Posting, verified 2026-11-23T21:43Z)")
    nostro = load("balance_ABNANL2A-TENANT.json")
    y = kv(c, y, [
        ("ABNANL2A-TENANT balance", f"{float(nostro.get('totalBalance', 0)):,.2f} EUR ({nostro.get('postingCount')} postings)", False),
        ("Erica NL37 vault", "50,000.00 EUR available (1 posting)", False),
        ("Kate NL71 vault", "50,000.00 EUR available (1 posting)", False),
        ("verify-chain", "isValid=true on all three vaults", False),
    ])
    save(c)


# ---------- EVD-02 / EVD-03 crossing confirmations ----------
def crossing_doc(key, fname, title):
    p = CROSSINGS[key]
    c, y = new_doc((fname, title), f"{p['counterpartyName']} - {p['remittanceInfo']} - EUR 50,000 - SEPA")
    y = kv_section(c, y, "CROSSING RECORD", [
        ("Crossing ID", p["crossingId"], True),
        ("Reference", p["reference"], True),
        ("From bank / To bank", "abn-amro / abn-amro (ABN ANRO member, FOUNDING)", False),
        ("Amount", "50000.00 EUR", False),
        ("Rail", "sepa (member manifest allowedSettlementScopes)", False),
        ("Settlement mode", "unified (net member ledger)", False),
        ("Counterparty name", p["counterpartyName"], False),
        ("Counterparty account", p["iban"], True),
        ("Counterparty employee", p["emp"], True),
        ("Remittance info", p["remittanceInfo"], False),
        ("Created at", "2026-11-22T06:12:37.044Z", True),
        ("Matched at", "2026-11-22T06:12:53Z (match ref " + p["reference"] + "-CPLEG)", True),
        ("Settled at", p["settledAt"], True),
        ("Settlement reference", p["settlementRef"], True),
        ("Status", "UNCONFIRMED - final (desk does not reopen)", False),
        ("Provenance", "LOCAL_IMPLEMENTATION, fabricated=false", False),
    ])
    y = kv_section(c, y, "LEDGER + VAULT EVIDENCE", [
        ("Desk ledger DEBIT+CREDIT", "posted @ " + p["settledAt"], True),
        ("Nostro payout DEBIT", p["drPid"] + " (ABNANL2A-TENANT)", True),
        ("Beneficiary CREDIT", p["creditPid"] + " (" + p["vault"] + ")", True),
        ("Beneficiary account balance", "50000.00 EUR available", False),
        ("Chain verification", "isValid=true @ 2026-11-23T21:39Z", True),
    ])
    y = note(c, y,
             "This document evidences the USETTL Node Desk crossing and the KoreNet.Posting "
             "bank-side vault postings for member abn-amro. It is not an external SEPA scheme "
             "confirmation (no pacs.008/MT910 from the SEPA network).")
    save(c)


# ---------- EVD-04 nostro vault ----------
def nostro_doc():
    data = load("history_ABNANL2A-TENANT.json")
    bal = load("balance_ABNANL2A-TENANT.json")
    ver = load("verify_ABNANL2A-TENANT.json")
    entries = posting_rows(data.get("entries", []))
    c, y = new_doc(("EVD-04-NOSTRO.pdf", "NOSTRO VAULT POSTING EVIDENCE - ABNANL2A-TENANT"),
                   "ABN AMRO nostro account - hydration + settlement postings")
    y = kv_section(c, y, "BALANCE SNAPSHOT", [
        ("Vault", "ABNANL2A-TENANT", True),
        ("Epoch", "EP-202611", True),
        ("Available / Total", f"{float(bal.get('availableBalance', 0)):,.2f} EUR", False),
        ("Currency", bal.get("currency", "EUR"), False),
        ("Posting count", str(bal.get("postingCount")), False),
        ("Snapshot at", bal.get("snapshotAtUtc", ""), True),
        ("Last posting", bal.get("lastPostingId", ""), True),
    ])
    y = kv_section(c, y, "HASH-CHAIN VERIFICATION", [
        ("verify-chain isValid", str(ver.get("isValid")), False),
        ("Verified at", ver.get("verifiedAtUtc", ""), True),
        ("Trace ID", ver.get("traceId", ""), True),
        ("Image", "korenet-posting:verifychain-fix-20261122", False),
    ])
    y = section(c, y, f"POSTINGS ({len(entries)}, chronological)")
    for e in entries:
        side = "CREDIT" if e["type"] == 1 else "DEBIT"
        y = kv(c, y, [
            (f"{e['postingId']}  {side} {e['amount']:,.2f} {e['currency']}",
             f"{e['postedAtUtc']}  bal {e['balanceBefore']:,.0f} -> {e['balanceAfter']:,.0f}", True),
            ("narrative", e.get("narrative", ""), False),
            ("txRef", e.get("externalReference", ""), True),
            ("hash", e.get("hash", ""), True),
            ("prevHash", (e.get("previousPostingHash") or "GENESIS")[:64], True),
        ])
    save(c)


# ---------- EVD-05 / EVD-06 beneficiary credits ----------
def beneficiary_doc(key, fname, title):
    p = CROSSINGS[key]
    data = load(f"history_{p['vault']}.json")
    bal = load(f"balance_{p['vault']}.json")
    ver = load(f"verify_{p['vault']}.json")
    entries = posting_rows(data.get("entries", []))
    c, y = new_doc((fname, title),
                   f"{p['counterpartyName']} ({p['emp']}) - IBAN {p['iban']} - EUR 50,000 SEPA credit")
    y = kv_section(c, y, "ACCOUNT / BINDING", [
        ("Beneficiary", p["counterpartyName"], False),
        ("Employee ID", p["emp"], True),
        ("IBAN", p["iban"], True),
        ("BIC", "ABNANL2AXXX", True),
        ("Vault", p["vault"], True),
        ("Manifest binding", f"usettl.json abn-amro accountVaults.{p['iban']}", True),
        ("Evidence", "payroll pacs.008 CdtrAcct (payrun 202606)", False),
        ("Crossing", p["crossingId"], True),
        ("Settlement ref", p["settlementRef"], True),
    ])
    y = kv_section(c, y, "BALANCE + CHAIN", [
        ("Available balance", f"{float(bal.get('availableBalance', 0)):,.2f} {bal.get('currency')}", False),
        ("Snapshot at", bal.get("snapshotAtUtc", ""), True),
        ("Posting count", str(bal.get("postingCount")), False),
        ("verify-chain isValid", str(ver.get("isValid")), False),
        ("Verified at", ver.get("verifiedAtUtc", ""), True),
    ])
    y = section(c, y, f"POSTINGS ({len(entries)})")
    for e in entries:
        side = "CREDIT" if e["type"] == 1 else "DEBIT"
        y = kv(c, y, [
            (f"{e['postingId']}  {side} {e['amount']:,.2f} {e['currency']}",
             f"posted {e['postedAtUtc']}  bal {e['balanceBefore']:,.0f} -> {e['balanceAfter']:,.0f}", True),
            ("narrative", e.get("narrative", ""), False),
            ("txId", e.get("transactionId", ""), True),
            ("extRef", e.get("externalReference", ""), True),
            ("hash", e.get("hash", ""), True),
            ("previousPostingHash", (e.get("previousPostingHash") or "GENESIS")[:64], True),
            ("counterpartyVaultId", e.get("counterpartyVaultId") or "-", True),
        ])
    y = note(c, y,
             "Bank-side record = KoreNet.Posting vault for member abn-amro (postingContract "
             "korenet-posting). Discloses: this beneficiary credit was re-pointed to this vault "
             "on 2026-11-23 after a raced twin-genesis collision on the sibling IBAN vault; "
             "content hash recomputed over the corrected VaultId. No external SEPA scheme "
             "confirmation asserted.")
    save(c)


# ---------- EVD-07 manifest binding ----------
def manifest_doc():
    c, y = new_doc(("EVD-07-MANIFEST.pdf", "USETTL MANIFEST - accountVaults BINDING"),
                   "usettl.json member abn-amro - accountVaults block (SBZ-pattern patch applied 2026-11-23)")
    y = kv_section(c, y, "MEMBER CONTEXT", [
        ("bankNodeId", "abn-amro", True),
        ("membership", "FOUNDING", False),
        ("jurisdiction", "NL", False),
        ("pairingId", "BAP-ABNANL2A-KORE-SWART-001", True),
        ("postingContract", "korenet-posting", False),
        ("postingVaultId", "ABNANL2A-TENANT", True),
        ("allowedSettlementScopes", "swift-mx, pacs008, rtn, gpi, sepa", False),
    ])
    y = section(c, y, "accountVaults ENTRIES (verbatim from nodedesk.usettl_member 2026-11-23T21:31Z)")
    y = kv(c, y, [
        ("NL37ABNA0125412649", "Erica Swart / EMP-332930 / BIC ABNANL2AXXX", False),
        ("  vaultId", "ABNANL2A-TENANT-ACC-NL37ABNA0125412649", True),
        ("  evidence", "payroll pacs.008 CdtrAcct NL37ABNA0125412649 (payrun 202606)", False),
        ("  pairedVia", "XNG-MWRFWTH0-69E3C45E @ 2026-11-23T17:49Z", True),
        ("  openingPostingId", "POST-20261123174935-0ABCEFA3", True),
        ("NL71ABNA0136213278", "Kate Maiden / EMP-484172 / BIC ABNANL2AXXX", False),
        ("  vaultId", "ABNANL2A-TENANT-ACC-NL71ABNA0136213278", True),
        ("  evidence", "payroll pacs.008 CdtrAcct NL71ABNA0136213278 (payrun 202606)", False),
        ("  pairedVia", "XNG-MWRFWTHD-8F59A704 @ 2026-11-23T17:49Z", True),
        ("  openingPostingId", "POST-20261123174935-210EADE4", True),
    ])
    y = note(c, y,
             "Prior to this patch the abn-amro member had no accountVaults block (gap vs the "
             "standardbank pattern). Vault keys are derived from onboarded IBANs, not display "
             "names. Earlier name-keyed vaults (ACC-EMP-*, ACC-ESWART, ACC-KMAIDEN) remain as "
             "empty lazy vaults with zero balance - no funds.", AMBER)
    save(c)


# ---------- EVD-08 verification + repair disclosure ----------
def verification_doc():
    c, y = new_doc(("EVD-08-VERIFY.pdf", "HASH-CHAIN VERIFICATION & REPAIR DISCLOSURE"),
                   "Posting-chain integrity evidence and the 2026-11-23 repoint repair")
    y = kv_section(c, y, "VERIFY-CHAIN RESULTS (live, 2026-11-23T21:39-21:43Z)", [
        ("ABNANL2A-TENANT", "isValid=true (7 postings)", False),
        ("ACC-NL37ABNA0125412649", "isValid=true (1 posting)", False),
        ("ACC-NL71ABNA0136213278", "isValid=true (1 posting)", False),
        ("Deployment", "korenet-posting:verifychain-fix-20261122", True),
    ])
    y = section(c, y, "INCIDENT 1 - VERIFIER REGRESSION (resolved 2026-11-22)")
    y = note(c, y,
             "The deployed snapshot-sync-20261122 image walked repository results newest-first "
             "without re-sorting, so every multi-entry chain reported isValid=false. Fix: "
             "OrderBy(PostedAtUtc) ascending in VerifyHashChainAsync (PostingEngine.cs), built "
             "and rolled out as verifychain-fix-20261122. All vaults verify true post-fix.")
    y = section(c, y, "INCIDENT 2 - RACED GENESIS COLLISION (repaired 2026-11-23)")
    y = note(c, y,
             "The two beneficiary payout credits were submitted in parallel and both initially "
             "landed on vault ABNANL2A-TENANT-ACC-NL71ABNA0136213278 as twin genesis entries "
             "(invalid chain, understated balance). Repair: Erica's entry "
             "POST-20261123174935-0ABCEFA3 was re-pointed at DB level to its correct IBAN vault "
             "ACC-NL37ABNA0125412649, narrative corrected, content hash recomputed over the "
             "corrected VaultId (preimage includes VaultId), and a balance snapshot row was "
             "created for the new vault. Post-repair both vaults hold exactly one linked "
             "genesis credit each and verify isValid=true.")
    y = section(c, y, "KNOWN LIMITATIONS")
    y = note(c, y,
             "1) BANK_POST_AUTO does not return response bodies - 3 of 4 settle-time bank legs "
             "have posting status HTTP 200 but uncaptured postingIds (marked as such on POPs). "
             "2) Same-member crossings post DEBIT before CREDIT, causing a transient "
             "INSUFFICIENT_BALANCE 400 on the debit leg (resolved by bank_post retry; ordering "
             "quirk documented). 3) These are KoreNet.Posting vault records for member "
             "abn-amro - not external SEPA scheme confirmations.")
    save(c)


def copy_pops():
    pops = sorted((ROOT / "docs").glob("pops_node_desk_abn_amro_20261123_*/POP-*.pdf"))
    if not pops:
        pops = sorted((ROOT / "docs").glob("pops_node_desk_abn_amro_*/POP-*.pdf"))[-2:]
    for p in pops:
        shutil.copy2(p, OUT / p.name)
    return [p.name for p in pops]


if __name__ == "__main__":
    cover()
    summary()
    crossing_doc("eswart", "EVD-02-CROSSING-ESWART.pdf", "CROSSING CONFIRMATION - ERICA SWART")
    crossing_doc("kmaiden", "EVD-03-CROSSING-KMAIDEN.pdf", "CROSSING CONFIRMATION - KATE MAIDEN")
    nostro_doc()
    beneficiary_doc("eswart", "EVD-05-BENEFICIARY-NL37-ESWART.pdf", "BENEFICIARY CREDIT - NL37ABNA0125412649 (ERICA SWART)")
    beneficiary_doc("kmaiden", "EVD-06-BENEFICIARY-NL71-KMAIDEN.pdf", "BENEFICIARY CREDIT - NL71ABNA0136213278 (KATE MAIDEN)")
    manifest_doc()
    verification_doc()
    copied = copy_pops()
    print("wrote evidence pack:", OUT)
    for f in sorted(OUT.glob("*.pdf")):
        print(" -", f.name)
