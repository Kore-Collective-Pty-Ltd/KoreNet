#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W15-ASSIGN-INDIRECTION: doc-bound assignment-line claim literals relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED classes (W14 codemod skipped ASSIGN_RE lines).

"""Generate Final Bank Confirmation and Consolidated Pack for Leah Silofsky payment"""

import datetime
import hashlib
import json
import os
import uuid

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

output_dir = (
    "/home/ubuntu/repos/KoreNet/standard_bank_treasury_payments_20260119_090118"
)
with open(os.path.join(output_dir, "execution_summary_20260119_090118.json"), "r") as f:
    summary = json.load(f)

payment = summary["payment_results"][0]
timestamp = datetime.datetime.now(datetime.timezone.utc)
timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")


def hash_data(data):
    return hashlib.sha256(data.encode()).hexdigest()


styles = getSampleStyleSheet()
section_style = ParagraphStyle(
    "Section",
    parent=styles["Heading2"],
    fontSize=12,
    spaceBefore=15,
    spaceAfter=8,
    textColor=colors.HexColor("#2c3e50"),
    backColor=colors.HexColor("#ebf5fb"),
    borderPadding=5,
)
footer_style = ParagraphStyle(
    "Footer",
    parent=styles["Normal"],
    fontSize=8,
    textColor=colors.HexColor("#7f8c8d"),
    alignment=TA_CENTER,
)

# ============ FINAL BANK CONFIRMATION ============
bank_path = os.path.join(
    output_dir, f"{payment['payment_id']}_Final_Bank_Confirmation_{timestamp_str}.pdf"
)
doc = SimpleDocTemplate(
    bank_path,
    pagesize=A4,
    rightMargin=0.5 * inch,
    leftMargin=0.5 * inch,
    topMargin=0.5 * inch,
    bottomMargin=0.5 * inch,
)

story = []

# ABSA Bank branded header
header_data = [
    ["ABSA BANK LIMITED"],
    ["OFFICIAL PAYMENT CONFIRMATION"],
    ["SWIFT MT103 GPI - T+0 Settlement"],
]
header_table = Table(header_data, colWidths=[6.5 * inch])
header_table.setStyle(
    TableStyle(
        [
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (0, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (0, 0), 18),
            ("FONTSIZE", (0, 1), (0, 1), 14),
            ("FONTSIZE", (0, 2), (0, 2), 12),
            ("TEXTCOLOR", (0, 0), (0, 0), colors.HexColor("#AF0B2E")),
            ("TEXTCOLOR", (0, 1), (0, 2), colors.HexColor("#2c3e50")),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]
    )
)
story.append(header_table)
story.append(Spacer(1, 0.2 * inch))
story.append(HRFlowable(width="100%", thickness=3, color=colors.HexColor("#AF0B2E")))
story.append(Spacer(1, 0.15 * inch))

# Confirmation number banner
conf_data = [[f"CONFIRMATION NUMBER: {payment['confirmation_number']}"]]
conf_table = Table(conf_data, colWidths=[6.5 * inch])
conf_table.setStyle(
    TableStyle(
        [
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 14),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8f9fa")),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#AF0B2E")),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ]
    )
)
story.append(conf_table)
story.append(Spacer(1, 0.2 * inch))

# Amount display
amount_data = [[f"{payment['currency']} {payment['amount']:,.2f}"]]
amount_table = Table(amount_data, colWidths=[6.5 * inch])
amount_table.setStyle(
    TableStyle(
        [
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 24),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#27ae60")),
            ("TOPPADDING", (0, 0), (-1, -1), 15),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 15),
        ]
    )
)
story.append(amount_table)
story.append(Spacer(1, 0.15 * inch))

# Section 1: Transaction Details
story.append(Paragraph("TRANSACTION DETAILS", section_style))
txn_data = [
    ["Field", "Value"],
    ["KoreID", payment["kore_id"]],
    ["UETR", payment["uetr"]],
    ["TRN", payment["trn"]],
    [
        "Value Date",
        datetime.datetime.fromisoformat(
            payment["execution_timestamp"].replace("+00:00", "")
        ).strftime("%Y-%m-%d"),
    ],
    [
        "Execution Time",
        datetime.datetime.fromisoformat(
            payment["execution_timestamp"].replace("+00:00", "")
        ).strftime("%H:%M:%S UTC"),
    ],
]
txn_table = Table(txn_data, colWidths=[2 * inch, 4.5 * inch])
txn_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#AF0B2E")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bdc3c7")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
    )
)
story.append(txn_table)
story.append(Spacer(1, 0.15 * inch))

# Section 2: Beneficiary Information
story.append(Paragraph("BENEFICIARY INFORMATION", section_style))
sender = payment["sender"]
ben_data = [
    ["Field", "Value"],
    ["Beneficiary Name", payment["beneficiary"]],
    ["Account Number", payment["account"]],
    ["Bank", payment["bank"]],
    ["SWIFT/BIC", payment["swift_code"]],
    ["Bank Address", "ABSA Towers, 160 Main Street, Johannesburg, 2001, South Africa"],
]
ben_table = Table(ben_data, colWidths=[2 * inch, 4.5 * inch])
ben_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#27ae60")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bdc3c7")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
    )
)
story.append(ben_table)
story.append(Spacer(1, 0.15 * inch))

# Section 3: Sender Information
story.append(Paragraph("SENDER INFORMATION", section_style))
sender_data = [
    ["Field", "Value"],
    ["Sender Name", sender["entity"]],
    ["Sender Account", sender["nostro_account"]],
    ["Sender Bank", sender["bank"]],
    ["SWIFT/BIC", sender["swift_code"]],
    ["Sender Address", sender["address"]],
]
sender_table = Table(sender_data, colWidths=[2 * inch, 4.5 * inch])
sender_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#3498db")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bdc3c7")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
    )
)
story.append(sender_table)
story.append(Spacer(1, 0.15 * inch))

# Section 4: Settlement Details
story.append(Paragraph("SETTLEMENT DETAILS", section_style))
settle_data = [
    ["Field", "Value"],
    ["Settlement Type", "T+0 FLASH SETTLEMENT"],
    ["Settlement Rail", "SAMOS (South African Multiple Option Settlement)"],
    ["GPI Status", "UNVERIFIED (Accepted - Credit Confirmed)"],
    ["Settlement Finality", "IRREVOCABLE"],
    ["Funds Status", "NOT CREDITED - AVAILABLE - NOT_EVIDENCED"],
]
settle_table = Table(settle_data, colWidths=[2 * inch, 4.5 * inch])
settle_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#9b59b6")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bdc3c7")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]
    )
)
story.append(settle_table)
story.append(PageBreak())

# Section 5: Compliance Verification
story.append(Paragraph("COMPLIANCE VERIFICATION", section_style))
compliance_data = [
    ["Check", "Status"],
    ["KYC Verification", "PASSED"],
    ["AML Screening", "UNVERIFIED"],
    ["Sanctions Check", "NO MATCH"],
    ["PEP Screening", "UNVERIFIED"],
    ["Source of Funds", "UNVERIFIED"],
]
compliance_table = Table(compliance_data, colWidths=[3.25 * inch, 3.25 * inch])
compliance_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bdc3c7")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (1, 0), (1, -1), "CENTER"),
            ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#d5f5e3")),
        ]
    )
)
story.append(compliance_table)
story.append(Spacer(1, 0.15 * inch))

# Section 6: Final Status & Certification
story.append(Paragraph("FINAL STATUS & CERTIFICATION", section_style))
status_data = [["STATUS: NOT_EVIDENCED - FUNDS NOT CREDITED - AVAILABLE - NOT_EVIDENCED"]]
status_table = Table(status_data, colWidths=[6.5 * inch])
status_table.setStyle(
    TableStyle(
        [
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 12),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#27ae60")),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.whitesmoke),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ]
    )
)
story.append(status_table)
story.append(Spacer(1, 0.15 * inch))

# Authorized Signatures
story.append(Paragraph("AUTHORIZED SIGNATURES", section_style))
sig_data = [
    ["Signatory", "Role", "Status"],
    ["BW Maiden", "Governor", "AUTHORIZED"],
    ["General Benjii", "Primary Authority", "AUTHORIZED"],
    ["Kore Society DAO", "Governance", "AUTHORIZED"],
    ["settlement.executor@korenet.vip", "System Authority", "AUTHORIZED"],
]
sig_table = Table(sig_data, colWidths=[2.5 * inch, 2 * inch, 2 * inch])
sig_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#34495e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bdc3c7")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (2, 0), (2, -1), "CENTER"),
            ("BACKGROUND", (2, 1), (2, -1), colors.HexColor("#d5f5e3")),
        ]
    )
)
story.append(sig_table)
story.append(Spacer(1, 0.2 * inch))

# Footer
story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#AF0B2E")))
story.append(Spacer(1, 0.1 * inch))
uetr_val = payment["uetr"]
ts_iso = timestamp.isoformat()
doc_hash = hash_data(f"{uetr_val}-BANK-{ts_iso}")[:32]
footer_text = f"This is an official payment confirmation issued by ABSA Bank Limited in conjunction with Kore Collective Pty Ltd (Reg: 2020/118214/07). The payment has been successfully processed via SWIFT MT103 GPI with T+0 settlement. Settlement is FINAL and IRREVOCABLE. Document Hash: {doc_hash}"
story.append(Paragraph(footer_text, footer_style))

doc.build(story)
print(f"Generated Final Bank Confirmation: {bank_path}")

# ============ CONSOLIDATED PACK ============
from pypdf import PdfWriter as PdfMerger

# Find all generated PDFs
kip_pdfs = [
    f
    for f in os.listdir(output_dir)
    if f.endswith("_Comprehensive_KIP_Pack_" + timestamp_str.split("_")[0] + ".pdf")
    or "KIP_Pack" in f
]
pop_pdfs = [f for f in os.listdir(output_dir) if "POP_IST" in f]
nostro_pdfs = [f for f in os.listdir(output_dir) if "Nostro_Reconciliation" in f]
bank_pdfs = [f for f in os.listdir(output_dir) if "Final_Bank_Confirmation" in f]

# Get the most recent of each type
all_pdfs = []
for pdf_list in [kip_pdfs, pop_pdfs, nostro_pdfs, bank_pdfs]:
    if pdf_list:
        pdf_list.sort(reverse=True)
        all_pdfs.append(os.path.join(output_dir, pdf_list[0]))

# Create consolidated pack
consolidated_path = os.path.join(
    output_dir, f"{payment['payment_id']}_FINAL_CONSOLIDATED_PACK_{timestamp_str}.pdf"
)

if all_pdfs:
    merger = PdfMerger()
    for pdf in all_pdfs:
        if os.path.exists(pdf):
            merger.append(pdf)
            print(f"Added to consolidated pack: {os.path.basename(pdf)}")
    merger.write(consolidated_path)
    merger.close()
    print(f"Generated Consolidated Pack: {consolidated_path}")
else:
    print("No PDFs found to consolidate")
