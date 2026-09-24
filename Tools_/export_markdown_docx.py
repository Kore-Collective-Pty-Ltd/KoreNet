#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt


def apply_font(paragraph, size: int | None = None, bold: bool | None = None) -> None:
    for run in paragraph.runs:
        run.font.name = "Calibri"
        if size is not None:
            run.font.size = Pt(size)
        if bold is not None:
            run.bold = bold


def write_markdown_to_docx(markdown_path: Path, output_path: Path) -> None:
    lines = markdown_path.read_text(encoding="utf-8").splitlines()
    document = Document()

    styles = document.styles
    styles["Normal"].font.name = "Calibri"
    styles["Normal"].font.size = Pt(10)

    for raw_line in lines:
        line = raw_line.rstrip()

        if not line:
            document.add_paragraph("")
            continue

        if line.startswith("### "):
            paragraph = document.add_heading(line[4:].strip(), level=3)
            apply_font(paragraph, size=11, bold=True)
            continue

        if line.startswith("## "):
            paragraph = document.add_heading(line[3:].strip(), level=2)
            apply_font(paragraph, size=13, bold=True)
            continue

        if line.startswith("# "):
            paragraph = document.add_heading(line[2:].strip(), level=1)
            apply_font(paragraph, size=16, bold=True)
            continue

        if line.startswith("- "):
            paragraph = document.add_paragraph(style="List Bullet")
            paragraph.add_run(line[2:].strip())
            apply_font(paragraph, size=10)
            continue

        paragraph = document.add_paragraph(line)
        apply_font(paragraph, size=10)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(output_path))


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("Usage: export_markdown_docx.py <input.md> <output.docx>")
        return 1

    markdown_path = Path(argv[1])
    output_path = Path(argv[2])

    if not markdown_path.exists():
        print(f"Input markdown not found: {markdown_path}")
        return 1

    write_markdown_to_docx(markdown_path, output_path)
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))