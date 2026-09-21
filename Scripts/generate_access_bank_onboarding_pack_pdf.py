#!/usr/bin/env python3
"""Render the Access Bank South Africa onboarding pack markdown to PDF.

Pure-reportlab (no weasyprint/wkhtmltopdf/pandoc PDF-engine dependency, none
of which are usable in this environment). Generic enough to reuse for other
`docs/partners/**/*.md` packs: supports #/##/### headings, `---` rules,
`- ` / `N. ` bullet lists (with nested continuation lines), GFM pipe tables,
and inline `**bold**` / `` `code` ``.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

INLINE_PATTERNS = [
    (re.compile(r"\*\*(.+?)\*\*"), r"<b>\1</b>"),
    (re.compile(r"`([^`]+?)`"), r'<font face="Courier">\1</font>'),
    (re.compile(r"\[([^\]]+)\]\(([^)]+)\)"), r"\1"),
]


def _inline(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # restore entities that the inline patterns themselves need to re-emit
    text = text.replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>")
    for pattern, repl in INLINE_PATTERNS:
        text = pattern.sub(repl, text)
    return text


def _split_row(line: str) -> list[str]:
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return cells


def _is_rule_row(cells: list[str]) -> bool:
    return all(re.fullmatch(r":?-{2,}:?", c or "-") for c in cells)


def build_flowables(md_text: str) -> list:
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=17, spaceAfter=10,
                         textColor=colors.HexColor("#1a2f4b"))
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=13, spaceBefore=14,
                         spaceAfter=6, textColor=colors.HexColor("#1a2f4b"))
    h3 = ParagraphStyle("H3", parent=styles["Heading3"], fontSize=11, spaceBefore=10,
                         spaceAfter=4, textColor=colors.HexColor("#1a2f4b"))
    body = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=9.3, leading=13,
                           spaceAfter=6)
    cell = ParagraphStyle("Cell", parent=body, fontSize=8.5, leading=11, spaceAfter=0)
    cell_head = ParagraphStyle("CellHead", parent=cell, textColor=colors.white,
                                fontName="Helvetica-Bold")
    bullet_style = ParagraphStyle("Bullet", parent=body, fontSize=9.3, leading=13,
                                   spaceAfter=2)

    flow: list = []
    lines = md_text.splitlines()
    i = 0
    n = len(lines)

    def flush_table(start: int) -> int:
        rows = []
        j = start
        while j < n and lines[j].strip().startswith("|"):
            rows.append(_split_row(lines[j]))
            j += 1
        if len(rows) >= 2 and _is_rule_row(rows[1]):
            header, data_rows = rows[0], rows[2:]
        else:
            header, data_rows = rows[0], rows[1:]
        ncols = len(header)
        table_data = [[Paragraph(_inline(h), cell_head) for h in header]]
        for r in data_rows:
            r = (r + [""] * ncols)[:ncols]
            table_data.append([Paragraph(_inline(c), cell) for c in r])
        avail_width = A4[0] - 4.4 * cm
        col_width = avail_width / ncols
        t = Table(table_data, colWidths=[col_width] * ncols, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a2f4b")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b5bcc7")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f4f7")]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        flow.append(t)
        flow.append(Spacer(1, 8))
        return j

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped == "---":
            flow.append(Spacer(1, 6))
            i += 1
            continue

        if stripped.startswith("#### "):
            flow.append(Paragraph(_inline(stripped[5:]), h3))
            i += 1
            continue
        if stripped.startswith("### "):
            flow.append(Paragraph(_inline(stripped[4:]), h3))
            i += 1
            continue
        if stripped.startswith("## "):
            flow.append(Paragraph(_inline(stripped[3:]), h2))
            i += 1
            continue
        if stripped.startswith("# "):
            flow.append(Paragraph(_inline(stripped[2:]), h1))
            i += 1
            continue

        if stripped.startswith("|"):
            i = flush_table(i)
            continue

        bullet_match = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", line)
        if bullet_match:
            flowable, i = _parse_list_block(lines, i, n, 0, bullet_style)
            flow.append(flowable)
            flow.append(Spacer(1, 6))
            continue

        # plain paragraph (accumulate until blank line)
        para_lines = [stripped]
        i += 1
        while i < n and lines[i].strip() and not lines[i].strip().startswith(("#", "|", "-", "*")):
            para_lines.append(lines[i].strip())
            i += 1
        flow.append(Paragraph(_inline(" ".join(para_lines)), body))

    return flow


_BULLET_RE = re.compile(r"^(\s*)([-*]|\d+\.)\s+(.*)$")


def _parse_list_block(lines: list[str], i: int, n: int, base_indent: int, style: ParagraphStyle):
    """Recursively parse a (possibly nested) bullet/numbered list starting at line i.

    Continuation lines (non-blank, non-bullet, more indented than `base_indent`)
    are appended to whichever bullet item most recently opened at this level, so
    no wrapped or nested content is silently dropped or mis-attached.
    """
    first = _BULLET_RE.match(lines[i])
    is_numbered = bool(re.match(r"^\d+\.$", first.group(2)))
    items: list[ListItem] = []

    while i < n:
        m = _BULLET_RE.match(lines[i]) if lines[i].strip() else None
        if not m or len(m.group(1)) < base_indent:
            break
        if len(m.group(1)) > base_indent:
            # a stray deeper bullet without a preceding sibling at this level; stop
            break

        text_parts = [m.group(3)]
        i += 1
        sub_flowable = None
        while i < n and lines[i].strip():
            m2 = _BULLET_RE.match(lines[i])
            if m2:
                if len(m2.group(1)) > base_indent:
                    sub_flowable, i = _parse_list_block(lines, i, n, len(m2.group(1)), style)
                break
            text_parts.append(lines[i].strip())
            i += 1

        para = Paragraph(_inline(" ".join(text_parts)), style)
        items.append(ListItem([para, sub_flowable] if sub_flowable is not None else para))

    bullet_type = "1" if is_numbered else "bullet"
    return (
        ListFlowable(items, bulletType=bullet_type, leftIndent=14 + base_indent, spaceBefore=2, spaceAfter=2),
        i,
    )


def render(md_path: Path, pdf_path: Path) -> None:
    md_text = md_path.read_text(encoding="utf-8")
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=2.2 * cm,
        rightMargin=2.2 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=md_path.stem.replace("_", " "),
    )
    doc.build(build_flowables(md_text))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        default="docs/partners/access-bank-south-africa/ONBOARDING_PACK_ACCESS_BANK_SA.md",
        help="Markdown source path, relative to repo root or absolute.",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="PDF output path. Defaults to the source path with a .pdf extension.",
    )
    args = parser.parse_args()

    src = Path(args.source)
    if not src.is_absolute():
        src = REPO_ROOT / src
    if not src.exists():
        raise SystemExit(f"Source markdown not found: {src}")

    out = Path(args.output) if args.output else src.with_suffix(".pdf")
    if not out.is_absolute():
        out = REPO_ROOT / out

    render(src, out)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
