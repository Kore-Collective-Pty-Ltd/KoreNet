#!/usr/bin/env python3
"""
Generate PDF documents for HSBC HK receiver bank release codes
Following the FNB format structure for each transaction
"""

import os
import json
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


def generate_hsbc_hk_receiver_pdf(transaction_data, transaction_name):
    """Generate PDF for a specific HSBC HK transaction"""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"HSBC_HK_{transaction_name}_RECEIVER_BANK_RELEASE_CODE_{timestamp}.pdf"

    doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.5 * inch)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=20,
        alignment=TA_CENTER,
        textColor=colors.darkred,
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=12,
        textColor=colors.darkred,
    )

    content = []

    content.append(Paragraph("HSBC HONG KONG", title_style))
    content.append(
        Paragraph(
            f"Receiver Bank Release Code - {transaction_name} USD Transaction",
            styles["Normal"],
        )
    )
    content.append(Spacer(1, 20))

    content.append(Paragraph("RECEIVER BANK DETAILS", header_style))
    bank_data = [
        ["Bank Name:", transaction_data["receiver_bank_details"]["bank_name"]],
        ["SWIFT Code:", transaction_data["receiver_bank_details"]["swift_code"]],
        ["Branch Code:", transaction_data["receiver_bank_details"]["branch_code"]],
        ["Clearing Code:", transaction_data["receiver_bank_details"]["clearing_code"]],
        [
            "Account Number:",
            transaction_data["receiver_bank_details"]["account_number"],
        ],
        ["Account Name:", transaction_data["receiver_bank_details"]["account_name"]],
    ]

    bank_table = Table(bank_data, colWidths=[2 * inch, 4 * inch])
    bank_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    content.append(bank_table)
    content.append(Spacer(1, 15))

    content.append(Paragraph("RECEIVER RELEASE CODES", header_style))
    release_data = [
        [
            "Release ID:",
            transaction_data["receiver_release_codes"]["receiver_release_id"],
        ],
        [
            "Confirmation Code:",
            transaction_data["receiver_release_codes"]["receiver_confirmation_code"],
        ],
        [
            "Settlement Ref:",
            transaction_data["receiver_release_codes"]["receiver_settlement_ref"],
        ],
        [
            "Clearing Ref:",
            transaction_data["receiver_release_codes"]["receiver_clearing_ref"],
        ],
        [
            "Nostro Ref:",
            transaction_data["receiver_release_codes"]["receiver_nostro_ref"],
        ],
        [
            "Ledger ID:",
            transaction_data["receiver_release_codes"]["receiver_ledger_id"],
        ],
    ]

    release_table = Table(release_data, colWidths=[2 * inch, 4 * inch])
    release_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    content.append(release_table)
    content.append(Spacer(1, 15))

    content.append(Paragraph("CREDIT CONFIRMATION", header_style))
    credit_data = [
        [
            "Credit Reference:",
            transaction_data["credit_confirmation"]["credit_reference"],
        ],
        [
            "Confirmation ID:",
            transaction_data["credit_confirmation"]["credit_confirmation_id"],
        ],
        ["Credit Amount:", transaction_data["credit_confirmation"]["credit_amount"]],
        ["Credit Status:", transaction_data["credit_confirmation"]["credit_status"]],
        [
            "Credit Timestamp:",
            transaction_data["credit_confirmation"]["credit_timestamp"],
        ],
        ["Value Date:", transaction_data["credit_confirmation"]["value_date"]],
    ]

    credit_table = Table(credit_data, colWidths=[2 * inch, 4 * inch])
    credit_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    content.append(credit_table)
    content.append(Spacer(1, 15))

    content.append(Paragraph("REGULATORY RECEIVER CODES", header_style))
    regulatory_data = [
        [
            "AML Reference:",
            transaction_data["regulatory_receiver_codes"]["hsbc_aml_ref"],
        ],
        [
            "KYC Reference:",
            transaction_data["regulatory_receiver_codes"]["hsbc_kyc_ref"],
        ],
        [
            "Compliance Ref:",
            transaction_data["regulatory_receiver_codes"]["hsbc_compliance_ref"],
        ],
        [
            "HKMA Reference:",
            transaction_data["regulatory_receiver_codes"]["hsbc_hkma_ref"],
        ],
    ]

    regulatory_table = Table(regulatory_data, colWidths=[2 * inch, 4 * inch])
    regulatory_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightyellow),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    content.append(regulatory_table)
    content.append(Spacer(1, 15))

    content.append(Paragraph("SWIFT RECEIVER CODES", header_style))
    swift_data = [
        [
            "MT103 Receiver Ref:",
            transaction_data["swift_receiver_codes"]["mt103_receiver_ref"],
        ],
        [
            "PACS008 Receiver Ref:",
            transaction_data["swift_receiver_codes"]["pacs008_receiver_ref"],
        ],
        ["Receiver UETR:", transaction_data["swift_receiver_codes"]["receiver_uetr"]],
        [
            "Instruction ID:",
            transaction_data["swift_receiver_codes"]["receiver_instruction_id"],
        ],
        [
            "End-to-End ID:",
            transaction_data["swift_receiver_codes"]["receiver_end_to_end_id"],
        ],
    ]

    swift_table = Table(swift_data, colWidths=[2 * inch, 4 * inch])
    swift_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightcyan),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    content.append(swift_table)
    content.append(Spacer(1, 15))

    content.append(Paragraph("OPERATIONAL RECEIVER CODES", header_style))
    operational_data = [
        [
            "Processing ID:",
            transaction_data["operational_receiver_codes"]["receiver_processing_id"],
        ],
        [
            "Validation ID:",
            transaction_data["operational_receiver_codes"]["receiver_validation_id"],
        ],
        [
            "Audit ID:",
            transaction_data["operational_receiver_codes"]["receiver_audit_id"],
        ],
        [
            "Trace ID:",
            transaction_data["operational_receiver_codes"]["receiver_trace_id"],
        ],
    ]

    operational_table = Table(operational_data, colWidths=[2 * inch, 4 * inch])
    operational_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightpink),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    content.append(operational_table)
    content.append(Spacer(1, 15))

    content.append(Paragraph("GENERATION METADATA", header_style))
    metadata_data = [
        ["Generation Timestamp:", transaction_data["metadata"]["generation_timestamp"]],
        ["Generation Date:", transaction_data["metadata"]["generation_date"]],
        ["Generation Time:", transaction_data["metadata"]["generation_time"]],
        ["Bank System:", transaction_data["metadata"]["receiver_bank_system"]],
        ["Generator ID:", transaction_data["metadata"]["generator_id"]],
    ]

    metadata_table = Table(metadata_data, colWidths=[2 * inch, 4 * inch])
    metadata_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )

    content.append(metadata_table)
    content.append(Spacer(1, 20))

    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=8,
        alignment=TA_CENTER,
        textColor=colors.grey,
    )

    content.append(
        Paragraph(
            f"Generated by KoreNet Financial Services | HSBC Hong Kong Receiver Bank Release Code | "
            f"Document ID: {transaction_data['metadata']['generator_id']} | "
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            footer_style,
        )
    )

    doc.build(content)

    print(
        f"✅ HSBC HK {transaction_name} USD receiver bank release PDF generated: {filename}"
    )
    return filename


def generate_all_hsbc_hk_receiver_pdfs():
    """Generate PDFs for all 3 HSBC HK transactions"""

    transactions = {
        "99M": "HSBC_HK_99M_USD_RECEIVER_BANK_RELEASE_CODE_20250912_043800.json",
        "3B": "HSBC_HK_3B_USD_RECEIVER_BANK_RELEASE_CODE_20250912_043800.json",
        "16B": "HSBC_HK_16B_USD_RECEIVER_BANK_RELEASE_CODE_20250912_043800.json",
    }

    generated_files = []

    for transaction_name, json_file in transactions.items():
        if os.path.exists(json_file):
            with open(json_file, "r") as f:
                transaction_data = json.load(f)

            pdf_file = generate_hsbc_hk_receiver_pdf(transaction_data, transaction_name)
            generated_files.append(pdf_file)
        else:
            print(f"❌ JSON file not found: {json_file}")

    print(f"\n🎯 Generated {len(generated_files)} HSBC HK receiver bank release PDFs")
    return generated_files


if __name__ == "__main__":
    generate_all_hsbc_hk_receiver_pdfs()
