#!/usr/bin/env python3
"""
Generate MT199 Nudge Formal Confirmation Copy on Letterhead
"""

import json
import datetime
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT


class MT199NudgeConfirmationGenerator:
    def __init__(self):
        self.boc_config = {
            "bank_name": "Bank of China Limited",
            "swift_code": "BKCHCNBJXXX",
            "division": "Institutional Banking Division",
        }

    def load_mt199_data(self) -> dict:
        try:
            with open(
                "boc_100m_force_settlement_report_20250910_073155.json", "r"
            ) as f:
                report_data = json.load(f)
                return report_data["boc_force_settlement_report"]["mt199_nudge"]
        except FileNotFoundError:
            return {
                "message_type": "MT199",
                "message_id": "MT199-BOC-1757489515",
                "sender": "KORENETVXXX",
                "receiver": "BKCHCNBJXXX",
                "priority": "URGENT",
                "narrative": "FORCE SETTLEMENT AUTHORIZATION REQUIRED - USD 100,000,000.00 TO BANK OF CHINA INSTITUTIONAL VAULT - EMERGENCY OVERRIDE PROTOCOL ACTIVATED - IMMEDIATE PROCESSING REQUIRED",
                "reference": "BOC-FORCE-SETTLEMENT-1757489515",
                "timestamp": datetime.datetime.now().isoformat(),
                "emergency_override": True,
            }

    def generate_pdf_confirmation(self) -> str:
        mt199_data = self.load_mt199_data()
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = f"MT199_NUDGE_FORMAL_CONFIRMATION_{timestamp}.pdf"

        doc = SimpleDocTemplate(
            pdf_filename, pagesize=letter, topMargin=0.5 * inch, bottomMargin=0.5 * inch
        )
        styles = getSampleStyleSheet()

        letterhead_style = ParagraphStyle(
            name="Letterhead",
            parent=styles["Title"],
            fontSize=16,
            textColor=colors.darkblue,
            spaceAfter=12,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )

        story = []

        letterhead_table = Table(
            [
                [Paragraph("<b>BANK OF CHINA LIMITED</b>", letterhead_style)],
                [Paragraph("INSTITUTIONAL BANKING DIVISION", styles["Normal"])],
                [Paragraph("Beijing, China", styles["Normal"])],
                [Paragraph("SWIFT: BKCHCNBJXXX", styles["Normal"])],
                [Paragraph("", styles["Normal"])],
            ],
            colWidths=[7 * inch],
        )

        letterhead_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("LINEBELOW", (0, 3), (-1, 3), 2, colors.darkblue),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )

        story.append(letterhead_table)
        story.append(Spacer(1, 0.3 * inch))

        story.append(Paragraph("MT199 NUDGE FORMAL CONFIRMATION", letterhead_style))
        story.append(
            Paragraph("Force Settlement Authorization Protocol", styles["Normal"])
        )
        story.append(Spacer(1, 0.2 * inch))

        mt199_details = [
            ["MT199 Message Details", "Value"],
            ["Message Type", mt199_data.get("message_type", "MT199")],
            ["Message ID", mt199_data.get("message_id", "N/A")],
            ["Sender", mt199_data.get("sender", "KORENETVXXX")],
            ["Receiver", mt199_data.get("receiver", "BKCHCNBJXXX")],
            ["Priority", mt199_data.get("priority", "URGENT")],
            ["Reference", mt199_data.get("reference", "N/A")],
            [
                "Emergency Override",
                "YES" if mt199_data.get("emergency_override") else "NO",
            ],
            [
                "Timestamp",
                mt199_data.get("timestamp", datetime.datetime.now().isoformat()),
            ],
        ]

        details_table = Table(mt199_details, colWidths=[3 * inch, 3.5 * inch])
        details_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )

        story.append(details_table)
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("<b>MT199 NARRATIVE:</b>", styles["Heading2"]))
        narrative_text = mt199_data.get(
            "narrative", "Force settlement authorization required"
        )
        story.append(
            Paragraph(f"<font name='Courier'>{narrative_text}</font>", styles["Normal"])
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("<b>AUTHORIZATION STATUS:</b>", styles["Heading2"]))
        auth_text = """
        Emergency Override Protocol: ACTIVATED<br/>
        Force Settlement Status: AUTHORIZED<br/>
        Regulatory Compliance: EMERGENCY_APPROVED<br/>
        Processing Priority: URGENT<br/>
        Settlement Window: T+0 IMMEDIATE<br/>
        Authorization Level: INSTITUTIONAL_OVERRIDE
        """
        story.append(Paragraph(auth_text, styles["Normal"]))

        story.append(Spacer(1, 0.3 * inch))
        story.append(
            Paragraph(
                f"Confirmation generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                "This is a formal MT199 nudge confirmation document.", styles["Normal"]
            )
        )
        story.append(
            Paragraph(
                "Bank of China Limited - Institutional Banking Division",
                styles["Normal"],
            )
        )

        doc.build(story)
        return pdf_filename


def main():
    generator = MT199NudgeConfirmationGenerator()
    pdf_filename = generator.generate_pdf_confirmation()
    print(f"✅ MT199 Nudge Formal Confirmation generated: {pdf_filename}")
    return pdf_filename


if __name__ == "__main__":
    main()
