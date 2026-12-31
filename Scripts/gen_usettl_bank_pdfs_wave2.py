#!/usr/bin/env python3
"""Generate USETTL request-letter / pairing-manifest / instructions PDFs for a
targeted bank list, sourcing signed manifests from the node-desk module
(korenet-plugin-v2/modules/node-desk/usettl/members) before config fallbacks.

Outputs to site/usettl/banks/<slug>/ and the bank-manifests mirror, plus the
onboarding-pack zip. Documentary fallback is used only when no signed manifest
exists (e.g. bank-of-botswana, not yet admitted).
"""
import json, os, re, zipfile

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

OUT = r"C:\Code\KoreNetFinal\KoreNet\site\usettl\banks"
OD = r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet-Dev - Documents\bank-manifests"
CFG = r"C:\Code\KoreNetFinal\KoreNet\config\usettl\pairing-manifests"
MEMBERS = r"C:\Users\BryanMaiden\korenet-plugin-v2\modules\node-desk\usettl\members"

INK = HexColor("#0d1117"); GOLD = HexColor("#c9a227"); NAVY = HexColor("#10233f")
GREY = HexColor("#55606e"); PALE = HexColor("#f4f6f9")

BANKS = {
    "deutsche-bundesbank": ("Deutsche Bundesbank", "MARKDEFF", "DE"),
    "sarb":                ("South African Reserve Bank", "SARBZAJP", "ZA"),
    "bank-of-botswana":    ("Bank of Botswana", "BBOTBWGX", "BW"),
    "stanbic-uganda":      ("Stanbic Bank Uganda Ltd", "SBICUGKX", "UG"),
    "standardbank":        ("The Standard Bank of South Africa Ltd", "SBZAZAJJ", "ZA"),
    "absa-uganda":         ("Absa Bank Uganda Ltd", "BARCUGKX", "UG"),
    "bank-of-uganda":      ("Bank of Uganda", "UGBAUGKA", "UG"),
}

DOC_SCOPES = {
    "allowedOperations": ["PAYMENT_INSTRUCTION","DELIVERY_STATUS","GPI_TRACK","LEDGER_SYNC","RECONCILIATION","SETTLEMENT_CONFIRM","INSTRUCTION_INGEST"],
    "allowedMessageTypes": ["PAYMENT","SETTLEMENT","LEDGER","RECONCILIATION","TREASURY","OPS","TECHNICAL","SECURITY","GOVERNANCE","COMPLIANCE"],
    "allowedLedgerScopes": ["settlement","reconciliation","nostro","vostro"],
    "allowedSettlementScopes": ["swift-mx","pacs008","rtn","gpi"],
    "allowedCommunicationScopes": ["treasury","ops"],
}

def doc_manifest(slug, bic, cc):
    m = {
        "pairingId": "(documentary - issued at pairing)",
        "bankNodeId": slug, "edgeNodeId": "agent-" + slug,
        "bankTenantId": bic + "-TENANT", "koreTenantId": "KORE-COLLECTIVE-PTY-LTD",
        "trustAnchorId": "TA-(pending issuance)", "mandateId": "MANDATE-(pending issuance)",
        "delegationId": "DEL-(pending issuance)", "pairingCertificate": "KSSCP-CERT-(pending issuance)",
        "jurisdiction": cc, "issuedAt": "2026-11-26T00:00:00Z", "expiresAt": "2027-11-26T00:00:00Z",
    }
    m.update(DOC_SCOPES)
    return m

def manifest_for(slug, bic, cc):
    for p in (os.path.join(MEMBERS, slug + ".json"),
              os.path.join(CFG, slug + ".json")):
        if os.path.exists(p):
            try:
                return json.load(open(p, encoding="utf-8"))
            except Exception:
                pass
    return doc_manifest(slug, bic, cc)

def chrome(c, title, sub):
    c.setFillColor(NAVY); c.rect(0, 272*mm, 210*mm, 25*mm, fill=1, stroke=0)
    c.setFillColor(GOLD); c.rect(0, 269*mm, 210*mm, 3*mm, fill=1, stroke=0)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 15); c.drawString(18*mm, 285*mm, "KORENATION")
    c.setFont("Helvetica", 8.5); c.drawString(18*mm, 279*mm, "Kore Collective (Pty) Ltd  |  Universal Settlement (USETTL)  |  KoreNet Sovereign Rail")
    c.setFont("Helvetica-Oblique", 8); c.drawRightString(192*mm, 279*mm, "usettl.korenet.cloud")
    c.setFillColor(INK); c.setFont("Helvetica-Bold", 12.5); c.drawString(18*mm, 258*mm, title)
    c.setFillColor(GREY); c.setFont("Helvetica", 9); c.drawString(18*mm, 252*mm, sub)
    c.setFont("Helvetica", 7.5)
    c.drawString(18*mm, 14*mm, "Kore Collective (Pty) Ltd  -  South Africa  -  KoreNet Sovereign Treasury  -  CONFIDENTIAL")
    c.drawRightString(192*mm, 14*mm, "Ref: USETTL-REQ-20261126")

def para(c, text, x, y, w=174, leading=4.6, size=9.5, bold=False):
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size); c.setFillColor(INK)
    for line in simpleSplit(text, "Helvetica-Bold" if bold else "Helvetica", size, w*mm):
        c.drawString(x*mm, y*mm, line); y -= leading
    return y

def letter_pdf(slug, name, bic, man, path):
    c = canvas.Canvas(path, pagesize=A4)
    chrome(c, "Request: USETTL Pairing, Channel Credentials & Manifest Countersignature",
           f"{name}  |  {bic}  |  {man.get('pairingId','BAP-' + bic + '-KORE')}")
    y = 244
    y = para(c, "Date: 26 November 2026", 18, y); y -= 2
    y = para(c, f"To: The Treasury / Correspondent Banking & NPS Integration desk, {name} ({bic})", 18, y); y -= 2
    y = para(c, "Dear Sir or Madam,", 18, y); y -= 2
    y = para(c, "Kore Collective (Pty) Ltd, operating the KoreNet sovereign settlement estate under the USETTL consortium, requests the following items from your institution to activate the pairing below. A bank-authorized signatory is required for item 1; items 2-4 are issued by your integration / host-to-host team.", 18, y); y -= 2
    y = para(c, "REQUESTED ITEMS", 18, y, bold=True)
    c.setFillColor(GOLD); c.rect(18*mm, y*mm + 1.4, 174*mm, 0.6, fill=1, stroke=0); y -= 4
    items = [
        "Countersigned Pairing Manifest - please sign and return the enclosed manifest (document 01). This activates the pairing mandate, delegation and pairing certificate referenced therein.",
        "Machine-channel credentials for the agreed transport - host-to-host (SFTP/FTPS/EBICS) or payment API client (client_id / client_secret / API key / token endpoint), plus the agreed base URL.",
        "Confirmation of your institution's issued BIC for settlement messaging, and the settlement / nostro account coordinates to be used for paired flows.",
        "A named technical contact for conformance testing of pain.001 / pacs.008 initiation and pain.002 / pacs.002 status flows.",
    ]
    for i, t in enumerate(items):
        c.setFillColor(GOLD); c.circle(20*mm, y*mm + 1.6, 1.4, fill=1, stroke=0)
        y = para(c, f"{i+1}.  {t}", 24, y); y -= 1.5
    y -= 2
    y = para(c, "Pairing reference: " + man.get("pairingId", "-") + "    Trust anchor: " + man.get("trustAnchorId", "-"), 18, y); y -= 2
    y = para(c, "KoreNet-side readiness is complete: the node-desk pairing, edge agent, instruction bus and ledger evidence paths are deployed and armed. This request is the only external dependency.", 18, y); y -= 3
    y = para(c, "Yours faithfully,", 18, y); y -= 8
    y = para(c, "Bryan Wayne Maiden", 18, y, bold=True)
    para(c, "Owner & Signatory, Kore Collective (Pty) Ltd - KoreNet Sovereign Treasury", 18, y)
    c.showPage(); c.save()

def manifest_pdf(slug, name, bic, man, path):
    c = canvas.Canvas(path, pagesize=A4)
    chrome(c, "USETTL Pairing Manifest - for countersignature", f"{name}  |  {bic}")
    y = 244
    y = para(c, "This manifest pairs the bank node identified below with the KoreNet sovereign settlement estate under the USETTL consortium. Countersignature by the bank's authorized officer activates the referenced mandate, delegation and pairing certificate.", 18, y); y -= 4
    keys = [k for k in ["pairingId","bankNodeId","edgeNodeId","bankTenantId","koreTenantId","trustAnchorId","mandateId","delegationId","pairingCertificate","jurisdiction","issuedAt","expiresAt"] if man.get(k)]
    scopes = [k for k in ["allowedOperations","allowedMessageTypes","allowedLedgerScopes","allowedSettlementScopes","allowedCommunicationScopes"] if man.get(k)]
    h = 10 + 5.6*(len(keys)+len(scopes)) + 4
    c.setFillColor(PALE); c.roundRect(18*mm, (y-h)*mm, 174*mm, h*mm, 3*mm, fill=1, stroke=0)
    yy = y - 8
    for k in keys:
        c.setFont("Helvetica-Bold", 8.5); c.setFillColor(GREY); c.drawString(24*mm, yy*mm, k)
        c.setFont("Courier-Bold", 8.5); c.setFillColor(INK); c.drawString(74*mm, yy*mm, str(man[k])[:60]); yy -= 5.6
    for k in scopes:
        c.setFont("Helvetica-Bold", 8.5); c.setFillColor(GREY); c.drawString(24*mm, yy*mm, k)
        c.setFont("Courier", 7.2); c.setFillColor(INK)
        for ln in simpleSplit(", ".join(man[k]), "Courier", 7.2, 118*mm):
            c.drawString(74*mm, yy*mm, ln); yy -= 4.4
    y = yy - 10
    y = para(c, "SIGNATURES", 18, y, bold=True)
    c.setFillColor(GOLD); c.rect(18*mm, y*mm + 1.4, 174*mm, 0.6, fill=1, stroke=0); y -= 7
    for side in [f"For and on behalf of {name} (authorized officer):", "For and on behalf of Kore Collective (Pty) Ltd:"]:
        y = para(c, side, 18, y); y -= 9
        c.setStrokeColor(GREY); c.line(18*mm, y*mm, 105*mm, y*mm); c.line(115*mm, y*mm, 192*mm, y*mm)
        c.setFont("Helvetica", 7.5); c.setFillColor(GREY)
        c.drawString(18*mm, (y-4)*mm, "Signature / name / title"); c.drawString(115*mm, (y-4)*mm, "Date"); y -= 12
    c.showPage(); c.save()

def instructions_pdf(slug, name, bic, man, path):
    c = canvas.Canvas(path, pagesize=A4)
    chrome(c, "Return & Activation Instructions", f"{name}  |  {bic}  |  {man.get('pairingId','')}")
    y = 244
    steps = [
        ("1. Review", "An authorized officer reviews the enclosed pairing manifest (document 01) covering the mandate, delegation, pairing certificate, permitted operations and message/ledger/settlement scopes."),
        ("2. Sign", "Sign and date both signature blocks - the bank block and the Kore Collective block - on the manifest."),
        ("3. Return", "Return the signed manifest (scan acceptable) to KoreNet Sovereign Treasury. It is registered as the countersigned member record for your bank node."),
        ("4. Issue credentials", "Your integration team issues the channel credentials listed in item 2 of the request letter for the KoreNet H2H client identity. Credentials are stored in Kore Collective's Azure Key Vault under your bank's alias - never embedded in code or documents."),
        ("5. Conformance", "A named contact joins a short conformance exchange: one pain.001 test initiation and one pain.002 status return, then live admission of the corridor."),
    ]
    for h, b in steps:
        c.setFont("Helvetica-Bold", 10); c.setFillColor(NAVY); c.drawString(18*mm, y*mm, h); y -= 5.5
        y = para(c, b, 20, y); y -= 3
    y -= 2
    para(c, "Note: KoreNet-side readiness is complete (node desk, edge agent, instruction bus, ledger evidence). The pairing is inactive until both the signed manifest and channel credentials are received. No KoreNet-side record constitutes a bank posting.", 18, y)
    c.showPage(); c.save()

def pack_zip(d, slug):
    zp = os.path.join(d, slug + "-onboarding-pack.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in ("00_REQUEST_LETTER.pdf", "01_PAIRING_MANIFEST.pdf", "02_INSTRUCTIONS.pdf"):
            p = os.path.join(d, f)
            if os.path.exists(p):
                z.write(p, arcname=f)
    return zp

for slug, (name, bic, cc) in sorted(BANKS.items()):
    man = manifest_for(slug, bic, cc)
    documentary = "pending issuance" in str(man.get("trustAnchorId", ""))
    for base in (OUT, OD):
        d = os.path.join(base, slug); os.makedirs(d, exist_ok=True)
        letter_pdf(slug, name, bic, man, os.path.join(d, "00_REQUEST_LETTER.pdf"))
        manifest_pdf(slug, name, bic, man, os.path.join(d, "01_PAIRING_MANIFEST.pdf"))
        instructions_pdf(slug, name, bic, man, os.path.join(d, "02_INSTRUCTIONS.pdf"))
        pack_zip(d, slug)
    print(f"{slug}: pairing={man.get('pairingId','-')} manifest={'documentary' if documentary else 'signed'}")
