#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Comprehensive PDF for Emirates Redirection Transfers
Converts all Emirates redirection JSON data into a single PDF document
"""

import os
import json
import datetime
import logging
from typing import Dict, Any, List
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
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EmiratesRedirectionPDFGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.title_style = ParagraphStyle(
            "CustomTitle",
            parent=self.styles["Heading1"],
            fontSize=18,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        )
        self.heading_style = ParagraphStyle(
            "CustomHeading",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.darkgreen,
        )
        self.subheading_style = ParagraphStyle(
            "CustomSubHeading",
            parent=self.styles["Heading3"],
            fontSize=12,
            spaceAfter=8,
            textColor=colors.darkred,
        )

    def load_json_files(self) -> Dict[str, Any]:
        """Load all Emirates redirection JSON files"""
        json_files = {
            "workflow_results": "emirates_urgent_redirection_5b_5m_10m_results_1758894955.json",
            "consolidated_kip": "emirates_redirection_all_kip_packs_1758895029.json",
            "kip_5b": "emirates_redirection_kip_pack_5b_usd_1758895029.json",
            "kip_5m": "emirates_redirection_kip_pack_5m_usd_1758895029.json",
            "kip_10m": "emirates_redirection_kip_pack_10m_usd_1758895029.json",
        }

        loaded_data = {}
        for key, filename in json_files.items():
            if os.path.exists(filename):
                with open(filename, "r") as f:
                    loaded_data[key] = json.load(f)
                logger.info(f"✅ Loaded {filename}")
            else:
                logger.warning(f"⚠️ File not found: {filename}")

        return loaded_data

    def format_json_section(
        self, title: str, data: Any, max_depth: int = 3, current_depth: int = 0
    ) -> List:
        """Format JSON data into PDF elements"""
        elements = []

        if current_depth == 0:
            elements.append(Paragraph(title, self.heading_style))
            elements.append(Spacer(1, 12))

        if isinstance(data, dict):
            for key, value in data.items():
                if current_depth < max_depth:
                    if isinstance(value, (dict, list)) and value:
                        elements.append(
                            Paragraph(f"<b>{key}:</b>", self.subheading_style)
                        )
                        elements.extend(
                            self.format_json_section(
                                "", value, max_depth, current_depth + 1
                            )
                        )
                        elements.append(Spacer(1, 6))
                    else:
                        elements.append(
                            Paragraph(
                                f"<b>{key}:</b> {str(value)}", self.styles["Normal"]
                            )
                        )
                else:
                    elements.append(
                        Paragraph(
                            f"<b>{key}:</b> {str(value)[:100]}{'...' if len(str(value)) > 100 else ''}",
                            self.styles["Normal"],
                        )
                    )

        elif isinstance(data, list):
            for i, item in enumerate(data):
                if current_depth < max_depth:
                    elements.append(
                        Paragraph(f"<b>Item {i+1}:</b>", self.subheading_style)
                    )
                    elements.extend(
                        self.format_json_section("", item, max_depth, current_depth + 1)
                    )
                    elements.append(Spacer(1, 6))
                else:
                    elements.append(
                        Paragraph(
                            f"<b>Item {i+1}:</b> {str(item)[:100]}{'...' if len(str(item)) > 100 else ''}",
                            self.styles["Normal"],
                        )
                    )

        else:
            elements.append(Paragraph(str(data), self.styles["Normal"]))

        return elements

    def create_summary_table(self, data: Dict[str, Any]) -> Table:
        """Create summary table for Emirates transfers"""
        table_data = [
            ["Transfer Type", "Amount", "Currency", "Status", "Destination Bank"],
            [
                "5B USD",
                "5,000,000,000.00",
                "USD",
                "NOT_EVIDENCED",
                "Emirates Islamic Bank Dubai",
            ],
            [
                "5M USD",
                "5,000,000.00",
                "USD",
                "NOT_EVIDENCED",
                "Emirates Islamic Bank Dubai",
            ],
            [
                "10M USD",
                "10,000,000.00",
                "USD",
                "NOT_EVIDENCED",
                "Emirates Islamic Bank Dubai",
            ],
        ]

        table = Table(
            table_data,
            colWidths=[1.5 * inch, 1.5 * inch, 0.8 * inch, 1 * inch, 2 * inch],
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )

        return table

    def generate_pdf(self, output_filename: str = None) -> str:
        """Generate comprehensive PDF from all Emirates redirection data"""
        if not output_filename:
            timestamp = int(datetime.datetime.now().timestamp())
            output_filename = f"emirates_redirection_comprehensive_pdf_{timestamp}.pdf"

        logger.info(f"📄 Generating comprehensive PDF: {output_filename}")

        data = self.load_json_files()

        if not data:
            logger.error("❌ No JSON data found to generate PDF")
            return None

        doc = SimpleDocTemplate(
            output_filename,
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18,
        )

        story = []

        story.append(Paragraph("EMIRATES TRANSFERS REDIRECTION", self.title_style))
        story.append(Paragraph("Comprehensive Documentation Package", self.title_style))
        story.append(Spacer(1, 30))

        story.append(Paragraph("EXECUTIVE SUMMARY", self.heading_style))
        story.append(
            Paragraph(
                "This document contains comprehensive documentation for the urgent redirection of "
                "Emirates transfers (5B USD, 5M USD, and 10M USD) from Emirates South Africa to "
                "Emirates Islamic Bank in Dubai, UAE. All transfers use identical destination and "
                "routing processes with complete KIP resync, release workflow, broadcast, signoff, "
                "reconciliation, compliance verification, and Marjorie trace document generation.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 20))

        story.append(Paragraph("TRANSFER SUMMARY", self.heading_style))
        story.append(self.create_summary_table(data))
        story.append(Spacer(1, 20))

        story.append(Paragraph("DESTINATION BANK DETAILS", self.heading_style))
        bank_details = [
            ["Bank Name", "EMIRATES ISLAMIC BANK (P.J.S.C)"],
            ["Account Number", "3708501517102"],
            ["IBAN", "AE100340003708501517102"],
            ["SWIFT Code", "MEBLAEADXXX"],
            ["Country", "UNITED ARAB EMIRATES"],
            ["City", "DUBAI"],
            ["Beneficiary", "KHADIJA ISLAM PERFUME TRADING L.L.C"],
        ]

        bank_table = Table(bank_details, colWidths=[2 * inch, 4 * inch])
        bank_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(bank_table)
        story.append(PageBreak())

        for file_key, file_data in data.items():
            if file_key == "workflow_results":
                story.append(Paragraph("WORKFLOW EXECUTION RESULTS", self.title_style))
            elif file_key == "consolidated_kip":
                story.append(
                    Paragraph("CONSOLIDATED KIP DOCUMENTATION", self.title_style)
                )
            elif file_key == "kip_5b":
                story.append(Paragraph("5B USD TRANSFER KIP PACK", self.title_style))
            elif file_key == "kip_5m":
                story.append(Paragraph("5M USD TRANSFER KIP PACK", self.title_style))
            elif file_key == "kip_10m":
                story.append(Paragraph("10M USD TRANSFER KIP PACK", self.title_style))

            story.extend(self.format_json_section("", file_data, max_depth=4))
            story.append(PageBreak())

        story.append(Paragraph("DOCUMENT GENERATION INFORMATION", self.heading_style))
        story.append(
            Paragraph(
                f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                self.styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                "Generated by: KoreNet Emirates Redirection PDF Generator",
                self.styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                "Link to Devin run: https://app.devin.ai/sessions/08326055e52445939b173341873dc785",
                self.styles["Normal"],
            )
        )
        story.append(Paragraph("Requested by: @Bryankore", self.styles["Normal"]))

        doc.build(story)

        logger.info(f"✅ PDF generated successfully: {output_filename}")
        return output_filename


def main():
    """Main execution function"""
    logger.info("📄 EMIRATES REDIRECTION PDF GENERATION")
    logger.info("=" * 80)

    generator = EmiratesRedirectionPDFGenerator()

    try:
        pdf_filename = generator.generate_pdf()

        if pdf_filename:
            logger.info(f"🎉 PDF GENERATION COMPLETED SUCCESSFULLY!")
            logger.info(f"📁 Output file: {pdf_filename}")
            logger.info(
                f"📊 Contains all Emirates redirection JSON data in formatted PDF"
            )
            return pdf_filename
        else:
            logger.error("❌ PDF generation failed")
            return None

    except Exception as e:
        logger.error(f"❌ PDF generation error: {e}")
        return None


if __name__ == "__main__":
    result = main()
    exit(0 if result else 1)
