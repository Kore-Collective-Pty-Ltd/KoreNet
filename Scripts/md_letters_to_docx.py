#!/usr/bin/env python3
"""Convert the Liquidity .md letter pack to Word (.docx) with real signature.

- Kore Collective letterhead on every document
- [Signature] / [Contact] / [Address block] placeholders resolved to the real
  signature image and contact details
- Renders headings, bold/italic, bullet + task lists, numbered lists,
  pipe tables, rules, inline code
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

LIQ_DIR = Path(
    r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet-Dev - Documents\Liquidity"
)
SIGNATURE_IMG = Path(
    r"C:\Code\KoreNetFinal\KoreNet\assets\signatures\bw_maiden_signature.png"
)

GOLD = RGBColor(0xB8, 0x86, 0x0B)
DARK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0x55, 0x55, 0x55)

SIGNER_NAME = "Bryan Maiden"
SIGNER_TITLE = "Director — Kore Collective Pty Ltd"
SIGNER_ORG = "KoreNet Treasury Operations"
SIGNER_EMAIL = "bryan@korenet.cloud"
SIGNER_PHONE = "+27 (0)73 855 5959"
ADDRESS_BLOCK = "Kore Collective (Pty) Ltd\nJohannesburg, South Africa"


def _add_runs(par, text: str) -> None:
    """Render inline markdown (**bold**, *italic*, `code`) into runs."""
    for tok in re.split(r"(\*\*[^*]+\*\*|\*[^*\n]+\*|`[^`]+`)", text):
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            r = par.add_run(tok[2:-2]); r.bold = True
        elif tok.startswith("`") and tok.endswith("`"):
            r = par.add_run(tok[1:-1]); r.font.name = "Consolas"; r.font.size = Pt(9)
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            r = par.add_run(tok[1:-1]); r.italic = True
        else:
            par.add_run(tok)


def _letterhead(doc: Document) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("KORE COLLECTIVE (PTY) LTD")
    r.bold = True; r.font.size = Pt(16); r.font.color.rgb = GOLD
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run(
        "KoreNet Treasury Operations — Sovereign Settlement Platform\n"
        "Johannesburg, South Africa · bryan@korenet.cloud · +27 (0)73 855 5959"
    )
    r2.font.size = Pt(8.5); r2.font.color.rgb = GREY
    # thin gold rule
    pr = doc.add_paragraph()
    pPr = pr._p.get_or_add_pPr()
    pBdr = pPr.makeelement(qn("w:pBdr"), {})
    bottom = pPr.makeelement(
        qn("w:bottom"),
        {qn("w:val"): "single", qn("w:sz"): "12", qn("w:space"): "1", qn("w:color"): "B8860B"},
    )
    pBdr.append(bottom); pPr.append(pBdr)


def _signature_block(doc: Document) -> None:
    if SIGNATURE_IMG.is_file():
        doc.add_picture(str(SIGNATURE_IMG), width=Inches(1.9))
    p = doc.add_paragraph()
    r = p.add_run(SIGNER_NAME); r.bold = True
    doc.add_paragraph(SIGNER_TITLE)
    doc.add_paragraph(SIGNER_ORG)
    c = doc.add_paragraph()
    cr = c.add_run(f"{SIGNER_EMAIL} · {SIGNER_PHONE}")
    cr.font.size = Pt(9); cr.font.color.rgb = GREY


def _address_block(doc: Document) -> None:
    for line in ADDRESS_BLOCK.splitlines():
        doc.add_paragraph(line)


def _is_table_sep(line: str) -> bool:
    return bool(re.match(r"^\s*\|?[\s:|-]+\|?\s*$", line)) and "-" in line


def _render_table(doc: Document, rows: list[list[str]]) -> None:
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    t = doc.add_table(rows=len(rows), cols=ncols)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j in range(ncols):
            cell = t.cell(i, j)
            cell.text = ""
            par = cell.paragraphs[0]
            txt = row[j] if j < len(row) else ""
            _add_runs(par, txt)
            for r in par.runs:
                r.font.size = Pt(8.5)
            if i == 0:
                for r in par.runs:
                    r.bold = True
    doc.add_paragraph()


def md_to_docx(md_path: Path, docx_path: Path) -> None:
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"; st.font.size = Pt(10.5)
    st.font.color.rgb = DARK
    _letterhead(doc)

    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()

        # pipe table block
        if stripped.startswith("|") and stripped.endswith("|"):
            rows = []
            while i < len(lines):
                tl = lines[i].strip()
                if not (tl.startswith("|") and tl.endswith("|")):
                    break
                if not _is_table_sep(tl):
                    cells = [c.strip() for c in tl.strip("|").split("|")]
                    rows.append(cells)
                i += 1
            _render_table(doc, rows)
            continue

        if not stripped:
            doc.add_paragraph()
            i += 1
            continue

        if stripped in {"[Signature] · [Contact]", "[Signature] · [Contact] "}:
            _signature_block(doc); i += 1; continue
        if stripped == "[Signature]":
            _signature_block(doc); i += 1; continue
        if stripped == "[Contact]":
            c = doc.add_paragraph()
            cr = c.add_run(f"{SIGNER_EMAIL} · {SIGNER_PHONE}")
            cr.font.size = Pt(9); cr.font.color.rgb = GREY
            i += 1; continue
        if stripped in {"[Address block]", "[Branch / address]"}:
            _address_block(doc); i += 1; continue
        if re.match(r"^-{3,}$", stripped):
            pr = doc.add_paragraph()
            pPr = pr._p.get_or_add_pPr()
            pBdr = pPr.makeelement(qn("w:pBdr"), {})
            bottom = pPr.makeelement(
                qn("w:bottom"),
                {qn("w:val"): "single", qn("w:sz"): "8", qn("w:space"): "1", qn("w:color"): "999999"},
            )
            pBdr.append(bottom); pPr.append(pBdr)
            i += 1; continue

        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            level = len(m.group(1))
            h = doc.add_heading(level=level)
            _add_runs(h, m.group(2))
            for r in h.runs:
                r.font.color.rgb = GOLD if level <= 2 else DARK
            i += 1; continue

        m = re.match(r"^[-*]\s+\[([ xX])\]\s+(.*)$", stripped)
        if m:
            mark = "☒" if m.group(1).lower() == "x" else "☐"
            par = doc.add_paragraph(style="List Bullet")
            par.add_run(mark + " ")
            _add_runs(par, m.group(2))
            i += 1; continue

        m = re.match(r"^[-*•]\s+(.*)$", stripped)
        if m:
            par = doc.add_paragraph(style="List Bullet")
            _add_runs(par, m.group(1))
            i += 1; continue

        m = re.match(r"^(\d+)[.)]\s+(.*)$", stripped)
        if m:
            par = doc.add_paragraph(style="List Number")
            _add_runs(par, m.group(2))
            i += 1; continue

        m = re.match(r"^>\s?(.*)$", stripped)
        if m:
            par = doc.add_paragraph(m.group(1))
            par.paragraph_format.left_indent = Inches(0.35)
            for r in par.runs:
                r.italic = True; r.font.color.rgb = GREY
            i += 1; continue

        # normal paragraph — keep inline bold/italic
        par = doc.add_paragraph()
        _add_runs(par, stripped)
        i += 1

    doc.save(str(docx_path))


def main() -> int:
    out_dir = LIQ_DIR
    md_files = sorted(LIQ_DIR.glob("*.md"))
    done = []
    for md in md_files:
        docx = out_dir / (md.stem + ".docx")
        try:
            md_to_docx(md, docx)
            done.append(docx.name)
            print("OK  ", docx.name)
        except Exception as exc:  # noqa: BLE001
            print("FAIL", md.name, "->", exc)
    print(f"\n{len(done)}/{len(md_files)} converted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
