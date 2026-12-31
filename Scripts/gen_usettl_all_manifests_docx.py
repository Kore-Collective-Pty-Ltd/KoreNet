#!/usr/bin/env python3
"""Generate USETTL pairing-manifest Word .docx for EVERY member in the
node-desk USETTL registry (usettl.json), with per-bank outstanding-items
schedule driven by registry evidence state.

Outputs site/usettl/banks/<slug>/USETTL_PAIRING_MANIFEST_<SLUG>.docx and the
bank-manifests mirror folder.
"""
import json, re
from pathlib import Path

from docx import Document
from docx.shared import Pt, Mm, RGBColor
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

REPO = Path(r"C:\Code\KoreNetFinal\KoreNet")
PLUGIN = Path(r"C:\Users\BryanMaiden\korenet-plugin-v2\modules\node-desk\usettl")
REGISTRY = PLUGIN / "usettl.json"
MEMBERS_DIR = PLUGIN / "members"
ROOTS = REPO / "config" / "usettl" / "member-bank-roots.json"
OUT_SITE = REPO / "site" / "usettl" / "banks"
OUT_OD = Path(r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet-Dev - Documents\bank-manifests")

GEN_DATE = "26 November 2026"
DOC_DATE = "2026-11-26"

NAVY = RGBColor(0x10, 0x23, 0x3F)
GREY = RGBColor(0x55, 0x60, 0x6E)
GREEN = RGBColor(0x1E, 0x7A, 0x34)
RED = RGBColor(0xB0, 0x1E, 0x1E)

# Members lacking a member-bank-roots entry (documentary founders + revoked nodes)
EXTRA = {
    "emirates-islamic": ("Emirates Islamic Bank PJSC", "MEBLAEAD"),
    "ubs": ("UBS AG", "UBSWCHZH"),
    "bank-of-japan": ("Bank of Japan", "BOJPJPJT"),
    "bundesbank": ("Deutsche Bundesbank", "BELADEFF"),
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
        "jurisdiction": cc, "issuedAt": DOC_DATE + "T00:00:00Z", "expiresAt": "2027-11-26T00:00:00Z",
    }
    m.update(DOC_SCOPES)
    return m

def load_manifest(slug, bic, cc):
    p = MEMBERS_DIR / f"{slug}.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return doc_manifest(slug, bic, cc)

def title_name(slug):
    return " ".join(w.capitalize() for w in slug.replace("-", " ").split())

def build_doc(slug, name, bic, juris, member, man):
    signed = member.get("evidence") == "signed-manifest"
    revoked = member.get("membership") == "REVOKED"
    caps = member.get("capabilities", {})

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

    def table(rows):
        t = doc.add_table(rows=len(rows), cols=2)
        t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, (k, v) in enumerate(rows):
            c0, c1 = t.rows[i].cells
            c0.text = ""; c1.text = ""
            r0 = c0.paragraphs[0].add_run(k); r0.bold = True; r0.font.size = Pt(9)
            r1 = c1.paragraphs[0].add_run(str(v)); r1.font.size = Pt(9)
            shade(c0, "F4F6F9")
        return t

    # Header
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
    para(f"{name}  |  BIC {bic}  |  bankNodeId: {slug}  |  Ref: USETTL-REQ-20261126", size=9.5, color=GREY, space_after=10)

    para(f"Date: {GEN_DATE}", space_after=2)
    para(f"To: The Treasury / Correspondent Banking & NPS Integration desk, {name} ({bic})", space_after=2)
    para("Dear Sir or Madam,", space_after=8)

    if revoked:
        para("NOTE: This bank node's USETTL membership is currently REVOKED in the node-desk registry. This document is issued for the record and for any re-admission application.", bold=True, size=10, color=RED, space_after=6)
    para("This document constitutes the USETTL pairing manifest for the bank node identified below, together with the schedule of outstanding items required to complete activation. The manifest is issued under the USETTL consortium governance model (signed bank-agent pairing manifest, BAP-*), pairing the member's edge node with the KoreNet sovereign settlement estate.", space_after=8)

    # 1. Membership status
    heading("1. Membership Status (node-desk registry)")
    cap_str = " / ".join(str(caps.get(k)) for k in ("postToLedger", "readLedger", "syncLedger")) if caps else "-"
    table([
        ("Membership", member.get("membership")),
        ("Evidence", member.get("evidence")),
        ("Admitted at", member.get("admittedAt", "-")),
        ("postToLedger / readLedger / syncLedger", cap_str),
        ("Posting endpoint", member.get("postingEndpoint", "-")),
        ("Posting contract", member.get("postingContract", "-")),
        ("Posting account", member.get("postingAccountId", "-")),
        ("Paired account vaults", str(len(member.get("accountVaults", {}))) if member.get("accountVaults") else "0"),
    ])

    # 2. Manifest
    heading("2. Pairing Manifest")
    keys = ["pairingId","bankNodeId","edgeNodeId","bankTenantId","koreTenantId","trustAnchorId",
            "mandateId","delegationId","pairingCertificate","jurisdiction","issuedAt","expiresAt"]
    table([(k, man.get(k, "-")) for k in keys])

    # 3. Scopes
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

    # 4. Outstanding items
    heading("4. Outstanding Items")
    sig_item = ("4.1  Pairing manifest countersignature (OUTSTANDING - unsigned)" if not signed
                else "4.1  Pairing manifest countersignature (COMPLETE - signed manifest on file)")
    sig_body = ("An authorized officer of the bank must review and sign this manifest on the bank signature block (section 6) and return the executed copy to KoreNet Sovereign Treasury. The pairing mandate, delegation and pairing certificate activate only on countersignature."
                if not signed else
                "The signed pairing manifest is on file in the node-desk registry (evidence: signed-manifest). No signature action is outstanding on this item.")
    funds = ("release of at least ZAR 7,700,000.00" if juris == "ZA"
             else "release of at least USD 7,700,000.00 (or the corridor equivalent)")
    outstanding = [
        (sig_item, sig_body),
        ("4.2  Channel credentials (OUTSTANDING - credentials missing)",
         "The bank's integration / host-to-host team has not yet issued machine-channel credentials for the agreed transport: host-to-host (SFTP/FTPS/EBICS host keys, CSI) or payment-API client credentials (client_id / client_secret / API key / token endpoint), plus the agreed base URL. Where a Cloudflare Access service token is used for the KoreNet H2H client, issue CF-Access-Client-Id / CF-Access-Client-Secret. Credentials are stored in Kore Collective's Azure Key Vault under the bank alias - never embedded in code or documents."),
        ("4.3  Live channel enrolment (OUTSTANDING)",
         "Desk-to-core posting remains PENDING_BANK_CHANNEL until the bank channel confirms receipt. Live admission of corridors follows successful bank-side acceptance and conformance."),
        ("4.4  Settlement / nostro coordinates confirmation (OUTSTANDING - data missing)",
         "Confirm the institution's issued BIC for settlement messaging and the settlement / nostro account coordinates for paired flows. Any KoreNet-side paired vault accounts are listed in section 1; bank-confirmed nostro coordinates for corridor postings are still required."),
        ("4.5  Named technical contact (OUTSTANDING)",
         "Nominate a named technical contact for conformance testing of pain.001 / pacs.008 initiation and pain.002 / pacs.002 status flows."),
        ("4.6  Release obligation",
         f"Standing member release obligation applies per the published timetable: {funds} through the paired channel by the member deadline. Confirm the corridor amount and deadline applicable to this bank."),
    ]
    if revoked:
        outstanding.insert(0, ("4.0  Re-admission (REQUIRED - membership revoked)",
            "This bank node's membership is REVOKED. Re-admission requires a fresh signed pairing manifest, admission via the USETTL gate (CONFIRM USETTL ADMISSION: " + slug + "), and re-issued mTLS router grants before any crossing can settle."))
    for title, body in outstanding:
        p = doc.add_paragraph()
        r = p.add_run(title); r.bold = True; r.font.size = Pt(10)
        r.font.color.rgb = RED if "OUTSTANDING" in title or "REQUIRED" in title else NAVY
        p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(2)
        para(body, size=10, space_after=4)

    # 5. Completed
    heading("5. Completed / On File")
    done = ["Node desk and edge agent deployed (agent-" + slug + ")."]
    if signed:
        done.append("Pairing manifest signed and on file (evidence: signed-manifest; pairingId " + str(man.get("pairingId")) + ").")
    else:
        done.append("Pairing manifest drafted (documentary evidence only - signature upgrade outstanding).")
    done.append(f"USETTL registry membership: {member.get('membership')}" + (f", admitted {member.get('admittedAt')}" if member.get("admittedAt") else "") + ".")
    if caps:
        done.append("Ledger capability flags: postToLedger=%s, readLedger=%s, syncLedger=%s." % (caps.get("postToLedger"), caps.get("readLedger"), caps.get("syncLedger")))
    done.append("KoreNet-side readiness complete: node desk, instruction bus and ledger evidence paths deployed.")
    for d in done:
        p = doc.add_paragraph(style="List Bullet")
        r = p.add_run(d); r.font.size = Pt(10)

    # 6. Signatures
    heading("6. Signatures")
    sig_tbl = doc.add_table(rows=2, cols=2)
    sig_tbl.style = "Table Grid"
    labels = [
        f"For and on behalf of {name} (authorized officer):",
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
    return doc

def main():
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    roots = {m["bankNodeId"]: m for m in json.loads(ROOTS.read_text(encoding="utf-8"))["members"]}
    count = 0
    for member in reg["members"]:
        slug = member["bankNodeId"]
        r = roots.get(slug, {})
        name, bic = EXTRA.get(slug, (None, None))
        name = name or r.get("bankName") or title_name(slug)
        bic = bic or r.get("bic") or "-"
        juris = member.get("jurisdiction") or r.get("jurisdiction") or "-"
        man = load_manifest(slug, bic, juris)
        doc = build_doc(slug, name, bic, juris, member, man)
        fname = f"USETTL_PAIRING_MANIFEST_{re.sub(r'-','_',slug).upper()}.docx"
        for base in (OUT_SITE, OUT_OD):
            d = base / slug
            d.mkdir(parents=True, exist_ok=True)
            doc.save(d / fname)
        count += 1
    print(f"generated {count} manifest docx files")

if __name__ == "__main__":
    main()
