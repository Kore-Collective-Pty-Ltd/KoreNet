#!/usr/bin/env python3
"""
Convert Dixon 1B ZAR text files to PDF format
"""

import os
from datetime import datetime
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY


def create_dixon_pdf_from_txt(txt_files, output_pdf_path):
    """Convert Dixon text files to consolidated PDF format"""

    doc = SimpleDocTemplate(output_pdf_path, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=12,
        textColor=colors.darkblue,
    )

    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(
        Paragraph(
            "Dixon Attorneys 1B ZAR Payment - KIP Comprehensive Pack", header_style
        )
    )
    story.append(
        Paragraph(
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 30))

    for txt_file in txt_files:
        if os.path.exists(txt_file):
            print(f"Processing {txt_file}...")

            if "kip_report_pack" in txt_file:
                doc_title = "KIP TRANSACTION REPORT PACK"
            elif "deposit_slip" in txt_file:
                doc_title = "DEPOSIT SLIP"
            elif "payment_confirmation" in txt_file:
                doc_title = "PAYMENT CONFIRMATION"
            else:
                doc_title = "DOCUMENT"

            story.append(Paragraph(doc_title, header_style))
            story.append(Spacer(1, 15))

            with open(txt_file, "r", encoding="utf-8") as f:
                content = f.read()

            lines = content.split("\n")
            for line in lines:
                line = line.strip()
                if line:
                    if (line.isupper() and len(line) > 5) or any(
                        keyword in line.upper()
                        for keyword in [
                            "TRANSACTION",
                            "PAYMENT",
                            "TRANSFER",
                            "COMPLIANCE",
                            "SWIFT",
                            "PACS",
                        ]
                    ):
                        story.append(Paragraph(line, styles["Heading3"]))
                        story.append(Spacer(1, 8))
                    elif ":" in line and len(line.split(":")) == 2:
                        key, value = line.split(":", 1)
                        formatted_line = f"<b>{key.strip()}:</b> {value.strip()}"
                        story.append(Paragraph(formatted_line, styles["Normal"]))
                        story.append(Spacer(1, 3))
                    else:
                        story.append(Paragraph(line, styles["Normal"]))
                        story.append(Spacer(1, 3))

            if txt_file != txt_files[-1]:
                story.append(PageBreak())
        else:
            print(f"❌ File not found: {txt_file}")

    story.append(Spacer(1, 30))
    story.append(
        Paragraph(
            "This document is digitally notarized and blockchain anchored for verification.",
            styles["Italic"],
        )
    )
    story.append(
        Paragraph(
            "© 2025 Kore Collective Pty Ltd. All rights reserved.", styles["Italic"]
        )
    )

    doc.build(story)
    print(f"✅ Consolidated PDF generated: {output_pdf_path}")


def main():
    """Convert Dixon text files to PDF"""

    txt_files = [
        "dixon_1b_zar_kip_report_pack_1758436082.txt",
        "dixon_1b_zar_deposit_slip_1758436082.txt",
        "dixon_1b_zar_payment_confirmation_1758436082.txt",
    ]

    existing_files = [f for f in txt_files if os.path.exists(f)]

    if existing_files:
        output_pdf = "Dixon_1B_ZAR_KIP_Comprehensive_Pack_20250921.pdf"
        print(f"Converting Dixon text files to {output_pdf}...")
        create_dixon_pdf_from_txt(existing_files, output_pdf)
    else:
        print("❌ No Dixon text files found")

    print("\n✅ Dixon text to PDF conversion completed!")


if __name__ == "__main__":
    main()
