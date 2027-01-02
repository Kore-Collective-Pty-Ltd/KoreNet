#!/usr/bin/env python3
"""Generate the Bank of Botswana USETTL pairing/onboarding agreement manifest.

Document-generation only. The output is a review/signature pack for outstanding
bank onboarding information; it does not admit the bank, sign on its behalf,
pair runtime endpoints, post to a bank ledger, or disburse funds.
"""
from __future__ import annotations

import hashlib
import html
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.shared import Inches, Pt, RGBColor

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "AFRA_GLOBAL/_tooling"))
import brand  # noqa: E402

brand.register_fonts()
SERIF, SERIF_B, SERIF_I = brand.SERIF, brand.SERIF_B, brand.SERIF_I
SANS, SANS_B = brand.SANS, brand.SANS_B

OUT = REPO / "deliverables/bob-usettl-onboarding/2026-12-31"
PDF = OUT / "BOB_USETTL_PAIRING_ONBOARDING_MANIFEST_2026-12-31.pdf"
DOCX = OUT / "BOB_USETTL_PAIRING_ONBOARDING_MANIFEST_2026-12-31.docx"
RECEIPT = OUT / "BOB_USETTL_PAIRING_ONBOARDING_MANIFEST_2026-12-31.receipt.json"

PAIRING_REF = REPO / "config/usettl/pairing-manifests/bank-of-botswana.json"
VAULT_REF = REPO / "config/vaults/aswm-bob-bwp-grant-vault-declaration.yaml"
ALLOC_REF = REPO / "config/blockchain/csrb-allocation-register.v1.33-amendments.json"
EXEC_SUMMARY_REF = REPO / "artifacts/alloc229-execution/2026-12-31/execution-summary.json"

DOC_ID = "BOB-USETTL-ONBOARDING-MANIFEST-20261231-001"
OP_ID = "OP-ALLOC229-ASWM-BWP-20261231-001"
DOC_DATE = "31 DEC 2026"
STATUS = "DRAFT FOR BANK REVIEW AND SIGNATURE — NOT ADMITTED / NOT PAIRED / NOT DISBURSED"

W, H = A4
M = 42
NAVY = "#062957"
FOREST = "#084C91"
GOLD = "#D4AF37"
INK = "#14243A"
WHITE = "#FFFFFF"
PAPER = "#F0F4FA"
MUTED = "#536276"
RED = "#8A2D2D"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_inputs():
    pairing = json.loads(PAIRING_REF.read_text(encoding="utf-8"))
    vault = yaml.safe_load(VAULT_REF.read_text(encoding="utf-8"))
    alloc = json.loads(ALLOC_REF.read_text(encoding="utf-8"))
    exec_summary = json.loads(EXEC_SUMMARY_REF.read_text(encoding="utf-8"))
    return pairing, vault, alloc, exec_summary


def ptext(c: Canvas, text: str, x: float, top: float, width: float, size: float = 10,
          color: str = INK, font: str = SERIF, leading: float | None = None,
          align: int = 0) -> float:
    style = ParagraphStyle(
        "x", fontName=font, fontSize=size, leading=leading or size * 1.38,
        textColor=HexColor(color), alignment=align, spaceAfter=0,
    )
    p = Paragraph(html.escape(text).replace("\n", "<br/>") , style)
    _, h = p.wrap(width, H)
    p.drawOn(c, x, H - top - h)
    return h


def label(c: Canvas, text: str, x: float, top: float, size: float = 8,
          color: str = MUTED, font: str = SANS_B) -> None:
    c.setFont(font, size)
    c.setFillColor(HexColor(color))
    c.drawString(x, H - top - size, text)


def image(c: Canvas, path: Path, x: float, top: float, w: float, h: float) -> None:
    with Image.open(path) as im:
        has_alpha = im.mode in ("RGBA", "LA") or "transparency" in im.info
        art = im.convert("RGBA" if has_alpha else "RGB")
    c.drawImage(ImageReader(art), x, H - top - h, w, h, preserveAspectRatio=True, anchor="c", mask="auto")


def table(c: Canvas, rows: list[tuple[str, str]], x: float, top: float, widths=(142, 360),
          font_size=8.7, row_pad=5) -> float:
    data = []
    for k, v in rows:
        ks = ParagraphStyle("k", fontName=SANS_B, fontSize=font_size, leading=font_size*1.22, textColor=HexColor(FOREST))
        vs = ParagraphStyle("v", fontName=SERIF, fontSize=font_size+0.2, leading=(font_size+0.2)*1.28, textColor=HexColor(INK))
        data.append([Paragraph(html.escape(k), ks), Paragraph(html.escape(v).replace("\n", "<br/>"), vs)])
    t = Table(data, colWidths=list(widths), hAlign="LEFT")
    t.setStyle(TableStyle([
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("GRID", (0,0), (-1,-1), 0.35, HexColor("#C9D3E2")),
        ("BACKGROUND", (0,0), (0,-1), HexColor(PAPER)),
        ("LEFTPADDING", (0,0), (-1,-1), row_pad),
        ("RIGHTPADDING", (0,0), (-1,-1), row_pad),
        ("TOPPADDING", (0,0), (-1,-1), row_pad),
        ("BOTTOMPADDING", (0,0), (-1,-1), row_pad),
    ]))
    _, h = t.wrap(sum(widths), H)
    t.drawOn(c, x, H - top - h)
    return h


class PdfPack:
    def __init__(self, path: Path):
        self.c = Canvas(str(path), pagesize=A4)
        self.c.setTitle(f"KoreNation | Bank of Botswana USETTL Pairing and Onboarding Manifest | {DOC_ID}")
        self.c.setAuthor("KoreNation / Kore Collective (Pty) Ltd — draft bank onboarding manifest")
        self.page = 0

    def start(self, title: str, category: str):
        if self.page:
            self.c.showPage()
        self.page += 1
        self.c.setFillColor(HexColor(WHITE))
        self.c.rect(0, 0, W, H, fill=1, stroke=0)
        self.c.setFillColor(HexColor(NAVY))
        self.c.rect(0, H-58, W, 58, fill=1, stroke=0)
        image(self.c, REPO/"assets/branding/korenation_crest.png", 12, 7, 38, 38)
        label(self.c, "KoreNation", 61, 13, 18, WHITE, SERIF_B)
        label(self.c, category.upper(), 61, 34, 7.5, "#C8D6EA", SANS_B)
        self.c.setFillColor(HexColor(GOLD))
        self.c.rect(0, H-61, W, 3, fill=1, stroke=0)
        label(self.c, title.upper(), M, 78, 13, FOREST, SERIF_B)
        self.c.setFillColor(HexColor(MUTED))
        self.c.setFont(SANS, 6.7)
        self.c.drawString(M, 27, f"DRAFT BANK REVIEW PACK / {DOC_DATE} / {DOC_ID} / OPERATIONS ID {OP_ID}")
        self.c.drawRightString(W-M, 27, f"PAGE {self.page}")
        image(self.c, REPO/"assets/branding/korenation_seal.png", W-40, 8, 27, 27)

    def save(self):
        self.c.save()


def input_rows(pairing, vault, alloc, exec_summary):
    alloc_row = next((a for a in alloc.get("allocations", []) if a.get("id") == "ALLOC-229"), {})
    vault_row = next((v for v in vault.get("vaults", []) if v.get("vault_id") == "M00LIQROOT-BOB-ASWM-BWP-GRANT-001"), {})
    return pairing, vault_row, alloc_row, exec_summary



def manifest_rows(pairing):
    return [
        ("Manifest version", str(pairing.get("manifestVersion", ""))),
        ("Pairing ID", pairing.get("pairingId", "")),
        ("Bank node ID", pairing.get("bankNodeId", "")),
        ("Edge node ID", pairing.get("edgeNodeId", "")),
        ("Bank tenant ID", pairing.get("bankTenantId", "")),
        ("Kore tenant ID", pairing.get("koreTenantId", "")),
        ("Trust anchor", pairing.get("trustAnchorId", "")),
        ("Mandate", pairing.get("mandateId", "")),
        ("Delegation", pairing.get("delegationId", "")),
        ("Pairing certificate", pairing.get("pairingCertificate", "")),
        ("Jurisdiction", pairing.get("jurisdiction", "")),
        ("Issued / expires", f"{pairing.get('issuedAt','')} / {pairing.get('expiresAt','')}"),
        ("Allowed operations", ", ".join(pairing.get("allowedOperations", []))),
        ("Allowed messages", ", ".join(pairing.get("allowedMessageTypes", []))),
        ("Ledger scopes", ", ".join(pairing.get("allowedLedgerScopes", []))),
        ("Settlement scopes", ", ".join(pairing.get("allowedSettlementScopes", []))),
        ("Communication scopes", ", ".join(pairing.get("allowedCommunicationScopes", []))),
        ("Vault binding", pairing.get("vaultId", "")),
        ("Credential status", pairing.get("credentialStatus", "")),
        ("Bank channel status", pairing.get("bankChannelStatus", "")),
    ]


def control_rows(pairing, vault_row, alloc_row):
    return [
        ("Document ID", DOC_ID),
        ("Operations ID", OP_ID),
        ("Document date", DOC_DATE),
        ("Status", STATUS),
        ("Bank", "Bank of Botswana — central bank of Botswana"),
        ("Bank node", pairing.get("bankNodeId", "bank-of-botswana")),
        ("Pairing ID", pairing.get("pairingId", "")),
        ("Mandate ID", pairing.get("mandateId", "")),
        ("Vault ID", vault_row.get("vault_id", "")),
        ("Allocation ID", alloc_row.get("id", "ALLOC-229")),
        ("Beneficiary", "African Sovereign Wealth Management Pty Ltd, Cape Town, South Africa — attention Mr GE Serfontein"),
        ("Purpose / reference", "CASH GRANT FOR INVESTMENT PURPOSES"),
    ]


def identifier_rows():
    return [
        ("Bank name", "Bank of Botswana"),
        ("SWIFT / BIC", "BBOTBWGX or BBOTBWGXXXX"),
        ("Branch code", "91-01-67 (or 910167)"),
        ("Physical address", "17938 Khama Crescent, Gaborone, Botswana"),
        ("Postal address", "Private Bag 154, Gaborone, Botswana"),
        ("IBAN", "Not applicable — Botswana does not use IBANs; use the account number when supplied"),
        ("Public leadership reference", "Mr Lesego Caster Moseki, Governor; Dr Kealeboga S. Masalila, Deputy Governor; Mr Kenneth Molosi, Board Chairman"),
        ("Evidence boundary", "Public identifiers and leadership names are reference context only — not a bank signature, mandate, account authority, or connectivity evidence."),
    ]


def readiness_rows(exec_summary):
    sv = exec_summary.get("sqlVerification", {})
    return [
        ("Vault ID", exec_summary.get("vaultId", "")),
        ("Internal funded amount", f"{exec_summary.get('currency','BWP')} {exec_summary.get('amount','')}") ,
        ("Allocation", exec_summary.get("allocationId", "")),
        ("fabric.Vaults", json.dumps(sv.get("fabricVaults", {}), sort_keys=True)),
        ("fabric.VaultBalances", json.dumps(sv.get("fabricVaultBalances", {}), sort_keys=True)),
        ("Create correlation", "9e503059-54f3-4901-b3d4-f171881627f9"),
        ("Fund correlation", "173b61ff-be8f-44ea-8459-ce0ce4d7c194"),
        ("Execution summary SHA-256", sha256_file(EXEC_SUMMARY_REF)),
        ("Evidence boundary", "No external pairing/mirroring, bank posting, crossing settlement, TRN/UETR, or beneficiary spendable-funds completion is claimed."),
    ]


def outstanding_rows():
    return [
        ("1. Signed pairing artifact", "Wet/qualified/electronic bank signature or verifiable detached signature over pairing BAP-BBOTBWGX-KORE-BW-001 and these manifest terms."),
        ("2. BWP posting account", "Beneficiary/settlement account number and account title. Botswana does not use IBAN; provide local account number and branch confirmation."),
        ("3. Posting endpoint / channel", "Core-banking posting endpoint, API contract, message format, authentication method, certificate thumbprints, and operational contact."),
        ("4. Runtime connectivity", "Hostnames, IP allowlist, mTLS certificate/client CA, test window, and production connectivity approval."),
        ("5. Authority and mandates", "Authorized signatory names/titles, mandate evidence, delegation limits, and bank seal or execution clause."),
        ("6. Operations contacts", "Treasury, settlement, reconciliation, security, compliance, incident and outage contacts."),
        ("7. Settlement/reconciliation rules", "Cutoff times, value dating, returns/rejects, statement format, reconciliation cadence, and exception handling."),
        ("8. Vault custody confirmation", "Confirmation that M00LIQROOT-BOB-ASWM-BWP-GRANT-001 may be paired/mirrored as the Botswana central-bank custody vault for the ASWM grant allocation."),
        ("Gate consequence", "Admission cannot proceed through the live Node Desk until item 1 exists. Disbursement cannot proceed until items 2–8 are sufficiently complete and verified."),
    ]


def signature_rows():
    return [
        ("For Bank of Botswana", "Name: ______________________________\nTitle: _______________________________\nSignature: ____________________________\nDate: _________________________________\nBank seal: ____________________________"),
        ("For Kore Collective / KoreNet", "Name: ______________________________\nTitle: _______________________________\nSignature: ____________________________\nDate: _________________________________"),
        ("Witness / notarial reference", "Name: ______________________________\nCapacity: ____________________________\nSignature: ____________________________\nDate: _________________________________"),
        ("Return instruction", "Attach the signed manifest/agreement and supporting bank evidence to the KoreNet onboarding review channel. This draft itself is not a signed agreement."),
    ]


def pdf_page(doc, title, category, intro, rows, font_size=8.2, widths=(142,368)):
    doc.start(title, category)
    top = 104
    if intro:
        top += ptext(doc.c, intro, M, top, W-2*M, 9.5, INK, SERIF, 13.2) + 13
    table(doc.c, rows, M, top, widths=widths, font_size=font_size, row_pad=4)


def build_pdf(pairing, vault_row, alloc_row, exec_summary):
    doc = PdfPack(PDF)
    pdf_page(doc, "Bank of Botswana pairing + onboarding agreement manifest", "Document control",
             "This pack consolidates the draft USETTL pairing manifest, onboarding agreement points, internal vault-readiness evidence, and outstanding information required from Bank of Botswana. It is prepared for review and signature only.",
             control_rows(pairing, vault_row, alloc_row), 7.9)
    pdf_page(doc, "Verified public bank identifiers", "Reference identifiers",
             "The following public identifiers are inclusion data for the draft manifest only.",
             identifier_rows(), 8.3)
    pdf_page(doc, "Draft pairing manifest", "USETTL member manifest — unsigned",
             "The manifest below is the proposed pairing agreement manifest. It is unsigned and not admitted.",
             manifest_rows(pairing), 7.15)
    pdf_page(doc, "Internal readiness evidence", "Vault creation and funding state",
             "KoreNet internal vault creation and funding have executed and been verified. The vault remains locked, quarantined and zero-limit. This internal readiness does not complete BoB onboarding, external pairing, bank posting or disbursement.",
             readiness_rows(exec_summary), 7.7)
    pdf_page(doc, "Outstanding information required from Bank of Botswana", "Onboarding checklist",
             "The following information is outstanding before admission, pairing and disbursement can proceed.",
             outstanding_rows(), 7.55, widths=(168,342))
    pdf_page(doc, "Agreement and signature blocks", "Draft execution page",
             "Draft agreement points: Bank of Botswana confirms the pairing manifest scope and vault custody posture; supplies outstanding account, endpoint, connectivity and mandate information; KoreNet performs USETTL admission only after a bank signature artifact is received; any disbursement remains subject to governed confirmation, ledger posting, bank posting, reconciliation and evidence retention.",
             signature_rows(), 8.2)
    doc.save()


def set_cell(cell, text, bold=False):
    cell.text = ""
    p = cell.paragraphs[0]
    for i, part in enumerate(str(text).split("\n")):
        if i:
            p.add_run().add_break()
        r = p.add_run(part)
        r.font.size = Pt(8.5)
        r.font.bold = bold


def add_doc_table(document, rows):
    t = document.add_table(rows=0, cols=2)
    t.style = "Table Grid"
    for k, v in rows:
        cells = t.add_row().cells
        set_cell(cells[0], k, True)
        set_cell(cells[1], v, False)
    return t


def add_doc_para(document, text, bold=False, italic=False, red=False):
    p = document.add_paragraph()
    for i, part in enumerate(str(text).split("\n")):
        if i:
            p.add_run().add_break()
        r = p.add_run(part)
        r.font.size = Pt(9.5)
        r.font.bold = bold
        r.font.italic = italic
        if red:
            r.font.color.rgb = RGBColor(138, 45, 45)
    return p


def add_doc_heading(document, text, level=1):
    p = document.add_heading(text, level=level)
    for r in p.runs:
        r.font.color.rgb = RGBColor(6, 41, 87)
    return p


def build_docx(pairing, vault_row, alloc_row, exec_summary):
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.65)
    section.right_margin = Inches(0.65)
    section.header.paragraphs[0].text = f"KoreNation | Bank of Botswana USETTL Pairing + Onboarding Manifest | {DOC_ID}"
    section.footer.paragraphs[0].text = f"DRAFT BANK REVIEW PACK / {DOC_DATE} / OPERATIONS ID {OP_ID}"

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("BANK OF BOTSWANA\nUSETTL PAIRING + ONBOARDING AGREEMENT MANIFEST")
    r.bold = True
    r.font.size = Pt(17)
    r.font.color.rgb = RGBColor(6, 41, 87)
    add_doc_para(document, STATUS, bold=True, red=True)
    add_doc_para(document, "This pack consolidates the draft USETTL pairing manifest, onboarding agreement points, internal vault-readiness evidence, and outstanding information required from Bank of Botswana. It is prepared for review and signature only. It does not represent bank admission, bank authorization, external pairing, bank posting, settlement finality, or beneficiary spendable funds.")

    sections = [
        ("1. Document control", control_rows(pairing, vault_row, alloc_row), None),
        ("2. Verified public bank identifiers", identifier_rows(), "Public identifiers are inclusion data only, not signature or mandate evidence."),
        ("3. Draft pairing manifest", manifest_rows(pairing), "The manifest below is unsigned and not admitted."),
        ("4. Internal readiness evidence", readiness_rows(exec_summary), "Internal vault creation/funding is verified; external onboarding, pairing, posting and disbursement remain incomplete."),
        ("5. Outstanding information required", outstanding_rows(), "Items 1–8 must be supplied and verified before admission/pairing/disbursement."),
        ("6. Agreement and signature blocks", signature_rows(), "Draft agreement points: BoB confirms manifest scope and custody posture; supplies outstanding evidence; KoreNet admits only after bank signature; disbursement remains governed and evidenced."),
    ]
    for heading, rows, intro in sections:
        add_doc_heading(document, heading)
        if intro:
            add_doc_para(document, intro, italic=True)
        add_doc_table(document, rows)
    document.save(DOCX)


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    pairing, vault, alloc, exec_summary = load_inputs()
    pairing, vault_row, alloc_row, exec_summary = input_rows(pairing, vault, alloc, exec_summary)
    build_pdf(pairing, vault_row, alloc_row, exec_summary)
    build_docx(pairing, vault_row, alloc_row, exec_summary)
    receipt = {
        "artifactPdf": str(PDF.relative_to(REPO)).replace("\\", "/"),
        "artifactDocx": str(DOCX.relative_to(REPO)).replace("\\", "/"),
        "pdfSha256": sha256_file(PDF),
        "docxSha256": sha256_file(DOCX),
        "generatedAtUtc": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "documentId": DOC_ID,
        "operationsId": OP_ID,
        "status": STATUS,
        "inputs": {
            "pairingManifest": {"path": str(PAIRING_REF.relative_to(REPO)).replace("\\", "/"), "sha256": sha256_file(PAIRING_REF)},
            "vaultDeclaration": {"path": str(VAULT_REF.relative_to(REPO)).replace("\\", "/"), "sha256": sha256_file(VAULT_REF)},
            "allocationRegister": {"path": str(ALLOC_REF.relative_to(REPO)).replace("\\", "/"), "sha256": sha256_file(ALLOC_REF)},
            "executionSummary": {"path": str(EXEC_SUMMARY_REF.relative_to(REPO)).replace("\\", "/"), "sha256": sha256_file(EXEC_SUMMARY_REF)},
        },
        "evidenceBoundary": "Draft review/signature pack only; no bank signature, USETTL admission, external pairing, bank posting, settlement finality, TRN/UETR or spendable-funds evidence is represented.",
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


if __name__ == "__main__":
    receipt = build()
    print(json.dumps({"pdf": receipt["artifactPdf"], "docx": receipt["artifactDocx"], "pdfSha256": receipt["pdfSha256"], "docxSha256": receipt["docxSha256"]}, indent=2))
