"""Render a directory of markdown pack documents to letterhead PDFs.

Usage: python md_pack_to_pdf.py <md_dir> [--out <pdf_dir>]
Reuses the KoreNet letterhead Binder so output matches house style.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import brand  # noqa: E402
import build_investec_jv_binder as inv  # noqa: E402
from build_csrb_disbursement_letters import LetterBinder  # noqa: E402

brand.register_fonts()

INK, NAVY, FOREST, GOLD = inv.INK, inv.NAVY, inv.FOREST, inv.GOLD
TOP_START = 175
LINE_H = 13
PAGE_BOTTOM = 760


def _clean(s: str) -> str:
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = s.replace("|", "|")
    return s.strip()


def _is_table_row(line: str) -> bool:
    return line.strip().startswith("|") and line.strip().endswith("|")


def _flush_table(doc, rows, top, state):
    if not rows:
        return top
    cells = [
        [c.strip() for c in r.strip().strip("|").split("|")]
        for r in rows
        if not re.match(r"^\s*\|?\s*:?-+", r)
    ]
    if not cells:
        return top
    ncols = max(len(r) for r in cells)
    cells = [r + [""] * (ncols - len(r)) for r in cells]
    total = 754 - 96
    widths = [total // ncols] * ncols
    header, body = cells[:1], cells[1:]
    CHUNK = 8
    first = True
    for i in range(0, len(body) if body else 1, CHUNK):
        if not first:
            state["newpage"](doc)
            top = TOP_START
        block = header + (body[i : i + CHUNK] if body else [])
        try:
            top = doc.table(block, widths, top, size=8) + LINE_H
        except AssertionError:
            state["newpage"](doc)
            top = doc.table(block, widths, TOP_START, size=8) + LINE_H
        first = False
    return top


def render(md_path: Path, pdf_path: Path) -> None:
    doc = LetterBinder(str(pdf_path))
    lines = md_path.read_text(encoding="utf-8").splitlines()
    title = md_path.stem.replace("_", " ").title()
    for line in lines:
        if line.startswith("# "):
            title = _clean(line[2:])
            break
    doc.start(
        title,
        "ACE acquisition pack",
        footer="CONFIDENTIAL / ACE GLOBAL / ACQUISITION PACK",
    )
    top = TOP_START
    trows: list[str] = []
    state = {
        "newpage": lambda d: d.start(
            "continued",
            "ACE acquisition pack",
            footer="CONFIDENTIAL / ACE GLOBAL / ACQUISITION PACK",
        )
    }
    for raw in lines:
        line = raw.rstrip()
        if _is_table_row(line):
            trows.append(line)
            continue
        top = _flush_table(doc, trows, top, state)
        trows = []
        s = line.strip()
        if not s or s.startswith(">") and not _clean(s.lstrip(">").strip()):
            top += 4
            continue
        if top > PAGE_BOTTOM - 40:
            state["newpage"](doc)
            top = TOP_START
        if re.match(r"^#{1,3}\s", s):
            top += 8
            top = (
                doc.text(
                    _clean(s.lstrip("#").strip()), 48, top, 12.5, NAVY, "Arial-Bold"
                )
                + 6
            )
            continue
        if re.match(r"^#{4,}\s", s):
            top = (
                doc.text(_clean(s.lstrip("#").strip()), 48, top, 11, NAVY, "Arial-Bold")
                + 4
            )
            continue
        if s.startswith(">"):
            s = _clean(s.lstrip(">").strip())
            top = doc.text(s, 60, top, 9.5, FOREST) + LINE_H
            continue
        if s == "---":
            top += 6
            continue
        m = re.match(r"^[-*]\s+(.*)", s)
        if m:
            top = doc.text("- " + _clean(m.group(1)), 56, top, 10.5) + LINE_H
            continue
        top = doc.text(_clean(s), 48, top, 10.5) + LINE_H
        if top > PAGE_BOTTOM:
            state["newpage"](doc)
            top = TOP_START
    _flush_table(doc, trows, top, state)
    doc.canvas.save()
    print(f"pdf: {pdf_path}")


def main() -> int:
    md_dir = Path(sys.argv[1])
    out = (
        Path(sys.argv[3])
        if len(sys.argv) > 3 and sys.argv[2] == "--out"
        else md_dir / "PDF"
    )
    out.mkdir(parents=True, exist_ok=True)
    for md in sorted(md_dir.glob("*.md")):
        render(md, out / (md.stem + ".pdf"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
