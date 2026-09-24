#!/usr/bin/env python3
"""Export AFRA Global markdown to branded PDF.

Renders every programme document into /exports/pdf using the KoreNation design
system in brand.py. Handles the markdown subset the programme actually uses:
headings, paragraphs, tables, lists, blockquotes, fenced code, links, emphasis
and horizontal rules.

Usage:
    python AFRA_GLOBAL/_tooling/export_pdf.py                 # everything
    python AFRA_GLOBAL/_tooling/export_pdf.py --only 05_Constitution
    python AFRA_GLOBAL/_tooling/export_pdf.py --file path/to/doc.md
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from datetime import date
from pathlib import Path

from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate, CondPageBreak, Frame, HRFlowable, KeepTogether,
    NextPageTemplate, PageBreak, PageTemplate, Paragraph, Preformatted, Spacer,
    Table,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "exports" / "pdf"
TODAY = date.today().isoformat()


# --------------------------------------------------------------------------
# Inline markdown
# --------------------------------------------------------------------------

def inline(text: str) -> str:
    """Convert inline markdown to reportlab mini-HTML."""
    # Protect code spans first so their contents are not further transformed.
    spans: list[str] = []

    def stash(m):
        spans.append(m.group(1))
        return f"\x00{len(spans) - 1}\x00"

    text = re.sub(r"`([^`]+)`", stash, text)
    text = html.escape(text, quote=False)

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)          # links -> label
    text = re.sub(r"\*\*\*(.+?)\*\*\*", r"<b><i>\1</i></b>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", text)
    text = re.sub(r"~~(.+?)~~", r"<strike>\1</strike>", text)

    def restore(m):
        code = html.escape(spans[int(m.group(1))], quote=False)
        return (f'<font face="{brand.MONO}" size="8" '
                f'color="{brand.HEX["forest-deep"]}">{code}</font>')

    text = re.sub(r"\x00(\d+)\x00", restore, text)
    return text.replace("—", "&#8212;").replace("–", "&#8211;")


def split_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", line)]


def is_divider(line: str) -> bool:
    return bool(re.fullmatch(r"\|?[\s:|-]*-{2,}[\s:|-]*\|?", line.strip()))


# --------------------------------------------------------------------------
# Block parsing
# --------------------------------------------------------------------------

def parse(md: str, ss, width: float) -> list:
    flow: list = []
    lines = md.replace("\r\n", "\n").split("\n")
    i, n = 0, len(lines)
    first_h1 = True

    while i < n:
        raw = lines[i]
        line = raw.rstrip()

        if not line.strip():
            i += 1
            continue

        # Fenced code
        if line.lstrip().startswith("```"):
            fence = line.strip()[:3]
            lang = line.strip()[3:].strip().lower()
            i += 1
            body: list[str] = []
            while i < n and not lines[i].strip().startswith(fence):
                body.append(lines[i])
                i += 1
            i += 1
            text = "\n".join(body)
            if lang == "mermaid":
                flow.append(Paragraph(
                    "<b>Diagram</b> &#8212; Mermaid source retained in the "
                    "markdown record.", ss["Caption"]))
            flow.append(Preformatted(text, ss["Code"], maxLineLength=96))
            continue

        # Horizontal rule
        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", line.strip()):
            flow.append(Spacer(1, 3 * mm))
            flow.append(HRFlowable(width="100%", thickness=0.6,
                                   color=brand.LINE, spaceAfter=4 * mm))
            i += 1
            continue

        # Heading
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            lvl, txt = len(m.group(1)), m.group(2).strip()
            if lvl == 1:
                if not first_h1:
                    flow.append(PageBreak())
                first_h1 = False
                flow.append(Paragraph(inline(txt), ss["H1"]))
                flow.append(HRFlowable(width="34%", thickness=2.2,
                                       color=brand.GOLD, spaceAfter=6 * mm,
                                       hAlign="LEFT"))
            else:
                style = ss[f"H{min(lvl, 4)}"]
                flow.append(CondPageBreak(24 * mm))
                flow.append(Paragraph(inline(txt), style))
            i += 1
            continue

        # Table
        if line.strip().startswith("|") and i + 1 < n and is_divider(lines[i + 1]):
            head = split_row(line)
            i += 2
            rows: list[list[str]] = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            flow.append(build_table(head, rows, ss, width))
            continue

        # Blockquote
        if line.lstrip().startswith(">"):
            buf: list[str] = []
            while i < n and lines[i].lstrip().startswith(">"):
                buf.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            text = " ".join(x.strip() for x in buf if x.strip())
            if text:
                flow.append(KeepTogether([
                    Spacer(1, 1.5 * mm),
                    Table([[Paragraph(inline(text), ss["Quote"])]],
                          colWidths=[width],
                          style=[
                              ("LINEBEFORE", (0, 0), (0, -1), 2.2, brand.GOLD),
                              ("LEFTPADDING", (0, 0), (-1, -1), 7),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                              ("TOPPADDING", (0, 0), (-1, -1), 3),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                              ("BACKGROUND", (0, 0), (-1, -1), brand.PAPER),
                          ]),
                    Spacer(1, 2.5 * mm),
                ]))
            continue

        # Lists
        m = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$", raw)
        if m:
            while i < n:
                mm_ = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$", lines[i])
                if not mm_:
                    if lines[i].strip() and lines[i].startswith(("  ", "\t")):
                        # continuation of previous item
                        if flow and isinstance(flow[-1], Paragraph):
                            i += 1
                            continue
                    break
                indent = len(mm_.group(1)) // 2
                marker = mm_.group(2)
                body = mm_.group(3)
                bullet = "&#8226;" if marker in "-*+" else marker
                st = brand.ParagraphStyle(
                    f"li{indent}", parent=ss["Bullet"],
                    leftIndent=(11 + indent * 9) * mm / mm,
                    bulletIndent=(3 + indent * 9) * mm / mm,
                )
                flow.append(Paragraph(inline(body), st, bulletText=bullet))
                i += 1
            flow.append(Spacer(1, 2 * mm))
            continue

        # Paragraph
        buf = [line]
        i += 1
        while i < n and lines[i].strip() and not re.match(
                r"^(#{1,6}\s|\||>|```|\s*([-*+]|\d+[.)])\s|(-{3,}|\*{3,}|_{3,})$)",
                lines[i].strip()):
            buf.append(lines[i].strip())
            i += 1
        flow.append(Paragraph(inline(" ".join(buf)), ss["Body"]))

    return flow


def build_table(head: list[str], rows: list[list[str]], ss, width: float):
    cols = max(len(head), max((len(r) for r in rows), default=0))
    head = (head + [""] * cols)[:cols]

    data = [[Paragraph(inline(c), ss["TableHead"]) for c in head]]
    for r in rows:
        r = (r + [""] * cols)[:cols]
        data.append([Paragraph(inline(c), ss["TableCell"]) for c in r])

    # Weight columns by content length so wide prose columns get the room.
    weights = []
    for c in range(cols):
        longest = max([len(head[c])] + [len(r[c]) if c < len(r) else 0
                                        for r in rows] or [1])
        weights.append(max(longest, 4) ** 0.62)
    total = sum(weights) or 1
    widths = [max(width * w / total, 15 * mm) for w in weights]
    if sum(widths) > width:
        f = width / sum(widths)
        widths = [w * f for w in widths]

    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(brand.TABLE_STYLE)
    return KeepTogether([t, Spacer(1, 4 * mm)]) if len(data) <= 12 else t


# --------------------------------------------------------------------------
# Page furniture
# --------------------------------------------------------------------------

class Doc(BaseDocTemplate):
    def __init__(self, path: Path, title: str, subtitle: str, **kw):
        spec = brand.REPORT
        super().__init__(
            str(path), pagesize=spec.size,
            leftMargin=spec.left, rightMargin=spec.right,
            topMargin=spec.top, bottomMargin=spec.bottom,
            title=title, author="AFRA Global / KoreNation",
            subject=subtitle, creator="AFRA_GLOBAL/_tooling/export_pdf.py", **kw)
        self.doc_title = title
        self.doc_subtitle = subtitle
        fw = self.width
        fh = self.height
        self.addPageTemplates([
            PageTemplate(id="cover",
                         frames=[Frame(spec.left, spec.bottom, fw, fh,
                                       id="cover", leftPadding=0,
                                       rightPadding=0, topPadding=0,
                                       bottomPadding=0)],
                         onPage=self._cover),
            PageTemplate(id="body",
                         frames=[Frame(spec.left, spec.bottom, fw, fh,
                                       id="body", leftPadding=0,
                                       rightPadding=0, topPadding=0,
                                       bottomPadding=0)],
                         onPage=self._body),
        ])

    def _cover(self, c, doc):
        w, h = doc.pagesize
        c.saveState()
        c.setFillColor(brand.FOREST_DEEP)
        c.rect(0, 0, w, h, stroke=0, fill=1)
        c.setFillColor(brand.FOREST)
        c.rect(0, h * 0.62, w, h * 0.38, stroke=0, fill=1)
        c.setStrokeColor(brand.GOLD)
        c.setLineWidth(2.6)
        c.line(26 * mm, h * 0.615, 26 * mm + 46 * mm, h * 0.615)
        c.setFillColor(brand.GOLD)
        c.setFont(brand.SANS, 7.6)
        c.drawString(26 * mm, 20 * mm, "AFRA GLOBAL  ·  KORENATION")
        c.setFillColor(brand.PAPER_DEEP)
        c.drawRightString(w - 22 * mm, 20 * mm, TODAY)
        c.restoreState()

    def _body(self, c, doc):
        w, h = doc.pagesize
        c.saveState()
        c.setFillColor(brand.WHITE)
        c.rect(0, 0, w, h, stroke=0, fill=1)

        c.setFont(brand.SANS, 6.8)
        c.setFillColor(brand.MUTED)
        c.drawString(26 * mm, h - 15 * mm, self.doc_title.upper()[:72])
        c.drawRightString(w - 22 * mm, h - 15 * mm, "AFRA GLOBAL")
        c.setStrokeColor(brand.LINE)
        c.setLineWidth(0.4)
        c.line(26 * mm, h - 17.5 * mm, w - 22 * mm, h - 17.5 * mm)

        c.line(26 * mm, 15 * mm, w - 22 * mm, 15 * mm)
        c.setFillColor(brand.MUTED)
        c.setFont(brand.SANS, 6.6)
        c.drawString(26 * mm, 11 * mm,
                     "Inherits the Charter of Assumptions · Draft, pending approval")
        c.setFillColor(brand.FOREST)
        c.setFont(brand.SANS_B, 8)
        c.drawRightString(w - 22 * mm, 11 * mm, str(doc.page - 1))
        c.restoreState()


def cover(ss, title: str, subtitle: str, doc_id: str) -> list:
    h = brand.REPORT.size[1]
    return [
        Spacer(1, h * 0.30),
        Paragraph(html.escape(title), ss["CoverTitle"]),
        Spacer(1, 5 * mm),
        Paragraph(html.escape(subtitle), ss["CoverSub"]),
        Spacer(1, 20 * mm),
        Paragraph(f"Document ID &#8212; {html.escape(doc_id)}<br/>"
                  f"Generated &#8212; {TODAY}<br/>"
                  "Status &#8212; DRAFT, pending Owner approval",
                  ss["CoverMeta"]),
        NextPageTemplate("body"),
        PageBreak(),
    ]


# --------------------------------------------------------------------------

def meta(md: str, fallback: str) -> tuple[str, str, str]:
    title = fallback
    m = re.search(r"^#\s+(.+)$", md, re.M)
    if m:
        title = m.group(1).strip()
    doc_id = "—"
    m = re.search(r"\|\s*\*\*Document ID\*\*\s*\|\s*([^|]+)\|", md)
    if m:
        doc_id = m.group(1).strip()
    subtitle = ""
    m = re.search(r"\|\s*\*\*Purpose\*\*\s*\|\s*([^|]+)\|", md)
    if m:
        subtitle = m.group(1).strip()
    return title, subtitle, doc_id


def render(src: Path, dst: Path) -> tuple[bool, str]:
    md = src.read_text(encoding="utf-8")
    title, subtitle, doc_id = meta(md, src.stem.replace("_", " ").title())
    ss = brand.stylesheet()
    dst.parent.mkdir(parents=True, exist_ok=True)
    doc = Doc(dst, title, subtitle or "AFRA Global programme document")
    story = cover(ss, title, subtitle or "AFRA Global programme document", doc_id)
    body = parse(md, ss, doc.width)
    # The H1 is already on the cover; drop the duplicate and its rule.
    while body and isinstance(body[0], (Paragraph, HRFlowable)):
        if isinstance(body[0], HRFlowable):
            body.pop(0)
            break
        if body[0].style.name == "H1":
            body.pop(0)
            continue
        break
    story += body
    try:
        doc.build(story)
        return True, ""
    except Exception as e:  # noqa: BLE001 - report, never swallow
        return False, f"{type(e).__name__}: {e}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="limit to one directory, e.g. 05_Constitution")
    ap.add_argument("--file", help="render a single markdown file")
    args = ap.parse_args()

    if args.file:
        src = Path(args.file).resolve()
        srcs = [src]
    else:
        base = ROOT / args.only if args.only else ROOT
        srcs = sorted(p for p in base.rglob("*.md")
                      if "_tooling" not in p.parts and "exports" not in p.parts)

    ok, failed = 0, []
    for src in srcs:
        rel = src.relative_to(ROOT) if ROOT in src.parents or src.parent == ROOT \
            else Path(src.name)
        dst = OUT / rel.with_suffix(".pdf")
        good, err = render(src, dst)
        if good:
            ok += 1
        else:
            failed.append((rel, err))

    print(f"rendered : {ok}")
    print(f"failed   : {len(failed)}")
    for rel, err in failed[:12]:
        print(f"  FAIL {rel}: {err}")
    print(f"output   : {OUT.relative_to(ROOT.parent)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
