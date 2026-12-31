import json, os, math
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

DOCS = r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet Docs - Documents\00 - Banks"
OUT = r"C:\Users\BryanMaiden\Desktop\USETTL_ZA_RAILS_TECHNICAL_REQUIREMENTS_20261115.pdf"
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
    c.drawString(18*mm, 258*mm, "ZA Rails - Technical Requirements")
    c.setFillColor(GREY); c.setFont("Helvetica", 9)
    c.drawString(18*mm, 252*mm, "Per-bank transport, credential, endpoint and conformance items for rail activation")
    c.setFont("Helvetica", 7.5)
    c.drawString(18*mm, 14*mm, "Kore Collective (Pty) Ltd  -  South Africa  -  KoreNet Sovereign Treasury  -  CONFIDENTIAL")
    c.drawRightString(192*mm, 14*mm, f"Ref: USETTL-RAIL-ZA-20261115  |  {page}/{TOTAL}")

def para(c, text, x, y, w=174, leading=4.4, size=8.5, bold=False, col=INK):
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size); c.setFillColor(col)
    for line in simpleSplit(text, "Helvetica-Bold" if bold else "Helvetica", size, w*mm):
        c.drawString(x*mm, y*mm, line); y -= leading
    return y

RAIL_BASE = [
    ("Transport selection",
     "One of: (a) Host-to-host SFTP/FTPS or EBICS file channel, (b) Open Banking / corporate API (REST, OAuth2 client_credentials, mTLS where offered), (c) SWIFT FIN/ISO 20022 via the bank's SWIFT service bureau for cross-border legs."),
    ("Client credentials",
     "OAuth2 client_id + client_secret, API key (if required by the gateway), token endpoint URL, and API base URL (production + sandbox). Delivered out-of-band; stored in Kore Collective Azure Key Vault under the bank alias - never in code."),
    ("mTLS / channel certificates",
     "Bank-issued client certificate for the channel (or confirmation of CA and pinning requirements) where the transport mandates mutual TLS."),
    ("IP allowlisting / edge admission",
     "Bank registers KoreNet egress addresses (AKS egress IP) on its gateway allowlist; where the gateway sits behind a WAF / Zero Trust proxy (e.g. Cloudflare Access), a service token or equivalent policy rule for the KoreNet client identity."),
    ("Message set",
     "Outbound pain.001.001.09 (credit transfer initiation) / pacs.008 for RTGS-venue legs; inbound pain.002.001.10 and pacs.002 status returns; camt.052/053 for reporting; MT910/MT103 equivalent confirmations where the bank offers FIN."),
    ("Settlement coordinates",
     "Account number + branch/BIC for the funding (debit) account, nostro/vostro coordinates for foreign-currency legs, and confirmation of intra-bank book-transfer support for same-bank beneficiaries."),
    ("Endpoints & environments",
     "Production and sandbox base URLs, connectivity details (VPN / private link / internet), and rate limits."),
    ("Conformance test",
     "One pain.001 test instruction to a bank-designated test account, one pain.002 status return, plus a negative test (rejected instruction) to verify status mapping - then live admission."),
    ("Topology admission (KoreNet)",
     "KoreNet sends X-KoreNet-AP-Number: LISAZAJJ, X-KoreNet-ASN, and X-KoreNet-Topology-Trust-Ref: AFRINIC/ASN/2026/BAACBBF448AE on every call. Bank to confirm whether these headers are consumed for admission or purely informational."),
]

def items(slug):
    if slug == "standardbank":
        return [
            ("Cloudflare Access service token (PRIMARY BLOCKER)",
             "CF-Access-Client-Id / CF-Access-Client-Secret for the KoreNet H2H client, OR Access policy rule admitting X-KoreNet-AP-Number: LISAZAJJ + trust ref, OR source-IP bypass. Observed: HTTP 403 Cloudflare Access page on openbanking.standardbank.co.za/as/token.oauth2 - request never reaches the API layer."),
            ("Application credentials (RECEIVED)",
             "H2H client_id + secret + API key uploaded by Phemelo, live in koreconfigsa (STANDARD-BANK-H2H-*) and k8s secret StandardBankApi__H2H__*. Verified real values."),
            ("Endpoints (CONFIGURED)",
             "Base https://api.standardbank.co.za/open-banking/v3.1, token https://openbanking.standardbank.co.za/as/token.oauth2 - both behind the CF edge."),
            ("Message set (ARMED)",
             "pain.001 submit via /api/v1/standardbank/iso20022/initiate, pain.002/pacs.002 inbound + polling. Two live submissions already reached the edge (AP AS400001 then LISAZAJJ - both 403)."),
            ("Book-transfer confirmation",
             "Confirm SBSA->SBSA book-transfer support for the BW Maiden leg (destination ...5279). No SAMOS/RTGS involvement for intra-bank."),
        ]
    if slug == "sarb":
        return [
            ("SAMOS access model", "Technical determination: direct SAMOS participation vs. sponsored/indirect access via a participant bank. All technical work below awaits this decision."),
            ("Message certification", "SAMOS/RTGS message conformance (ISO 20022 pacs family, settlement windows, contingency procedures) - not started."),
            ("Settlement account & collateral", "Account provisioning and collateral/liquidity technical arrangements - not started."),
            ("Connectivity", "SAMOS network access (SWIFT Alliance / SAMOS gateway) - only if a direct model is approved."),
            ("Status", "SARB_SAMOS_PARTICIPATION_NOT_GRANTED. KoreNet routes ZAR via participant member banks meanwhile."),
        ]
    return RAIL_BASE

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
y = para(c, "Technical requirements only - the rail/channel side of each ZA bank pairing. Signature and governance items are tracked separately in USETTL_ZA_BANK_OUTSTANDING_REQUIREMENTS_20261115.pdf. A rail is live only after credentials are issued AND the bank's edge admits the KoreNet client.", 18, y, size=9.5); y -= 3
y = para(c, "KORENET-SIDE POSTURE (CONSTANT)", 18, y, size=9.5, bold=True)
c.setFillColor(GOLD); c.rect(18*mm, y*mm + 1.4, 174*mm, 0.6, fill=1, stroke=0); y -= 5
y = para(c, "Identity: X-KoreNet-AP-Number: LISAZAJJ | X-KoreNet-Topology-Trust-Ref: AFRINIC/ASN/2026/BAACBBF448AE | Issuer auth.korenet.cloud | Secrets: Azure Key Vault (koreconfigsa) under bank alias | Message flows: pain.001/pacs.008 out, pain.002/pacs.002 + camt.052/053 in | Every submission is vault-reserved and fail-safe released on transport failure - no partial commitments.", 18, y, size=9)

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
y = para(c, "RAIL STATUS MATRIX", 18, y, size=10, bold=True)
c.setFillColor(GOLD); c.rect(18*mm, y*mm + 1.4, 174*mm, 0.6, fill=1, stroke=0); y -= 6
c.setFont("Helvetica-Bold", 8.5); c.setFillColor(NAVY)
c.drawString(18*mm, y*mm, "Item"); c.drawRightString(192*mm, y*mm, "State"); y -= 4.6
for t, s in [
    ("Credentials loaded (SBSA H2H, Phemelo)", "1 of 19"),
    ("Edge admission confirmed", "0 of 19"),
    ("pain.001 accepted by a bank API", "0 - best attempt reached CF edge (403)"),
    ("pain.002/pacs.002 received", "0"),
    ("Conformance tests scheduled", "0"),
    ("Rails LIVE", "0 of 19"),
]:
    c.setFillColor(INK); c.setFont("Helvetica", 8.5); c.drawString(18*mm, y*mm, t)
    c.setFillColor(RED); c.setFont("Helvetica-Bold", 8.5); c.drawRightString(192*mm, y*mm, s)
    y -= 5
y -= 2
para(c, "Nearest-live rail: Standard Bank. Credentials loaded, instruction drafted and transmitted twice, blocked only at the bank's Cloudflare Access edge. One credential artifact (CF service token or policy rule) moves it to live submission.", 18, y, size=9)
c.save()
print("written", OUT)
