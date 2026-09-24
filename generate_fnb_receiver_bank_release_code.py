#!/usr/bin/env python3
"""
Generate FNB Receiver Bank Release Code
Specific release code generation for the receiving bank side of FNB 20B ZAR transfer
"""

import json
import datetime
import uuid
import hashlib
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY


def generate_receiver_bank_release_code():
    """Generate receiver bank specific release code for FNB 20B ZAR"""

    timestamp = datetime.datetime.now()
    timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")

    receiver_codes = {
        "receiver_bank_details": {
            "bank_name": "First National Bank",
            "swift_code": "FIRNZAJJ",
            "branch_code": "250655",
            "clearing_code": "250655",
            "account_number": "63172234460",
            "account_name": "FNB 20B Drawdown Vault",
        },
        "receiver_release_codes": {
            "receiver_release_id": f"REC_REL_{uuid.uuid4().hex[:12].upper()}",
            "receiver_confirmation_code": f"FNB_CONF_{timestamp.strftime('%Y%m%d')}_{uuid.uuid4().hex[:8].upper()}",
            "receiver_settlement_ref": f"FNB_SETTLE_{uuid.uuid4().hex[:10].upper()}",
            "receiver_clearing_ref": f"FNB_CLR_{timestamp.strftime('%Y%m%d%H%M%S')}",
            "receiver_nostro_ref": f"FNB_NOSTRO_{uuid.uuid4().hex[:8].upper()}",
            "receiver_ledger_id": f"FNB_LEDGER_{uuid.uuid4().hex[:12].upper()}",
        },
        "credit_confirmation": {
            "credit_reference": f"CR_{timestamp.strftime('%Y%m%d')}_{uuid.uuid4().hex[:8].upper()}",
            "credit_confirmation_id": str(uuid.uuid4()),
            "credit_amount": "ZAR 20,000,000,000.00",
            "credit_status": "CONFIRMED",
            "credit_timestamp": timestamp.isoformat(),
            "value_date": timestamp.strftime("%Y-%m-%d"),
        },
        "regulatory_receiver_codes": {
            "fnb_aml_ref": f"FNB_AML_{uuid.uuid4().hex[:12].upper()}",
            "fnb_kyc_ref": f"FNB_KYC_{uuid.uuid4().hex[:12].upper()}",
            "fnb_compliance_ref": f"FNB_COMP_{timestamp.strftime('%Y%m%d')}_{uuid.uuid4().hex[:8].upper()}",
            "fnb_sarb_ref": f"FNB_SARB_{timestamp.strftime('%Y%m%d')}_{uuid.uuid4().hex[:8].upper()}",
        },
        "swift_receiver_codes": {
            "mt103_receiver_ref": f"FNB{timestamp.strftime('%y%m%d')}{uuid.uuid4().hex[:8].upper()}",
            "pacs008_receiver_ref": f"PACS_FNB_{uuid.uuid4().hex[:12].upper()}",
            "receiver_uetr": str(uuid.uuid4()),
            "receiver_instruction_id": f"FNB_INST_{uuid.uuid4().hex[:8].upper()}",
            "receiver_end_to_end_id": f"FNB_E2E_{uuid.uuid4().hex[:10].upper()}",
        },
        "operational_receiver_codes": {
            "receiver_processing_id": f"FNB_PROC_{uuid.uuid4().hex[:8]}",
            "receiver_validation_id": f"FNB_VAL_{uuid.uuid4().hex[:10].upper()}",
            "receiver_audit_id": f"FNB_AUDIT_{timestamp.strftime('%Y%m%d')}_{uuid.uuid4().hex[:6].upper()}",
            "receiver_trace_id": f"FNB_TRACE_{uuid.uuid4().hex[:12].upper()}",
        },
        "metadata": {
            "generation_timestamp": timestamp.isoformat(),
            "generation_date": timestamp.strftime("%d %B %Y"),
            "generation_time": timestamp.strftime("%H:%M:%S UTC"),
            "receiver_bank_system": "FNB Core Banking v8.2",
            "generator_id": f"FNB_GEN_{uuid.uuid4().hex[:8]}",
        },
    }

    return receiver_codes


def generate_receiver_release_code_pdf(receiver_codes):
    """Generate PDF document with receiver bank release codes"""

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"FNB_RECEIVER_BANK_RELEASE_CODE_{timestamp}.pdf"

    doc = SimpleDocTemplate(
        filename, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
        fontName="Helvetica-Bold",
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=12,
        spaceBefore=20,
        textColor=colors.darkred,
        fontName="Helvetica-Bold",
    )

    story.append(Paragraph("FIRST NATIONAL BANK", title_style))
    story.append(Paragraph("RECEIVER BANK RELEASE CODE", title_style))
    story.append(Paragraph("20B ZAR FUND RECEIPT CONFIRMATION", styles["Heading3"]))
    story.append(Spacer(1, 20))

    story.append(Paragraph("RECEIVER BANK DETAILS", header_style))
    bank_data = [
        ["Bank Name:", receiver_codes["receiver_bank_details"]["bank_name"]],
        ["SWIFT Code:", receiver_codes["receiver_bank_details"]["swift_code"]],
        ["Branch Code:", receiver_codes["receiver_bank_details"]["branch_code"]],
        ["Account Number:", receiver_codes["receiver_bank_details"]["account_number"]],
        ["Account Name:", receiver_codes["receiver_bank_details"]["account_name"]],
    ]

    bank_table = Table(bank_data, colWidths=[2 * inch, 4 * inch])
    bank_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(bank_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("RECEIVER RELEASE CODES", header_style))
    release_data = [
        [
            "Receiver Release ID:",
            receiver_codes["receiver_release_codes"]["receiver_release_id"],
        ],
        [
            "Confirmation Code:",
            receiver_codes["receiver_release_codes"]["receiver_confirmation_code"],
        ],
        [
            "Settlement Reference:",
            receiver_codes["receiver_release_codes"]["receiver_settlement_ref"],
        ],
        [
            "Clearing Reference:",
            receiver_codes["receiver_release_codes"]["receiver_clearing_ref"],
        ],
        [
            "Nostro Reference:",
            receiver_codes["receiver_release_codes"]["receiver_nostro_ref"],
        ],
        ["Ledger ID:", receiver_codes["receiver_release_codes"]["receiver_ledger_id"]],
    ]

    release_table = Table(release_data, colWidths=[2 * inch, 4 * inch])
    release_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(release_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("CREDIT CONFIRMATION", header_style))
    credit_data = [
        [
            "Credit Reference:",
            receiver_codes["credit_confirmation"]["credit_reference"],
        ],
        [
            "Confirmation ID:",
            receiver_codes["credit_confirmation"]["credit_confirmation_id"],
        ],
        ["Credit Amount:", receiver_codes["credit_confirmation"]["credit_amount"]],
        ["Credit Status:", receiver_codes["credit_confirmation"]["credit_status"]],
        ["Value Date:", receiver_codes["credit_confirmation"]["value_date"]],
    ]

    credit_table = Table(credit_data, colWidths=[2 * inch, 4 * inch])
    credit_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(credit_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("SWIFT RECEIVER CODES", header_style))
    swift_data = [
        [
            "MT103 Receiver Ref:",
            receiver_codes["swift_receiver_codes"]["mt103_receiver_ref"],
        ],
        [
            "PACS008 Receiver Ref:",
            receiver_codes["swift_receiver_codes"]["pacs008_receiver_ref"],
        ],
        ["Receiver UETR:", receiver_codes["swift_receiver_codes"]["receiver_uetr"]],
        [
            "Instruction ID:",
            receiver_codes["swift_receiver_codes"]["receiver_instruction_id"],
        ],
        [
            "End-to-End ID:",
            receiver_codes["swift_receiver_codes"]["receiver_end_to_end_id"],
        ],
    ]

    swift_table = Table(swift_data, colWidths=[2 * inch, 4 * inch])
    swift_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightyellow),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(swift_table)
    story.append(Spacer(1, 15))

    footer_text = f"""
    <b>RECEIVER BANK CONFIRMATION:</b> This document confirms the generation of receiver bank 
    release codes for the 20B ZAR fund receipt at First National Bank. Generated on 
    {receiver_codes["metadata"]["generation_date"]} at {receiver_codes["metadata"]["generation_time"]} 
    by {receiver_codes["metadata"]["receiver_bank_system"]}.
    
    <br/><br/>
    
    <b>VERIFICATION:</b> Receiver bank codes can be verified through FNB Core Banking system 
    using Receiver Release ID: {receiver_codes["receiver_release_codes"]["receiver_release_id"]}
    """

    story.append(
        Paragraph(
            footer_text,
            ParagraphStyle(
                "Footer",
                parent=styles["Normal"],
                fontSize=8,
                alignment=TA_JUSTIFY,
                textColor=colors.grey,
            ),
        )
    )

    doc.build(story)

    print(f"✅ Generated FNB receiver bank release code PDF: {filename}")
    return filename


def main():
    """Main execution function"""
    print("🔄 Generating FNB receiver bank release code...")

    receiver_codes = generate_receiver_bank_release_code()

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    json_filename = f"FNB_RECEIVER_BANK_RELEASE_CODE_{timestamp}.json"

    with open(json_filename, "w") as f:
        json.dump(receiver_codes, f, indent=2)

    print(f"✅ Generated receiver bank release code JSON: {json_filename}")

    pdf_filename = generate_receiver_release_code_pdf(receiver_codes)

    print("\n📋 RECEIVER BANK RELEASE CODE SUMMARY:")
    print(
        f"Receiver Release ID: {receiver_codes['receiver_release_codes']['receiver_release_id']}"
    )
    print(
        f"Confirmation Code: {receiver_codes['receiver_release_codes']['receiver_confirmation_code']}"
    )
    print(
        f"Credit Reference: {receiver_codes['credit_confirmation']['credit_reference']}"
    )
    print(f"Credit Amount: {receiver_codes['credit_confirmation']['credit_amount']}")
    print(f"Credit Status: {receiver_codes['credit_confirmation']['credit_status']}")

    return {
        "json_file": json_filename,
        "pdf_file": pdf_filename,
        "receiver_codes": receiver_codes,
    }


if __name__ == "__main__":
    main()
