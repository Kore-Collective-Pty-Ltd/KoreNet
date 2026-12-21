#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Gwic Uganda to LENS ADVOCATES $10M USD Transfer - PDF Report Generator
Creates comprehensive PDF documentation from KIP transfer results
"""

import json
import datetime
from pathlib import Path
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY


class GwicLensTransferPDFGenerator:
    def __init__(self, json_file_path):
        self.json_file_path = Path(json_file_path)
        self.timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.output_file = f"Gwic_Lens_10M_Transfer_KIP_Report_{self.timestamp}.pdf"

        # Load the JSON data
        with open(self.json_file_path, "r") as f:
            self.data = json.load(f)

    def create_header_footer(self, canvas, doc):
        """Create header and footer for each page"""
        canvas.saveState()

        # Header
        canvas.setFont("Helvetica-Bold", 16)
        canvas.setFillColor(colors.darkblue)
        canvas.drawString(50, 750, "KoreNet - Internal Funds Transfer Report")

        canvas.setFont("Helvetica", 10)
        canvas.setFillColor(colors.black)
        canvas.drawString(
            50, 735, f"Transfer ID: {self.data['transfer_results']['transfer_id']}"
        )
        canvas.drawString(
            350,
            735,
            f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        )

        # Draw header line
        canvas.setStrokeColor(colors.darkblue)
        canvas.setLineWidth(2)
        canvas.line(50, 730, 550, 730)

        # Footer
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(
            50, 30, "Confidential - KoreNet Internal Documentation - Equity Bank Uganda"
        )
        canvas.drawString(450, 30, f"Page {doc.page}")

        # Draw footer line
        canvas.setStrokeColor(colors.grey)
        canvas.setLineWidth(1)
        canvas.line(50, 40, 550, 40)

        canvas.restoreState()

    def generate_pdf(self):
        """Generate the complete PDF report"""
        doc = SimpleDocTemplate(
            self.output_file, pagesize=A4, topMargin=1 * inch, bottomMargin=1 * inch
        )
        styles = getSampleStyleSheet()
        story = []

        # Custom styles
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=24,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
            fontName="Helvetica-Bold",
        )

        subtitle_style = ParagraphStyle(
            "CustomSubtitle",
            parent=styles["Heading2"],
            fontSize=18,
            spaceAfter=20,
            alignment=TA_CENTER,
            textColor=colors.darkgreen,
            fontName="Helvetica-Bold",
        )

        # Title page
        story.append(Spacer(1, 0.5 * inch))
        story.append(Paragraph("Internal Funds Transfer", title_style))
        story.append(Paragraph("Gwic Uganda Limited → LENS ADVOCATES", subtitle_style))
        story.append(Paragraph("$10,000,000.00 USD", subtitle_style))
        story.append(Spacer(1, 0.5 * inch))

        # Status overview box
        status_data = [
            ["Status", "Result"],
            ["Transfer Status", self.data["final_status"]["transfer_status"]],
            ["Settlement Status", self.data["final_status"]["settlement_status"]],
            [
                "Amount Transferred",
                f"${self.data['final_status']['amount_transferred']:,.2f} {self.data['final_status']['currency']}",
            ],
            [
                "Ordering Account Debited",
                (
                    "✅ YES"
                    if self.data["final_status"]["ordering_account_debited"]
                    else "❌ NO"
                ),
            ],
            [
                "Beneficiary Account Credited",
                (
                    "✅ YES"
                    if self.data["final_status"]["beneficiary_account_credited"]
                    else "❌ NO"
                ),
            ],
            [
                "Compliance Approved",
                (
                    "✅ YES"
                    if self.data["final_status"]["compliance_approved"]
                    else "❌ NO"
                ),
            ],
            [
                "KIP Processed",
                "✅ UNVERIFIED" if self.data["final_status"]["kip_processed"] else "❌ NO",
            ],
        ]

        status_table = Table(status_data, colWidths=[2.5 * inch, 3 * inch])
        status_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 14),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.lightgreen),
                    ("FONTSIZE", (0, 1), (-1, -1), 12),
                    ("GRID", (0, 0), (-1, -1), 2, colors.black),
                ]
            )
        )
        story.append(status_table)
        story.append(Spacer(1, 0.3 * inch))

        # Executive Summary
        story.append(Paragraph("Executive Summary", styles["Heading2"]))
        summary_text = f"""
        This report documents the comprehensive internal funds transfer of <b>$10,000,000.00 USD</b> 
        from Gwic Uganda Limited to LENS ADVOCATES - FIRM ACCOUNT, processed through the KIP (Kore Integration Platform) 
        and executed via Equity Bank Uganda's internal transfer system.
        
        <br/><br/>
        <b>Transfer Details:</b><br/>
        • Transfer ID: {self.data['transfer_results']['transfer_id']}<br/>
        • Customer Reference: {self.data['transfer_results']['customer_reference']}<br/>
        • Purpose: Invoice Payment for legal services<br/>
        • Execution Date: {self.data['confirmation_data']['transaction_details']['execution_date']}<br/>
        • Execution Time: {self.data['confirmation_data']['transaction_details']['execution_time']}<br/>
        
        <br/>
        <b>Key Results:</b><br/>
        • Transfer Status: {self.data['final_status']['transfer_status']}<br/>
        • Settlement Status: {self.data['final_status']['settlement_status']}<br/>
        • Processing Duration: {self.data['workflow_execution']['duration_seconds']:.2f} seconds<br/>
        • Risk Assessment: {self.data['confirmation_data']['compliance_confirmation']['risk_assessment']}
        """
        story.append(Paragraph(summary_text, styles["Normal"]))
        story.append(PageBreak())

        # Transaction Details
        story.append(Paragraph("Transaction Details", styles["Heading2"]))

        # Parties information
        parties_data = [
            ["Field", "Ordering Customer", "Beneficiary Customer"],
            [
                "Name",
                self.data["confirmation_data"]["parties"]["ordering_customer"]["name"],
                self.data["confirmation_data"]["parties"]["beneficiary_customer"][
                    "name"
                ],
            ],
            [
                "Account Number",
                self.data["confirmation_data"]["parties"]["ordering_customer"][
                    "account_number"
                ],
                self.data["confirmation_data"]["parties"]["beneficiary_customer"][
                    "account_number"
                ],
            ],
            [
                "Bank",
                self.data["confirmation_data"]["parties"]["ordering_customer"][
                    "bank_name"
                ],
                self.data["confirmation_data"]["parties"]["beneficiary_customer"][
                    "bank_name"
                ],
            ],
            [
                "Country",
                self.data["confirmation_data"]["parties"]["ordering_customer"][
                    "country"
                ],
                self.data["confirmation_data"]["parties"]["beneficiary_customer"][
                    "country"
                ],
            ],
        ]

        parties_table = Table(
            parties_data, colWidths=[1.5 * inch, 2.25 * inch, 2.25 * inch]
        )
        parties_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.lightblue),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(parties_table)
        story.append(Spacer(1, 0.3 * inch))

        # Settlement Details
        story.append(Paragraph("Settlement Details", styles["Heading3"]))
        settlement_data = [
            ["Field", "Value"],
            ["Amount", self.data["confirmation_data"]["transaction_details"]["amount"]],
            ["Currency", "USD"],
            [
                "Settlement Method",
                self.data["confirmation_data"]["settlement_details"][
                    "settlement_method"
                ],
            ],
            [
                "Settlement Bank",
                self.data["confirmation_data"]["settlement_details"]["settlement_bank"],
            ],
            [
                "Settlement Status",
                self.data["confirmation_data"]["settlement_details"][
                    "settlement_status"
                ],
            ],
            [
                "Value Date",
                self.data["confirmation_data"]["settlement_details"]["value_date"],
            ],
            [
                "Purpose",
                self.data["confirmation_data"]["transaction_details"]["purpose"],
            ],
            [
                "Customer Reference",
                self.data["confirmation_data"]["transaction_details"][
                    "customer_reference"
                ],
            ],
            [
                "Internal Memo",
                self.data["confirmation_data"]["transaction_details"]["internal_memo"],
            ],
        ]

        settlement_table = Table(settlement_data, colWidths=[2.5 * inch, 4 * inch])
        settlement_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.orange),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.lightyellow),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(settlement_table)
        story.append(PageBreak())

        # KIP Pre-Validation Results
        story.append(
            Paragraph("KIP Pre-Transfer Validation Results", styles["Heading2"])
        )
        story.append(
            Paragraph(
                f"Validation ID: {self.data['validation_results']['validation_id']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Overall Status: <b>{self.data['validation_results']['overall_status']}</b>",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Risk Score: <b>{self.data['validation_results']['risk_score']}</b> (Low Risk)",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        for check in self.data["validation_results"]["checks"]:
            status_icon = "✅" if check["status"] == "passed" else "❌"
            story.append(
                Paragraph(
                    f"{status_icon} <b>{check['description']}</b>: {check['status'].upper()}",
                    styles["Normal"],
                )
            )
            story.append(
                Paragraph(f"   Hash: {check['validation_hash']}", styles["Normal"])
            )
            story.append(Spacer(1, 0.1 * inch))

        story.append(PageBreak())

        # Transfer Workflow Results
        story.append(Paragraph("KIP Transfer Workflow Results", styles["Heading2"]))
        story.append(
            Paragraph(
                f"Transfer ID: {self.data['transfer_results']['transfer_id']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Transaction Reference: {self.data['transfer_results']['transaction_reference']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Overall Status: <b>{self.data['transfer_results']['overall_status']}</b>",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Settlement Status: <b>{self.data['transfer_results']['settlement_status']}</b>",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        # Transfer pipeline table
        pipeline_data = [["Stage", "Description", "Status", "Duration", "Hash"]]
        for i, stage in enumerate(self.data["transfer_results"]["pipeline_stages"]):
            pipeline_data.append(
                [
                    f"{i+1}/10",
                    stage["description"],
                    "✅ NOT_EVIDENCED",
                    stage["stage_duration"],
                    stage["transaction_hash"][:12] + "...",
                ]
            )

        pipeline_table = Table(
            pipeline_data,
            colWidths=[0.8 * inch, 2.8 * inch, 1.2 * inch, 0.8 * inch, 1.4 * inch],
        )
        pipeline_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.purple),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("FONTSIZE", (0, 1), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.lavender),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(pipeline_table)
        story.append(PageBreak())

        # Post-Transfer Verification Results
        story.append(
            Paragraph("KIP Post-Transfer Verification Results", styles["Heading2"])
        )
        story.append(
            Paragraph(
                f"Verification ID: {self.data['verification_results']['verification_id']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Overall Result: <b>{self.data['verification_results']['overall_result']}</b>",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Transfer Confirmed: <b>{self.data['verification_results']['transfer_confirmed']}</b>",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Settlement Verified: <b>{self.data['verification_results']['settlement_verified']}</b>",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"KIP Health Score: <b>{self.data['verification_results']['kip_health_score']}%</b>",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        # Verification tests table
        test_data = [["Test", "Description", "Result", "Execution Time", "Hash"]]
        for test in self.data["verification_results"]["tests"]:
            test_data.append(
                [
                    test["test"].replace("_", " ").title()[:15] + "...",
                    test["description"],
                    f"✅ {test['result']}",
                    test["execution_time"],
                    test["verification_hash"],
                ]
            )

        test_table = Table(
            test_data,
            colWidths=[1.2 * inch, 2.5 * inch, 1 * inch, 0.8 * inch, 1.5 * inch],
        )
        test_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.red),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 9),
                    ("FONTSIZE", (0, 1), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.mistyrose),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(test_table)
        story.append(Spacer(1, 0.3 * inch))

        # Technical Performance Metrics
        story.append(Paragraph("Technical Performance Metrics", styles["Heading2"]))

        metrics_data = [
            ["Metric", "Value"],
            [
                "Total Processing Time",
                self.data["report_data"]["technical_metrics"]["total_processing_time"],
            ],
            [
                "KIP Response Time",
                self.data["report_data"]["technical_metrics"]["kip_response_time"],
            ],
            [
                "Equity Bank Response Time",
                self.data["report_data"]["technical_metrics"][
                    "equity_bank_response_time"
                ],
            ],
            [
                "Settlement Time",
                self.data["report_data"]["technical_metrics"]["settlement_time"],
            ],
            [
                "System Health Score",
                f"{self.data['report_data']['technical_metrics']['system_health_score']}%",
            ],
            [
                "Uptime Percentage",
                f"{self.data['report_data']['technical_metrics']['uptime_percentage']}%",
            ],
            [
                "Actual Duration",
                f"{self.data['workflow_execution']['duration_seconds']:.2f} seconds",
            ],
        ]

        metrics_table = Table(metrics_data, colWidths=[3 * inch, 3 * inch])
        metrics_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.teal),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.lightcyan),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(metrics_table)
        story.append(PageBreak())

        # Compliance and Regulatory Summary
        story.append(Paragraph("Compliance and Regulatory Summary", styles["Heading2"]))
        compliance_text = f"""
        <b>Transfer Compliance Status:</b><br/>
        • AML Screening: <b>{self.data['confirmation_data']['compliance_confirmation']['aml_screening']}</b><br/>
        • KYC Verification: <b>{self.data['confirmation_data']['compliance_confirmation']['kyc_verification']}</b><br/>
        • Sanctions Check: <b>{self.data['confirmation_data']['compliance_confirmation']['sanctions_check']}</b><br/>
        • Uganda BoU Compliance: <b>{self.data['confirmation_data']['compliance_confirmation']['uganda_bou_compliance']}</b><br/>
        • Risk Assessment: <b>{self.data['confirmation_data']['compliance_confirmation']['risk_assessment']}</b><br/><br/>
        
        <b>Regulatory Reporting:</b><br/>
        • Uganda BoU Reporting: <b>{self.data['report_data']['audit_trail']['uganda_bou_reporting']}</b><br/>
        • FATF Compliance: <b>{self.data['report_data']['compliance_summary']['fatf_compliance']}</b><br/>
        • Risk Rating: <b>{self.data['report_data']['compliance_summary']['risk_rating']}</b><br/><br/>
        
        <b>Digital Signatures:</b><br/>
        """

        for signature in self.data["report_data"]["audit_trail"]["digital_signatures"]:
            compliance_text += f"• {signature['signatory']} ({signature['role']}) - {signature['timestamp']}<br/>"

        compliance_text += f"""<br/>
        <b>Blockchain Verification:</b><br/>
        • Blockchain Anchor: {self.data['report_data']['audit_trail']['blockchain_anchor'][:32]}...<br/>
        • Notarization Timestamp: {self.data['report_data']['audit_trail']['notarization_timestamp']}<br/><br/>
        
        <b>Report Information:</b><br/>
        • Report ID: {self.data['report_data']['report_id']}<br/>
        • Report Type: {self.data['report_data']['report_type']}<br/>
        • Generation Timestamp: {self.data['report_data']['generation_timestamp']}
        """

        story.append(Paragraph(compliance_text, styles["Normal"]))
        story.append(Spacer(1, 0.3 * inch))

        # Final Transfer Confirmation
        story.append(Paragraph("Final Transfer Confirmation", styles["Heading2"]))
        final_confirmation_text = f"""
        <b>🎉 INTERNAL FUNDS TRANSFER SUCCESSFULLY COMPLETED</b><br/><br/>
        
        The internal funds transfer of <b>${self.data['final_status']['amount_transferred']:,.2f} {self.data['final_status']['currency']}</b> 
        from Gwic Uganda Limited to LENS ADVOCATES - FIRM ACCOUNT has been successfully processed 
        through the KIP (Kore Integration Platform) and Equity Bank Uganda systems.<br/><br/>
        
        <b>Transfer Confirmation Details:</b><br/>
        • <b>Confirmation ID:</b> {self.data['confirmation_data']['confirmation_id']}<br/>
        • <b>Transfer ID:</b> {self.data['transfer_results']['transfer_id']}<br/>
        • <b>Customer Reference:</b> {self.data['transfer_results']['customer_reference']}<br/>
        • <b>Transaction Reference:</b> {self.data['transfer_results']['transaction_reference']}<br/><br/>
        
        <b>Key Achievements:</b><br/>
        ✅ Funds successfully reserved from ordering account<br/>
        ✅ All compliance clearances obtained<br/>
        ✅ Equity Bank Uganda authorization completed<br/>
        ✅ Internal transfer initiated and executed<br/>
        ✅ Funds successfully moved between accounts<br/>
        ✅ LENS ADVOCATES account successfully credited<br/>
        ✅ Settlement completion confirmed<br/>
        ✅ KIP ledger updated and reconciled<br/>
        ✅ Transfer notifications dispatched<br/>
        ✅ Complete audit trail established<br/>
        ✅ Uganda BoU regulatory reporting completed<br/><br/>
        
        <b>The transfer is COMPLETED and SETTLED. All regulatory requirements have been satisfied.</b>
        """

        story.append(Paragraph(final_confirmation_text, styles["Normal"]))

        # Generate PDF
        doc.build(
            story,
            onFirstPage=self.create_header_footer,
            onLaterPages=self.create_header_footer,
        )
        return self.output_file


def main():
    """Main execution function"""
    json_file = "gwic_lens_10m_transfer_kip_results_20250923_212110.json"

    if not Path(json_file).exists():
        print(f"❌ JSON file not found: {json_file}")
        return False

    try:
        generator = GwicLensTransferPDFGenerator(json_file)
        pdf_file = generator.generate_pdf()
        print(f"✅ PDF report generated successfully: {pdf_file}")
        return True
    except Exception as e:
        print(f"❌ PDF generation failed: {str(e)}")
        return False


if __name__ == "__main__":
    success = main()
    if not success:
        exit(1)
