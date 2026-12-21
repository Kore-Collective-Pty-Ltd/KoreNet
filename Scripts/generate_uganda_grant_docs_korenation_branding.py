#!/usr/bin/env python3
"""Render the Uganda sovereign-grant contract/onboarding Markdown set (in
``docs/grants/uganda/``) into KoreNation-branded PDF and Word (.docx)
versions, one pair per source document.

This is a presentation-layer converter only: it re-formats the existing,
already-reviewed Markdown content. It does not change wording, add new
clauses, invent figures, or alter any placeholder/blank field. Every
"[TBD]" and every blank signature line in the source Markdown remains
blank/`[TBD]` in the rendered output.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    Image,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = REPO_ROOT / "docs" / "grants" / "uganda"
OUTPUT_DIR = (
    REPO_ROOT
    / "deliverables"
    / "country_grant_proposals"
    / "uganda_contracts_and_onboarding"
    / date.today().isoformat()
)
CREST_PATH = REPO_ROOT / "assets" / "branding" / "korenation_crest.png"
CREST_SIZE_MM = 26

ORG = "Kore Collective (Pty) Ltd"
ORG_REG = "Reg 2020/118214/07"
BRAND = "KoreNation"
CONFIDENTIAL_NOTE = (
    "CONFIDENTIAL \u2014 Draft for review. No funds are committed or "
    "disbursed by this document."
)

NAVY = colors.HexColor("#0B1F3A")
NAVY_LIGHT = colors.HexColor("#16335C")
GOLD = colors.HexColor("#C6A15B")
GOLD_LIGHT = colors.HexColor("#E4D2A6")
INK = colors.HexColor("#1A1A1A")
SLATE = colors.HexColor("#4A5568")
PAPER = colors.HexColor("#FBFAF6")
PALE_GOLD = colors.HexColor("#FFF8E1")
LINE = colors.HexColor("#D8D2C2")

DOCX_NAVY = RGBColor(0x0B, 0x1F, 0x3A)
DOCX_GOLD = RGBColor(0xC6, 0xA1, 0x5B)
DOCX_INK = RGBColor(0x1A, 0x1A, 0x1A)
DOCX_SLATE = RGBColor(0x4A, 0x55, 0x68)

DOCUMENTS = (
    ("README.md", "KoreNation_Uganda_Grant_Contracts_and_Onboarding_Index"),
    (
        "00_Sovereign_Grant_Agreement_DRAFT.md",
        "KoreNation_Uganda_Sovereign_Grant_Agreement_DRAFT",
    ),
    (
        "01_Country_Onboarding_Application_Form.md",
        "KoreNation_Uganda_Country_Onboarding_Application_Form",
    ),
    (
        "02_Authorized_Signatory_and_Banking_Details_Form.md",
        "KoreNation_Uganda_Authorized_Signatory_and_Banking_Details_Form",
    ),
)


# ---------------------------------------------------------------------------
# Markdown -> block parser (covers only the constructs used in these 4 files)
# ---------------------------------------------------------------------------


@dataclass
class Block:
    kind: str
    text: str = ""
    items: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    level: int = 0


_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_TABLE_SEP_RE = re.compile(r"^\|[\s:\-|]+\|$")
_BULLET_RE = re.compile(r"^-\s+(.*)$")
_ORDERED_RE = re.compile(r"^(\d+)\.\s+(.*)$")
_LETTER_RE = re.compile(r"^\(([a-z0-9]+)\)\s+(.*)$")
_FIELD_LINE_RE = re.compile(r"^.{0,80}:\s*_{3,}\s*$")


def strip_links(text: str) -> str:
    return _LINK_RE.sub(r"\1", text)


def parse_markdown(path: Path) -> list[Block]:
    blocks: list[Block] = []
    mode: str | None = None
    para_buf: list[str] = []
    quote_buf: list[str] = []
    table_rows: list[list[str]] = []
    code_buf: list[str] = []
    in_code = False

    def flush() -> None:
        nonlocal mode, para_buf, quote_buf, table_rows
        if mode == "para" and para_buf:
            blocks.append(Block(kind="p", text=strip_links(" ".join(para_buf))))
        elif mode == "quote" and quote_buf:
            blocks.append(Block(kind="bq", text=strip_links(" ".join(quote_buf))))
        elif mode == "table" and table_rows:
            blocks.append(Block(kind="table", rows=[list(r) for r in table_rows]))
        para_buf = []
        quote_buf = []
        table_rows = []
        mode = None

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        s = raw_line.strip()

        if s.startswith("```"):
            if in_code:
                blocks.append(Block(kind="code", text="\n".join(code_buf)))
                code_buf = []
                in_code = False
            else:
                flush()
                in_code = True
            continue
        if in_code:
            code_buf.append(raw_line)
            continue

        if s == "":
            flush()
            continue

        heading_match = re.match(r"^(#{1,6})\s+(.*)$", s)
        if heading_match:
            flush()
            blocks.append(
                Block(
                    kind="h",
                    level=len(heading_match.group(1)),
                    text=strip_links(heading_match.group(2)),
                )
            )
            continue

        if re.match(r"^-{3,}$", s):
            flush()
            blocks.append(Block(kind="hr"))
            continue

        if s.startswith(">"):
            if mode != "quote":
                flush()
                mode = "quote"
            quote_buf.append(s.lstrip(">").strip())
            continue

        if s.startswith("|"):
            if mode != "table":
                flush()
                mode = "table"
            if _TABLE_SEP_RE.match(s):
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            table_rows.append(cells)
            continue

        if _FIELD_LINE_RE.match(s):
            flush()
            blocks.append(Block(kind="p", text=strip_links(s)))
            continue

        bullet_match = _BULLET_RE.match(s)
        ordered_match = _ORDERED_RE.match(s)
        letter_match = _LETTER_RE.match(s)
        if bullet_match or ordered_match or letter_match:
            if mode != "list":
                flush()
                mode = "list"
                blocks.append(Block(kind="ul", items=[]))
            if bullet_match:
                item_text = bullet_match.group(1)
            elif ordered_match:
                item_text = f"{ordered_match.group(1)}. {ordered_match.group(2)}"
            else:
                item_text = f"({letter_match.group(1)}) {letter_match.group(2)}"
            blocks[-1].items.append(strip_links(item_text))
            continue

        if mode == "list" and blocks and blocks[-1].kind == "ul":
            blocks[-1].items[-1] += " " + s
            continue

        if mode != "para":
            flush()
            mode = "para"
        para_buf.append(s)

    flush()
    return blocks


# ---------------------------------------------------------------------------
# Inline markup (bold / italic / code) shared parsing
# ---------------------------------------------------------------------------

_INLINE_RE = re.compile(r"\*\*(?P<bold>.+?)\*\*|\*(?P<italic>[^*]+?)\*|`(?P<code>[^`]+?)`")


def inline_segments(text: str) -> list[tuple[str, str]]:
    """Return [(text, kind)] where kind in {'plain','bold','italic','code'}."""
    segments: list[tuple[str, str]] = []
    pos = 0
    for m in _INLINE_RE.finditer(text):
        if m.start() > pos:
            segments.append((text[pos : m.start()], "plain"))
        if m.group("bold") is not None:
            segments.append((m.group("bold"), "bold"))
        elif m.group("italic") is not None:
            segments.append((m.group("italic"), "italic"))
        else:
            segments.append((m.group("code"), "code"))
        pos = m.end()
    if pos < len(text):
        segments.append((text[pos:], "plain"))
    return segments


def to_reportlab_markup(text: str) -> str:
    escaped_segments = []
    for chunk, kind in inline_segments(text):
        chunk = chunk.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if kind == "bold":
            escaped_segments.append(f"<b>{chunk}</b>")
        elif kind == "italic":
            escaped_segments.append(f"<i>{chunk}</i>")
        elif kind == "code":
            escaped_segments.append(f'<font face="Courier">{chunk}</font>')
        else:
            escaped_segments.append(chunk)
    return "".join(escaped_segments)


def add_docx_runs(paragraph, text: str, color: RGBColor = DOCX_INK) -> None:
    for chunk, kind in inline_segments(text):
        run = paragraph.add_run(chunk)
        run.font.color.rgb = color
        if kind == "bold":
            run.bold = True
        elif kind == "italic":
            run.italic = True
        elif kind == "code":
            run.font.name = "Consolas"


# ---------------------------------------------------------------------------
# PDF rendering
# ---------------------------------------------------------------------------


def _pdf_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "brand": ParagraphStyle(
            "brand", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=28, textColor=GOLD, alignment=TA_CENTER, leading=32,
        ),
        "csub": ParagraphStyle(
            "csub", parent=base["Normal"], fontName="Helvetica", fontSize=11,
            textColor=colors.white, alignment=TA_CENTER, leading=16,
        ),
        "ctitle": ParagraphStyle(
            "ctitle", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=19, textColor=colors.white, alignment=TA_CENTER, leading=24,
        ),
        "cgold": ParagraphStyle(
            "cgold", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=13, textColor=GOLD_LIGHT, alignment=TA_CENTER, leading=18,
        ),
        "h1": ParagraphStyle(
            "h1", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=13,
            textColor=NAVY, leading=17, spaceBefore=13, spaceAfter=5,
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=11,
            textColor=NAVY_LIGHT, leading=15, spaceBefore=9, spaceAfter=3,
        ),
        "h3": ParagraphStyle(
            "h3", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=10,
            textColor=SLATE, leading=14, spaceBefore=6, spaceAfter=2,
        ),
        "body": ParagraphStyle(
            "body", parent=base["Normal"], fontName="Helvetica", fontSize=9.6,
            textColor=INK, leading=14, alignment=TA_JUSTIFY, spaceAfter=6,
        ),
        "bullet": ParagraphStyle(
            "bullet", parent=base["Normal"], fontName="Helvetica", fontSize=9.6,
            textColor=INK, leading=14, alignment=TA_JUSTIFY, leftIndent=14,
            spaceAfter=3,
        ),
        "notice": ParagraphStyle(
            "notice", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=9,
            textColor=NAVY, leading=13, alignment=TA_JUSTIFY,
        ),
        "cell": ParagraphStyle(
            "cell", parent=base["Normal"], fontName="Helvetica", fontSize=8.6,
            textColor=INK, leading=12,
        ),
        "cellh": ParagraphStyle(
            "cellh", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8.6,
            textColor=colors.white, leading=12,
        ),
        "code": ParagraphStyle(
            "code", parent=base["Normal"], fontName="Courier", fontSize=8.2,
            textColor=INK, leading=11,
        ),
    }


ST = _pdf_styles()


def _cover_bg(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(NAVY)
    canvas.rect(0, 0, w, h, fill=1, stroke=0)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 6 * mm, w, 6 * mm, fill=1, stroke=0)
    canvas.rect(0, 0, w, 6 * mm, fill=1, stroke=0)
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(0.7)
    canvas.rect(16 * mm, 16 * mm, w - 32 * mm, h - 32 * mm, stroke=1, fill=0)
    canvas.restoreState()


def _body_bg(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(NAVY)
    canvas.rect(0, h - 16 * mm, w, 16 * mm, fill=1, stroke=0)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 16.8 * mm, w, 0.8 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 9.5)
    canvas.drawString(18 * mm, h - 11 * mm, doc._hdr)
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 14 * mm, w - 18 * mm, 14 * mm)
    canvas.setFillColor(SLATE)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(18 * mm, 9.5 * mm, doc._foot)
    canvas.drawRightString(w - 18 * mm, 9.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _pdf_doc(path: Path, title: str, hdr: str, foot: str) -> BaseDocTemplate:
    d = BaseDocTemplate(
        str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=22 * mm, bottomMargin=18 * mm, title=title, author=ORG,
    )
    d._hdr = hdr
    d._foot = foot
    fc = Frame(0, 0, *A4, id="c", leftPadding=28 * mm, rightPadding=28 * mm,
               topPadding=34 * mm, bottomPadding=34 * mm)
    fb = Frame(d.leftMargin, d.bottomMargin, d.width, d.height, id="b")
    d.addPageTemplates([
        PageTemplate(id="cover", frames=[fc], onPage=_cover_bg),
        PageTemplate(id="body", frames=[fb], onPage=_body_bg),
    ])
    return d


def _pdf_cover(story: list[Any], title: str, kind: str) -> None:
    if CREST_PATH.exists():
        story.append(
            Image(
                str(CREST_PATH),
                width=CREST_SIZE_MM * mm,
                height=CREST_SIZE_MM * mm,
                hAlign="CENTER",
            )
        )
        story.append(Spacer(1, 4 * mm))
    story += [
        Paragraph(BRAND, ST["brand"]),
        Paragraph(ORG, ST["csub"]),
        Spacer(1, 18 * mm),
        Paragraph(title, ST["ctitle"]),
        Spacer(1, 20 * mm),
        Paragraph(kind, ST["cgold"]),
        Spacer(1, 20 * mm),
        Paragraph(f"Date: {date.today().isoformat()}", ST["csub"]),
        Paragraph("CONFIDENTIAL", ST["csub"]),
        Paragraph(f"{ORG} \u2022 {ORG_REG}", ST["csub"]),
    ]
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())


def _pdf_table(rows: list[list[str]]) -> Table:
    ncols = max(len(r) for r in rows)
    norm_rows = [r + [""] * (ncols - len(r)) for r in rows]
    header = [Paragraph(to_reportlab_markup(c), ST["cellh"]) for c in norm_rows[0]]
    body = [
        [Paragraph(to_reportlab_markup(c), ST["cell"]) for c in row]
        for row in norm_rows[1:]
    ]
    data = [header] + body
    col_width = (167 / ncols) * mm
    t = Table(data, colWidths=[col_width] * ncols)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PAPER, colors.white]),
    ]
    t.setStyle(TableStyle(style))
    return t


def render_pdf(
    blocks: list[Block],
    out_path: Path,
    doc_title: str,
    hdr: str,
    cover_kind: str = "SOVEREIGN GRANT PROGRAMME \u2014 UGANDA",
) -> None:
    d = _pdf_doc(out_path, doc_title, f"{BRAND} \u2022 {hdr}", CONFIDENTIAL_NOTE)
    story: list[Any] = []
    _pdf_cover(story, doc_title, cover_kind)

    heading_style_for_level = {2: "h1", 3: "h2", 4: "h3", 5: "h3", 6: "h3"}
    for block in blocks:
        if block.kind == "h":
            style_key = heading_style_for_level.get(block.level, "h1")
            story.append(Paragraph(to_reportlab_markup(block.text), ST[style_key]))
            if block.level == 2:
                story.append(HRFlowable(width="100%", thickness=0.8, color=GOLD, spaceAfter=5))
        elif block.kind == "p":
            story.append(Paragraph(to_reportlab_markup(block.text), ST["body"]))
        elif block.kind == "bq":
            box = Table(
                [[Paragraph(to_reportlab_markup(block.text), ST["notice"])]],
                colWidths=[167 * mm],
            )
            box.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), PALE_GOLD),
                ("BOX", (0, 0), (-1, -1), 0.6, GOLD),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]))
            story.append(box)
            story.append(Spacer(1, 3 * mm))
        elif block.kind == "ul":
            for item in block.items:
                story.append(Paragraph(f"\u2022&nbsp;&nbsp;{to_reportlab_markup(item)}", ST["bullet"]))
        elif block.kind == "table":
            story.append(_pdf_table(block.rows))
            story.append(Spacer(1, 3 * mm))
        elif block.kind == "hr":
            story.append(HRFlowable(width="100%", thickness=0.6, color=LINE, spaceBefore=4, spaceAfter=4))
        elif block.kind == "code":
            story.append(Preformatted(block.text, ST["code"]))
            story.append(Spacer(1, 2 * mm))

    d.build(story)


# ---------------------------------------------------------------------------
# DOCX rendering
# ---------------------------------------------------------------------------


def _set_cell_shading(cell, hex_color: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    cell._tc.get_or_add_tcPr().append(shd)


def _add_docx_footer(document: Document) -> None:
    section = document.sections[0]
    footer = section.footer
    p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    p.text = ""
    run = p.add_run(f"{BRAND} \u2014 Sovereign Grant Programme \u2014 Uganda \u2014 {CONFIDENTIAL_NOTE}")
    run.font.size = Pt(7)
    run.font.color.rgb = DOCX_SLATE
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER


def render_docx(blocks: list[Block], out_path: Path, doc_title: str, hdr: str) -> None:
    document = Document()
    section = document.sections[0]
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)

    if CREST_PATH.exists():
        p = document.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        run.add_picture(str(CREST_PATH), width=Cm(3.2))

    brand_p = document.add_paragraph()
    brand_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    brand_run = brand_p.add_run(BRAND)
    brand_run.bold = True
    brand_run.font.size = Pt(26)
    brand_run.font.color.rgb = DOCX_GOLD

    org_p = document.add_paragraph()
    org_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    org_run = org_p.add_run(ORG)
    org_run.font.size = Pt(11)
    org_run.font.color.rgb = DOCX_SLATE

    document.add_paragraph()
    title_p = document.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_p.add_run(doc_title)
    title_run.bold = True
    title_run.font.size = Pt(18)
    title_run.font.color.rgb = DOCX_NAVY

    kind_p = document.add_paragraph()
    kind_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    kind_run = kind_p.add_run("SOVEREIGN GRANT PROGRAMME \u2014 UGANDA")
    kind_run.bold = True
    kind_run.font.size = Pt(12)
    kind_run.font.color.rgb = DOCX_GOLD

    document.add_paragraph()
    meta_p = document.add_paragraph()
    meta_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_run = meta_p.add_run(f"Date: {date.today().isoformat()}  |  CONFIDENTIAL  |  {ORG_REG}")
    meta_run.font.size = Pt(9)
    meta_run.font.color.rgb = DOCX_SLATE

    document.add_page_break()

    heading_level_for = {2: 1, 3: 2, 4: 3, 5: 3, 6: 3}
    for block in blocks:
        if block.kind == "h":
            level = heading_level_for.get(block.level, 1)
            heading = document.add_heading(level=level)
            add_docx_runs(heading, block.text, color=DOCX_NAVY)
        elif block.kind == "p":
            para = document.add_paragraph()
            add_docx_runs(para, block.text)
        elif block.kind == "bq":
            para = document.add_paragraph()
            para.paragraph_format.left_indent = Cm(0.6)
            run = para.add_run("\u25b8 ")
            run.bold = True
            run.font.color.rgb = DOCX_GOLD
            add_docx_runs(para, block.text, color=DOCX_NAVY)
            for run in para.runs[1:]:
                run.italic = True
        elif block.kind == "ul":
            for item in block.items:
                para = document.add_paragraph(style="List Bullet")
                add_docx_runs(para, item)
        elif block.kind == "table":
            ncols = max(len(r) for r in block.rows)
            rows = [r + [""] * (ncols - len(r)) for r in block.rows]
            table = document.add_table(rows=len(rows), cols=ncols)
            table.style = "Table Grid"
            for r_idx, row in enumerate(rows):
                for c_idx, cell_text in enumerate(row):
                    cell = table.cell(r_idx, c_idx)
                    cell.text = ""
                    para = cell.paragraphs[0]
                    if r_idx == 0:
                        _set_cell_shading(cell, "16335C")
                        run = para.add_run(cell_text)
                        run.bold = True
                        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                        run.font.size = Pt(9)
                    else:
                        add_docx_runs(para, cell_text)
            document.add_paragraph()
        elif block.kind == "hr":
            document.add_paragraph("\u2500" * 40).alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif block.kind == "code":
            para = document.add_paragraph()
            run = para.add_run(block.text)
            run.font.name = "Consolas"
            run.font.size = Pt(9)

    _add_docx_footer(document)
    document.save(str(out_path))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {
        "schema": "korenet.uganda-grant-contracts-onboarding-branded/v1",
        "generatedDate": date.today().isoformat(),
        "brand": BRAND,
        "sourceDirectory": str(SOURCE_DIR.relative_to(REPO_ROOT)).replace("\\", "/"),
        "proposalStatus": "CONDITIONAL PROPOSAL - NO FUNDS COMMITTED OR DISBURSED",
        "documents": [],
    }

    for filename, out_stem in DOCUMENTS:
        source_path = SOURCE_DIR / filename
        if not source_path.exists():
            raise FileNotFoundError(f"Missing source document: {source_path}")
        blocks = parse_markdown(source_path)

        doc_title = filename
        if blocks and blocks[0].kind == "h" and blocks[0].level == 1:
            doc_title = blocks[0].text
            blocks = blocks[1:]

        pdf_path = OUTPUT_DIR / f"{out_stem}.pdf"
        docx_path = OUTPUT_DIR / f"{out_stem}.docx"
        render_pdf(blocks, pdf_path, doc_title, filename)
        render_docx(blocks, docx_path, doc_title, filename)

        manifest["documents"].append(
            {
                "sourceMarkdown": str(source_path.relative_to(REPO_ROOT)).replace("\\", "/"),
                "title": doc_title,
                "pdf": {
                    "filename": pdf_path.name,
                    "sha256": file_sha256(pdf_path),
                    "sizeBytes": pdf_path.stat().st_size,
                },
                "docx": {
                    "filename": docx_path.name,
                    "sha256": file_sha256(docx_path),
                    "sizeBytes": docx_path.stat().st_size,
                },
            }
        )
        print(f"[ok] {filename} -> {pdf_path.name}, {docx_path.name}")

    manifest_path = OUTPUT_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"outputDirectory": str(OUTPUT_DIR), "documentCount": len(DOCUMENTS)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
