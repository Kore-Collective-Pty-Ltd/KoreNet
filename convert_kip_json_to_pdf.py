#!/usr/bin/env python3
"""
Convert KIP JSON documentation to PDF format
"""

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
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY


def create_kip_pdf_from_json(json_file_path, output_pdf_path):
    """Convert KIP JSON documentation to PDF format"""

    with open(json_file_path, "r") as f:
        kip_data = json.load(f)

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

    subheader_style = ParagraphStyle(
        "CustomSubHeader",
        parent=styles["Heading3"],
        fontSize=12,
        spaceAfter=8,
        textColor=colors.darkgreen,
    )

    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(Paragraph("KIP Transaction Report Pack", header_style))
    story.append(
        Paragraph(
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 20))

    if "documentType" in kip_data:
        story.append(
            Paragraph(f"Document Type: {kip_data['documentType']}", styles["Normal"])
        )
    if "executionTimestamp" in kip_data:
        story.append(
            Paragraph(
                f"Execution Timestamp: {kip_data['executionTimestamp']}",
                styles["Normal"],
            )
        )
    story.append(Spacer(1, 20))

    if "operationSummary" in kip_data:
        story.append(Paragraph("OPERATION SUMMARY", header_style))
        op_summary = kip_data["operationSummary"]

        summary_data = [
            ["Operation", op_summary.get("operation", "N/A")],
            ["Source Bank", op_summary.get("sourceBank", "N/A")],
            ["Destination Bank", op_summary.get("destinationBank", "N/A")],
            ["Beneficiary", op_summary.get("beneficiary", "N/A")],
            [
                "Amount",
                f"{op_summary.get('currency', 'USD')} {op_summary.get('amount', 0):,.2f}",
            ],
            ["KoreID", op_summary.get("koreid", "N/A")],
            ["UETR", op_summary.get("uetr", "N/A")],
        ]

        summary_table = Table(summary_data, colWidths=[2 * inch, 4 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(summary_table)
        story.append(Spacer(1, 20))

    if (
        "report_sections" in kip_data
        and "transaction_core" in kip_data["report_sections"]
    ):
        story.append(Paragraph("TRANSACTION CORE", header_style))
        tx_core = kip_data["report_sections"]["transaction_core"]

        if "summary" in tx_core:
            summary = tx_core["summary"]
            core_data = [
                ["Transaction ID", summary.get("transaction_id", "N/A")],
                [
                    "Amount",
                    f"{summary.get('currency', 'USD')} {summary.get('amount', 0):,.2f}",
                ],
                ["Type", summary.get("transaction_type", "N/A")],
                ["Status", summary.get("status", "N/A")],
                ["Completion", summary.get("completion_timestamp", "N/A")],
            ]

            core_table = Table(core_data, colWidths=[2 * inch, 4 * inch])
            core_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgreen),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 10),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.lightgrey),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ]
                )
            )
            story.append(core_table)
            story.append(Spacer(1, 20))

    if "swiftMT103" in kip_data:
        story.append(Paragraph("SWIFT MT103 MESSAGE", header_style))
        mt103 = kip_data["swiftMT103"]

        mt103_data = []
        for field, value in mt103.items():
            mt103_data.append([field.upper(), str(value)])

        mt103_table = Table(mt103_data, colWidths=[1.5 * inch, 4.5 * inch])
        mt103_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.lightcyan),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(mt103_table)
        story.append(Spacer(1, 20))

    if (
        "report_sections" in kip_data
        and "messaging_evidence" in kip_data["report_sections"]
    ):
        story.append(Paragraph("MESSAGING EVIDENCE", header_style))
        msg_evidence = kip_data["report_sections"]["messaging_evidence"]

        msg_data = []
        for msg_type, reference in msg_evidence.items():
            msg_data.append([msg_type.upper().replace("_", " "), reference])

        msg_table = Table(msg_data, colWidths=[2 * inch, 4 * inch])
        msg_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.orange),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.lightyellow),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(msg_table)
        story.append(Spacer(1, 20))

    if "complianceCertification" in kip_data:
        story.append(Paragraph("COMPLIANCE CERTIFICATION", header_style))
        compliance = kip_data["complianceCertification"]

        compliance_data = []
        for key, value in compliance.items():
            if key != "regulatoryJurisdiction":
                compliance_data.append([key.replace("_", " ").title(), str(value)])

        compliance_table = Table(compliance_data, colWidths=[2.5 * inch, 3.5 * inch])
        compliance_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.lightgreen),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(compliance_table)
        story.append(Spacer(1, 20))

    if "report_sections" in kip_data and "traces" in kip_data["report_sections"]:
        story.append(Paragraph("TRANSACTION TRACES", header_style))
        traces = kip_data["report_sections"]["traces"]

        if "ledger_traces" in traces:
            story.append(Paragraph("Ledger Traces", subheader_style))
            ledger_data = []
            for level, trace_id in traces["ledger_traces"].items():
                ledger_data.append([level.replace("_", " ").title(), trace_id])

            ledger_table = Table(ledger_data, colWidths=[2 * inch, 4 * inch])
            ledger_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.purple),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.lavender),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ]
                )
            )
            story.append(ledger_table)
            story.append(Spacer(1, 15))

        if "hummingbird_traces" in traces:
            story.append(Paragraph("Hummingbird Traces", subheader_style))
            hb_data = []
            for level, trace_id in traces["hummingbird_traces"].items():
                hb_data.append([level.replace("_", " ").title(), trace_id])

            hb_table = Table(hb_data, colWidths=[2 * inch, 4 * inch])
            hb_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.red),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.mistyrose),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ]
                )
            )
            story.append(hb_table)
            story.append(Spacer(1, 15))

    if "releaseNotes" in kip_data:
        story.append(Paragraph("RELEASE NOTES", header_style))
        for note in kip_data["releaseNotes"]:
            story.append(Paragraph(f"• {note}", styles["Normal"]))
            story.append(Spacer(1, 5))
        story.append(Spacer(1, 20))

    if "digitalSignatures" in kip_data:
        story.append(Paragraph("DIGITAL SIGNATURES", header_style))
        for signature in kip_data["digitalSignatures"]:
            story.append(Paragraph(f"✓ {signature}", styles["Normal"]))
            story.append(Spacer(1, 5))
        story.append(Spacer(1, 20))

    if (
        "report_sections" in kip_data
        and "assurance_anchors" in kip_data["report_sections"]
    ):
        story.append(Paragraph("ASSURANCE & ANCHORS", header_style))
        anchors = kip_data["report_sections"]["assurance_anchors"]

        if "blockchain_anchor" in anchors:
            blockchain = anchors["blockchain_anchor"]
            story.append(
                Paragraph(
                    f"Blockchain: {blockchain.get('blockchain', 'N/A')}",
                    styles["Normal"],
                )
            )
            story.append(
                Paragraph(
                    f"Transaction Hash: {blockchain.get('transaction_hash', 'N/A')}",
                    styles["Normal"],
                )
            )
            story.append(Spacer(1, 10))

        if "qr_verification" in anchors:
            qr = anchors["qr_verification"]
            story.append(
                Paragraph(
                    f"QR Verification: {qr.get('qr_code', 'N/A')}", styles["Normal"]
                )
            )
            story.append(
                Paragraph(
                    f"Verification URL: {qr.get('verification_url', 'N/A')}",
                    styles["Normal"],
                )
            )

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
    print(f"✅ PDF generated: {output_pdf_path}")


def create_text_kip_pdf(text_file_path, output_pdf_path):
    """Convert text KIP file to PDF format"""

    with open(text_file_path, "r") as f:
        content = f.read()

    doc = SimpleDocTemplate(output_pdf_path, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=16,
        spaceAfter=20,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
    )

    normal_style = ParagraphStyle(
        "CustomNormal",
        parent=styles["Normal"],
        fontSize=9,
        spaceAfter=4,
        fontName="Courier",
    )

    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(Paragraph("KIP Transaction Report Pack", styles["Heading2"]))
    story.append(
        Paragraph(
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 20))

    lines = content.split("\n")

    for line in lines:
        if line.strip():
            if "═══" in line or "===" in line or line.startswith("KIP"):
                story.append(Paragraph(line, styles["Heading3"]))
            else:
                story.append(Paragraph(line, normal_style))
        else:
            story.append(Spacer(1, 6))

    doc.build(story)
    print(f"✅ Text KIP PDF generated: {output_pdf_path}")


def main():
    """Convert all KIP JSON files to PDF"""

    json_files = [
        "JP_Morgan_Fidelity_5M_USD_Flash_Settlement_KIP_Package_20250921_063050.json",
        "KIP_TRANSACTION_REPORT_PACK_20250921_063104.json",
        "Emirates_10M_USD_KIP_Comprehensive_Pack_20250921_073831.json",
        "Capitec_50K_ZAR_J_VAN_DER_BYL_KIP_Pack_20250921_073839.json",
        "FNB_100K_ZAR_NOMBULELO_KIP_Pack_20250921_073938.json",
        "SASFI_20K_USD_Exim_Bank_Evidence_Pack_20250921_073846.json",
        "bw_maiden_50k_comprehensive_documentation_20250912_185730.json",
        "Wells_Fargo_80M_Iron_Horse_LKIP_KIP_Pack_20250921_081805.json",
        "citibank_200m_payment_trace_20250813_212146.json",
        "citibank_200m_payment_trace_20250813_212540.json",
        "citibank_200m_payment_trace_20250813_220915.json",
        "citibank_banking_circle_comprehensive_workflow_results_20250912_211824.json",
        "citibank_banking_circle_comprehensive_workflow_results_20250916_060039.json",
        "citibank_banking_circle_comprehensive_workflow_results_20250912_211746.json",
        "real_sunnex_25m_force_credit_reversal_report_20250910_091438.json",
        "real_sunnex_alpha_refinery_level34_traces_report_20250910_071407.json",
        "stanbic_uganda_real_sunnex_limited_trace_20250906_122915.json",
        "Real_Sunnex_25M_USD_Force_Credit_Reversal_KIP_Pack_20250921_090815.json",
        "Real_Sunnex_10M_USD_Escrow_Operation_KIP_Pack_20250921_090815.json",
        "Real_Sunnex_100M_USD_Redirected_From_Alpha_Refinery_KIP_Pack_20250921_090815.json",
        "Bank_of_China_HK_100M_USD_KIP_Pack_20250921_090853.json",
    ]

    text_kip_files = [
        "emirates_5m_usd_kip_report_pack_1758440304.txt",
        "emirates_9b_zar_usd_kip_report_pack_1758440304.txt",
    ]

    import glob

    additional_kip_files = glob.glob("*_KIP_Pack_*.json")
    comprehensive_kip_files = glob.glob("*_Comprehensive_KIP_Pack_*.json")

    for kip_file in additional_kip_files + comprehensive_kip_files:
        if kip_file not in json_files:
            json_files.append(kip_file)

    for json_file in json_files:
        if os.path.exists(json_file):
            pdf_file = json_file.replace(".json", ".pdf")

            print(f"Converting {json_file} to {pdf_file}...")
            create_kip_pdf_from_json(json_file, pdf_file)
        else:
            print(f"❌ File not found: {json_file}")

    for text_file in text_kip_files:
        if os.path.exists(text_file):
            pdf_file = text_file.replace(".txt", ".pdf")
            print(f"Converting {text_file} to {pdf_file}...")
            create_text_kip_pdf(text_file, pdf_file)
        else:
            print(f"❌ File not found: {text_file}")

    print("\n✅ KIP JSON and text to PDF conversion completed!")


if __name__ == "__main__":
    main()
