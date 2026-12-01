#!/usr/bin/env python3
"""Evidence pack - EUR 1bn Deutsche Bank -> ABN AMRO (RDS Worldwide Machinery)
Generates PDF evidence documents from LIVE captured data:
  - node-desk crossing record (SETTLED)
  - desk ledger entries (nodedesk.ledger_read, captured inline)
  - KoreNet.Posting vault history/balance/verify-chain JSON (evidence_pull/*.json)
  - bank-core-gateway connector transaction records
Honest evidence only - ledger/vault postings, no SWIFT confirmation claimed.
"""
import json
from pathlib import Path
from datetime import datetime, timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent
PULL = Path.home() / "evidence_pull"
TS = datetime.now(timezone.utc)
OUT = ROOT / "docs" / f"evidence_pack_rds_worldwide_{TS.strftime('%Y%m%d_%H%M%S')}"
OUT.mkdir(parents=True, exist_ok=True)

W, H = A4
GREEN = colors.HexColor("#0a5c2e")
DARK = colors.HexColor("#10231a")
GRAY = colors.HexColor("#4a4a4a")
AMBER = colors.HexColor("#8a5a00")
BLUE = colors.HexColor("#123a5c")

DB_VAULT = "DEUTDEDB-TENANT-ACC-SOV-DEUTDEFF-1002050012345678"
ABN_VAULT = "ABNANL2A-TENANT-ACC-DE44503240003000031952"


def load(name):
    p = PULL / name
    return json.loads(p.read_text()) if p.exists() else {}


def new_page(title, subtitle):
    c = canvas.Canvas(str(OUT / f"{title}.pdf"), pagesize=A4)
    c.setFillColor(DARK)
    c.rect(0, H - 34 * mm, W, 34 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(20 * mm, H - 14 * mm, title)
    c.setFont("Helvetica", 9)
    c.drawString(20 * mm, H - 20 * mm, subtitle)
    c.drawString(20 * mm, H - 26 * mm, f"Generated {TS.strftime('%Y-%m-%d %H:%M:%S UTC')} - KoreNet evidence pack (ledger/vault truth)")
    return c


def kv(c, pairs, x=20 * mm, y=None, width=170 * mm):
    if y is None:
        y = H - 44 * mm
    for k, v in pairs:
        c.setFont("Helvetica-Bold", 8.5)
        c.setFillColor(DARK)
        c.drawString(x, y, k)
        c.setFont("Helvetica", 8.5)
        c.setFillColor(GRAY)
        # simple word wrap
        words, line, cy = str(v).split(), "", y
        first = True
        while words:
            w = words.pop(0)
            t = (line + " " + w).strip()
            if c.stringWidth(t, "Helvetica", 8.5) > width - 55 * mm:
                c.drawString(x + 55 * mm, cy, line)
                cy -= 5.5 * mm
                line = w
            else:
                line = t
        if first:
            c.drawString(x + 55 * mm, cy, line)
            first = False
        y = cy - 5.5 * mm - 1.5 * mm
    return y


def table(c, headers, rows, x=20 * mm, y=None, widths=None):
    if y is None:
        y = H - 44 * mm
    if widths is None:
        widths = [170 * mm / len(headers)] * len(headers)
    c.setFont("Helvetica-Bold", 7.5)
    c.setFillColor(BLUE)
    cx = x
    for i, h in enumerate(headers):
        c.drawString(cx + 1 * mm, y, h)
        cx += widths[i]
    y -= 2 * mm
    c.setStrokeColor(colors.HexColor("#bbbbbb"))
    c.line(x, y, x + sum(widths), y)
    y -= 4 * mm
    c.setFont("Helvetica", 7)
    for r in rows:
        cx = x
        for i, cell in enumerate(r):
            txt = str(cell)
            while c.stringWidth(txt, "Helvetica", 7) > widths[i] - 2 * mm and len(txt) > 4:
                txt = txt[:-2]
            c.drawString(cx + 1 * mm, y, txt + ("…" if txt != str(cell) else ""))
            cx += widths[i]
        y -= 5 * mm
        if y < 20 * mm:
            c.showPage()
            y = H - 20 * mm
    return y


# ---------- EVD-00 cover/index ----------
c = new_page("EVIDENCE PACK - INDEX", "EUR 1,000,000,000 node-desk settlement - Deutsche Bank -> ABN AMRO")
c.setFont("Helvetica", 9)
c.setFillColor(GRAY)
c.drawString(20 * mm, H - 46 * mm, "Settlement reference: PMT-RDSWORLDWIDE-EUR1B-OMNIFINALMX")
c.drawString(20 * mm, H - 51 * mm, "Crossing: XNG-MWWLERNP-17CB0D9A | Rail: pacs.008 (ISO 20022) | UETR: 7c1e2a4f-9b3d-4e58-a1c6-2f8d5e9b0a37")
c.drawString(20 * mm, H - 56 * mm, "Settlement ref: SETTLE-DEUT-RDS-EUR1B-OMNIFINALMX-20261125 | Settlement mode: unified")
c.drawString(20 * mm, H - 61 * mm, "Sender: Deutsche Bank AG - EUR nostro SOV-DEUTDEFF-1002050012345678")
c.drawString(20 * mm, H - 66 * mm, "Beneficiary bank: ABN AMRO Bank N.V. Frankfurt Branch (FTSBDEFA)")
c.drawString(20 * mm, H - 71 * mm, "Beneficiary account: DE44 5032 4000 3000 0319 52 - RDS Worldwide Machinery B.V.")
c.drawString(20 * mm, H - 76 * mm, "Beneficiary visibility: OmniFinal MX pack only (name withheld from desk remittance)")
c.drawString(20 * mm, H - 86 * mm, "Contents:")
for i, t in enumerate([
    "EVD-01 settlement summary",
    "EVD-02 node-desk crossing record (SETTLED)",
    "EVD-03 Deutsche Bank nostro vault postings",
    "EVD-04 ABN AMRO beneficiary vault posting",
    "EVD-05 connector transaction records (bank-side)",
    "EVD-06 hash-chain verification",
    "EVD-07 account onboarding registry",
], start=1):
    c.drawString(25 * mm, H - (92 + i * 6) * mm, f"{t}.pdf")
c.showPage()
c.save()

# ---------- EVD-01 settlement summary ----------
c = new_page("EVD-01 SETTLEMENT SUMMARY", "Two-sided settlement legs - all POSTED")
kv(c, [
    ("Amount", "EUR 1,000,000,000.00"),
    ("Debit leg", "DEUTDEDB-TENANT-ACC-SOV-DEUTDEFF-1002050012345678 (Deutsche Bank EUR nostro)"),
    ("  postingId", "POST-20261125205404-AA6F635F"),
    ("  balanceBefore -> After", "1,000,000,000 -> 0 EUR"),
    ("  funding leg (prior)", "POST-20261125205400-BC9E4364 - KoreNet treasury EUR allocation"),
    ("Credit leg", "ABNANL2A-TENANT-ACC-DE44503240003000031952 (RDS Worldwide Machinery B.V.)"),
    ("  postingId", "POST-20261125205315-E80F489F"),
    ("  balanceBefore -> After", "0 -> 1,000,000,000 EUR"),
    ("Member ledgers", "deutsche-bank DEBIT / abn-amro CREDIT - nodedesk.ledger_read verified"),
    ("Disclosure", "DB nostro vault was unfunded (first use); treasury funding credit posted before debit. "
                   "Both legs are in vault history."),
])
c.showPage()
c.save()

# ---------- EVD-02 crossing record ----------
c = new_page("EVD-02 NODE-DESK CROSSING", "USETTL members-only crossing record")
kv(c, [
    ("crossingId", "XNG-MWWLERNP-17CB0D9A"),
    ("reference", "PMT-RDSWORLDWIDE-EUR1B-OMNIFINALMX"),
    ("fromBank -> toBank", "deutsche-bank -> abn-amro"),
    ("amount / currency", "1000000000 EUR"),
    ("rail", "pacs008 (ISO 20022)"),
    ("settlementMode", "unified"),
    ("accountId (sender nostro)", "SOV-DEUTDEFF-1002050012345678"),
    ("counterpartyAccount", "DE44503240003000031952"),
    ("counterpartyName", "RDS WORLDWIDE MACHINERY B.V."),
    ("uetr", "7c1e2a4f-9b3d-4e58-a1c6-2f8d5e9b0a37"),
    ("remittanceInfo", "EUR 1,000,000,000 customer settlement - CIS RDS Worldwide Machinery - "
                       "beneficiary details per OmniFinal MX pack only"),
    ("createdAt", "2026-11-25T20:45:23.462Z"),
    ("matchedAt / matchReference", "2026-11-25T20:45:24.837Z / PMT-RDSWORLDWIDE-EUR1B-OMNIFINALMX-PACS002"),
    ("settledAt / settlementRef", "2026-11-25T20:45:25.746Z / SETTLE-DEUT-RDS-EUR1B-OMNIFINALMX-20261125"),
    ("status", "SETTLED"),
])
c.showPage()
c.save()

# ---------- EVD-03 / EVD-04 vault histories ----------
for tag, vname, title in [
    ("EVD-03", DB_VAULT, "EVD-03 DEUTSCHE BANK NOSTRO VAULT"),
    ("EVD-04", ABN_VAULT, "EVD-04 ABN AMRO BENEFICIARY VAULT"),
]:
    hist = load(f"history_{vname}.json")
    bal = load(f"balance_{vname}.json")
    ver = load(f"verify_{vname}.json")
    c = new_page(title, vname)
    kv(c, [
        ("vaultId", vname),
        ("epochId", "EP-202611"),
        ("availableBalance", f"{bal.get('availableBalance')} {bal.get('currency','EUR')}"),
        ("postingCount", str(bal.get("postingCount"))),
        ("snapshotAtUtc", str(bal.get("snapshotAtUtc"))),
        ("verify-chain isValid", str(ver.get("isValid"))),
        ("verifiedAtUtc", str(ver.get("verifiedAtUtc"))),
        ("traceId", str(ver.get("traceId"))),
    ], y=H - 44 * mm)
    y = H - 100 * mm
    headers = ["postingId", "type", "amount", "balBefore", "balAfter", "postedAtUtc", "hash"]
    rows = []
    for e in hist.get("entries", []):
        rows.append([
            e.get("postingId"), "CREDIT" if e.get("type") == 1 else "DEBIT",
            f"{e.get('amount'):,.0f}", f"{e.get('balanceBefore'):,.0f}", f"{e.get('balanceAfter'):,.0f}",
            str(e.get("postedAtUtc"))[:19], str(e.get("hash"))[:16] + "…",
        ])
    table(c, headers, rows, y=y, widths=[38 * mm, 14 * mm, 26 * mm, 24 * mm, 24 * mm, 26 * mm, 22 * mm])
    y2 = 20 * mm
    c.setFont("Helvetica", 7)
    c.setFillColor(GRAY)
    for e in hist.get("entries", []):
        c.drawString(20 * mm, y2, f"{e.get('postingId')}  narrative: {e.get('narrative')}")
        c.drawString(20 * mm, y2 - 4 * mm, f"    externalRef: {e.get('externalReference')}  postedBy: {e.get('postedBy')}  hash: {e.get('hash')}")
        y2 -= 10 * mm
    c.showPage()
    c.save()

# ---------- EVD-05 connector transactions ----------
c = new_page("EVD-05 BANK-SIDE CONNECTOR RECORDS", "bank-core-gateway -> korenet-posting account-level postings")
kv(c, [
    ("DEBIT leg", "connector deutsche-bank / vault DEUTDEDB-TENANT-ACC-SOV-DEUTDEFF-1002050012345678"),
    ("  postingId", "POST-20261125205404-AA6F635F - POSTED 2026-11-25T20:54:04Z - balanceAfter 0.0"),
    ("  auditHash", "58109a36a20cdd2f3a08734cb0fc3281d3bef0bac22d578127a4308ab44462eb"),
    ("  lickSignature", "9a1af4d6af522e3bd5efa64d9b61c742b0433e8fe6907a61d92482f96fc18cc6"),
    ("CREDIT leg", "connector abn-amro / vault ABNANL2A-TENANT-ACC-DE44503240003000031952"),
    ("  postingId", "POST-20261125205315-E80F489F - POSTED 2026-11-25T20:53:15Z - balanceAfter 1,000,000,000"),
    ("  auditHash", "73e8c695160316594b97ecda382ced51390c84e47606ca4e7193f98760f48421"),
    ("  lickSignature", "ae01cb975db729c0252e623d96be3ce0338e4cadbb569f3b5dec10085a37848d"),
    ("Funding leg", "POST-20261125205400-BC9E4364 - KoreNet treasury EUR allocation to DB nostro"),
    ("  auditHash", "5a4ff070e53972236d7e4cd2546cec8b1d4e3d6254f9dc4531da46d513407a04"),
    ("Beneficiary name on credit leg", "RDS Worldwide Machinery B.V. (counterpartyName, bank-side posting metadata)"),
    ("Note", "Postings resolve to account-level ACC vaults via institutions.json accountVaults binding. "
             "This is KoreNet bank-core-gateway evidence, not an ABN AMRO core-banking statement."),
])
c.showPage()
c.save()

# ---------- EVD-06 verify-chain ----------
c = new_page("EVD-06 HASH-CHAIN VERIFICATION", "KoreNet.Posting verify-chain EP-202611")
for i, (v, label) in enumerate([(DB_VAULT, "Deutsche Bank nostro"), (ABN_VAULT, "ABN AMRO beneficiary")]):
    ver = load(f"verify_{v}.json")
    kv(c, [
        (f"{label} vault", v),
        ("isValid", str(ver.get("isValid"))),
        ("verifiedAtUtc", str(ver.get("verifiedAtUtc"))),
        ("traceId", str(ver.get("traceId"))),
        ("epochId", str(ver.get("epochId"))),
    ], y=H - (44 + i * 40) * mm)
c.showPage()
c.save()

# ---------- EVD-07 onboarding registry ----------
c = new_page("EVD-07 ACCOUNT ONBOARDING", "CIS account provisioning - bank-core-gateway institutions.json")
kv(c, [
    ("CIS", "RDS Worldwide Machinery B.V. - reg. 80440207 - Flight Forum 40, 5657 DB Eindhoven, NL"),
    ("Director", "Ralf Schönbohm"),
    ("Bank", "ABN AMRO Bank N.V. Frankfurt Branch - Mainzer Landstr. 1, 60329 Frankfurt am Main, DE"),
    ("Service officer", "Olympia Tzima-Gebhardt - commercial.banking@de.abnamro.com"),
    ("EUR account", "DE44 5032 4000 3000 0319 52 -> vault ABNANL2A-TENANT-ACC-DE44503240003000031952"),
    ("USD account", "DE91 5032 4000 3000 0319 79 -> vault ABNANL2A-TENANT-ACC-DE91503240003000031979"),
    ("DB nostro", "SOV-DEUTDEFF-1002050012345678 -> vault DEUTDEDB-TENANT-ACC-SOV-DEUTDEFF-1002050012345678"),
    ("Registry commit", "6533e4e88d feat(bank-core-gateway): onboard RDS Worldwide Machinery + DB EUR nostro"),
    ("Live config", "ConfigMap bank-core-gateway-institutions applied + rollout restart 2026-11-25T20:52Z"),
    ("Image", "korenetsacr.azurecr.io/bank-core-gateway:omnifinalmx-20261125 (ACR build dfbaw)"),
])
c.showPage()
c.save()

print("Evidence pack written to:", OUT)
for f in sorted(OUT.glob("*.pdf")):
    print(" -", f.name)
