#!/usr/bin/env python3
"""Render the bank rail topology option catalogue as a deterministic branded PDF."""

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
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = REPO_ROOT / "docs" / "bank-onboarding" / "BANK_RAIL_TOPOLOGY_OPTIONS_2026-09-15.md"
BRANDING_TEMPLATE_PATH = "services/crm-portal/assets/templates/Payslip_Template.docx"
DOCUMENT_REFERENCE = "KRN-BANK-RAIL-TOPOLOGY-20260915-001"
DOCUMENT_TITLE = "Bank Rail Connectivity - Technical Topology and Option Catalogue"

# Column weights keyed by the header cell count, so wide matrices stay legible.
COLUMN_WEIGHTS = {
    8: [0.5, 1.45, 1.35, 1.4, 1.35, 1.45, 1.05, 1.3],
    4: [0.4, 1.8, 2.4, 3.2],
    3: [1.6, 2.0, 2.0],
    2: [1.2, 3.6],
}

rl_config.invariant = True


def _inline(text: str) -> str:
    rendered = escape(text.strip())
    rendered = re.sub(r"`([^`]+)`", r"<font name='Courier' size='7'>\1</font>", rendered)
    rendered = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", rendered)
    return rendered


def _split_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _column_widths(count: int, total: float) -> list[float]:
    weights = COLUMN_WEIGHTS.get(count, [1.0] * count)
    scale = total / sum(weights)
    return [weight * scale for weight in weights]


def _table(lines: list[str], header: ParagraphStyle, cell: ParagraphStyle) -> Table:
    rows = []
    for line in lines:
        cells = _split_row(line)
        if all(set(item) <= {"-", ":"} for item in cells):
            continue
        style = header if not rows else cell
        rows.append([Paragraph(_inline(item), style) for item in cells])
    table = Table(rows, colWidths=_column_widths(len(rows[0]), 17 * cm), repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17324d")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#8293a1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5f7")]),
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
        return ImageReader(io.BytesIO(archive.read("word/media/image5.png")))


def _build_story(lines: list[str], styles: dict[str, ParagraphStyle]) -> list:
    story: list = []
    index = 0
    while index < len(lines):
        line = lines[index].rstrip()
        if not line:
            story.append(Spacer(1, 3))
            index += 1
            continue

        heading = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading:
            level = len(heading.group(1))
            text = heading.group(2)
            if level == 2 and text.startswith(("4.", "5.", "6.", "8.")):
                story.append(PageBreak())
            story.append(Paragraph(_inline(text), styles[f"h{level}"]))
            index += 1
            continue

        if line.startswith("```"):
            index += 1
            block: list[str] = []
            while index < len(lines) and not lines[index].startswith("```"):
                block.append(lines[index].rstrip())
                index += 1
            index += 1
            story.append(KeepTogether(Preformatted("\n".join(block), styles["diagram"])))
            story.append(Spacer(1, 6))
            continue

        if line.startswith("|"):
            table_lines = []
            while index < len(lines) and lines[index].startswith("|"):
                table_lines.append(lines[index])
                index += 1
            story.append(_table(table_lines, styles["th"], styles["td"]))
            story.append(Spacer(1, 6))
            continue

        numbered = re.match(r"^(\d+)\.\s+(.+)$", line)
        if numbered:
            story.append(
                Paragraph(f"<b>{numbered.group(1)}.</b> {_inline(numbered.group(2))}", styles["bullet"])
            )
            index += 1
            continue

        if line.startswith("- "):
            story.append(Paragraph(f"\u2022 {_inline(line[2:])}", styles["bullet"]))
            index += 1
            continue

        style = (
            styles["notice"]
            if line.startswith(("It is deliberately institution-neutral", "None of the following"))
            else styles["body"]
        )
        story.append(Paragraph(_inline(line), style))
        index += 1
    return story


def render(source: Path, output: Path) -> None:
    sample = getSampleStyleSheet()
    navy = colors.HexColor("#17324d")
    body = ParagraphStyle("BodyKore", parent=sample["BodyText"], fontSize=8.4, leading=11.6, spaceAfter=4)
    styles = {
        "h1": ParagraphStyle("H1Kore", parent=sample["Title"], fontSize=18, leading=22, textColor=navy, spaceAfter=10),
        "h2": ParagraphStyle("H2Kore", parent=sample["Heading2"], fontSize=13, leading=16, textColor=navy, spaceBefore=12, spaceAfter=6, keepWithNext=True),
        "h3": ParagraphStyle("H3Kore", parent=sample["Heading3"], fontSize=10.5, leading=13.5, textColor=colors.HexColor("#31536f"), spaceBefore=9, spaceAfter=4, keepWithNext=True),
        "body": body,
        "bullet": ParagraphStyle("BulletKore", parent=body, leftIndent=14, firstLineIndent=-8),
        "th": ParagraphStyle("ThKore", parent=body, fontName="Helvetica-Bold", fontSize=7.4, leading=9.4, textColor=colors.white, spaceAfter=0),
        "td": ParagraphStyle("TdKore", parent=body, fontSize=7.4, leading=9.4, spaceAfter=0),
        "diagram": ParagraphStyle("DiagramKore", parent=sample["Code"], fontName="Courier", fontSize=6.6, leading=8.0, textColor=navy),
        "notice": ParagraphStyle("NoticeKore", parent=body, borderColor=colors.HexColor("#a33a3a"), borderWidth=0.8, borderPadding=7, backColor=colors.HexColor("#fff1f1"), textColor=colors.HexColor("#7f2020"), spaceAfter=8),
    }

    story = _build_story(source.read_text(encoding="utf-8").splitlines(), styles)

    output.parent.mkdir(parents=True, exist_ok=True)
    branding = _branding_background()

    def branded_page(canvas, document) -> None:
        width, _ = A4
        canvas.saveState()
        canvas.drawImage(branding, 0, 0, width=width, height=A4[1], preserveAspectRatio=False, mask="auto")
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(1.5 * cm, 0.42 * cm, DOCUMENT_REFERENCE)
        canvas.drawRightString(width - 1.5 * cm, 0.42 * cm, f"Page {document.page}")
        canvas.restoreState()

    document = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=4.1 * cm,
        bottomMargin=2.6 * cm,
        title=DOCUMENT_TITLE,
        author="Kore Collective Pty Ltd",
    )
    document.build(story, onFirstPage=branded_page, onLaterPages=branded_page)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or args.source.with_suffix(".pdf")
    render(args.source, output)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
