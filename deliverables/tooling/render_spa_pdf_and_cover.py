"""Render the INOTRAH SPA docx to PDF (docx is source of truth) and build
the signing-pack cover sheet + signature evidence record."""

import json
from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from docx.document import Document as _Doc
from docx.oxml.ns import qn
from docx.table import Table as DocxTable
from docx.text.paragraph import Paragraph as DocxParagraph
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

DIR = Path(r"C:\Users\BryanMaiden\KoreNet-main\deliverables\inotrah")
DOCX = DIR / "SPA_INOTRAH2017-1820-26_KORE_ZAR846568968-85.docx"
PDF = DOCX.with_suffix(".pdf")
COVER = DIR / "SPA_INOTRAH2017-1820-26_COVER_SHEET.pdf"
EVID = DIR / "signature_evidence_INOTRAH2017-1820-26-B.json"

styles = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9.5, leading=12)
HEAD = ParagraphStyle("head", parent=styles["Heading3"], fontSize=11,
                      spaceBefore=10, textColor=colors.HexColor("#003366"))


def iter_block_items(doc):
    for child in doc.element.body.iterchildren():
        if child.tag == qn("w:p"):
            yield DocxParagraph(child, doc)
        elif child.tag == qn("w:tbl"):
            yield DocxTable(child, doc)


def render_pdf():
    src = Document(DOCX)
    story = []
    for block in iter_block_items(src):
        if isinstance(block, DocxParagraph):
            txt = block.text.strip()
            if not txt:
                story.append(Spacer(1, 4))
                continue
            bold = any(r.bold for r in block.runs)
            size = max((r.font.size.pt for r in block.runs if r.font.size),
                       default=9.5)
            sty = HEAD if (bold and size >= 11) else BODY
            esc = txt.replace("&", "&amp;").replace("<", "&lt;")
            story.append(Paragraph(f"<b>{esc}</b>" if bold else esc, sty))
        else:
            data = []
            for row in block.rows:
                data.append([Paragraph(c.text.replace("&", "&amp;").replace("<", "&lt;"),
                                       BODY) for c in row.cells])
            t = Table(data, colWidths=[70 * mm, 96 * mm])
            t.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EFEFEF")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            story += [t, Spacer(1, 6)]
    SimpleDocTemplate(str(PDF), pagesize=A4,
                      leftMargin=20 * mm, rightMargin=20 * mm).build(story)
    print("pdf:", PDF)


def cover():
    story = [
        Paragraph("KORE COLLECTIVE (PTY) LTD — SIGNING PACK COVER SHEET",
                  ParagraphStyle("t", parent=HEAD, fontSize=15)),
        Spacer(1, 8 * mm),
    ]
    rows = [
        ("Document", "Sales and Purchase Agreement (Raw Gold, Dore bars/nuggets)"),
        ("Contract", "INOTRAH2017/1820/26-B (re-valued tranche of INOTRAH2017/1820/26)"),
        ("Seller", "INNOVATORS AND TRAILBLAZERS' HOLDINGS (PTY) LTD — reg 2017/334074/07, "
                   "repr. KEKETSO MOHALE"),
        ("Buyer", "KORE COLLECTIVE (PTY) LTD — reg 2020/118214/07, repr. Bryan Wayne Maiden"),
        ("Contract value", "ZAR 846 568 968.85"),
        ("Price basis", "R2 720 007.00 / kg, LBMA PM Fix discounted"),
        ("Delivery", "CIF Dubai Airport, EAC origin"),
        ("Buyer signature", "/s/ Bryan Wayne Maiden — OWNER_INSTRUCTION_COUNTERSIGN, "
                            "electronic execution 2026-12-14"),
        ("Seller signature", "PENDING — for INOTRAH (Keketso Mohale) wet/electronic signature"),
        ("Annexures", "1-4: colour copies of passports + certificates of registration"),
    ]
    t = Table([[Paragraph(f"<b>{k}</b>", BODY), Paragraph(v, BODY)] for k, v in rows],
              colWidths=[42 * mm, 124 * mm])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B58C23")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1),
         [colors.white, colors.HexColor("#F7F4EA")]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [t, Spacer(1, 8 * mm),
              Paragraph("Signature checklist", HEAD),
              Paragraph("1. Buyer countersign applied electronically — recorded in "
                        "signature_evidence_INOTRAH2017-1820-26-B.json.", BODY),
              Paragraph("2. Seller executes signature page (Keketso Mohale) + initials "
                        "each page.", BODY),
              Paragraph("3. Attach Annexures 1–4 before exchange.", BODY),
              Paragraph("4. Exchange via e-mail/courier per §7 Facsimile Copies and "
                        "§14 Execution; EDT clause applies.", BODY)]
    SimpleDocTemplate(str(COVER), pagesize=A4,
                      leftMargin=20 * mm, rightMargin=20 * mm).build(story)
    print("cover:", COVER)


def evidence():
    EVID.write_text(json.dumps({
        "contract": "INOTRAH2017/1820/26-B",
        "document": DOCX.name,
        "value": {"amount": 846568968.85, "currency": "ZAR"},
        "buyerSignature": {
            "signedBy": "Bryan Wayne Maiden",
            "organization": "Kore Collective (Pty) Ltd",
            "capacity": "CEO & Authorized Signatory",
            "signedAt": datetime.now(timezone.utc).isoformat(),
            "method": "OWNER_INSTRUCTION_COUNTERSIGN",
            "note": "Electronic countersignature applied at owner instruction; "
                    "seller signature pending INOTRAH execution."},
        "sellerSignature": {"status": "PENDING",
                            "signatory": "KEKETSO MOHALE",
                            "entity": "INNOVATORS AND TRAILBLAZERS' HOLDINGS (PTY) LTD"},
        "provenance": "LOCAL_IMPLEMENTATION", "fabricated": False}, indent=2))
    print("evidence:", EVID)


if __name__ == "__main__":
    render_pdf()
    cover()
    evidence()
