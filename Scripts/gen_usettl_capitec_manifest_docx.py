#!/usr/bin/env python3
"""Generate the Capitec USETTL pairing manifest as a Word .docx,
including the outstanding-items schedule reflecting what is still
missing for capitec (channel credentials, live channel enrolment,
settlement coordinates confirmation, named technical contact).
Manifest data sourced from the node-desk member registry."""
import json
from pathlib import Path

from docx import Document
from docx.shared import Pt, Mm, RGBColor
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

REPO = Path(r"C:\Code\KoreNetFinal\KoreNet")
MEMBER_MANIFEST = Path(r"C:\Users\BryanMaiden\korenet-plugin-v2\modules\node-desk\usettl\members\capitec.json")
REGISTRY = Path(r"C:\Users\BryanMaiden\korenet-plugin-v2\modules\node-desk\usettl\usettl.json")
OUT_DIRS = [
    REPO / "site" / "usettl" / "banks" / "capitec",
    Path(r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet-Dev - Documents\bank-manifests\capitec"),
]

BANK_NAME = "Capitec Bank Limited"
BIC = "CABLZAJJ"
SLUG = "capitec"
GEN_DATE = "26 November 2026"

NAVY = RGBColor(0x10, 0x23, 0x3F)
GOLD = RGBColor(0xC9, 0xA2, 0x27)
GREY = RGBColor(0x55, 0x60, 0x6E)
GREEN = RGBColor(0x1E, 0x7A, 0x34)

man = json.loads(MEMBER_MANIFEST.read_text(encoding="utf-8"))
reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
member = next(m for m in reg["members"] if m["bankNodeId"] == SLUG)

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

# ---------- Header ----------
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

para("This document constitutes the USETTL pairing manifest for the bank node identified below, together with the schedule of outstanding items required to complete activation. The manifest is issued under the USETTL consortium governance model (signed bank-agent pairing manifest, BAP-*), pairing the member's edge node with the KoreNet sovereign settlement estate.", space_after=8)

# ---------- Registry status ----------
heading("1. Membership Status (node-desk registry)")
status_rows = [
    ("Membership", member.get("membership")),
    ("Evidence", member.get("evidence")),
    ("Admitted at", member.get("admittedAt", "-")),
    ("postToLedger / readLedger / syncLedger",
     " / ".join(str(member.get("capabilities", {}).get(k)) for k in ("postToLedger", "readLedger", "syncLedger"))),
    ("Posting endpoint", member.get("postingEndpoint", "-")),
    ("Posting contract", member.get("postingContract", "-")),
    ("Posting account", member.get("postingAccountId", "-")),
]
t = doc.add_table(rows=len(status_rows), cols=2)
t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, (k, v) in enumerate(status_rows):
    c0, c1 = t.rows[i].cells
    c0.text = ""; c1.text = ""
    r0 = c0.paragraphs[0].add_run(k); r0.bold = True; r0.font.size = Pt(9)
    r1 = c1.paragraphs[0].add_run(str(v)); r1.font.size = Pt(9)
    if k == "Evidence" and v == "signed-manifest":
        r1.font.color.rgb = GREEN
    shade(c0, "F4F6F9")

# ---------- Manifest details ----------
heading("2. Pairing Manifest")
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
    c0.text = ""; c1.text = ""
    r0 = c0.paragraphs[0].add_run(k); r0.bold = True; r0.font.size = Pt(9)
    r1 = c1.paragraphs[0].add_run(str(v)); r1.font.name = "Consolas"; r1.font.size = Pt(9)
    shade(c0, "F4F6F9")

# ---------- Scopes ----------
heading("3. Permitted Scopes")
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
heading("4. Outstanding Items")
para("The signed pairing manifest is on file (evidence: signed-manifest; admitted 2026-11-15). The items below are the data still missing before desk-to-core settlement is live end-to-end.", space_after=8)

outstanding = [
    ("4.1  Channel credentials (OUTSTANDING - credentials missing)",
     "The bank's integration / host-to-host team has not yet issued machine-channel credentials for the agreed transport: host-to-host (SFTP/FTPS/EBICS host keys, CSI) or payment-API client credentials (client_id / client_secret / API key / token endpoint), plus the agreed base URL. Where a Cloudflare Access service token is used for the KoreNet H2H client, issue CF-Access-Client-Id / CF-Access-Client-Secret. Credentials are stored in Kore Collective's Azure Key Vault under the bank alias - never embedded in code or documents. Until issued, all capitec crossings settle on the internal / DLT-broadcast rail only."),
    ("4.2  Live channel enrolment (OUTSTANDING)",
     "Desk-to-core posting remains PENDING_BANK_CHANNEL. The member posting contract (core-banking-posting via https://api.korenet.cloud) is armed, but no live bank channel confirmation has been received. Live admission of corridors (rtn / swift-mx / pacs008 / gpi per manifest scopes) follows bank-side acceptance."),
    ("4.3  Settlement / nostro coordinates confirmation (OUTSTANDING - data missing)",
     "Confirm the institution's issued BIC for settlement messaging and the settlement / nostro account coordinates for paired flows. KoreNet-side vault accounts currently paired: 1055662995 (Capiteus Holdings (Pty) Ltd) and KORECOLLECTIVE-BUS (Kore Collective Pty Ltd). Bank-confirmed nostro coordinates for corridor postings are still required."),
    ("4.4  Named technical contact (OUTSTANDING)",
     "Nominate a named technical contact for conformance testing of pain.001 / pacs.008 initiation and pain.002 / pacs.002 status flows."),
    ("4.5  Release obligation",
     "Standing member release obligation applies per the published timetable; ZAR-denominated release condition of at least ZAR 7,700,000.00 for ZA members. Confirm the corridor amount and deadline applicable to capitec."),
]
for title, body in outstanding:
    p = doc.add_paragraph()
    r = p.add_run(title); r.bold = True; r.font.size = Pt(10); r.font.color.rgb = NAVY
    p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(2)
    para(body, size=10, space_after=4)

# ---------- Completed items ----------
heading("5. Completed / On File")
done = [
    "Pairing manifest signed and on file (evidence: signed-manifest; pairingId " + str(man.get("pairingId")) + ").",
    "USETTL registry admission complete - membership ADMITTED, admittedAt " + str(member.get("admittedAt", "-")) + ".",
    "Ledger capability flags enabled: postToLedger, readLedger, syncLedger = true.",
    "KoreNet-side readiness complete: node desk, edge agent (agent-capitec), instruction bus and ledger evidence paths deployed.",
]
for d in done:
    p = doc.add_paragraph(style="List Bullet")
    r = p.add_run(d); r.font.size = Pt(10)

# ---------- Signature block ----------
heading("6. Signatures")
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
    for _ in range(3):
        p = cell.add_paragraph(); p.add_run("\n"); p.paragraph_format.space_after = Pt(14)
    p = cell.add_paragraph(); r = p.add_run("Signature / name / title        Date: ____________"); r.font.size = Pt(8.5); r.font.color.rgb = GREY
    right = sig_tbl.rows[i].cells[1]
    right.width = Mm(90); right.text = ""

para("", space_after=4)
para("This manifest is issued under USETTL consortium governance. The pairing is inactive for bank-channel settlement until channel credentials are received and the corridor passes conformance. No KoreNet-side record constitutes a bank posting.", italic=True, size=9, color=GREY)
para("Kore Collective (Pty) Ltd - South Africa - KoreNet Sovereign Treasury - CONFIDENTIAL", size=8, color=GREY)

for d in OUT_DIRS:
    d.mkdir(parents=True, exist_ok=True)
    out = d / "USETTL_PAIRING_MANIFEST_CAPITEC.docx"
    doc.save(out)
    print("wrote", out)
