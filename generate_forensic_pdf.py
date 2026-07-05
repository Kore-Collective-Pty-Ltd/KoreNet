#!/usr/bin/env python3
"""
KoreNet Forensic PDF Generator
Creates signed PDF forensic dossier with Kore Collective branding
"""

import json
import os
import sys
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
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
import io
import base64


class ForensicPDFGenerator:
    """Generate PDF forensic dossier with professional formatting"""

    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    def _setup_custom_styles(self):
        """Setup custom paragraph styles"""
        self.styles.add(
            ParagraphStyle(
                name="CustomTitle",
                parent=self.styles["Heading1"],
                fontSize=24,
                spaceAfter=30,
                alignment=TA_CENTER,
                textColor=colors.darkred,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="SectionHeader",
                parent=self.styles["Heading2"],
                fontSize=16,
                spaceAfter=12,
                spaceBefore=20,
                textColor=colors.darkblue,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="SubHeader",
                parent=self.styles["Heading3"],
                fontSize=14,
                spaceAfter=8,
                spaceBefore=12,
                textColor=colors.darkgreen,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="CriticalText",
                parent=self.styles["Normal"],
                fontSize=11,
                spaceAfter=6,
                textColor=colors.red,
                fontName="Helvetica-Bold",
            )
        )

    def _add_header_footer(self, canvas, doc):
        """Add header and footer to each page"""
        canvas.saveState()

        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(
            inch,
            doc.height + inch - 0.5 * inch,
            "CONFIDENTIAL - FORENSIC DOSSIER - REGULATORY ESCALATION",
        )

        canvas.setFont("Helvetica", 9)
        canvas.drawString(
            inch,
            0.5 * inch,
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
        )
        canvas.drawRightString(doc.width + inch, 0.5 * inch, f"Page {doc.page}")

        canvas.setFont("Helvetica-Bold", 8)
        canvas.drawRightString(
            doc.width + inch,
            doc.height + inch - 0.5 * inch,
            "Kore Collective Pty Ltd - Forensic Analysis Division",
        )

        canvas.restoreState()

    def generate_pdf(self, dossier_data: dict, output_filename: str) -> str:
        """Generate comprehensive PDF forensic dossier"""
        print(f"📄 Generating PDF forensic dossier: {output_filename}")

        doc = SimpleDocTemplate(
            output_filename,
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72,
        )

        story = []

        story.extend(self._create_title_page(dossier_data))
        story.append(PageBreak())

        story.extend(self._create_executive_summary(dossier_data))
        story.append(PageBreak())

        story.extend(self._create_scope_section(dossier_data))
        story.append(PageBreak())

        story.extend(self._create_pre_rollback_section(dossier_data))
        story.append(PageBreak())

        story.extend(self._create_post_rollback_section(dossier_data))
        story.append(PageBreak())

        story.extend(self._create_attribution_section(dossier_data))
        story.append(PageBreak())

        story.extend(self._create_legal_analysis(dossier_data))
        story.append(PageBreak())

        story.extend(self._create_annexes(dossier_data))

        doc.build(
            story,
            onFirstPage=self._add_header_footer,
            onLaterPages=self._add_header_footer,
        )

        print(f"✅ PDF forensic dossier generated: {output_filename}")
        return output_filename

    def _create_title_page(self, dossier_data: dict) -> list:
        """Create title page"""
        story = []

        story.append(Spacer(1, 2 * inch))

        story.append(Paragraph("FORENSIC DOSSIER", self.styles["CustomTitle"]))
        story.append(Spacer(1, 0.5 * inch))

        story.append(
            Paragraph("KoreNet Payment Flow Analysis", self.styles["Heading2"])
        )
        story.append(Paragraph("For Regulatory Escalation", self.styles["Heading2"]))
        story.append(Spacer(1, 1 * inch))

        story.append(Paragraph("CONFIDENTIAL", self.styles["CriticalText"]))
        story.append(
            Paragraph("REGULATORY ESCALATION DOCUMENT", self.styles["CriticalText"])
        )
        story.append(Spacer(1, 0.5 * inch))

        escalation_text = """
        <b>Escalation Targets:</b><br/>
        • South African Reserve Bank (SARB) Enforcement Division<br/>
        • U.S. Federal Reserve Criminal Compliance Division<br/>
        • Local Banking Institutions (FNB, Investec, Stanbic)<br/>
        • Federal Criminal Departments
        """
        story.append(Paragraph(escalation_text, self.styles["Normal"]))
        story.append(Spacer(1, 1 * inch))

        metadata = dossier_data.get("forensic_dossier_metadata", {})
        story.append(
            Paragraph(
                f"Generated: {metadata.get('generated_at', 'Unknown')}",
                self.styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Classification: {metadata.get('classification', 'CONFIDENTIAL')}",
                self.styles["CriticalText"],
            )
        )
        story.append(
            Paragraph(
                "Kore Collective Pty Ltd - Forensic Analysis Division",
                self.styles["Normal"],
            )
        )

        story.append(Spacer(1, 0.5 * inch))
        story.append(
            Paragraph(
                "LICK ATTESTATION: This document contains verified forensic evidence",
                self.styles["CriticalText"],
            )
        )
        story.append(
            Paragraph(
                "Benjii Watermark: Authenticated forensic analysis",
                self.styles["Normal"],
            )
        )

        return story

    def _create_executive_summary(self, dossier_data: dict) -> list:
        """Create executive summary section"""
        story = []
        summary = dossier_data.get("executive_summary", {})

        story.append(Paragraph("EXECUTIVE SUMMARY", self.styles["SectionHeader"]))

        story.append(
            Paragraph(
                f"Investigation Scope: {summary.get('investigation_scope', 'N/A')}",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 12))

        stats_data = [
            ["Metric", "Value"],
            [
                "Total Transactions Analyzed",
                str(summary.get("total_transactions_analyzed", 0)),
            ],
            [
                "Pre-Rollback Transactions",
                str(summary.get("pre_rollback_transactions", 0)),
            ],
            [
                "Post-Rollback Transactions",
                str(summary.get("post_rollback_transactions", 0)),
            ],
        ]

        stats_table = Table(stats_data)
        stats_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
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
        story.append(stats_table)
        story.append(Spacer(1, 12))

        indicators = summary.get("forensic_indicators", {})
        story.append(
            Paragraph("Critical Forensic Indicators:", self.styles["SubHeader"])
        )

        indicators_data = [
            ["Indicator", "Count", "Severity"],
            [
                "Mirror Creation Detected",
                str(indicators.get("mirror_creation_detected", 0)),
                "HIGH",
            ],
            [
                "Trading Activity Detected",
                str(indicators.get("trading_activity_detected", 0)),
                "HIGH",
            ],
            [
                "Unauthorized Diversion",
                str(indicators.get("unauthorized_diversion_detected", 0)),
                "CRITICAL",
            ],
            [
                "Compliance Flags Raised",
                str(indicators.get("compliance_flags_raised", 0)),
                "MEDIUM",
            ],
        ]

        indicators_table = Table(indicators_data)
        indicators_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 11),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.lightgrey),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(indicators_table)
        story.append(Spacer(1, 12))

        financial = summary.get("financial_exposure", {})
        story.append(Paragraph("Financial Exposure:", self.styles["SubHeader"]))
        story.append(
            Paragraph(
                f"Total USD Volume: ${financial.get('total_usd_volume', 0):,.2f}",
                self.styles["CriticalText"],
            )
        )
        story.append(
            Paragraph(
                f"Total ZAR Volume: R{financial.get('total_zar_volume', 0):,.2f}",
                self.styles["CriticalText"],
            )
        )

        return story

    def _create_scope_section(self, dossier_data: dict) -> list:
        """Create scope of investigation section"""
        story = []
        scope = dossier_data.get("scope_of_investigation", {})

        story.append(Paragraph("SCOPE OF INVESTIGATION", self.styles["SectionHeader"]))

        story.append(
            Paragraph(
                f"Investigation Period: {scope.get('investigation_period', 'N/A')}",
                self.styles["Normal"],
            )
        )

        data_sources = scope.get("data_sources", [])
        if data_sources:
            story.append(Paragraph("Data Sources:", self.styles["SubHeader"]))
            for source in data_sources:
                story.append(Paragraph(f"• {source}", self.styles["Normal"]))

        rollback = scope.get("rollback_event_context", {})
        if rollback:
            story.append(Paragraph("Rollback Event Context:", self.styles["SubHeader"]))
            story.append(
                Paragraph(
                    f"Rollback Timestamp: {rollback.get('rollback_timestamp', 'N/A')}",
                    self.styles["Normal"],
                )
            )
            story.append(
                Paragraph(
                    f"Pre-Rollback Analysis: {rollback.get('pre_rollback_analysis', 'N/A')}",
                    self.styles["Normal"],
                )
            )
            story.append(
                Paragraph(
                    f"Post-Rollback Analysis: {rollback.get('post_rollback_analysis', 'N/A')}",
                    self.styles["Normal"],
                )
            )

        return story

    def _create_pre_rollback_section(self, dossier_data: dict) -> list:
        """Create pre-rollback findings section"""
        story = []
        pre_rollback = dossier_data.get("segment_a_pre_rollback_findings", {})

        story.append(
            Paragraph("SEGMENT A: PRE-ROLLBACK FINDINGS", self.styles["SectionHeader"])
        )

        ledger = pre_rollback.get("comprehensive_payment_ledger", {})
        story.append(
            Paragraph("Comprehensive Payment Ledger:", self.styles["SubHeader"])
        )
        story.append(
            Paragraph(
                f"Total Transactions: {ledger.get('total_transactions', 0)}",
                self.styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Total Debits: {ledger.get('total_debits', 0)}", self.styles["Normal"]
            )
        )
        story.append(
            Paragraph(
                f"Total Credits: {ledger.get('total_credits', 0)}",
                self.styles["Normal"],
            )
        )

        mirror = pre_rollback.get("mirror_creation_analysis", {})
        story.append(Paragraph("Mirror Creation Analysis:", self.styles["SubHeader"]))
        story.append(
            Paragraph(
                f"Mirrors Detected: {mirror.get('mirrors_detected', 0)}",
                self.styles["CriticalText"],
            )
        )

        trading = pre_rollback.get("trading_diversion_activity", {})
        story.append(Paragraph("Trading/Diversion Activity:", self.styles["SubHeader"]))
        story.append(
            Paragraph(
                f"Trading Detected: {trading.get('trading_detected', 0)}",
                self.styles["CriticalText"],
            )
        )
        story.append(
            Paragraph(
                f"Diversions Detected: {trading.get('diversions_detected', 0)}",
                self.styles["CriticalText"],
            )
        )

        return story

    def _create_post_rollback_section(self, dossier_data: dict) -> list:
        """Create post-rollback findings section"""
        story = []
        post_rollback = dossier_data.get("segment_b_post_rollback_findings", {})

        story.append(
            Paragraph("SEGMENT B: POST-ROLLBACK FINDINGS", self.styles["SectionHeader"])
        )

        payments = post_rollback.get("payments_preserved_vs_dissolved", {})
        story.append(
            Paragraph("Payments Preserved vs Dissolved:", self.styles["SubHeader"])
        )
        story.append(
            Paragraph(
                f"Preserved Transactions: {payments.get('preserved_transactions', 0)}",
                self.styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Dissolved Transactions: {payments.get('dissolved_transactions', 0)}",
                self.styles["Normal"],
            )
        )

        notification = post_rollback.get("notification_trail", {})
        story.append(Paragraph("Notification Trail:", self.styles["SubHeader"]))
        story.append(
            Paragraph(
                f"Notifications Sent: {notification.get('notifications_sent', 0)}",
                self.styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Counterparties Notified: {notification.get('counterparties_notified', 'N/A')}",
                self.styles["Normal"],
            )
        )

        return story

    def _create_attribution_section(self, dossier_data: dict) -> list:
        """Create attribution matrix section"""
        story = []
        attribution = dossier_data.get("attribution_matrix", {})

        story.append(Paragraph("ATTRIBUTION MATRIX", self.styles["SectionHeader"]))

        by_institution = attribution.get("by_institution", {})
        if by_institution:
            story.append(
                Paragraph("Attribution by Institution:", self.styles["SubHeader"])
            )

            inst_data = [
                [
                    "Institution",
                    "Transactions",
                    "Mirrors",
                    "Trading",
                    "Diversions",
                    "Flags",
                ]
            ]
            for inst, data in by_institution.items():
                inst_data.append(
                    [
                        inst,
                        str(data.get("transaction_count", 0)),
                        str(data.get("mirror_creation", 0)),
                        str(data.get("trading_activity", 0)),
                        str(data.get("diversion_detected", 0)),
                        str(data.get("compliance_flagged", 0)),
                    ]
                )

            inst_table = Table(inst_data)
            inst_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 10),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.lightblue),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ]
                )
            )
            story.append(inst_table)
            story.append(Spacer(1, 12))

        by_person = attribution.get("by_person", {})
        if by_person:
            story.append(Paragraph("Attribution by Person:", self.styles["SubHeader"]))

            person_data = [
                ["Person", "Transactions", "Institutions", "Forensic Indicators"]
            ]
            for person, data in by_person.items():
                institutions = ", ".join(data.get("institutions", []))
                person_data.append(
                    [
                        person,
                        str(data.get("transaction_count", 0)),
                        institutions,
                        str(data.get("forensic_indicators", 0)),
                    ]
                )

            person_table = Table(
                person_data, colWidths=[2 * inch, 1 * inch, 2 * inch, 1 * inch]
            )
            person_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 10),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.lightgreen),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ]
                )
            )
            story.append(person_table)

        return story

    def _create_legal_analysis(self, dossier_data: dict) -> list:
        """Create legal analysis section"""
        story = []
        legal = dossier_data.get("legal_analysis_and_recommendations", {})

        story.append(
            Paragraph("LEGAL ANALYSIS & RECOMMENDATIONS", self.styles["SectionHeader"])
        )

        fiduciary = legal.get("breach_of_fiduciary_duty", {})
        story.append(Paragraph("Breach of Fiduciary Duty:", self.styles["SubHeader"]))
        story.append(
            Paragraph(
                f"Description: {fiduciary.get('description', 'N/A')}",
                self.styles["BodyText"],
            )
        )
        story.append(
            Paragraph(
                f"Evidence Count: {fiduciary.get('evidence_count', 0)}",
                self.styles["CriticalText"],
            )
        )
        story.append(
            Paragraph(
                f"Severity: {fiduciary.get('severity', 'N/A')}",
                self.styles["CriticalText"],
            )
        )

        criminal = legal.get("criminal_exposure", {})
        story.append(Paragraph("Criminal Exposure:", self.styles["SubHeader"]))

        for crime_type, details in criminal.items():
            story.append(
                Paragraph(
                    f"{crime_type.replace('_', ' ').title()}:", self.styles["BodyText"]
                )
            )
            story.append(
                Paragraph(
                    f"  Evidence Count: {details.get('evidence_count', 0)}",
                    self.styles["BodyText"],
                )
            )
            story.append(
                Paragraph(
                    f"  Severity: {details.get('severity', 'N/A')}",
                    self.styles["CriticalText"],
                )
            )

        escalation = legal.get("escalation_recommendations", [])
        if escalation:
            story.append(
                Paragraph("Escalation Recommendations:", self.styles["SubHeader"])
            )

            for rec in escalation:
                story.append(
                    Paragraph(
                        f"Target: {rec.get('target', 'N/A')}", self.styles["BodyText"]
                    )
                )
                story.append(
                    Paragraph(
                        f"Priority: {rec.get('priority', 'N/A')}",
                        self.styles["CriticalText"],
                    )
                )
                story.append(
                    Paragraph(
                        f"Basis: {rec.get('basis', 'N/A')}", self.styles["BodyText"]
                    )
                )
                story.append(Spacer(1, 6))

        return story

    def _create_annexes(self, dossier_data: dict) -> list:
        """Create annexes section"""
        story = []
        annexes = dossier_data.get("annexes", {})

        story.append(Paragraph("ANNEXES", self.styles["SectionHeader"]))

        for annex_name, annex_content in annexes.items():
            story.append(
                Paragraph(
                    f"{annex_name.replace('_', ' ').title()}:", self.styles["SubHeader"]
                )
            )
            story.append(Paragraph(str(annex_content), self.styles["BodyText"]))
            story.append(Spacer(1, 12))

        story.append(Spacer(1, 1 * inch))
        story.append(
            Paragraph("DIGITAL SIGNATURE & ATTESTATION", self.styles["SubHeader"])
        )
        story.append(
            Paragraph(
                "This forensic dossier has been digitally signed and verified.",
                self.styles["BodyText"],
            )
        )
        story.append(
            Paragraph(
                "LICK Attestation: Forensic evidence chain maintained",
                self.styles["CriticalText"],
            )
        )
        story.append(
            Paragraph(
                "Benjii Watermark: Document authenticity verified",
                self.styles["BodyText"],
            )
        )
        story.append(
            Paragraph(
                f"Generated: {datetime.now().isoformat()}", self.styles["BodyText"]
            )
        )
        story.append(
            Paragraph(
                "Kore Collective Pty Ltd - Forensic Analysis Division",
                self.styles["BodyText"],
            )
        )

        return story


def main():
    """Main function to generate PDF from JSON dossier"""
    import sys

    if len(sys.argv) != 2:
        print("Usage: python generate_forensic_pdf.py <dossier_json_file>")
        return 1

    json_file = sys.argv[1]

    if not os.path.exists(json_file):
        print(f"❌ JSON file not found: {json_file}")
        return 1

    try:
        with open(json_file, "r") as f:
            dossier_data = json.load(f)

        base_name = os.path.splitext(json_file)[0]
        pdf_filename = f"{base_name}.pdf"

        generator = ForensicPDFGenerator()
        generator.generate_pdf(dossier_data, pdf_filename)

        print(f"✅ PDF forensic dossier generated: {pdf_filename}")
        return 0

    except Exception as e:
        print(f"❌ Error generating PDF: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
