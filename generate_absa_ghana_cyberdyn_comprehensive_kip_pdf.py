#!/usr/bin/env python3

import json
import os
import time
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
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
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas


class ABSAGhanaCyberdynKIPPDFGenerator:
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.setup_styles()

    def setup_styles(self):
        """Setup custom styles for the PDF"""
        self.styles = getSampleStyleSheet()

        self.styles.add(
            ParagraphStyle(
                name="KoreTitle",
                parent=self.styles["Title"],
                fontSize=18,
                spaceAfter=20,
                textColor=colors.darkblue,
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="SectionHeader",
                parent=self.styles["Heading1"],
                fontSize=14,
                spaceAfter=12,
                spaceBefore=20,
                textColor=colors.darkblue,
                fontName="Helvetica-Bold",
                borderWidth=1,
                borderColor=colors.darkblue,
                borderPadding=5,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreHeading3",
                parent=self.styles["Heading3"],
                fontSize=12,
                spaceAfter=8,
                spaceBefore=12,
                textColor=colors.darkblue,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreBody",
                parent=self.styles["Normal"],
                fontSize=10,
                spaceAfter=6,
                alignment=TA_JUSTIFY,
                fontName="Helvetica",
            )
        )

    def create_letterhead(self, canvas, doc):
        """Create Kore Collective letterhead"""
        canvas.saveState()

        canvas.setFont("Helvetica-Bold", 16)
        canvas.setFillColor(colors.darkblue)
        canvas.drawCentredString(A4[0] / 2, A4[1] - 50, "KORE COLLECTIVE PTY LTD")

        canvas.setFont("Helvetica", 10)
        canvas.setFillColor(colors.black)
        canvas.drawCentredString(
            A4[0] / 2, A4[1] - 65, "Registration Number: 2020/118214/07"
        )
        canvas.drawCentredString(
            A4[0] / 2, A4[1] - 78, "Comprehensive KIP Transaction Report Pack"
        )

        canvas.setStrokeColor(colors.darkblue)
        canvas.setLineWidth(2)
        canvas.line(50, A4[1] - 90, A4[0] - 50, A4[1] - 90)

        canvas.restoreState()

    def generate_comprehensive_pdf(self, json_filename):
        """Generate comprehensive PDF from JSON data"""

        with open(json_filename, "r") as f:
            kip_data = json.load(f)

        pdf_filename = json_filename.replace(".json", ".pdf")

        doc = SimpleDocTemplate(
            pdf_filename,
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=100,
            bottomMargin=50,
        )

        story = []

        story.append(
            Paragraph("ABSA BANK GHANA EMERGENCY RELIEF", self.styles["KoreTitle"])
        )
        story.append(
            Paragraph(
                "COMPREHENSIVE KIP TRANSACTION REPORT PACK", self.styles["KoreTitle"]
            )
        )
        story.append(Spacer(1, 20))

        metadata = kip_data["kip_metadata"]
        story.append(
            Paragraph(f"KIP ID: {metadata['kip_id']}", self.styles["KoreBody"])
        )
        story.append(
            Paragraph(
                f"Generated: {metadata['generation_timestamp']}",
                self.styles["KoreBody"],
            )
        )
        story.append(
            Paragraph(f"Kore ID: {metadata['kore_id']}", self.styles["KoreBody"])
        )
        story.append(Spacer(1, 20))

        story.append(Paragraph("1. TRANSACTION CORE", self.styles["SectionHeader"]))

        core = kip_data["report_sections"]["transaction_core"]
        core_data = [
            ["Kore ID", core["kore_id"]],
            ["Amount", f"{core['amount']} {core['currency']}"],
            ["Beneficiary", core["beneficiary_name"]],
            ["Account Number", core["beneficiary_account"]],
            ["Bank Name", core["bank_name"]],
            ["Branch", core["branch_name"]],
            ["SWIFT Code", core["swift_code"]],
            ["Settlement Type", core["settlement_type"]],
            ["Status", core["transaction_status"]],
            ["Purpose", core["purpose"]],
            ["Priority", core["priority"]],
            ["Force Credit", "YES" if core["force_credit"] else "NO"],
        ]

        core_table = Table(core_data, colWidths=[2 * inch, 4 * inch])
        core_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(core_table)
        story.append(PageBreak())

        story.append(Paragraph("2. MESSAGING EVIDENCE", self.styles["SectionHeader"]))

        messaging = kip_data["report_sections"]["messaging_evidence"]
        msg_data = [
            ["MT103 Reference", messaging["mt103_reference"]],
            ["PACS.008 Reference", messaging["pacs008_reference"]],
            ["PACS.002 Reference", messaging["pacs002_reference"]],
            ["MT910 Reference", messaging["mt910_reference"]],
            ["MT199 Nudge Ref", messaging["mt199_nudge"]["mt199_reference"]],
            ["SWIFT Network Status", messaging["swift_network_status"]],
            ["ACK Status", messaging["ack_status"]],
        ]

        msg_table = Table(msg_data, colWidths=[2 * inch, 4 * inch])
        msg_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(msg_table)
        story.append(PageBreak())

        story.append(Paragraph("3. VAULT EVIDENCE", self.styles["SectionHeader"]))

        vault = kip_data["report_sections"]["vault_evidence"]
        vault_data = [
            ["Vault Certificate", vault["vault_certificate"]],
            ["Local Bank ID", vault["local_bank_id"]],
            ["Vault Pairing", vault["vault_pairing"]],
            ["Drawdown Authorization", vault["drawdown_authorization"]],
            ["Pre-Transaction Balance", f"{vault['vault_balance_pre']} GHS"],
            ["Post-Transaction Balance", f"{vault['vault_balance_post']} GHS"],
            ["Operation Status", vault["vault_operation_status"]],
        ]

        vault_table = Table(vault_data, colWidths=[2 * inch, 4 * inch])
        vault_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(vault_table)
        story.append(PageBreak())

        story.append(
            Paragraph("4. COMPLIANCE & APPROVALS", self.styles["SectionHeader"])
        )

        compliance = kip_data["report_sections"]["compliance_approvals"]
        comp_data = [
            ["AML Status", compliance["aml_status"]],
            ["KYC Status", compliance["kyc_status"]],
            ["Sanctions Screening", compliance["sanctions_screening"]],
            ["Compliance Certificate", compliance["compliance_certificate"]],
            ["Regulatory Framework", compliance["regulatory_framework"]],
            ["Authorization", compliance["authorization"]],
            ["Approver", compliance["approver"]],
            ["Risk Assessment", compliance["risk_assessment"]],
            ["Compliance Notes", compliance["compliance_notes"]],
        ]

        comp_table = Table(comp_data, colWidths=[2 * inch, 4 * inch])
        comp_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(comp_table)
        story.append(PageBreak())

        story.append(
            Paragraph("5. LEDGER & NOTIFICATIONS", self.styles["SectionHeader"])
        )

        ledger = kip_data["report_sections"]["ledger_notifications"]

        story.append(
            Paragraph("5.1 General Ledger Entries", self.styles["KoreHeading3"])
        )
        gl_data = [["Entry ID", "Account", "Debit", "Credit", "Timestamp"]]
        for entry in ledger["general_ledger_entries"]:
            gl_data.append(
                [
                    entry["entry_id"],
                    entry["account"],
                    entry["debit"],
                    entry["credit"],
                    entry["timestamp"],
                ]
            )

        gl_table = Table(
            gl_data, colWidths=[1.5 * inch, 2 * inch, 1 * inch, 1 * inch, 1.5 * inch]
        )
        gl_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(gl_table)

        story.append(Paragraph("5.2 System Notifications", self.styles["KoreHeading3"]))
        for notification in ledger["system_notifications"]:
            story.append(Paragraph(f"• {notification}", self.styles["KoreBody"]))

        story.append(Paragraph("5.3 Release Codes", self.styles["KoreHeading3"]))
        for code in ledger["release_codes"]:
            story.append(Paragraph(f"• {code}", self.styles["KoreBody"]))

        story.append(PageBreak())

        story.append(Paragraph("6. TRACES", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                "6.1 Deep Ledger Traces (Levels 3-5)", self.styles["KoreHeading3"]
            )
        )

        traces = kip_data["report_sections"]["traces"]
        trace_data = [
            ["Level 3 Trace", traces["ledger_traces"]["level_3_trace"]],
            ["Level 4 Trace", traces["ledger_traces"]["level_4_trace"]],
            ["Level 5 Trace", traces["ledger_traces"]["level_5_trace"]],
        ]

        trace_table = Table(trace_data, colWidths=[2 * inch, 4 * inch])
        trace_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(trace_table)

        story.append(
            Paragraph(
                "6.2 Hummingbird Traces (Levels 1-6)", self.styles["KoreHeading3"]
            )
        )
        hb_traces = traces["hummingbird_traces"]
        for level, trace_id in hb_traces.items():
            story.append(
                Paragraph(
                    f"{level.replace('_', ' ').title()}: {trace_id}",
                    self.styles["KoreBody"],
                )
            )

        story.append(
            Paragraph("6.3 SniffSniff Traces (Levels 1-6)", self.styles["KoreHeading3"])
        )
        ss_traces = traces["sniffsniff_traces"]
        for level, trace_id in ss_traces.items():
            story.append(
                Paragraph(
                    f"{level.replace('_', ' ').title()}: {trace_id}",
                    self.styles["KoreBody"],
                )
            )

        story.append(PageBreak())

        story.append(Paragraph("7. CONFIRMATIONS", self.styles["SectionHeader"]))

        confirmations = kip_data["report_sections"]["confirmations"]
        conf_data = [
            ["Deposit Slip", confirmations["deposit_slip"]],
            ["Payment Slip", confirmations["payment_slip"]],
            ["Branded Confirmation", confirmations["branded_confirmation"]],
            ["SWIFT Confirmation", confirmations["swift_confirmation"]],
            ["Beneficiary Confirmation", confirmations["beneficiary_confirmation"]],
            ["Amount Verification", confirmations["amount_verification"]],
            ["Settlement Confirmation", confirmations["settlement_confirmation"]],
            ["Force Credit Confirmation", confirmations["force_credit_confirmation"]],
        ]

        conf_table = Table(conf_data, colWidths=[2 * inch, 4 * inch])
        conf_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(conf_table)
        story.append(PageBreak())

        story.append(Paragraph("8. ASSURANCE & ANCHORS", self.styles["SectionHeader"]))

        anchors = kip_data["report_sections"]["assurance_anchors"]

        story.append(Paragraph("8.1 LICK Notarization", self.styles["KoreHeading3"]))
        lick_data = [
            ["Notary ID", anchors["lick_notarization"]["notary_id"]],
            ["Notary Signature", anchors["lick_notarization"]["notary_signature"]],
            ["Notary Timestamp", anchors["lick_notarization"]["notary_timestamp"]],
            ["Lloyd's Wrap Reference", anchors["lloyds_wrap_reference"]],
        ]

        lick_table = Table(lick_data, colWidths=[2 * inch, 4 * inch])
        lick_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(lick_table)

        story.append(Paragraph("8.2 Signatories", self.styles["KoreHeading3"]))
        for signatory in anchors["lick_notarization"]["signatories"]:
            story.append(Paragraph(f"• {signatory}", self.styles["KoreBody"]))

        story.append(Paragraph("8.3 Blockchain Anchor", self.styles["KoreHeading3"]))
        blockchain = anchors["blockchain_anchor"]
        bc_data = [
            ["Blockchain", blockchain["blockchain"]],
            ["Transaction Hash", blockchain["transaction_hash"]],
            ["Block Number", str(blockchain["block_number"])],
            ["Confirmations", str(blockchain["confirmation_count"])],
            ["Anchor Timestamp", blockchain["anchor_timestamp"]],
        ]

        bc_table = Table(bc_data, colWidths=[2 * inch, 4 * inch])
        bc_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(bc_table)
        story.append(PageBreak())

        story.append(Paragraph("9. PROTECTION FEATURES", self.styles["SectionHeader"]))

        protection = kip_data["report_sections"]["protection_features"]

        story.append(
            Paragraph("9.1 Anti-Tampering Features", self.styles["KoreHeading3"])
        )
        for feature in protection["antiTamperingFeatures"]:
            story.append(Paragraph(f"• {feature}", self.styles["KoreBody"]))

        story.append(
            Paragraph("9.2 Anti-Diversion Protection", self.styles["KoreHeading3"])
        )
        for feature in protection["antiDiversionProtection"]:
            story.append(Paragraph(f"• {feature}", self.styles["KoreBody"]))

        story.append(
            Paragraph("9.3 Anti-Trading Protection", self.styles["KoreHeading3"])
        )
        for feature in protection["antiTradingProtection"]:
            story.append(Paragraph(f"• {feature}", self.styles["KoreBody"]))

        story.append(
            Paragraph("9.4 Anti-Mirroring Protection", self.styles["KoreHeading3"])
        )
        for feature in protection["antiMirroringProtection"]:
            story.append(Paragraph(f"• {feature}", self.styles["KoreBody"]))

        story.append(Spacer(1, 20))
        story.append(Paragraph("Digital Signatures:", self.styles["KoreHeading3"]))
        for signature in kip_data["digitalSignatures"]:
            story.append(Paragraph(f"• {signature}", self.styles["KoreBody"]))

        story.append(Spacer(1, 20))
        story.append(Paragraph("Release Notes:", self.styles["KoreHeading3"]))
        for note in kip_data["releaseNotes"]:
            story.append(Paragraph(f"• {note}", self.styles["KoreBody"]))

        doc.build(
            story,
            onFirstPage=self.create_letterhead,
            onLaterPages=self.create_letterhead,
        )

        print(f"✅ Comprehensive ABSA Ghana KIP PDF generated: {pdf_filename}")
        return pdf_filename


def main():
    print("📄 ABSA Ghana Cyberdyn Emergency Relief KIP PDF Generator")
    print("=" * 70)

    generator = ABSAGhanaCyberdynKIPPDFGenerator()

    json_files = [
        f
        for f in os.listdir(".")
        if f.startswith("ABSA_Ghana_Cyberdyn") and f.endswith(".json")
    ]

    if json_files:
        json_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
        json_filename = json_files[0]

        print(f"📄 Processing: {json_filename}")
        pdf_filename = generator.generate_comprehensive_pdf(json_filename)

        print("\n" + "=" * 70)
        print("✅ ABSA Ghana Emergency Relief KIP PDF Generated Successfully")
        print(f"📄 PDF File: {pdf_filename}")
        print("=" * 70)
    else:
        print("❌ No ABSA Ghana KIP JSON files found")


if __name__ == "__main__":
    main()
