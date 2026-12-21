#!/usr/bin/env python3
"""
Enhanced KIP PDF Converter
Handles both legacy and new comprehensive KIP JSON structures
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
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def create_enhanced_kip_pdf_from_json(json_file_path, output_pdf_path):
    """Convert KIP JSON documentation to PDF format - handles both legacy and new structures"""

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
    story.append(Paragraph("KIP Comprehensive Transaction Report Pack", header_style))
    story.append(
        Paragraph(
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 20))

    is_comprehensive_kip = "kip_metadata" in kip_data

    if is_comprehensive_kip:
        logger.info(f"Processing comprehensive KIP structure for {json_file_path}")

        if "kip_metadata" in kip_data:
            metadata = kip_data["kip_metadata"]
            story.append(Paragraph("KIP METADATA", header_style))

            metadata_data = [
                ["Report Type", metadata.get("report_type", "N/A")],
                ["Report ID", metadata.get("report_id", "N/A")],
                [
                    "Category/Entity",
                    metadata.get("category", metadata.get("entity", "N/A")),
                ],
                ["Generated At", metadata.get("generated_at", "N/A")],
                ["Compliance Level", metadata.get("compliance_level", "N/A")],
            ]

            if "total_payments" in metadata:
                metadata_data.append(
                    ["Total Payments", str(metadata["total_payments"])]
                )
            if "amount" in metadata:
                metadata_data.append(["Amount", metadata["amount"]])

            metadata_table = Table(metadata_data, colWidths=[2 * inch, 4 * inch])
            metadata_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 10),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.lightblue),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ]
                )
            )
            story.append(metadata_table)
            story.append(Spacer(1, 20))

        if "section_1_transaction_core" in kip_data:
            story.append(Paragraph("SECTION 1: TRANSACTION CORE", header_style))
            tx_core = kip_data["section_1_transaction_core"]

            if "category_summary" in tx_core:
                story.append(Paragraph("Category Summary", subheader_style))
                cat_summary = tx_core["category_summary"]

                summary_data = [
                    ["Category Name", cat_summary.get("category_name", "N/A")],
                    ["Total Payments", str(cat_summary.get("total_payments", 0))],
                    ["Primary SWIFT", cat_summary.get("primary_swift", "N/A")],
                    ["Payment Types", ", ".join(cat_summary.get("payment_types", []))],
                ]

                if "total_value" in cat_summary and cat_summary["total_value"]:
                    total_val = cat_summary["total_value"]
                    value_parts = []
                    if total_val.get("total_usd"):
                        value_parts.append(total_val["total_usd"])
                    if total_val.get("total_zar"):
                        value_parts.append(total_val["total_zar"])
                    if total_val.get("total_eur"):
                        value_parts.append(total_val["total_eur"])
                    summary_data.append(["Total Value", ", ".join(value_parts)])

                summary_table = Table(summary_data, colWidths=[2 * inch, 4 * inch])
                summary_table.setStyle(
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
                story.append(summary_table)
                story.append(Spacer(1, 15))

            if "transaction_id" in tx_core:
                story.append(Paragraph("Transaction Details", subheader_style))

                tx_data = [
                    ["Transaction ID", tx_core.get("transaction_id", "N/A")],
                    [
                        "Amount",
                        f"{tx_core.get('amount', 0):,.2f} {tx_core.get('currency', 'USD')}",
                    ],
                    ["Beneficiary", tx_core.get("beneficiary_name", "N/A")],
                    ["Account", tx_core.get("beneficiary_account", "N/A")],
                    ["Bank", tx_core.get("beneficiary_bank", "N/A")],
                    ["SWIFT Code", tx_core.get("swift_code", "N/A")],
                    ["Status", tx_core.get("status", "N/A")],
                    ["Execution Date", tx_core.get("execution_date", "N/A")],
                ]

                if "uetr" in tx_core:
                    tx_data.append(["UETR", tx_core.get("uetr", "N/A")])
                if "pid" in tx_core:
                    tx_data.append(["PID", tx_core.get("pid", "N/A")])
                if "kore_id" in tx_core:
                    tx_data.append(["KoreID", tx_core.get("kore_id", "N/A")])

                tx_table = Table(tx_data, colWidths=[2 * inch, 4 * inch])
                tx_table.setStyle(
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
                story.append(tx_table)
                story.append(Spacer(1, 15))

            if "payments_detail" in tx_core and tx_core["payments_detail"]:
                story.append(Paragraph("Payments Detail", subheader_style))

                for i, payment in enumerate(
                    tx_core["payments_detail"][:5]
                ):  # Limit to first 5 for space
                    payment_data = [
                        ["Payment Name", payment.get("name", "N/A")],
                        ["Amount", payment.get("amount", "N/A")],
                        ["Beneficiary", payment.get("beneficiary", "N/A")],
                        ["Account", payment.get("account", "N/A")],
                        ["Transaction ID", payment.get("transaction_id", "N/A")],
                        ["Status", payment.get("status", "N/A")],
                    ]

                    payment_table = Table(
                        payment_data, colWidths=[1.5 * inch, 4.5 * inch]
                    )
                    payment_table.setStyle(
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
                    story.append(payment_table)
                    story.append(Spacer(1, 10))

                if len(tx_core["payments_detail"]) > 5:
                    story.append(
                        Paragraph(
                            f"... and {len(tx_core['payments_detail']) - 5} more payments",
                            styles["Italic"],
                        )
                    )
                    story.append(Spacer(1, 15))

            story.append(Spacer(1, 20))

        if "section_2_messaging_evidence" in kip_data:
            story.append(Paragraph("SECTION 2: MESSAGING EVIDENCE", header_style))
            msg_evidence = kip_data["section_2_messaging_evidence"]

            msg_data = []
            for key, value in msg_evidence.items():
                if isinstance(value, list):
                    for item in value:
                        if isinstance(item, dict):
                            for sub_key, sub_value in item.items():
                                display_key = f"{key.replace('_', ' ').title()} - {sub_key.replace('_', ' ').title()}"
                                msg_data.append([display_key, str(sub_value)])
                        else:
                            display_key = key.replace("_", " ").title()
                            msg_data.append([display_key, str(item)])
                else:
                    display_key = key.replace("_", " ").title()
                    msg_data.append([display_key, str(value)])

            msg_table = Table(msg_data, colWidths=[2.5 * inch, 3.5 * inch])
            msg_table.setStyle(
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
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            story.append(msg_table)
            story.append(Spacer(1, 20))

        if "section_3_vault_evidence" in kip_data:
            story.append(Paragraph("SECTION 3: VAULT EVIDENCE", header_style))
            vault_evidence = kip_data["section_3_vault_evidence"]

            vault_data = []
            for key, value in vault_evidence.items():
                if isinstance(value, dict):
                    for sub_key, sub_value in value.items():
                        display_key = f"{key.replace('_', ' ').title()} - {sub_key.replace('_', ' ').title()}"
                        vault_data.append([display_key, str(sub_value)])
                elif isinstance(value, list):
                    display_key = key.replace("_", " ").title()
                    if value and isinstance(value[0], dict):
                        list_items = []
                        for item in value:
                            if isinstance(item, dict):
                                item_str = ", ".join(
                                    [f"{k}: {v}" for k, v in item.items()]
                                )
                                list_items.append(item_str)
                            else:
                                list_items.append(str(item))
                        vault_data.append([display_key, "; ".join(list_items)])
                    else:
                        vault_data.append(
                            [display_key, ", ".join(str(item) for item in value)]
                        )
                else:
                    display_key = key.replace("_", " ").title()
                    vault_data.append([display_key, str(value)])

            vault_table = Table(vault_data, colWidths=[2.5 * inch, 3.5 * inch])
            vault_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.lightgreen),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            story.append(vault_table)
            story.append(Spacer(1, 20))

        if "section_4_compliance_approvals" in kip_data:
            story.append(Paragraph("SECTION 4: COMPLIANCE & APPROVALS", header_style))
            compliance = kip_data["section_4_compliance_approvals"]

            if (
                "category_aml_screening" in compliance
                or "aml_screening_result" in compliance
            ):
                aml = compliance.get(
                    "category_aml_screening", compliance.get("aml_screening_result", {})
                )
                story.append(Paragraph("AML Screening Results", subheader_style))

                aml_data = [
                    ["Status", aml.get("status", "N/A")],
                    ["Screening ID", aml.get("screening_id", "N/A")],
                    ["Risk Score", aml.get("risk_score", "N/A")],
                    ["Sanctions Check", aml.get("sanctions_check", "N/A")],
                ]

                if "pep_check" in aml:
                    aml_data.append(["PEP Check", aml.get("pep_check", "N/A")])

                aml_table = Table(aml_data, colWidths=[2 * inch, 4 * inch])
                aml_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.navy),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, 0), 10),
                            ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                            ("BACKGROUND", (0, 1), (-1, -1), colors.lightcyan),
                            ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ]
                    )
                )
                story.append(aml_table)
                story.append(Spacer(1, 15))

            if "regulatory_approvals" in compliance:
                story.append(Paragraph("Regulatory Approvals", subheader_style))
                for approval in compliance["regulatory_approvals"]:
                    approval_data = [
                        ["Authority", approval.get("authority", "N/A")],
                        ["Reference", approval.get("approval_reference", "N/A")],
                        ["Status", approval.get("status", "N/A")],
                    ]

                    approval_table = Table(
                        approval_data, colWidths=[2 * inch, 4 * inch]
                    )
                    approval_table.setStyle(
                        TableStyle(
                            [
                                ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
                                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                                ("FONTSIZE", (0, 0), (-1, 0), 9),
                                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                                ("BACKGROUND", (0, 1), (-1, -1), colors.lightpink),
                                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                            ]
                        )
                    )
                    story.append(approval_table)
                    story.append(Spacer(1, 10))

            if "compliance_certificates" in compliance:
                story.append(Paragraph("Compliance Certificates", subheader_style))
                for cert in compliance["compliance_certificates"]:
                    story.append(Paragraph(f"✓ {cert}", styles["Normal"]))
                story.append(Spacer(1, 10))

            if "authorized_signatories" in compliance:
                story.append(Paragraph("Authorized Signatories", subheader_style))
                for signatory in compliance["authorized_signatories"]:
                    story.append(Paragraph(f"✓ {signatory}", styles["Normal"]))
                story.append(Spacer(1, 20))

        if "section_5_ledger_notifications" in kip_data:
            story.append(Paragraph("SECTION 5: LEDGER & NOTIFICATIONS", header_style))
            ledger = kip_data["section_5_ledger_notifications"]

            if "general_ledger_entries" in ledger:
                story.append(Paragraph("General Ledger Entries", subheader_style))

                for entry in ledger["general_ledger_entries"]:
                    entry_data = [
                        ["Account", entry.get("account", "N/A")],
                        ["Debit", f"{entry.get('debit', 0):,.2f}"],
                        ["Credit", f"{entry.get('credit', 0):,.2f}"],
                        ["Description", entry.get("description", "N/A")],
                    ]

                    entry_table = Table(entry_data, colWidths=[1.5 * inch, 4.5 * inch])
                    entry_table.setStyle(
                        TableStyle(
                            [
                                ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                                ("FONTSIZE", (0, 0), (-1, 0), 9),
                                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                                ("BACKGROUND", (0, 1), (-1, -1), colors.lightblue),
                                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                            ]
                        )
                    )
                    story.append(entry_table)
                    story.append(Spacer(1, 10))

            if "release_codes" in ledger:
                story.append(Paragraph("Release Codes", subheader_style))
                for code in ledger["release_codes"]:
                    story.append(Paragraph(f"• {code}", styles["Normal"]))
                story.append(Spacer(1, 20))

        if "section_6_traces" in kip_data:
            story.append(Paragraph("SECTION 6: TRANSACTION TRACES", header_style))
            traces = kip_data["section_6_traces"]

            for trace_level in [
                "l3_ledger_trace",
                "l4_ledger_trace",
                "l5_ledger_trace",
            ]:
                if trace_level in traces:
                    trace_data = traces[trace_level]
                    story.append(
                        Paragraph(
                            f"{trace_level.replace('_', ' ').title()}", subheader_style
                        )
                    )

                    trace_table_data = []
                    for key, value in trace_data.items():
                        display_key = key.replace("_", " ").title()
                        if isinstance(value, list):
                            trace_table_data.append([display_key, " → ".join(value)])
                        else:
                            trace_table_data.append([display_key, str(value)])

                    trace_table = Table(
                        trace_table_data, colWidths=[2 * inch, 4 * inch]
                    )
                    trace_table.setStyle(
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
                    story.append(trace_table)
                    story.append(Spacer(1, 15))

            if (
                "category_hummingbird_traces" in traces
                or "hummingbird_traces" in traces
            ):
                hb_traces = traces.get(
                    "category_hummingbird_traces", traces.get("hummingbird_traces", {})
                )
                story.append(Paragraph("Hummingbird Traces", subheader_style))

                hb_data = []
                for level, trace_id in hb_traces.items():
                    display_level = level.replace("_", " ").title()
                    hb_data.append([display_level, trace_id])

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

            if "category_sniffsniff_traces" in traces or "sniffsniff_traces" in traces:
                ss_traces = traces.get(
                    "category_sniffsniff_traces", traces.get("sniffsniff_traces", {})
                )
                story.append(Paragraph("SniffSniff Traces", subheader_style))

                ss_data = []
                for level, trace_id in ss_traces.items():
                    display_level = level.replace("_", " ").title()
                    ss_data.append([display_level, trace_id])

                ss_table = Table(ss_data, colWidths=[2 * inch, 4 * inch])
                ss_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, 0), 9),
                            ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                            ("BACKGROUND", (0, 1), (-1, -1), colors.lightblue),
                            ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ]
                    )
                )
                story.append(ss_table)
                story.append(Spacer(1, 20))

        if "section_7_confirmations" in kip_data:
            story.append(Paragraph("SECTION 7: CONFIRMATIONS", header_style))
            confirmations = kip_data["section_7_confirmations"]

            for conf_type, conf_data in confirmations.items():
                if isinstance(conf_data, dict):
                    story.append(
                        Paragraph(conf_type.replace("_", " ").title(), subheader_style)
                    )

                    conf_table_data = []
                    for key, value in conf_data.items():
                        display_key = key.replace("_", " ").title()
                        conf_table_data.append([display_key, str(value)])

                    conf_table = Table(conf_table_data, colWidths=[2 * inch, 4 * inch])
                    conf_table.setStyle(
                        TableStyle(
                            [
                                ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                                ("FONTSIZE", (0, 0), (-1, 0), 9),
                                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                                ("BACKGROUND", (0, 1), (-1, -1), colors.lightgreen),
                                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                            ]
                        )
                    )
                    story.append(conf_table)
                    story.append(Spacer(1, 15))

        if "section_8_assurance_anchors" in kip_data:
            story.append(Paragraph("SECTION 8: ASSURANCE & ANCHORS", header_style))
            anchors = kip_data["section_8_assurance_anchors"]

            if "lick_notarization" in anchors:
                lick = anchors["lick_notarization"]
                story.append(Paragraph("LICK Notarization", subheader_style))

                lick_data = []
                for key, value in lick.items():
                    display_key = key.replace("_", " ").title()
                    lick_data.append([display_key, str(value)])

                lick_table = Table(lick_data, colWidths=[2 * inch, 4 * inch])
                lick_table.setStyle(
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
                story.append(lick_table)
                story.append(Spacer(1, 15))

            if "blockchain_anchor" in anchors:
                blockchain = anchors["blockchain_anchor"]
                story.append(Paragraph("Blockchain Anchoring", subheader_style))

                blockchain_data = []
                for key, value in blockchain.items():
                    display_key = key.replace("_", " ").title()
                    blockchain_data.append([display_key, str(value)])

                blockchain_table = Table(
                    blockchain_data, colWidths=[2 * inch, 4 * inch]
                )
                blockchain_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, 0), 10),
                            ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                            ("BACKGROUND", (0, 1), (-1, -1), colors.lightblue),
                            ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ]
                    )
                )
                story.append(blockchain_table)
                story.append(Spacer(1, 15))

            if "qr_verification" in anchors:
                qr = anchors["qr_verification"]
                story.append(Paragraph("QR Verification", subheader_style))

                qr_data = []
                for key, value in qr.items():
                    display_key = key.replace("_", " ").title()
                    qr_data.append([display_key, str(value)])

                qr_table = Table(qr_data, colWidths=[2 * inch, 4 * inch])
                qr_table.setStyle(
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
                story.append(qr_table)
                story.append(Spacer(1, 20))

        if "section_9_protection_features" in kip_data:
            story.append(Paragraph("SECTION 9: PROTECTION FEATURES", header_style))
            protection = kip_data["section_9_protection_features"]

            if "anti_tampering" in protection:
                anti_tamper = protection["anti_tampering"]
                story.append(Paragraph("Anti-Tampering Protection", subheader_style))

                tamper_data = []
                for key, value in anti_tamper.items():
                    display_key = key.replace("_", " ").title()
                    tamper_data.append([display_key, str(value)])

                tamper_table = Table(tamper_data, colWidths=[2 * inch, 4 * inch])
                tamper_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, 0), 10),
                            ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                            ("BACKGROUND", (0, 1), (-1, -1), colors.lightpink),
                            ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ]
                    )
                )
                story.append(tamper_table)
                story.append(Spacer(1, 15))

            if "anti_diversion" in protection:
                anti_divert = protection["anti_diversion"]
                story.append(Paragraph("Anti-Diversion Protection", subheader_style))

                divert_data = []
                for key, value in anti_divert.items():
                    display_key = key.replace("_", " ").title()
                    divert_data.append([display_key, str(value)])

                divert_table = Table(divert_data, colWidths=[2 * inch, 4 * inch])
                divert_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, 0), 10),
                            ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                            ("BACKGROUND", (0, 1), (-1, -1), colors.lightpink),
                            ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ]
                    )
                )
                story.append(divert_table)
                story.append(Spacer(1, 15))

            if "digital_signatures" in protection:
                story.append(Paragraph("Digital Signatures", subheader_style))

                for signature in protection["digital_signatures"]:
                    sig_data = [
                        ["Signatory", signature.get("signatory", "N/A")],
                        ["Signature", signature.get("signature", "N/A")],
                        ["Timestamp", signature.get("timestamp", "N/A")],
                    ]

                    sig_table = Table(sig_data, colWidths=[1.5 * inch, 4.5 * inch])
                    sig_table.setStyle(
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
                    story.append(sig_table)
                    story.append(Spacer(1, 10))

                story.append(Spacer(1, 20))

    else:
        logger.info(f"Processing legacy KIP structure for {json_file_path}")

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

        if "swiftMT103" in kip_data:
            story.append(Paragraph("SWIFT MT103 MESSAGE", header_style))
            mt103 = kip_data["swiftMT103"]
            story.append(Paragraph(str(mt103), styles["Normal"]))
            story.append(Spacer(1, 20))

        if "complianceCertification" in kip_data:
            story.append(Paragraph("COMPLIANCE CERTIFICATION", header_style))
            compliance = kip_data["complianceCertification"]
            story.append(Paragraph(str(compliance), styles["Normal"]))
            story.append(Spacer(1, 20))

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
    logger.info(f"✅ Enhanced KIP PDF generated: {output_pdf_path}")


def main():
    """Convert all KIP JSON files to PDF using enhanced converter"""

    import glob

    comprehensive_kip_files = glob.glob("*_Comprehensive_KIP_Pack_*.json")
    additional_kip_files = glob.glob("*_KIP_Pack_*.json")

    all_kip_files = comprehensive_kip_files + additional_kip_files

    logger.info(f"Found {len(all_kip_files)} KIP files to convert")

    converted_count = 0
    for json_file in all_kip_files:
        if os.path.exists(json_file):
            pdf_file = json_file.replace(".json", ".pdf")

            logger.info(f"Converting {json_file} to {pdf_file}...")
            try:
                create_enhanced_kip_pdf_from_json(json_file, pdf_file)
                converted_count += 1
            except Exception as e:
                logger.error(f"❌ Failed to convert {json_file}: {str(e)}")
        else:
            logger.warning(f"❌ File not found: {json_file}")

    logger.info(f"\n✅ Enhanced KIP JSON to PDF conversion completed!")
    logger.info(
        f"📄 Successfully converted {converted_count}/{len(all_kip_files)} files"
    )


if __name__ == "__main__":
    main()
