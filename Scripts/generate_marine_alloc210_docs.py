#!/usr/bin/env python3
"""Marine Corporation (Japan) — CSRB sovereign grant documents.

Renders three branded PDFs for ALLOC-210 (first USD 20T leg):
  1. CSRB Allocation Letter
  2. Sovereign Grant Certificate
  3. Vault Certificate (seeded receiving vault + paired wallet)

Honest labeling per repo truth conventions: allocation is DECLARED in sealed
register amendment v1.26; disbursement is PENDING governed runbook execution —
nothing here asserts bank-rail settlement or spendable funds.
"""
from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "artifacts" / "csrb_allocations" / "marine-corporation-japan"
BRAND = REPO / "assets" / "branding" / "korenation"
IMG_CREST = ImageReader(str(BRAND / "korenation-crest-alpha.png"))
IMG_SEAL = ImageReader(str(BRAND / "korenation-sovereign-seal.jpg"))

INK = HexColor("#16201c"); NAVY = HexColor("#0a1f3a"); NAVY_DEEP = HexColor("#061224")
GOLD = HexColor("#c6a15b"); GOLD_DEEP = HexColor("#a8843f")
PAPER = HexColor("#f4f1e9"); WHITE = HexColor("#fffdf8")
MUTED = HexColor("#66716b"); LINE = HexColor("#cfc9bc")
W, H = A4

REGISTER = json.loads((REPO / "config/blockchain/csrb-allocation-register.v1.26-amendments.json").read_text())
ALLOC = next(a for a in REGISTER["allocations"] if a["id"] == "ALLOC-210")
ALLOC2 = next(a for a in REGISTER["allocations"] if a["id"] == "ALLOC-211")
BEN = "Marine Corporation (Japan)"
BANK = "Sumitomo Mitsui Banking Corporation"
BIC = "SMBCJPJT"
AMT = "20,000,000,000,000"
AMT2 = "20,000,000,000,000"
TOTAL = "40,000,000,000,000"
DATE = "27 November 2026"

def base(path):
    c = Canvas(str(path), pagesize=A4)
    c.setFillColor(PAPER); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(NAVY); c.rect(0, H - 150, W, 150, fill=1, stroke=0)
    c.setFillColor(GOLD); c.rect(0, H - 162, W, 12, fill=1, stroke=0)
    c.drawImage(IMG_CREST, 60, H - 140, width=90, height=90, mask="auto")
    c.setFillColor(WHITE); c.setFont("Helvetica-Bold", 26)
    c.drawString(170, H - 80, "KORENATION")
    c.setFont("Helvetica", 10); c.setFillColor(GOLD)
    c.drawString(172, H - 100, "Commonwealth Sovereign Reserve Bank  |  Kore Society")
    c.drawString(172, H - 116, "KCSA Master Vault - Omega777 Sovereign - Standard Bank custodian")
    return c

def footer(c, doc_title, page=[0]):
    page[0] += 1
    c.setStrokeColor(LINE); c.line(50, 70, W - 50, 70)
    c.setFont("Helvetica", 7.5); c.setFillColor(MUTED)
    c.drawString(50, 56, f"{doc_title}  |  {BEN}  |  ALLOC-210  |  CONFIDENTIAL")
    c.drawRightString(W - 50, 56, f"Page {page[0]}  |  usettl.korenet.cloud  |  {DATE}")

def wrap(c, text, x, y, maxw, font="Helvetica", size=10, leading=13, color=INK):
    words = text.split()
    line = ""
    for wd in words:
        t = (line + " " + wd).strip()
        if c.stringWidth(t, font, size) <= maxw:
            line = t
        else:
            c.setFont(font, size); c.setFillColor(color)
            c.drawString(x, y, line); y -= leading; line = wd
    if line:
        c.setFont(font, size); c.setFillColor(color)
        c.drawString(x, y, line); y -= leading
    return y

def kv(c, x, y, rows, w=260):
    for k, v in rows:
        c.setFont("Helvetica-Bold", 8.5); c.setFillColor(MUTED)
        c.drawString(x, y, k)
        c.setFont("Courier-Bold", 8.5); c.setFillColor(INK)
        c.drawString(x + 170, y, str(v)[:52])
        y -= 13
    return y

def seal_img(c, x, y, size=110):
    c.drawImage(IMG_SEAL, x, y, width=size, height=size, mask="auto")

OUT.mkdir(parents=True, exist_ok=True)

# ============ 1. ALLOCATION LETTER ============
c = base(OUT / "CSRB_ALLOCATION_LETTER_MARINE_CORPORATION_JAPAN_ALLOC210.pdf")
c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 17)
c.drawString(50, H - 210, "CSRB ALLOCATION LETTER")
c.setFont("Helvetica", 9.5); c.setFillColor(MUTED)
c.drawString(50, H - 228, "Sovereign grant allocation - Commonwealth Sovereign Reserve Bank under Kore Society")
y = H - 265
y = wrap(c, f"{DATE}", 50, y, 500, size=9.5); y -= 6
y = wrap(c, f"To: The Board of Directors / Treasury, {BEN}, {BANK} ({BIC}), Japan", 50, y, 500, size=9.5); y -= 6
y = wrap(c, "Dear Sirs / Madam,", 50, y, 500, size=9.5); y -= 10

y = wrap(c, "Pursuant to owner directive dated 27 November 2026, the Commonwealth "
           "Sovereign Reserve Bank, under Kore Society, hereby records sovereign grant "
           "allocation ALLOC-210 in favour of Marine Corporation (Japan) for projects "
           "and humanitarian work, held at Sumitomo Mitsui Banking Corporation "
           "(SMBCJPJT), Japan.", 50, y, 500, size=10, leading=14); y -= 8

y = wrap(c, f"ALLOCATION", 50, y, 500, font="Helvetica-Bold", size=10.5, color=GOLD_DEEP); y -= 4
rows = [
    ("Allocation ID", ALLOC["id"]),
    ("Beneficiary", BEN),
    ("Amount", f"USD {AMT} ({AMT} nominal)"),
    ("Currency", "USD (owner-confirmed)"),
    ("Source", "CSRB - KCSA Master Vault (Omega777 Sovereign)"),
    ("Receiving bank", f"{BANK} ({BIC})"),
    ("Receiving vault", ALLOC["pairedVault"]),
    ("Paired wallet", ALLOC["pairedWallet"]),
    ("Grant leg", "1 of 2 - total grant USD 40,000,000,000,000 (ALLOC-210 + ALLOC-211)"),
    ("Purpose", "sovereign grant - projects and humanitarian work"),
    ("Register", "csrb-allocation-register.v1.26-amendments.json (SEALED)"),
    ("Status", "DECLARED - NOT_EVIDENCED pending governed disbursement"),
]
y = kv(c, 50, y, rows); y -= 10

y = wrap(c, "This letter records the allocation as sealed in the CSRB register. "
           "Disbursement of the first USD 20T leg is executed through the governed "
           "runbook RB-CSRB-DISBURSEMENT-001 under owner confirmation; until bank-"
           "confirmed posting evidence exists, the allocation status remains "
           "NOT_EVIDENCED and no KoreNet-side record constitutes a bank posting.",
           50, y, 500, size=9.5, leading=13, color=MUTED); y -= 16

y = wrap(c, "For and on behalf of the Commonwealth Sovereign Reserve Bank", 50, y, 500, size=10); y -= 2
y = wrap(c, "Kore Society / Kore Collective (Pty) Ltd - KoreNet Sovereign Treasury", 50, y, 500, size=9, color=MUTED); y -= 14
seal_img(c, W - 160, 90, 100)
c.setFont("Helvetica", 7.5); c.setFillColor(MUTED)
c.drawString(W - 160, 78, "KoreNation sovereign seal")
footer(c, "CSRB Allocation Letter - ALLOC-210"); c.showPage(); c.save()

# ============ 2. GRANT CERTIFICATE ============
c = base(OUT / "SOVEREIGN_GRANT_CERTIFICATE_MARINE_CORPORATION_JAPAN_ALLOC210.pdf")
c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 17)
c.drawString(50, H - 210, "SOVEREIGN GRANT CERTIFICATE")
c.setFont("Helvetica", 9.5); c.setFillColor(MUTED)
c.drawString(50, H - 228, "KoreNation Sovereign Grant Programme - leg 1 of 2")
y = H - 270
y = wrap(c, "THIS CERTIFIES THAT", 50, y, 500, font="Helvetica-Bold", size=11, color=GOLD_DEEP); y -= 8
y = wrap(c, BEN, 50, y, 500, font="Helvetica-Bold", size=20, color=NAVY); y -= 6
y = wrap(c, f"{BANK} ({BIC}), Japan", 50, y, 500, font="Helvetica", size=12, color=INK); y -= 14

y = wrap(c, f"is awarded a sovereign grant of USD {AMT} "
           f"({AMT} nominal, {TOTAL} grant total across ALLOC-210 and ALLOC-211) "
           "from the Commonwealth Sovereign Reserve Bank under Kore Society, "
           "for projects and humanitarian work, per owner directive dated "
           "27 November 2026.", 50, y, 500, size=10.5, leading=15); y -= 10

cert_rows = [
    ("Certificate ref", "KGRANT-2026-ALLOC210-MCJP"),
    ("Grant leg", "1 of 2 (ALLOC-210); ALLOC-211 held as leg 2"),
    ("Amount", f"USD {AMT}"),
    ("Currency", "USD"),
    ("Source vault", "KCSA Master Vault - Omega777 Sovereign (Standard Bank custodian)"),
    ("Receiving vault", ALLOC["pairedVault"]),
    ("Paired wallet", ALLOC["pairedWallet"]),
    ("Purpose", "projects and humanitarian work"),
    ("Register seal", (REGISTER.get("seal") or {}).get("sha256", "-")[:32] + "…"),
    ("Issue date", DATE),
    ("Status", "DECLARED - disbursement pending governed execution"),
]
y = kv(c, 50, y, cert_rows); y -= 12

y = wrap(c, "This certificate is a grant instrument record. It does not itself "
           "evidence bank-rail settlement; spendability is established only by "
           "authenticated settlement evidence under RB-CSRB-DISBURSEMENT-001.",
           50, y, 500, size=9, leading=12, color=MUTED); y -= 18
seal_img(c, 50, 120, 120)
c.setFont("Helvetica", 7.5); c.setFillColor(MUTED)
c.drawString(50, 106, "KoreNation sovereign seal")
footer(c, "Sovereign Grant Certificate - ALLOC-210"); c.showPage(); c.save()

# ============ 3. VAULT CERTIFICATE ============
c = base(OUT / "VAULT_CERTIFICATE_MARINE_CORPORATION_JAPAN_ALLOC210.pdf")
c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 17)
c.drawString(50, H - 210, "VAULT CERTIFICATE")
c.setFont("Helvetica", 9.5); c.setFillColor(MUTED)
c.drawString(50, H - 228, "Seeded receiving vault and paired wallet - CSRB allocation ALLOC-210")
y = H - 265
y = wrap(c, "THIS CERTIFIES THAT the following vault pair has been seeded and "
           "paired in the KoreNet vault fabric for the ALLOC-210 sovereign "
           "grant to Marine Corporation (Japan):", 50, y, 500, size=10, leading=14); y -= 10

vault_rows = [
    ("Receiving vault", ALLOC["pairedVault"]),
    ("Vault ID", "CSRB-USD-ALLOC-210"),
    ("Paired wallet", ALLOC["pairedWallet"]),
    ("Wallet owner route", f"{BANK} ({BIC}) - SMBC Japan corridor"),
    ("Allocated amount", f"USD {AMT}"),
    ("Currency", "USD"),
    ("Pairing basis", "owner directive 2026-11-27 - SMBC corridor override of USD default JPMorgan route"),
    ("Seed state", "SEEDED - declared balance recorded; NOT_EVIDENCED pending disbursement"),
    ("Sibling vault", ALLOC2["pairedVault"] + " / " + ALLOC2["pairedWallet"]),
    ("Sibling allocation", "ALLOC-211 - USD 20,000,000,000,000 (leg 2 of 2)"),
    ("Register", "csrb-allocation-register.v1.26-amendments.json (SEALED)"),
]
y = kv(c, 50, y, vault_rows); y -= 10

y = wrap(c, "The vault pair is seeded and paired for ALLOC-210. The first USD 20T "
           "disbursement is executed through RB-CSRB-DISBURSEMENT-001 under owner "
           "confirmation phrase after beneficiary KYC and bank-confirmed SMBC "
           "account coordinates. Until authenticated settlement evidence exists, "
           "the vault balance is a declared allocation, not evidenced funds.",
           50, y, 500, size=9.5, leading=13, color=MUTED); y -= 16
y = wrap(c, "For and on behalf of Kore Collective (Pty) Ltd - KoreNet Sovereign Treasury",
           50, y, 500, size=10); y -= 2
y = wrap(c, "Vault Custody & Pairing Authority - USETTL Node Desk", 50, y, 500, size=9, color=MUTED); y -= 14
seal_img(c, W - 160, 90, 100)
c.setFont("Helvetica", 7.5); c.setFillColor(MUTED)
c.drawString(W - 160, 78, "KoreNation sovereign seal")
footer(c, "Vault Certificate - ALLOC-210"); c.showPage(); c.save()

print("wrote:")
for f in sorted(OUT.glob("*.pdf")):
    print(" ", f)
