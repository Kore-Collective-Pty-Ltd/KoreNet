#!/usr/bin/env python3
"""Generate a single USETTL manifest PDF per bank: cover/info sheet +
pairing manifest + scopes + outstanding items + signature blocks.

Targets: smbc, bundesbank, deutsche-bank, deutsche-bundesbank, abn-amro.
Manifest data sourced from the node-desk member registry.
"""
import json, re
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

REPO = Path(r"C:\Code\KoreNetFinal\KoreNet")
PLUGIN = Path(r"C:\Users\BryanMaiden\korenet-plugin-v2\modules\node-desk\usettl")
REGISTRY = PLUGIN / "usettl.json"
MEMBERS_DIR = PLUGIN / "members"
ROOTS = REPO / "config" / "usettl" / "member-bank-roots.json"
OUT_SITE = REPO / "site" / "usettl" / "banks"
OUT_OD = Path(r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet-Dev - Documents\bank-manifests")

GEN_DATE = "26 November 2026"

INK = HexColor("#0d1117"); GOLD = HexColor("#c9a227"); NAVY = HexColor("#10233f")
GREY = HexColor("#55606e"); PALE = HexColor("#f4f6f9"); RED = HexColor("#b01e1e")
GREEN = HexColor("#1e7a34")

TARGETS = None  # None = all registry members

DOC_SCOPES = {
    "allowedOperations": ["PAYMENT_INSTRUCTION","DELIVERY_STATUS","GPI_TRACK","LEDGER_SYNC","RECONCILIATION","SETTLEMENT_CONFIRM","INSTRUCTION_INGEST"],
    "allowedMessageTypes": ["PAYMENT","SETTLEMENT","LEDGER","RECONCILIATION","TREASURY","OPS","TECHNICAL","SECURITY","GOVERNANCE","COMPLIANCE"],
    "allowedLedgerScopes": ["settlement","reconciliation","nostro","vostro"],
    "allowedSettlementScopes": ["swift-mx","pacs008","rtn","gpi"],
    "allowedCommunicationScopes": ["treasury","ops"],
}

def doc_manifest(slug, bic, cc):
    m = {"pairingId": "(documentary - issued at pairing)", "bankNodeId": slug,
         "edgeNodeId": "agent-" + slug, "bankTenantId": bic + "-TENANT",
         "koreTenantId": "KORE-COLLECTIVE-PTY-LTD",
         "trustAnchorId": "TA-(pending issuance)", "mandateId": "MANDATE-(pending issuance)",
         "delegationId": "DEL-(pending issuance)", "pairingCertificate": "KSSCP-CERT-(pending issuance)",
         "jurisdiction": cc, "issuedAt": "2026-11-26T00:00:00Z", "expiresAt": "2027-11-26T00:00:00Z"}
    m.update(DOC_SCOPES)
    return m

def title_name(slug):
    return " ".join(w.capitalize() for w in slug.replace("-", " ").split())

def chrome(c, title, sub, page_no=[0]):
    page_no[0] += 1
    c.setFillColor(NAVY); c.rect(0, 272*mm, 210*mm, 25*mm, fill=1, stroke=0)
    c.setFillColor(GOLD); c.rect(0, 269*mm, 210*mm, 3*mm, fill=1, stroke=0)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 15); c.drawString(18*mm, 285*mm, "KORENATION")
    c.setFont("Helvetica", 8.5); c.drawString(18*mm, 279*mm, "Kore Collective (Pty) Ltd  |  Universal Settlement (USETTL)  |  KoreNet Sovereign Rail")
    c.setFont("Helvetica-Oblique", 8); c.drawRightString(192*mm, 279*mm, "usettl.korenet.cloud")
    c.setFillColor(INK); c.setFont("Helvetica-Bold", 12.5); c.drawString(18*mm, 258*mm, title)
    c.setFillColor(GREY); c.setFont("Helvetica", 9); c.drawString(18*mm, 252*mm, sub)
    c.setFont("Helvetica", 7.5)
    c.drawString(18*mm, 14*mm, "Kore Collective (Pty) Ltd  -  South Africa  -  KoreNet Sovereign Treasury  -  CONFIDENTIAL")
    c.drawRightString(192*mm, 14*mm, f"Ref: USETTL-REQ-20261126   p{page_no[0]}")

def para(c, text, x, y, w=174, leading=4.6, size=9.5, bold=False, color=None):
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    c.setFillColor(color or INK)
    for line in simpleSplit(text, "Helvetica-Bold" if bold else "Helvetica", size, w*mm):
        c.drawString(x*mm, y*mm, line); y -= leading
    return y

def section(c, text, y):
    c.setFont("Helvetica-Bold", 11); c.setFillColor(NAVY); c.drawString(18*mm, y*mm, text); y -= 5
    c.setFillColor(GOLD); c.rect(18*mm, y*mm + 1.2, 174*mm, 0.6, fill=1, stroke=0)
    return y - 4

def kv_table(c, rows, x, y, w=174, lh=5.6):
    h = 4 + lh*len(rows)
    c.setFillColor(PALE); c.roundRect(x*mm, (y-h)*mm, w*mm, h*mm, 3*mm, fill=1, stroke=0)
    yy = y - 4
    for k, v in rows:
        c.setFont("Helvetica-Bold", 8.5); c.setFillColor(GREY); c.drawString((x+6)*mm, yy*mm, k)
        c.setFont("Courier-Bold", 8.5); c.setFillColor(INK); c.drawString((x+62)*mm, yy*mm, str(v)[:58])
        yy -= lh
    return yy - 6

def make_pdf(slug, name, bic, juris, member, man, path):
    signed = member.get("evidence") == "signed-manifest"
    revoked = member.get("membership") == "REVOKED"
    caps = member.get("capabilities", {})
    pn = [0]
    c = canvas.Canvas(str(path), pagesize=A4)

    # ---- Page 1: cover / info capture sheet ----
    chrome(c, "USETTL Pairing Manifest - Member Information Sheet",
           f"{name}  |  {bic}  |  {slug}", pn)
    y = 244
    y = para(c, f"Date: {GEN_DATE}", 18, y); y -= 2
    y = para(c, f"To: The Treasury / Correspondent Banking & NPS Integration desk, {name} ({bic})", 18, y); y -= 6

    if revoked:
        y = para(c, "STATUS: membership REVOKED - document issued for the record / re-admission.", 18, y, bold=True, color=RED); y -= 4

    y = section(c, "MEMBERSHIP STATUS (node-desk registry)", y)
    y = kv_table(c, [
        ("membership", member.get("membership")),
        ("evidence", member.get("evidence")),
        ("admittedAt", member.get("admittedAt", "-")),
        ("ledgerFlags", f"post={caps.get('postToLedger')} read={caps.get('readLedger')} sync={caps.get('syncLedger')}" if caps else "-"),
        ("postingEndpoint", member.get("postingEndpoint", "-")),
        ("postingContract", member.get("postingContract", "-")),
        ("postingAccount", member.get("postingAccountId", "-")),
        ("pairedVaults", str(len(member.get("accountVaults", {}))) if member.get("accountVaults") else "0"),
    ], 18, y); y -= 4

    y = section(c, "PAIRING MANIFEST", y)
    y = kv_table(c, [
        ("pairingId", man.get("pairingId", "-")),
        ("bankNodeId", man.get("bankNodeId", "-")),
        ("edgeNodeId", man.get("edgeNodeId", "-")),
        ("bankTenantId", man.get("bankTenantId", "-")),
        ("koreTenantId", man.get("koreTenantId", "-")),
        ("trustAnchorId", man.get("trustAnchorId", "-")),
        ("mandateId", man.get("mandateId", "-")),
        ("delegationId", man.get("delegationId", "-")),
        ("pairingCertificate", man.get("pairingCertificate", "-")),
        ("jurisdiction", man.get("jurisdiction", juris)),
        ("issuedAt", man.get("issuedAt", "-")),
        ("expiresAt", man.get("expiresAt", "-")),
    ], 18, y); y -= 4

    y = section(c, "OUTSTANDING ITEMS AT A GLANCE", y)
    funds = "ZAR 7,700,000.00" if juris == "ZA" else "USD 7,700,000.00 (or corridor equivalent)"
    glance = [
        ("1. Countersignature", "COMPLETE - signed manifest on file" if signed else "OUTSTANDING - signature required"),
        ("2. Channel credentials", "OUTSTANDING - H2H/API creds + CF-Access token if applicable"),
        ("3. Live channel enrolment", "OUTSTANDING - postings PENDING_BANK_CHANNEL"),
        ("4. Settlement/nostro coords", "OUTSTANDING - bank-confirmed coordinates required"),
        ("5. Technical contact", "OUTSTANDING - conformance contact nomination"),
        ("6. Release obligation", f"{funds} per published member timetable"),
    ]
    if revoked:
        glance.insert(0, ("0. Re-admission", "REQUIRED - membership revoked; fresh manifest + CONFIRM USETTL ADMISSION gate"))
    for i, (k, v) in enumerate(glance):
        if y < 40:
            c.showPage(); chrome(c, "USETTL Pairing Manifest - Outstanding Items", f"{name}  |  {bic}", pn); y = 270
        c.setFillColor(GOLD); c.circle(20*mm, y*mm + 1.5, 1.3, fill=1, stroke=0)
        y = para(c, f"{k}:  {v}", 24, y, size=9); y -= 1.5
    c.showPage()

    # ---- Page 2: scopes + outstanding detail + signatures ----
    chrome(c, "USETTL Pairing Manifest - Scopes, Outstanding Items & Signatures",
           f"{name}  |  {bic}  |  {man.get('pairingId','')}", pn)
    y = 244
    y = section(c, "PERMITTED SCOPES", y)
    for key, label in [
        ("allowedOperations", "Allowed Operations"),
        ("allowedMessageTypes", "Allowed Message Types"),
        ("allowedLedgerScopes", "Allowed Ledger Scopes"),
        ("allowedSettlementScopes", "Allowed Settlement Scopes"),
        ("allowedCommunicationScopes", "Allowed Communication Scopes"),
    ]:
        vals = man.get(key) or []
        y = para(c, f"{label}:  {', '.join(vals) if vals else '-'}", 18, y, size=8.5); y -= 1.5
    y -= 4

    y = section(c, "OUTSTANDING ITEMS - DETAIL", y)
    detail = [
        ("Countersigned manifest", "COMPLETE - signed manifest on file in the node-desk registry." if signed else
         "An authorized officer reviews and signs the manifest (signature block below) and returns it to KoreNet Sovereign Treasury. Mandate, delegation and pairing certificate activate on countersignature."),
        ("Channel credentials", "Bank integration/H2H team issues machine-channel credentials for the agreed transport: SFTP/FTPS/EBICS host keys + CSI, or payment-API client_id / client_secret / API key / token endpoint + base URL. CF-Access-Client-Id / CF-Access-Client-Secret where the KoreNet H2H client uses Cloudflare Access. Stored in Azure Key Vault under the bank alias - never inline."),
        ("Live channel enrolment", "Desk-to-core posting remains PENDING_BANK_CHANNEL until the bank channel confirms receipt. Corridor admission follows bank-side acceptance and conformance."),
        ("Settlement / nostro coordinates", "Confirm issued BIC for settlement messaging and settlement/nostro account coordinates for paired flows. KoreNet-side paired vault accounts are listed on the cover sheet; bank-confirmed coordinates still required."),
        ("Named technical contact", "Nominate a contact for conformance testing of pain.001 / pacs.008 initiation and pain.002 / pacs.002 status flows."),
        ("Release obligation", f"Standing member release obligation: {funds} through the paired channel by the member deadline. Confirm corridor amount and deadline."),
    ]
    if revoked:
        detail.insert(0, ("Re-admission", "Membership is REVOKED. Re-admission requires a fresh signed pairing manifest, admission via the USETTL gate (CONFIRM USETTL ADMISSION: " + slug + "), and re-issued mTLS router grants."))
    for i, (k, v) in enumerate(detail):
        c.setFillColor(GOLD); c.circle(20*mm, y*mm + 1.5, 1.3, fill=1, stroke=0)
        y = para(c, f"{i+1}.  {k}", 24, y, bold=True, size=9.5); y -= 1.5
        y = para(c, v, 26, y, size=8.5); y -= 3
    y -= 2

    y = section(c, "SIGNATURES", y)
    for side in [f"For and on behalf of {name} (authorized officer):", "For and on behalf of Kore Collective (Pty) Ltd:"]:
        if y < 45:
            c.showPage(); chrome(c, "USETTL Pairing Manifest - Signatures", f"{name}  |  {bic}", pn); y = 270
        y = para(c, side, 18, y, size=9.5); y -= 12
        c.setStrokeColor(GREY); c.line(18*mm, y*mm, 105*mm, y*mm); c.line(115*mm, y*mm, 192*mm, y*mm)
        c.setFont("Helvetica", 7.5); c.setFillColor(GREY)
        c.drawString(18*mm, (y-4)*mm, "Signature / name / title"); c.drawString(115*mm, (y-4)*mm, "Date"); y -= 11
    y -= 4
    y = para(c, "Issued under USETTL consortium governance. The pairing is inactive for bank-channel settlement until channel credentials are received and the corridor passes conformance. No KoreNet-side record constitutes a bank posting.", 18, y, size=8, color=GREY)
    c.showPage(); c.save()

def main():
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    members = {m["bankNodeId"]: m for m in reg["members"]}
    roots = {m["bankNodeId"]: m for m in json.loads(ROOTS.read_text(encoding="utf-8"))["members"]}
    targets = TARGETS or list(members.keys())
    for slug in targets:
        member = members.get(slug)
        if not member:
            print(f"{slug}: NOT IN REGISTRY - skipped"); continue
        r = roots.get(slug, {})
        name = r.get("bankName") or title_name(slug)
        bic = r.get("bic") or "-"
        juris = member.get("jurisdiction") or r.get("jurisdiction") or "-"
        mp = MEMBERS_DIR / f"{slug}.json"
        man = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else doc_manifest(slug, bic, juris)
        if bic == "-":
            bic = str(man.get("bankTenantId", "-")).replace("-TENANT", "")
        fname = f"USETTL_MANIFEST_{re.sub(r'-','_',slug).upper()}.pdf"
        for base in (OUT_SITE, OUT_OD):
            d = base / slug; d.mkdir(parents=True, exist_ok=True)
            make_pdf(slug, name, bic, juris, member, man, d / fname)
        print(f"{slug}: {name} ({bic}) -> {fname}")

if __name__ == "__main__":
    main()
