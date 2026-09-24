#!/usr/bin/env python3
"""Render the Oman fund-release pack to branded PDFs.

Markdown -> PDF via reportlab, SVG -> PDF via svglib. Offline only: no diagram
content leaves the machine.
"""

from __future__ import annotations

import argparse
import re
import sys
from html import escape
from pathlib import Path

from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
PACK_DIR = REPO_ROOT / "deliverables" / "oman" / "2026-09-23"
DIAGRAM_DIR = PACK_DIR / "diagrams"

PLATFORM = "KORENATION"
COMPANY_NAME = "Kore Collective (Pty) Ltd"
REG_NO = "2020/118214/07"
TAGLINE = "Shaping the Character of Africa"
PACK_REFERENCE = "KRN-OM-MOF-20260923-001"

NAVY = colors.HexColor("#003366")
GREEN = colors.HexColor("#00A676")
GOLD = colors.HexColor("#C9A227")
INK = colors.HexColor("#1b2b36")
MUTED = colors.HexColor("#5b6b76")
RULE = colors.HexColor("#8293a1")
BAND = colors.HexColor("#f2f5f7")

rl_config.invariant = True

DOC_TITLES = {
    "00": "Letter to the Minister of Finance",
    "01": "Annex 01 - Requirements and Evidence Schedule",
    "02": "Annex 02 - Draft Forms and Capture Fields",
    "03": "Annex 03 - Technical, Onboarding and Contract Annex",
    "04": "Annex 04 - Process Flow Diagrams",
    "05": "Annex 05 - Release Process Infographic",
    "06": "Annex 06 - Location and Provenance Statement",
    "RE": "Oman Fund-Release Pack - Index",
}


# --------------------------------------------------------------------------
# page furniture
# --------------------------------------------------------------------------
def _decorate(canvas, doc, title: str, footer: str = "") -> None:
    canvas.saveState()
    w, h = A4

    canvas.setFillColor(NAVY)
    canvas.rect(0, h - 20 * mm, w, 20 * mm, stroke=0, fill=1)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 20.8 * mm, w, 0.8 * mm, stroke=0, fill=1)

    canvas.setFillColor(colors.HexColor("#F0D67A"))
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(15 * mm, h - 8.5 * mm, PLATFORM)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(15 * mm, h - 14.5 * mm, COMPANY_NAME)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawRightString(w - 15 * mm, h - 8.5 * mm, title)
    canvas.drawRightString(w - 15 * mm, h - 14.5 * mm, TAGLINE)

    canvas.setFillColor(GREEN)
    canvas.rect(0, 0, w, 12 * mm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(15 * mm, 7 * mm, f"Registration No: {REG_NO}")
    canvas.drawString(15 * mm, 3.4 * mm, f"Reference: {PACK_REFERENCE}")
    canvas.drawCentredString(
        w / 2.0, 5 * mm,
        footer or "Confidential - request document. Not evidence of funds.",
    )
    canvas.drawRightString(w - 15 * mm, 5 * mm, f"Page {canvas.getPageNumber()}")
    canvas.restoreState()


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()["BodyText"]
    mk = lambda **kw: ParagraphStyle(alignment=TA_LEFT, parent=base, **kw)
    return {
        "h1": mk(
            name="h1", fontName="Helvetica-Bold", fontSize=17, leading=21,
            textColor=NAVY, spaceBefore=4, spaceAfter=8,
        ),
        "h2": mk(
            name="h2", fontName="Helvetica-Bold", fontSize=12.5, leading=16,
            textColor=NAVY, spaceBefore=12, spaceAfter=5,
        ),
        "h3": mk(
            name="h3", fontName="Helvetica-Bold", fontSize=10.5, leading=13.5,
            textColor=colors.HexColor("#14506b"), spaceBefore=9, spaceAfter=4,
        ),
        "h4": mk(
            name="h4", fontName="Helvetica-BoldOblique", fontSize=9.5, leading=12.5,
            textColor=colors.HexColor("#14506b"), spaceBefore=7, spaceAfter=3,
        ),
        "body": mk(
            name="body", fontName="Helvetica", fontSize=9, leading=12.5,
            textColor=INK, spaceAfter=5,
        ),
        "cell": mk(name="cell", fontName="Helvetica", fontSize=7.6, leading=9.8, textColor=INK),
        "cellh": mk(
            name="cellh", fontName="Helvetica-Bold", fontSize=7.6, leading=9.8,
            textColor=colors.white,
        ),
        "li": mk(
            name="li", fontName="Helvetica", fontSize=9, leading=12.5,
            textColor=INK, leftIndent=10, bulletIndent=2, spaceAfter=2.5,
        ),
        "quote": mk(
            name="quote", fontName="Helvetica-Oblique", fontSize=8.8, leading=12,
            textColor=colors.HexColor("#42566b"), leftIndent=8, rightIndent=6,
            spaceBefore=3, spaceAfter=3,
        ),
        "code": mk(
            name="code", fontName="Courier", fontSize=7.4, leading=9.6,
            textColor=colors.HexColor("#243b4a"), leftIndent=6,
        ),
        "caption": mk(
            name="caption", fontName="Helvetica-Oblique", fontSize=7.8, leading=10,
            textColor=MUTED, spaceBefore=2, spaceAfter=8,
        ),
    }


# --------------------------------------------------------------------------
# markdown
# --------------------------------------------------------------------------
def _inline(text: str) -> str:
    out = text.strip()
    out = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", out)          # links -> label
    out = re.sub(r"<br\s*/?>", " ", out, flags=re.I)
    out = re.sub(r"<!--.*?-->", "", out)
    out = escape(out)
    out = re.sub(r"`([^`]+)`", r"<font name='Courier' size='8'>\1</font>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", out)
    out = out.replace("[ ]", "&#9744;").replace("[x]", "&#9746;")
    return out


def _split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_divider(cells: list[str]) -> bool:
    return bool(cells) and all(set(c) <= {"-", ":", " "} and "-" in c for c in cells)


def _table(rows: list[list[str]], st: dict) -> Table:
    if not rows:
        raise ValueError("empty table")
    ncols = max(len(r) for r in rows)
    rows = [r + [""] * (ncols - len(r)) for r in rows]

    weights = []
    for c in range(ncols):
        longest = max((len(rows[r][c]) for r in range(len(rows))), default=1)
        weights.append(max(6, min(longest, 70)))
    total = float(sum(weights))
    avail = 17.2 * cm
    widths = [max(1.5 * cm, avail * (wt / total)) for wt in weights]
    scale = avail / sum(widths)
    widths = [w * scale for w in widths]

    data = [[Paragraph(_inline(c), st["cellh"]) for c in rows[0]]]
    data += [[Paragraph(_inline(c), st["cell"]) for c in r] for r in rows[1:]]

    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("GRID", (0, 0), (-1, -1), 0.35, RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BAND]),
            ]
        )
    )
    return t


def _quote_block(lines: list[str], st: dict) -> Table:
    body = [Paragraph(_inline(x), st["quote"]) for x in lines if x.strip()]
    t = Table([[body]], colWidths=[17.2 * cm], hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fbfaf4")),
                ("LINEBEFORE", (0, 0), (0, -1), 2.2, GOLD),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return t


def _code_block(lines: list[str], st: dict, label: str | None) -> KeepTogether:
    flow = []
    if label:
        flow.append(Paragraph(label, st["caption"]))
    inner = [Paragraph(escape(x) or "&nbsp;", st["code"]) for x in lines]
    t = Table([[inner]], colWidths=[17.2 * cm], hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f7f9")),
                ("BOX", (0, 0), (-1, -1), 0.4, RULE),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    flow.append(t)
    flow.append(Spacer(1, 6))
    return KeepTogether(flow)


def _scaled_drawing(svg_path: Path, max_w: float, max_h: float):
    from svglib.svglib import svg2rlg

    drawing = svg2rlg(str(svg_path))
    if drawing is None:
        raise RuntimeError(f"could not parse {svg_path.name}")
    scale = min(max_w / drawing.width, max_h / drawing.height)
    drawing.scale(scale, scale)
    drawing.width *= scale
    drawing.height *= scale
    drawing.hAlign = "CENTER"
    return drawing


def build_story(md: str, st: dict, diagrams: list[Path] | None = None) -> list:
    story: list = []
    diagrams = list(diagrams or [])
    diagram_n = 0
    lines = md.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        stripped = line.strip()

        if not stripped or stripped.startswith("<!--"):
            i += 1
            continue

        if stripped.startswith("```"):
            fence = stripped[3:].strip().lower()
            buf = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i].rstrip())
                i += 1
            i += 1

            if fence == "mermaid" and diagram_n < len(diagrams):
                svg = diagrams[diagram_n]
                diagram_n += 1
                story.append(Spacer(1, 4))
                story.append(
                    _scaled_drawing(svg, 17.2 * cm, A4[1] - 70 * mm)
                )
                story.append(Spacer(1, 10))
                continue

            label = (
                "Diagram definition (Mermaid)" if fence == "mermaid" else None
            )
            story.append(_code_block(buf, st, label))
            continue

        if set(stripped) <= {"-", "*", "_"} and len(stripped) >= 3:
            story.append(Spacer(1, 3))
            story.append(HRFlowable(width="100%", thickness=0.7, color=GOLD))
            story.append(Spacer(1, 7))
            i += 1
            continue

        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            text = stripped.lstrip("#").strip()
            key = {1: "h1", 2: "h2", 3: "h3"}.get(level, "h4")
            story.append(Paragraph(_inline(text), st[key]))
            if level == 1:
                story.append(HRFlowable(width="100%", thickness=1.4, color=GOLD))
                story.append(Spacer(1, 8))
            i += 1
            continue

        if stripped.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            story.append(Spacer(1, 3))
            story.append(_quote_block(buf, st))
            story.append(Spacer(1, 6))
            continue

        if stripped.startswith("|"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = _split_row(lines[i])
                if not _is_divider(cells):
                    buf.append(cells)
                i += 1
            if buf:
                story.append(Spacer(1, 3))
                story.append(_table(buf, st))
                story.append(Spacer(1, 8))
            continue

        m = re.match(r"^\s*(?:[-*]|\d+\.)\s+(.*)$", line)
        if m:
            bullet = "\u2022" if re.match(r"^\s*[-*]\s", line) else ""
            story.append(
                Paragraph(_inline(m.group(1)), st["li"], bulletText=bullet or None)
            )
            i += 1
            continue

        story.append(Paragraph(_inline(stripped), st["body"]))
        i += 1

    return story


def render_markdown(src: Path, out: Path, title: str, diagrams: list[Path] | None = None) -> None:
    st = _styles()
    story = build_story(src.read_text(encoding="utf-8"), st, diagrams)
    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=27 * mm,
        bottomMargin=17 * mm,
        title=title,
        author=COMPANY_NAME,
        subject=PACK_REFERENCE,
    )
    cb = lambda c, d: _decorate(c, d, title)
    doc.build(story, onFirstPage=cb, onLaterPages=cb)


def render_svg(src: Path, out: Path, title: str, footer: str = "") -> None:
    drawing = _scaled_drawing(src, A4[0] - 30 * mm, A4[1] - 44 * mm)

    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=27 * mm,
        bottomMargin=17 * mm,
        title=title,
        author=COMPANY_NAME,
        subject=PACK_REFERENCE,
    )
    cb = lambda c, d: _decorate(c, d, title, footer)
    doc.build([drawing], onFirstPage=cb, onLaterPages=cb)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack-dir", type=Path, default=PACK_DIR)
    args = ap.parse_args()

    pack: Path = args.pack_dir
    if not pack.is_dir():
        print(f"pack directory not found: {pack}", file=sys.stderr)
        return 2

    sources = sorted(
        [p for p in pack.iterdir() if p.suffix.lower() in {".md", ".svg"}],
        key=lambda p: p.name,
    )
    if not sources:
        print(f"no source documents in {pack}", file=sys.stderr)
        return 2

    failures = 0
    diagrams = sorted(DIAGRAM_DIR.glob("*.svg")) if DIAGRAM_DIR.is_dir() else []
    if not diagrams:
        print(
            "  note: no diagrams found - run Scripts/render_oman_pack_diagrams.py "
            "first or Annex 04 falls back to Mermaid source",
            file=sys.stderr,
        )

    for src in sources:
        title = DOC_TITLES.get(src.name[:2], src.stem)
        out = src.with_suffix(".pdf")
        try:
            if src.suffix.lower() == ".svg":
                render_svg(src, out, title)
            else:
                render_markdown(
                    src, out, title, diagrams if src.name.startswith("04") else None
                )
            print(f"  OK    {out.name:52} {out.stat().st_size / 1024:7.1f} KB")
        except Exception as exc:  # surfaced, never silently skipped
            failures += 1
            print(f"  FAIL  {src.name:52} {exc}", file=sys.stderr)

    print(f"\n  {len(sources) - failures}/{len(sources)} rendered -> {pack}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
