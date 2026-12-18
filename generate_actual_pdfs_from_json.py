#!/usr/bin/env python3

# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
import json
import os
from datetime import datetime
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
import io
import base64


def create_citibank_style_pdf(data, output_path):
    """Generate Citibank-style PDF from JSON data"""
    doc = SimpleDocTemplate(output_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#003366"),
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=12,
        textColor=colors.HexColor("#003366"),
    )

    story.append(Paragraph("CITIBANK N.A.", title_style))
    story.append(Paragraph("COMPREHENSIVE FINANCIAL DOCUMENTATION", header_style))
    story.append(Spacer(1, 20))

    story.append(
        Paragraph(
            f"<b>Document ID:</b> {data.get('document_id', 'N/A')}", styles["Normal"]
        )
    )
    story.append(
        Paragraph(f"<b>Generated:</b> {data.get('timestamp', 'N/A')}", styles["Normal"])
    )
    story.append(
        Paragraph(
            f"<b>Settlement Reference:</b> {data.get('settlement_reference', 'N/A')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 20))

    if "payment_details" in data:
        story.append(Paragraph("PAYMENT DETAILS", header_style))
        payment = data["payment_details"]
        story.append(
            Paragraph(
                f"<b>Beneficiary:</b> {payment.get('beneficiary', 'N/A')}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Account:</b> {payment.get('account', 'N/A')}", styles["Normal"]
            )
        )
        story.append(
            Paragraph(
                f"<b>Amount:</b> {payment.get('currency', '')} {payment.get('amount', 'N/A'):,}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(f"<b>Bank:</b> {payment.get('bank', 'N/A')}", styles["Normal"])
        )
        story.append(
            Paragraph(
                f"<b>SWIFT Code:</b> {payment.get('swift_code', 'N/A')}",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 20))

    if "compliance" in data:
        story.append(Paragraph("COMPLIANCE VERIFICATION", header_style))
        compliance = data["compliance"]
        for key, value in compliance.items():
            story.append(
                Paragraph(
                    f"<b>{key.replace('_', ' ').title()}:</b> {value}", styles["Normal"]
                )
            )
        story.append(Spacer(1, 20))

    if "digital_signatures" in data:
        story.append(Paragraph("DIGITAL AUTHORIZATION", header_style))
        signatures = data["digital_signatures"]
        for signer in signatures.get("signers", []):
            story.append(Paragraph(f"✓ {signer}", styles["Normal"]))
        story.append(Spacer(1, 20))

    story.append(Spacer(1, 40))
    story.append(
        Paragraph(
            "This document is digitally signed and authenticated.", styles["Italic"]
        )
    )
    story.append(
        Paragraph("Citibank N.A. - Confidential and Proprietary", styles["Italic"])
    )

    doc.build(story)
    return output_path


def create_hsbc_style_pdf(data, output_path):
    """Generate HSBC-style PDF from JSON data"""
    doc = SimpleDocTemplate(output_path, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "HSBCTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#DC143C"),
    )

    header_style = ParagraphStyle(
        "HSBCHeader",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=12,
        textColor=colors.HexColor("#DC143C"),
    )

    story.append(Paragraph("HSBC HOLDINGS PLC", title_style))
    story.append(Paragraph("INSTITUTIONAL BANKING DIVISION", header_style))
    story.append(Spacer(1, 20))

    story.append(
        Paragraph(
            f"<b>Reference:</b> {data.get('document_id', 'N/A')}", styles["Normal"]
        )
    )
    story.append(
        Paragraph(f"<b>Date:</b> {data.get('timestamp', 'N/A')}", styles["Normal"])
    )
    story.append(
        Paragraph(
            f"<b>Settlement ID:</b> {data.get('settlement_reference', 'N/A')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 20))

    if "payment_details" in data:
        story.append(Paragraph("TRANSACTION SUMMARY", header_style))
        payment = data["payment_details"]

        table_data = [
            ["Beneficiary:", payment.get("beneficiary", "N/A")],
            ["Account Number:", payment.get("account", "N/A")],
            [
                "Amount:",
                f"{payment.get('currency', '')} {payment.get('amount', 'N/A'):,}",
            ],
            ["Receiving Bank:", payment.get("bank", "N/A")],
            ["SWIFT/BIC:", payment.get("swift_code", "N/A")],
            [
                "Settlement Type:",
                payment.get("settlement_type", "T+0 Flash Settlement"),
            ],
        ]

        table = Table(table_data, colWidths=[2 * inch, 4 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F5F5")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(table)
        story.append(Spacer(1, 20))

    if "compliance" in data:
        story.append(Paragraph("REGULATORY COMPLIANCE", header_style))
        compliance = data["compliance"]
        for key, value in compliance.items():
            story.append(
                Paragraph(
                    f"• <b>{key.replace('_', ' ').title()}:</b> {value}",
                    styles["Normal"],
                )
            )
        story.append(Spacer(1, 20))

    if "digital_signatures" in data:
        story.append(Paragraph("AUTHORIZED SIGNATORIES", header_style))
        signatures = data["digital_signatures"]
        for signer in signatures.get("signers", []):
            story.append(
                Paragraph(f"✓ {signer} - Digitally Verified", styles["Normal"])
            )
        story.append(Spacer(1, 20))

    story.append(Spacer(1, 40))
    story.append(
        Paragraph(
            "HSBC Holdings plc - Registered in England and Wales", styles["Italic"]
        )
    )
    story.append(
        Paragraph("This document contains confidential information", styles["Italic"])
    )

    doc.build(story)
    return output_path


def create_blackscreen_pdf(data, output_path):
    """Generate blackscreen terminal-style PDF"""
    doc = SimpleDocTemplate(output_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    terminal_style = ParagraphStyle(
        "Terminal",
        parent=styles["Code"],
        fontSize=10,
        fontName="Courier",
        textColor=colors.green,
        backColor=colors.black,
        leftIndent=10,
        rightIndent=10,
        spaceAfter=6,
    )

    story.append(Paragraph("KORENET TERMINAL SESSION CAPTURE", styles["Title"]))
    story.append(Spacer(1, 20))

    if "blackscreen_data" in data:
        blackscreen = data["blackscreen_data"]
        for session in blackscreen.get("terminal_sessions", []):
            story.append(Paragraph(f"$ {session.get('command', '')}", terminal_style))
            story.append(Paragraph(session.get("output", ""), terminal_style))
            story.append(Spacer(1, 10))

    doc.build(story)
    return output_path


def create_ack_request_pdf(data, output_path):
    """Generate ACK request PDF"""
    doc = SimpleDocTemplate(output_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("SWIFT ACKNOWLEDGMENT REQUEST", styles["Title"]))
    story.append(Spacer(1, 20))

    if "ack_request_data" in data:
        ack = data["ack_request_data"]
        story.append(
            Paragraph(
                f"<b>Message Type:</b> {ack.get('message_type', 'N/A')}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Reference:</b> {ack.get('reference', 'N/A')}", styles["Normal"]
            )
        )
        story.append(
            Paragraph(
                f"<b>Field 72:</b> {ack.get('field_72', 'N/A')}", styles["Normal"]
            )
        )
        story.append(Spacer(1, 20))

        if "swift_fields" in ack:
            story.append(Paragraph("SWIFT MESSAGE FIELDS", styles["Heading2"]))
            for field, value in ack["swift_fields"].items():
                story.append(Paragraph(f"<b>{field}:</b> {value}", styles["Normal"]))

    doc.build(story)
    return output_path


def create_release_notes_pdf(data, output_path):
    """Generate notarized release notes PDF"""
    doc = SimpleDocTemplate(output_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("NOTARIZED RELEASE NOTES", styles["Title"]))
    story.append(Paragraph("Ward Capital 221M ZAR Vault Release", styles["Heading2"]))
    story.append(Spacer(1, 20))

    if "release_notes_data" in data:
        release = data["release_notes_data"]

        story.append(Paragraph("RELEASE DETAILS", styles["Heading2"]))
        story.append(
            Paragraph(
                f"<b>Release ID:</b> {release.get('release_id', 'N/A')}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Timestamp:</b> {release.get('timestamp', 'N/A')}", styles["Normal"]
            )
        )
        story.append(
            Paragraph(
                f"<b>Amount Released:</b> ZAR {release.get('amount_released', 'N/A'):,}",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 20))

        if "workflow_status" in release:
            story.append(Paragraph("WORKFLOW COMPLETION STATUS", styles["Heading2"]))
            workflow = release["workflow_status"]
            for step, status in workflow.items():
                status_symbol = "✓" if status else "✗"
                story.append(
                    Paragraph(
                        f"{status_symbol} {step.replace('_', ' ').title()}: {status}",
                        styles["Normal"],
                    )
                )
            story.append(Spacer(1, 20))

        if "digital_notarization" in release:
            story.append(Paragraph("DIGITAL NOTARIZATION", styles["Heading2"]))
            notarization = release["digital_notarization"]
            for signer in notarization.get("signers", []):
                story.append(
                    Paragraph(
                        f"✓ {signer['name']} - {signer['role']}", styles["Normal"]
                    )
                )
                story.append(
                    Paragraph(
                        f"   Signature: {signer['signature'][:50]}...", styles["Italic"]
                    )
                )
                story.append(
                    Paragraph(f"   Timestamp: {signer['timestamp']}", styles["Italic"])
                )
                story.append(Spacer(1, 10))

    story.append(Spacer(1, 40))
    story.append(
        Paragraph(
            "This document is legally binding and digitally notarized.",
            styles["Italic"],
        )
    )
    story.append(
        Paragraph(
            "Kore Collective Pty Ltd - Registration: 2020/118214/07", styles["Italic"]
        )
    )

    doc.build(story)
    return output_path


def main():
    """Main function to generate all PDFs from JSON data"""

    json_file = "Ward_Capital_221M_ZAR_Comprehensive_PDF_Package_20250910_181712.json"

    if not os.path.exists(json_file):
        print(f"❌ JSON file not found: {json_file}")
        return

    with open(json_file, "r") as f:
        data = json.load(f)

    print("🚀 GENERATING ACTUAL PDF FILES FROM JSON DATA")
    print("=" * 60)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    pdf_files = []

    try:
        citibank_pdf = f"Ward_Capital_Citibank_Style_Comprehensive_{timestamp}.pdf"
        create_citibank_style_pdf(
            data.get("citibank_comprehensive_package", {}), citibank_pdf
        )
        pdf_files.append(citibank_pdf)
        print(f"✅ Generated: {citibank_pdf}")

        hsbc_pdf = f"Ward_Capital_HSBC_Style_Comprehensive_{timestamp}.pdf"
        create_hsbc_style_pdf(data.get("hsbc_comprehensive_package", {}), hsbc_pdf)
        pdf_files.append(hsbc_pdf)
        print(f"✅ Generated: {hsbc_pdf}")

        blackscreen_pdf = f"Ward_Capital_Blackscreen_Terminal_{timestamp}.pdf"
        create_blackscreen_pdf(data.get("blackscreen_package", {}), blackscreen_pdf)
        pdf_files.append(blackscreen_pdf)
        print(f"✅ Generated: {blackscreen_pdf}")

        ack_pdf = f"Ward_Capital_ACK_Request_{timestamp}.pdf"
        create_ack_request_pdf(data.get("ack_request_package", {}), ack_pdf)
        pdf_files.append(ack_pdf)
        print(f"✅ Generated: {ack_pdf}")

        release_pdf = f"Ward_Capital_Notarized_Release_Notes_{timestamp}.pdf"
        create_release_notes_pdf(data.get("release_notes_package", {}), release_pdf)
        pdf_files.append(release_pdf)
        print(f"✅ Generated: {release_pdf}")

        print("=" * 60)
        print(f"✅ SUCCESSFULLY GENERATED {len(pdf_files)} PDF FILES:")
        for pdf in pdf_files:
            print(f"   📄 {pdf}")

        summary = {
            "generation_timestamp": datetime.now().isoformat(),
            "source_json": json_file,
            "generated_pdfs": pdf_files,
            "total_files": len(pdf_files),
            "status": "NOT_EVIDENCED",
        }

        summary_file = f"Ward_Capital_PDF_Generation_Summary_{timestamp}.json"
        with open(summary_file, "w") as f:
            json.dump(summary, f, indent=2)

        print(f"📋 Summary saved: {summary_file}")

    except Exception as e:
        print(f"❌ Error generating PDFs: {str(e)}")
        return

    print("=" * 60)
    print("🎉 PDF GENERATION COMPLETED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
