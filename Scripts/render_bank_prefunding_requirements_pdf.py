#!/usr/bin/env python3
"""Render the bank prefunding requirements with Payslip_Template branding."""

from __future__ import annotations

import argparse
import io
import re
import subprocess
import zipfile
from html import escape
from pathlib import Path

from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = (
    REPO_ROOT
    / "deliverables"
    / "bank-onboarding"
    / "2026-08-26"
    / "KORENET_BANK_PREFUNDING_AND_BENEFITS_REQUIREMENTS_20260826.md"
)
DEFAULT_OUTPUT = DEFAULT_SOURCE.with_suffix(".pdf")
BRANDING_TEMPLATE_PATH = "services/crm-portal/assets/templates/Payslip_Template.docx"
DOCUMENT_REFERENCE = "KRN-BANK-PREFUND-REQ-20260826-001"
DOCUMENT_TITLE = "KoreNet Bank Prefunding and Benefits Requirements"

rl_config.invariant = True


def _inline(text: str) -> str:
    rendered = escape(text.strip())
    rendered = re.sub(r"`([^`]+)`", r"<font name='Courier'>\1</font>", rendered)
    rendered = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", rendered)
    return rendered


def _table(lines: list[str], body: ParagraphStyle) -> Table:
    rows: list[list[Paragraph]] = []
    for line in lines:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if all(set(cell) <= {"-", ":"} for cell in cells):
            continue
        rows.append([Paragraph(_inline(cell), body) for cell in cells])

    if not rows:
        raise ValueError("Markdown table has no data rows")

    column_width = 17 * cm / len(rows[0])
    table = Table(
        rows,
        colWidths=[column_width] * len(rows[0]),
        repeatRows=1,
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17324d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#8293a1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#f2f5f7")],
                ),
            ]
        )
    )
    return table


def _branding_background() -> ImageReader:
    workspace_template = REPO_ROOT / BRANDING_TEMPLATE_PATH
    if workspace_template.exists():
        template_bytes = workspace_template.read_bytes()
    else:
        result = subprocess.run(
            ["git", "show", f"origin/main:{BRANDING_TEMPLATE_PATH}"],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
        )
        template_bytes = result.stdout

    with zipfile.ZipFile(io.BytesIO(template_bytes)) as archive:
        background = archive.read("word/media/image5.png")
    return ImageReader(io.BytesIO(background))


def render(
    source: Path,
    output: Path,
    title_text: str = DOCUMENT_TITLE,
    document_reference: str = DOCUMENT_REFERENCE,
) -> None:
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "TitleKore",
        parent=styles["Title"],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#17324d"),
        spaceAfter=10,
    )
    headings = {
        1: title,
        2: ParagraphStyle(
            "H2Kore",
            parent=styles["Heading2"],
            fontSize=13,
            leading=16,
            textColor=colors.HexColor("#17324d"),
            spaceBefore=12,
            spaceAfter=6,
            keepWithNext=True,
        ),
        3: ParagraphStyle(
            "H3Kore",
            parent=styles["Heading3"],
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#31536f"),
            spaceBefore=9,
            spaceAfter=4,
            keepWithNext=True,
        ),
    }
    body = ParagraphStyle(
        "BodyKore",
        parent=styles["BodyText"],
        fontSize=8.2,
        leading=11.2,
        spaceAfter=4,
    )
    bullet = ParagraphStyle(
        "BulletKore",
        parent=body,
        leftIndent=14,
        firstLineIndent=-8,
    )
    notice = ParagraphStyle(
        "NoticeKore",
        parent=body,
        borderColor=colors.HexColor("#a33a3a"),
        borderWidth=0.8,
        borderPadding=7,
        backColor=colors.HexColor("#fff1f1"),
        textColor=colors.HexColor("#7f2020"),
        spaceAfter=8,
    )

    story = []
    lines = source.read_text(encoding="utf-8").splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].rstrip()
        if not line:
            story.append(Spacer(1, 3))
            index += 1
            continue

        heading_match = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading_match:
            level = len(heading_match.group(1))
            text = heading_match.group(2)
            if level == 2 and text.startswith(("4.", "8.", "12.", "14.")):
                story.append(PageBreak())
            story.append(Paragraph(_inline(text), headings[level]))
            index += 1
            continue

        if line.startswith("|"):
            table_lines = []
            while index < len(lines) and lines[index].startswith("|"):
                table_lines.append(lines[index])
                index += 1
            story.append(_table(table_lines, body))
            story.append(Spacer(1, 5))
            continue

        numbered = re.match(r"^(\d+)\.\s+(.+)$", line)
        if numbered:
            story.append(
                Paragraph(
                    f"<b>{numbered.group(1)}.</b> {_inline(numbered.group(2))}",
                    bullet,
                )
            )
            index += 1
            continue

        if line.startswith("- "):
            story.append(Paragraph(f"- {_inline(line[2:])}", bullet))
            index += 1
            continue

        is_notice = (
            line.startswith("This document records")
            or line.startswith("No affected benefit")
            or line.startswith("Receipt or signature")
        )
        story.append(Paragraph(_inline(line), notice if is_notice else body))
        index += 1

    output.parent.mkdir(parents=True, exist_ok=True)
    branding = _branding_background()

    def branded_page(canvas, document) -> None:
        width, height = A4
        canvas.saveState()
        canvas.drawImage(
            branding,
            0,
            0,
            width=width,
            height=height,
            preserveAspectRatio=False,
            mask="auto",
        )
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(1.5 * cm, 0.42 * cm, document_reference)
        canvas.drawRightString(
            width - 1.5 * cm,
            0.42 * cm,
            f"Page {document.page}",
        )
        canvas.restoreState()

    document = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=4.1 * cm,
        bottomMargin=2.6 * cm,
        title=title_text,
        author="Kore Collective Pty Ltd",
        subject="Bank onboarding, prefunding, statements and benefit activation",
    )
    document.build(
        story,
        onFirstPage=branded_page,
        onLaterPages=branded_page,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--title", default=DOCUMENT_TITLE)
    parser.add_argument("--reference", default=DOCUMENT_REFERENCE)
    args = parser.parse_args()
    render(args.source, args.output, args.title, args.reference)
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())