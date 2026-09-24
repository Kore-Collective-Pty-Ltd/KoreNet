#!/usr/bin/env python3
"""
Generate a single PDF report containing all compliance documentation, certificates, and workflow results for HSBC HK payments.
"""

import json
import os
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet


def load_compliance_pack():
    with open("HSBC_HK_Full_Compliance_Pack.json", "r") as f:
        return json.load(f)


def generate_single_pdf(output_path="HSBC_HK_Compliance_Report.pdf"):
    compliance_pack = load_compliance_pack()
    styles = getSampleStyleSheet()
    story = []

    story.append(
        Paragraph("HSBC HK Payments - Full Compliance Report", styles["Title"])
    )
    story.append(Spacer(1, 20))

    for idx, entry in enumerate(compliance_pack, 1):
        story.append(
            Paragraph(f"Payment {idx}: {entry['payment_id']}", styles["Heading2"])
        )
        story.append(Spacer(1, 10))
        story.append(Paragraph("<b>Compliance Data:</b>", styles["Heading3"]))
        for section, data in entry["compliance_data"].items():
            story.append(
                Paragraph(
                    f"<b>{section.replace('_', ' ').title()}:</b>", styles["Heading4"]
                )
            )
            for k, v in data.items():
                story.append(
                    Paragraph(f"{k.replace('_', ' ').title()}: {v}", styles["Normal"])
                )
            story.append(Spacer(1, 5))
        story.append(Spacer(1, 10))
        story.append(Paragraph("<b>Certificate:</b>", styles["Heading3"]))
        cert = entry["compliance_data"].get("certifications", {})
        for k, v in cert.items():
            story.append(
                Paragraph(f"{k.replace('_', ' ').title()}: {v}", styles["Normal"])
            )
        story.append(Spacer(1, 10))
        story.append(Paragraph("<b>PDF Package Summary:</b>", styles["Heading3"]))
        pdf_package = entry.get("pdf_package", {})
        for section, data in pdf_package.items():
            if isinstance(data, dict):
                story.append(
                    Paragraph(
                        f"<b>{section.replace('_', ' ').title()}:</b>",
                        styles["Heading4"],
                    )
                )
                for k, v in data.items():
                    story.append(
                        Paragraph(
                            f"{k.replace('_', ' ').title()}: {v}", styles["Normal"]
                        )
                    )
            else:
                story.append(
                    Paragraph(
                        f"{section.replace('_', ' ').title()}: {data}", styles["Normal"]
                    )
                )
            story.append(Spacer(1, 5))
        story.append(PageBreak())

    doc = SimpleDocTemplate(output_path, pagesize=A4)
    doc.build(story)
    print(f"✅ Single PDF report generated: {output_path}")


if __name__ == "__main__":
    generate_single_pdf()
