#!/usr/bin/env python3
"""Generate the Standard Bank USETTL pairing manifest as a Word .docx,
including the full outstanding-items schedule (signature, credentials,
channel enrolment, release obligation)."""
import json
from pathlib import Path

from docx import Document
from docx.shared import Pt, Mm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

REPO = Path(r"C:\Code\KoreNetFinal\KoreNet")
MEMBER_MANIFEST = Path(r"C:\Users\BryanMaiden\korenet-plugin-v2\modules\node-desk\usettl\members\standardbank.json")
OUT_DIRS = [
    REPO / "site" / "usettl" / "banks" / "standardbank",
    Path(r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet-Dev - Documents\bank-manifests\standardbank"),
]

BANK_NAME = "The Standard Bank of South Africa Ltd"
BIC = "SBZAZAJJ"
SLUG = "standardbank"
GEN_DATE = "26 November 2026"

NAVY = RGBColor(0x10, 0x23, 0x3F)
GOLD = RGBColor(0xC9, 0xA2, 0x27)
GREY = RGBColor(0x55, 0x60, 0x6E)

man = json.loads(MEMBER_MANIFEST.read_text(encoding="utf-8"))

doc = Document()
for section in doc.sections:
    section.top_margin = Mm(20); section.bottom_margin = Mm(18)
    section.left_margin = Mm(18); section.right_margin = Mm(18)

style = doc.styles["Normal"]
style.font.name = "Calibri"; style.font.size = Pt(10.5)
style.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), hexcolor)
    tcPr.append(shd)

def para(text, bold=False, size=10.5, color=None, italic=False, space_after=6):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = bold; r.italic = italic; r.font.size = Pt(size)
    if color: r.font.color.rgb = color
    p.paragraph_format.space_after = Pt(space_after)
    return p

def heading(text, size=13):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True; r.font.size = Pt(size); r.font.color.rgb = NAVY
    p.paragraph_format.space_before = Pt(12); p.paragraph_format.space_after = Pt(4)
    return p

# ---------- Header band ----------
p = doc.add_paragraph()
r = p.add_run("KORENATION")
r.bold = True; r.font.size = Pt(20); r.font.color.rgb = NAVY
p2 = doc.add_paragraph()
r = p2.add_run("Kore Collective (Pty) Ltd  |  Universal Settlement (USETTL)  |  KoreNet Sovereign Rail  |  usettl.korenet.cloud")
r.font.size = Pt(8.5); r.font.color.rgb = GREY
pPr = p2._p.get_or_add_pPr()
pbdr = OxmlElement("w:pBdr")
bottom = OxmlElement("w:bottom")
bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), "12")
bottom.set(qn("w:space"), "4"); bottom.set(qn("w:color"), "C9A227")
pbdr.append(bottom); pPr.append(pbdr)

para("USETTL PAIRING MANIFEST & OUTSTANDING ITEMS SCHEDULE", bold=True, size=15, color=NAVY, space_after=2)
para(f"{BANK_NAME}  |  BIC {BIC}  |  bankNodeId: {SLUG}  |  Ref: USETTL-REQ-20261126", size=9.5, color=GREY, space_after=10)

para(f"Date: {GEN_DATE}", space_after=2)
para(f"To: The Treasury / Correspondent Banking & NPS Integration desk, {BANK_NAME} ({BIC})", space_after=2)
para("Dear Sir or Madam,", space_after=8)

para("This document constitutes the USETTL pairing manifest for the bank node identified below, together with the full schedule of outstanding items required to activate the pairing. The manifest is issued under the USETTL consortium governance model (signed bank-agent pairing manifest, BAP-*), pairing the member's edge node with the KoreNet sovereign settlement estate.", space_after=8)

# ---------- Manifest details ----------
heading("1. Pairing Manifest")
rows = [
    ("pairingId", man.get("pairingId")),
    ("bankNodeId", man.get("bankNodeId")),
    ("edgeNodeId", man.get("edgeNodeId")),
    ("bankTenantId", man.get("bankTenantId")),
    ("koreTenantId", man.get("koreTenantId")),
    ("trustAnchorId", man.get("trustAnchorId")),
    ("mandateId", man.get("mandateId")),
    ("delegationId", man.get("delegationId")),
    ("pairingCertificate", man.get("pairingCertificate")),
    ("jurisdiction", man.get("jurisdiction")),
    ("issuedAt", man.get("issuedAt")),
    ("expiresAt", man.get("expiresAt")),
]
t = doc.add_table(rows=len(rows), cols=2)
t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, (k, v) in enumerate(rows):
    c0, c1 = t.rows[i].cells
    c0.width = Mm(55); c1.width = Mm(120)
    c0.text = ""; c1.text = ""
    r0 = c0.paragraphs[0].add_run(k); r0.bold = True; r0.font.size = Pt(9)
    r1 = c1.paragraphs[0].add_run(str(v)); r1.font.name = "Consolas"; r1.font.size = Pt(9)
    shade(c0, "F4F6F9")

# ---------- Scopes ----------
heading("2. Permitted Scopes")
for key, label in [
    ("allowedOperations", "Allowed Operations"),
    ("allowedMessageTypes", "Allowed Message Types"),
    ("allowedLedgerScopes", "Allowed Ledger Scopes"),
    ("allowedSettlementScopes", "Allowed Settlement Scopes"),
    ("allowedCommunicationScopes", "Allowed Communication Scopes"),
]:
    vals = man.get(key) or []
    p = doc.add_paragraph()
    r = p.add_run(f"{label}: "); r.bold = True; r.font.size = Pt(9.5)
    r2 = p.add_run(", ".join(vals) if vals else "-")
    r2.font.size = Pt(9.5)
    p.paragraph_format.space_after = Pt(2)

# ---------- Outstanding items ----------
heading("3. Outstanding Items")
para("The following items are outstanding before the pairing is live. Items 1-2 require bank-side action; item 3 is a standing release obligation; items 4-5 complete activation.", space_after=8)

outstanding = [
    ("3.1  Countersigned manifest (signature outstanding)",
     "An authorized officer of the bank must review and sign this manifest on the bank signature block (section 4) and return the executed copy to KoreNet Sovereign Treasury. The pairing mandate, delegation and pairing certificate referenced above activate only on countersignature."),
    ("3.2  Channel credentials (credentials outstanding)",
     "The bank's integration / host-to-host team must issue machine-channel credentials for the agreed transport: host-to-host (SFTP/FTPS/EBICS host keys, CSI) or payment-API client credentials (client_id / client_secret / API key / token endpoint), plus the agreed base URL. Where a Cloudflare Access service token is used for the KoreNet H2H client, issue CF-Access-Client-Id / CF-Access-Client-Secret. Credentials are stored in Kore Collective's Azure Key Vault under the bank alias - never embedded in code or documents."),
    ("3.3  Settlement coordinates & release obligation",
     "Confirm the institution's issued BIC for settlement messaging and the settlement / nostro account coordinates for paired flows. Standing release obligation applies: release of at least ZAR 7,777,777.77 (or the agreed corridor amount) through the paired channel by the published member deadline."),
    ("3.4  Named technical contact",
     "Nominate a named technical contact for conformance testing of pain.001 / pacs.008 initiation and pain.002 / pacs.002 status flows."),
    ("3.5  Channel enrolment & first posting",
     "Desk-to-core posting remains PENDING_BANK_CHANNEL until the bank channel confirms receipt. Live admission of the corridor follows successful conformance exchange."),
]
for title, body in outstanding:
    p = doc.add_paragraph()
    r = p.add_run(title); r.bold = True; r.font.size = Pt(10); r.font.color.rgb = NAVY
    p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(2)
    para(body, size=10, space_after=4)

# ---------- Signature block ----------
heading("4. Signatures")
sig_tbl = doc.add_table(rows=2, cols=2)
sig_tbl.style = "Table Grid"
labels = [
    f"For and on behalf of {BANK_NAME} (authorized officer):",
    "For and on behalf of Kore Collective (Pty) Ltd:",
]
for i, lab in enumerate(labels):
    cell = sig_tbl.rows[i].cells[0]
    cell.width = Mm(90)
    cell.text = ""
    p = cell.paragraphs[0]; r = p.add_run(lab); r.bold = True; r.font.size = Pt(9.5)
    for extra in ["", "", ""]:
        p = cell.add_paragraph(); p.add_run("\n"); p.paragraph_format.space_after = Pt(14)
    p = cell.add_paragraph(); r = p.add_run("Signature / name / title        Date: ____________"); r.font.size = Pt(8.5); r.font.color.rgb = GREY
    right = sig_tbl.rows[i].cells[1]
    right.width = Mm(90); right.text = ""

para("", space_after=4)
para("This manifest is issued under USETTL consortium governance. Signature blocks are the countersignature mechanism; the pairing is inactive until both the signed manifest and channel credentials are received. No KoreNet-side record constitutes a bank posting.", italic=True, size=9, color=GREY)
para("Kore Collective (Pty) Ltd - South Africa - KoreNet Sovereign Treasury - CONFIDENTIAL", size=8, color=GREY)

for d in OUT_DIRS:
    d.mkdir(parents=True, exist_ok=True)
    out = d / "USETTL_PAIRING_MANIFEST_STANDARD_BANK.docx"
    doc.save(out)
    print("wrote", out)
