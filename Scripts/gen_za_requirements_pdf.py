import json, os, math
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

DOCS = r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet Docs - Documents\00 - Banks"
OUT = r"C:\Users\BryanMaiden\Desktop\USETTL_ZA_BANK_OUTSTANDING_REQUIREMENTS_20261115.pdf"
INK = HexColor("#0d1117"); GOLD = HexColor("#c9a227"); NAVY = HexColor("#10233f")
GREY = HexColor("#55606e"); PALE = HexColor("#f4f6f9"); RED = HexColor("#8f1f1f")

ZA = [
 ("sarb",          "South African Reserve Bank"),
 ("standardbank",  "Standard Bank of South Africa Ltd"),
 ("absa",          "Absa Bank Limited"),
 ("african-bank",  "African Bank Limited"),
 ("bidvest",       "Bidvest Bank Limited"),
 ("capitec",       "Capitec Bank Limited"),
 ("discovery",     "Discovery Bank Limited"),
 ("fnb",           "First National Bank (FirstRand)"),
 ("grindrod",      "Grindrod Bank Limited"),
 ("investec",      "Investec Bank Limited"),
 ("ithala",        "Ithala SOC Limited"),
 ("mercantile",    "Mercantile Bank / Capitec Business"),
 ("nedbank",       "Nedbank Limited"),
 ("postbank",      "Postbank (SAPO)"),
 ("rmb",           "Rand Merchant Bank (FirstRand)"),
 ("sasfin",        "Sasfin Bank Limited"),
 ("tymebank",      "TymeBank Limited"),
 ("ubank",         "Ubank Limited"),
 ("zerobank",      "Bank Zero Mutual Bank"),
]
TOTAL = 2 + math.ceil(len(ZA) / 3)

def man(slug):
    p = os.path.join(DOCS, "ZA", slug, "04_PAIRING_MANIFEST.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}

def chrome(c, page):
    c.setFillColor(NAVY); c.rect(0, 272*mm, 210*mm, 25*mm, fill=1, stroke=0)
    c.setFillColor(GOLD); c.rect(0, 269*mm, 210*mm, 3*mm, fill=1, stroke=0)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 15); c.drawString(18*mm, 285*mm, "KORENATION")
    c.setFont("Helvetica", 8.5); c.drawString(18*mm, 279*mm, "Kore Collective (Pty) Ltd  |  Universal Settlement (USETTL)  |  KoreNet Sovereign Rail")
    c.setFont("Helvetica-Oblique", 8); c.drawRightString(192*mm, 279*mm, "usettl.korenet.cloud")
    c.setFillColor(INK); c.setFont("Helvetica-Bold", 12.5)
    c.drawString(18*mm, 258*mm, "South African Banks - Outstanding Requirements")
    c.setFillColor(GREY); c.setFont("Helvetica", 9)
    c.drawString(18*mm, 252*mm, "Explicit items required from each ZA member bank to activate its USETTL pairing")
    c.setFont("Helvetica", 7.5)
    c.drawString(18*mm, 14*mm, "Kore Collective (Pty) Ltd  -  South Africa  -  KoreNet Sovereign Treasury  -  CONFIDENTIAL")
    c.drawRightString(192*mm, 14*mm, f"Ref: USETTL-REQ-ZA-20261115  |  {page}/{TOTAL}")

def para(c, text, x, y, w=174, leading=4.4, size=8.5, bold=False, col=INK):
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size); c.setFillColor(col)
    for line in simpleSplit(text, "Helvetica-Bold" if bold else "Helvetica", size, w*mm):
        c.drawString(x*mm, y*mm, line); y -= leading
    return y

def items(slug):
    base = [
        ("Countersigned pairing manifest",
         "Bank-authorized officer signs and returns the pairing manifest (document 01 in the bank's request pack, usettl.korenet.cloud/banks/" + slug + "/). KoreNet-issued manifest is registered; bank countersignature is outstanding."),
        ("Membership deed countersignature",
         "Signature on 05_MEMBERSHIP_DEED in the bank's onboarding pack."),
        ("Channel credentials",
         "Machine-channel credentials for the agreed transport: host-to-host (SFTP/FTPS/EBICS) or Open Banking API client (client_id / client_secret / API key / token endpoint) plus base URL."),
        ("BIC & settlement coordinates",
         "Confirmation of issued BIC for settlement messaging and the settlement / nostro account coordinates for paired flows."),
        ("Technical contact & conformance",
         "Named contact for one pain.001 test initiation + one pain.002 status return before live corridor admission."),
    ]
    if slug == "standardbank":
        base[2] = ("Cloudflare Access service token (PRIMARY BLOCKER)",
                   "CF-Access-Client-Id / CF-Access-Client-Secret for the KoreNet H2H client, OR an Access policy rule admitting X-KoreNet-AP-Number: LISAZAJJ + trust ref AFRINIC/ASN/2026/BAACBBF448AE, OR source-IP bypass for KoreNet egress. H2H application credentials are already loaded - two submissions reached the edge and were rejected HTTP 403 by Cloudflare Access before reaching the payment API.")
        base.insert(3, ("BW Maiden R7,777,777.77 leg",
                        "Once the edge admits the client: book-transfer instruction (drafted pacs.008, destination account ...5279) resubmits identically. Payment RESERVED, crossing OPEN, no funds committed."))
    if slug == "sarb":
        return [
            ("Countersigned pairing manifest (BAP-SRBPZAJP-KORE-ZA-001)",
             "SARB authorized officer signs the manifest; this is USETTL membership only - it does not grant SAMOS participation."),
            ("BIC verification",
             "Manifest carries SRBPZAJP - SARB to confirm its issued BIC at signature."),
            ("SAMOS access-model determination",
             "Direct participation vs. sponsored access via a member bank. KoreNet is NOT a SAMOS participant; ZAR settlement routes via participant member banks until SARB approves an access model."),
            ("SAMOS technical certification / conformance",
             "Message flows, contingency, settlement windows - not started; awaits access-model decision."),
            ("Collateral / liquidity arrangements", "With SARB for any settlement account - awaits access-model decision."),
            ("Legal & regulatory review", "NPS Act and settlement finality provisions."),
            ("Status", "SARB_SAMOS_PARTICIPATION_NOT_GRANTED - certification checklist pending."),
        ]
    return base

c = canvas.Canvas(OUT, pagesize=A4)
page = 0
def new_page():
    global page
    if page:
        c.showPage()
    page += 1
    chrome(c, page)

new_page()
y = 240
y = para(c, "Date: 15 November 2026", 18, y, size=9.5); y -= 2
y = para(c, "This document lists the explicit outstanding items required from each South African (ZA) bank node registered in the USETTL consortium. It is the master requirements schedule referenced by the per-bank request packs published at usettl.korenet.cloud/banks/ and mirrored to KoreNet-Dev / bank-manifests.", 18, y, size=9.5); y -= 3
y = para(c, "READING THIS DOCUMENT", 18, y, size=9.5, bold=True)
c.setFillColor(GOLD); c.rect(18*mm, y*mm + 1.4, 174*mm, 0.6, fill=1, stroke=0); y -= 5
y = para(c, "Registry status reflects the KoreNet-issued pairing manifest on file. Every pairing is inactive until the bank returns a countersigned manifest and issues channel credentials. No KoreNet-side record constitutes a bank posting, bank signature, or settlement finality.", 18, y, size=9); y -= 3
y = para(c, "KoreNet-side readiness (complete): node-desk member record, edge agent identity, instruction bus, ledger evidence paths, branded request pack, live pairing manifest at the bank's URL.", 18, y, size=9)

for i, (slug, name) in enumerate(ZA):
    if i % 3 == 0:
        new_page(); y = 243
    m = man(slug)
    bic = (m.get("bankTenantId") or "-").replace("-TENANT", "")
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 10)
    c.drawString(18*mm, y*mm, name)
    c.setFont("Courier", 8); c.setFillColor(GREY)
    c.drawRightString(192*mm, y*mm, f"{slug}  |  {bic}")
    y -= 4.4
    c.setFont("Courier-Bold", 8); c.setFillColor(INK)
    c.drawString(18*mm, y*mm, m.get("pairingId", "-")); y -= 4.6
    for j, (t, d) in enumerate(items(slug)):
        c.setFillColor(GOLD); c.circle(20*mm, y*mm + 1.4, 1.2, fill=1, stroke=0)
        y = para(c, f"{j+1}. {t}", 24, y, size=8.2, bold=True)
        y = para(c, d, 26, y, w=164, size=7.6, col=GREY, leading=3.9)
        y -= 0.8
    y -= 3.5
    c.setFillColor(PALE); c.rect(18*mm, y*mm + 1.2, 174*mm, 0.4, fill=1, stroke=0); y -= 3

new_page(); y = 243
y = para(c, "SUMMARY - OUTSTANDING BY CATEGORY", 18, y, size=10, bold=True)
c.setFillColor(GOLD); c.rect(18*mm, y*mm + 1.4, 174*mm, 0.6, fill=1, stroke=0); y -= 6
rows = [
    ("Countersigned pairing manifest", "All 19 ZA banks - 0 returned", "Every registered pairing is KoreNet-issued only"),
    ("Membership deed countersignature", "All 19 ZA banks - 0 returned", ""),
    ("Channel credentials", "18 ZA banks outstanding", "Standard Bank H2H credentials received (Phemelo) but blocked by Cloudflare Access"),
    ("BIC / settlement coordinate confirmation", "All 19 - unverified at signature", "Values are registry best-known, confirmed at countersignature"),
    ("Technical contact + conformance", "All 19 - not scheduled", ""),
    ("SARB SAMOS access", "NOT GRANTED", "Access-model decision + certification + collateral + legal review all pending"),
]
for t, s, n in rows:
    c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 8.5); c.drawString(18*mm, y*mm, t)
    c.setFillColor(RED); c.setFont("Helvetica-Bold", 8.5); c.drawRightString(192*mm, y*mm, s)
    y -= 4.4
    if n:
        y = para(c, n, 20, y, size=7.6, col=GREY, leading=3.8)
    y -= 2
y -= 3
para(c, "The only item that unblocks live ZAR settlement today is the Standard Bank Cloudflare Access service token (or equivalent edge admission). Once received, the BW Maiden R7,777,777.77 book-transfer instruction resubmits identically. All other items expand corridor coverage.", 18, y, size=9)
c.save()
print("written", OUT)
