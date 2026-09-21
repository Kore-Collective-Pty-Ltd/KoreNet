from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "docs" / "runbooks" / "emp001"
OUTPUT_DIR = SOURCE_DIR / "pdf"
DOCUMENTS = [
    "EMP001_OPERATIONS_RUNBOOK.md",
    "EMP001_TECHNICAL_GUIDE.md",
    "EMP001_EXECUTIVE_OVERVIEW.md",
    "EMP001_BANKER_GUIDE.md",
]
DISCLAIMER = "DRAFT / UNSIGNED / NON-EXECUTABLE / NOT BANK-ISSUED"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strip_frontmatter(lines: list[str]) -> list[str]:
    if not lines or lines[0].strip() != "---":
        return lines
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return lines[index + 1 :]
    raise ValueError("Unclosed YAML frontmatter")


def escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def inline_markup(text: str) -> str:
    value = escape(text)
    value = re.sub(r"`([^`]+)`", r"<font name='Courier'>\1</font>", value)
    value = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", value)
    return value


def page_chrome(canvas, document) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(colors.HexColor("#842029"))
    canvas.setFont("Helvetica-Bold", 8)
    canvas.drawCentredString(width / 2, height - 10 * mm, DISCLAIMER)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.setFont("Helvetica", 7)
    canvas.drawString(16 * mm, 9 * mm, "KoreNet EMP001 governance documentation")
    canvas.drawRightString(width - 16 * mm, 9 * mm, f"Page {document.page}")
    canvas.setStrokeColor(colors.HexColor("#C9C4B8"))
    canvas.line(16 * mm, 13 * mm, width - 16 * mm, 13 * mm)
    canvas.restoreState()


def build_pdf(source: Path, target: Path) -> None:
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="DocumentTitle",
            parent=styles["Title"],
            fontName="Times-Bold",
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#20292B"),
            spaceAfter=12,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Section",
            parent=styles["Heading2"],
            fontName="Times-Bold",
            fontSize=14,
            leading=17,
            textColor=colors.HexColor("#6A4A12"),
            spaceBefore=10,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodyTight",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Notice",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=14,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#842029"),
            borderColor=colors.HexColor("#842029"),
            borderWidth=1,
            borderPadding=7,
            spaceAfter=12,
        )
    )

    document = SimpleDocTemplate(
        str(target),
        pagesize=A4,
        rightMargin=17 * mm,
        leftMargin=17 * mm,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
        title=source.stem,
        author="KoreNet Engineering",
        subject=DISCLAIMER,
    )
    story = [Paragraph(DISCLAIMER, styles["Notice"])]
    lines = strip_frontmatter(source.read_text(encoding="utf-8").splitlines())
    in_code = False
    code_lines: list[str] = []
    table_lines: list[str] = []

    def flush_table() -> None:
        nonlocal table_lines
        if not table_lines:
            return
        rows = [
            [Paragraph(inline_markup(cell.strip()), styles["BodyTight"]) for cell in line.strip("|").split("|")]
            for line in table_lines
            if not re.match(r"^\s*\|?\s*:?-+", line)
        ]
        if rows:
            table = Table(rows, repeatRows=1, hAlign="LEFT")
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8E5DD")),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C9C4B8")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 5),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.extend([table, Spacer(1, 6)])
        table_lines = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            flush_table()
            if in_code:
                story.append(
                    Preformatted(
                        "\n".join(code_lines),
                        ParagraphStyle(
                            "CodeBlock",
                            fontName="Courier",
                            fontSize=7,
                            leading=9,
                            backColor=colors.HexColor("#F0EEE8"),
                            borderPadding=6,
                            spaceAfter=7,
                        ),
                    )
                )
                code_lines = []
            in_code = not in_code
            continue
        if in_code:
            code_lines.append(line)
            continue
        if stripped.startswith("|"):
            table_lines.append(line)
            continue
        flush_table()
        if not stripped:
            story.append(Spacer(1, 3))
        elif stripped.startswith("# "):
            story.append(Paragraph(inline_markup(stripped[2:]), styles["DocumentTitle"]))
        elif stripped.startswith("## "):
            story.append(Paragraph(inline_markup(stripped[3:]), styles["Section"]))
        elif stripped.startswith("### "):
            story.append(Paragraph(inline_markup(stripped[4:]), styles["Heading3"]))
        elif re.match(r"^\d+\. ", stripped):
            story.append(Paragraph(inline_markup(stripped), styles["BodyTight"], bulletText=None))
        elif stripped.startswith("- "):
            story.append(
                Paragraph(inline_markup(stripped[2:]), styles["BodyTight"], bulletText="-")
            )
        elif stripped.startswith("$$"):
            continue
        elif stripped.startswith("\\text") or stripped == "\\]":
            story.append(Preformatted(stripped, styles["Code"]))
        else:
            story.append(Paragraph(inline_markup(stripped), styles["BodyTight"]))
    flush_table()
    if in_code:
        raise ValueError(f"Unclosed code fence in {source}")
    story.extend(
        [
            Spacer(1, 10),
            Paragraph(
                f"Source SHA-256: <font name='Courier'>{sha256(source)}</font>",
                styles["BodyTight"],
            ),
        ]
    )
    document.build(story, onFirstPage=page_chrome, onLaterPages=page_chrome)


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {
        "status": "DRAFT_UNSIGNED_NON_EXECUTABLE",
        "generatedFrom": [],
    }
    for filename in DOCUMENTS:
        source = SOURCE_DIR / filename
        if not source.is_file():
            raise FileNotFoundError(source)
        target = OUTPUT_DIR / f"{source.stem}.pdf"
        build_pdf(source, target)
        manifest["generatedFrom"].append(
            {
                "source": source.relative_to(ROOT).as_posix(),
                "sourceSha256": sha256(source),
                "pdf": target.relative_to(ROOT).as_posix(),
                "pdfSha256": sha256(target),
                "sizeBytes": target.stat().st_size,
            }
        )
    manifest_path = OUTPUT_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
