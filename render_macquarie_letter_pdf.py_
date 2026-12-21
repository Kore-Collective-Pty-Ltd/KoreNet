#!/usr/bin/env python3
"""Render the Macquarie API fund-delivery/rails letter to a branded PDF.

Kore Collective letterhead header/footer on every page, parsed from the
markdown source so the .md remains the single source of truth.

Output: docs/bank-onboarding/MACQUARIE_BANK_API_FUND_DELIVERY_AND_RAILS_REQUEST_2026-10-30.pdf
"""

import html
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

REPO = Path(__file__).resolve().parent
MD_PATH = REPO / "docs/bank-onboarding/MACQUARIE_BANK_API_FUND_DELIVERY_AND_RAILS_REQUEST_2026-10-30.md"
OUT_PDF = MD_PATH.with_suffix(".pdf")

HEADER_IMG = REPO / "assets/letterhead/header_with_logo.png"
FOOTER_IMG = REPO / "assets/letterhead/footer_with_logo.png"
SIGNATURE_IMG = REPO / ".wt-unified-build/assets/signatures/bw_maiden_signature.png"
STAMP_IMG = REPO / "assets/kore_collective_stamp_with_signature.jpg"

PAGE_W, PAGE_H = A4
HEADER_H = 120 * (PAGE_W / 1869.0)
FOOTER_H = 80 * (PAGE_W / 1869.0)
TOP_PAD = 8 * mm
BOT_PAD = 6 * mm


def _on_page(canvas, doc):
    if HEADER_IMG.is_file():
        canvas.drawImage(
            str(HEADER_IMG), 0, PAGE_H - HEADER_H, PAGE_W, HEADER_H,
            preserveAspectRatio=True, mask="auto",
        )
    if FOOTER_IMG.is_file():
        canvas.drawImage(
            str(FOOTER_IMG), 0, 0, PAGE_W, FOOTER_H,
            preserveAspectRatio=True, mask="auto",
        )


def _inline(md: str) -> str:
    """Escape XML then convert **bold** and `code` to reportlab tags."""
    t = html.escape(md)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r'<font face="Courier" size="8">\1</font>', t)
    return t


def _parse_letter_body(md_text: str):
    """Extract the blockquoted letter and the capture table from the .md."""
    lines = md_text.splitlines()
    quote_lines, in_quote = [], False
    for ln in lines:
        if ln.lstrip().startswith(">"):
            quote_lines.append(re.sub(r"^\s*>\s?", "", ln))
            in_quote = True
        elif in_quote and ln.strip() == "":
            quote_lines.append("")
        elif in_quote:
            break

    # Fields-to-capture table
    table_rows = []
    in_table = False
    for ln in lines:
        if ln.strip().startswith("|"):
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue
            table_rows.append(cells)
            in_table = True
        elif in_table:
            break
    # keep only the capture table (last pipe table in file is the capture table)
    capture = [r for r in table_rows if len(r) == 3 and r[0] != "Field"] or None
    if capture and any(r[0] == "Field" for r in table_rows):
        header = next(r for r in table_rows if r[0] == "Field")
        capture = [header] + capture

    # Paragraph-group the quote lines (continuation lines fold into prev para)
    paras = []
    for ln in quote_lines:
        stripped = ln.rstrip()
        if stripped == "" or re.match(
            r"^\s*(###|##|#|\d+[a-z]?\.|\|[-| ]*\||\| ?)", stripped
        ):
            paras.append(stripped)
        elif stripped.lstrip().startswith("|"):
            paras.append(stripped)
        elif paras and stripped.startswith(" ") is False and paras[-1] == "":
            paras.append(stripped)
        elif paras and not paras[-1].startswith(("###", "##", "#")) and stripped.startswith(" "):
            paras[-1] += " " + stripped.strip()
        else:
            paras.append(stripped)
    return paras, capture


def build():
    st = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=st["Normal"], fontSize=9.5, leading=13,
                          spaceAfter=6, alignment=TA_LEFT)
    subj = ParagraphStyle("subj", parent=body, fontSize=11, spaceAfter=12)
    h2 = ParagraphStyle("h2", parent=st["Heading2"], fontSize=11.5,
                        textColor=colors.HexColor("#1a1a1a"), spaceBefore=12,
                        spaceAfter=6)
    item = ParagraphStyle("item", parent=body, leftIndent=14, firstLineIndent=-14)

    md_text = MD_PATH.read_text(encoding="utf-8")
    paras, capture = _parse_letter_body(md_text)

    story = []
    rail_table_buf = []

    def flush_rail_table():
        if not rail_table_buf:
            return
        rows = []
        for r in rail_table_buf:
            cells = [c.strip() for c in r.strip().strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue
            rows.append([Paragraph(_inline(c), ParagraphStyle(
                "tc", parent=st["Normal"], fontSize=8, leading=10)) for c in cells])
        if rows:
            t = Table(rows, colWidths=[58 * mm, 22 * mm, 30 * mm, 62 * mm],
                      repeatRows=1)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a1a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
            ]))
            story.append(t)
            story.append(Spacer(1, 6))
        rail_table_buf.clear()

    sig_added = False
    for p in paras:
        if p.lstrip().startswith("|"):
            rail_table_buf.append(p)
            continue
        flush_rail_table()
        if p == "":
            continue
        if p.startswith("### "):
            story.append(Paragraph(_inline(p[4:]), h2))
        elif re.match(r"^\d+[a-z]?\. ", p):
            story.append(Paragraph(_inline(p), item))
        elif p.startswith("**Subject:"):
            story.append(Paragraph(_inline(p), subj))
        elif p.startswith("Kind regards,"):
            story.append(Spacer(1, 10))
            story.append(Paragraph("Kind regards,", body))
            story.append(Spacer(1, 8))
            if SIGNATURE_IMG.is_file():
                story.append(Image(str(SIGNATURE_IMG), width=90, height=90 * 74 / 224))
            story.append(
                Paragraph("<b>Bryan Maiden</b><br/>Director — Kore Collective Pty Ltd<br/>"
                          "KoreNet Treasury Operations<br/>bryan@korenet.cloud", body))
            if STAMP_IMG.is_file():
                story.append(Spacer(1, 6))
                story.append(Image(str(STAMP_IMG), width=110, height=110 * 1024 / 1536))
            sig_added = True
        elif sig_added:
            continue  # skip the duplicated md sign-off line
        else:
            story.append(Paragraph(_inline(p), body))
    flush_rail_table()

    # Annexure A — fields for the bank to complete
    if capture:
        story.append(PageBreak())
        story.append(Paragraph(
            "<b>Annexure A — Confirmation fields (for Macquarie to complete)</b>", h2))
        rows = [[Paragraph("<b>" + _inline(c) + "</b>",
                           ParagraphStyle("th", parent=st["Normal"], fontSize=8))
                 for c in capture[0]]]
        for r in capture[1:]:
            rows.append([Paragraph(_inline(c), ParagraphStyle(
                "tc2", parent=st["Normal"], fontSize=8, leading=10)) for c in r])
        t = Table(rows, colWidths=[85 * mm, 45 * mm, 42 * mm], repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a1a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(t)

    doc = BaseDocTemplate(
        str(OUT_PDF), pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=HEADER_H + TOP_PAD, bottomMargin=FOOTER_H + BOT_PAD,
        title="Macquarie Bank — API Fund Delivery and Payment Rails Request",
        author="Kore Collective Pty Ltd",
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="letter", frames=[frame], onPage=_on_page)])
    doc.build(story)
    print(f"-> {OUT_PDF} ({OUT_PDF.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build()
