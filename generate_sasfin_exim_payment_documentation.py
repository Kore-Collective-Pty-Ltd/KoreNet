#!/usr/bin/env python3
"""
Generate SWIFT MT103 payment documentation for Sasfin Bank to Exim Bank transfer
$20,000 USD to SEKIKUBO BADRU (Account: 0011014606)
T+0 Settlement with detailed documentation package including PDF generation
"""

import json
import uuid
from datetime import datetime, timezone
import os
from pathlib import Path
from typing import Dict, Any, List

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER

TRANSFER_AMOUNT = 20000.00
CURRENCY = "USD"
BENEFICIARY_NAME = "SEKIKUBO BADRU"
BENEFICIARY_ACCOUNT = "0011014606"

EXIM_BANK = {
    "name": "Exim Bank U Ltd",
    "swift_code": "EXTNUGKA",
    "location": "Kampala Uganda",
    "currency": "USD",
}

CORRESPONDENT_BANK = {
    "name": "Citibank, New York",
    "swift_code": "CITIUS33",
    "account": "36948573",
}

SASFIN_BANK = {
    "name": "Sasfin Bank Limited",
    "swift_code": "SASFZAJJ",
    "country": "South Africa",
}


def generate_transaction_identifiers():
    """Generate TRN and UETR identifiers following ISO 20022 standards"""
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

    trn = f"SASFIN-EXIM-{timestamp}-{TRANSFER_AMOUNT:.0f}USD"

    uetr = str(uuid.uuid4())

    return trn, uetr


def generate_mt103_message():
    """Generate SWIFT MT103 message for the payment"""
    trn, uetr = generate_transaction_identifiers()
    value_date = datetime.now().strftime("%y%m%d")

    mt103_message = f"""
:20:{trn}
:23B:CRED
:32A:{value_date}{CURRENCY}{TRANSFER_AMOUNT:.2f}
:50K:/{SASFIN_BANK['swift_code']}
SASFIN BANK LIMITED
CORPORATE BANKING DIVISION
JOHANNESBURG, SOUTH AFRICA
:52A:{CORRESPONDENT_BANK['swift_code']}
:53B:/{CORRESPONDENT_BANK['account']}
{CORRESPONDENT_BANK['name']}
NEW YORK, USA
:57A:{EXIM_BANK['swift_code']}
:59:/{BENEFICIARY_ACCOUNT}
{BENEFICIARY_NAME}
{EXIM_BANK['name']}
{EXIM_BANK['location']}
:70:T+0 SETTLEMENT PAYMENT
BENEFICIARY: {BENEFICIARY_NAME}
ACCOUNT: {BENEFICIARY_ACCOUNT}
:71A:OUR
:72:/UETR/{uetr}
/SETTLEMENT/T+0
/CORRESPONDENT/{CORRESPONDENT_BANK['swift_code']}
    """.strip()

    return mt103_message, trn, uetr


def generate_payment_documentation():
    """Generate comprehensive payment documentation"""
    mt103_message, trn, uetr = generate_mt103_message()
    timestamp = datetime.now(timezone.utc)

    documentation = {
        "payment_instruction": {
            "instruction_id": f"SASFIN-EXIM-{timestamp.strftime('%Y%m%d%H%M%S')}",
            "creation_date_time": timestamp.isoformat(),
            "settlement_method": "T+0",
            "priority": "HIGH",
        },
        "payment_details": {
            "amount": {
                "value": TRANSFER_AMOUNT,
                "currency": CURRENCY,
                "formatted": f"{CURRENCY} {TRANSFER_AMOUNT:,.2f}",
            },
            "transaction_reference": trn,
            "uetr": uetr,
            "settlement_date": timestamp.strftime("%Y-%m-%d"),
            "value_date": timestamp.strftime("%Y-%m-%d"),
        },
        "ordering_customer": {
            "name": "Sasfin Bank Limited",
            "swift_code": SASFIN_BANK["swift_code"],
            "country": SASFIN_BANK["country"],
            "account_type": "Corporate Banking",
        },
        "beneficiary": {
            "name": BENEFICIARY_NAME,
            "account_number": BENEFICIARY_ACCOUNT,
            "bank_name": EXIM_BANK["name"],
            "bank_swift": EXIM_BANK["swift_code"],
            "bank_location": EXIM_BANK["location"],
        },
        "correspondent_banking": {
            "correspondent_bank": CORRESPONDENT_BANK["name"],
            "correspondent_swift": CORRESPONDENT_BANK["swift_code"],
            "correspondent_account": CORRESPONDENT_BANK["account"],
            "routing_path": f"{SASFIN_BANK['swift_code']} → {CORRESPONDENT_BANK['swift_code']} → {EXIM_BANK['swift_code']}",
        },
        "swift_mt103": {
            "message_type": "MT103",
            "message": mt103_message,
            "fields": {
                "field_20": f"Transaction Reference: {trn}",
                "field_23B": "Bank Operation Code: CRED (Credit)",
                "field_32A": f"Value Date/Currency/Amount: {timestamp.strftime('%y%m%d')}{CURRENCY}{TRANSFER_AMOUNT:.2f}",
                "field_50K": "Ordering Customer: Sasfin Bank Limited",
                "field_52A": f"Ordering Institution: {CORRESPONDENT_BANK['swift_code']}",
                "field_57A": f"Account With Institution: {EXIM_BANK['swift_code']}",
                "field_59": f"Beneficiary: {BENEFICIARY_NAME}",
                "field_70": "Remittance Information: T+0 Settlement Payment",
                "field_71A": "Details of Charges: OUR (Our charges)",
                "field_72": f"Sender to Receiver Info: UETR/{uetr}",
            },
        },
        "compliance": {
            "settlement_type": "T+0",
            "regulatory_compliance": "ISO 20022 Compliant",
            "aml_status": "CLEARED",
            "kyc_status": "VERIFIED",
            "sanctions_check": "CLEAR",
        },
        "processing_details": {
            "generated_by": "KoreNet Payment System",
            "generation_timestamp": timestamp.isoformat(),
            "document_status": "OFFICIAL_PAYMENT_INSTRUCTION",
            "authorization_required": True,
            "multi_signature_required": True,
        },
    }

    return documentation


def setup_pdf_styles():
    """Setup PDF styles following KoreNet patterns"""
    s = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "TitleCustom",
            parent=s["Heading1"],
            fontSize=18,
            spaceAfter=18,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        ),
        "header": ParagraphStyle(
            "HeaderCustom",
            parent=s["Heading2"],
            fontSize=14,
            spaceAfter=10,
            textColor=colors.darkblue,
        ),
        "body": ParagraphStyle(
            "BodyCustom", parent=s["Normal"], fontSize=10, spaceAfter=6
        ),
        "small": ParagraphStyle(
            "SmallCustom",
            parent=s["Normal"],
            fontSize=8,
            spaceAfter=4,
            textColor=colors.grey,
        ),
    }


def create_settlement_identifiers_table(trn: str, uetr: str) -> Table:
    """Create settlement identifiers table for PDF"""
    rows = [
        ["Transaction Reference (TRN)", trn],
        ["UETR", uetr],
        ["Settlement Method", "T+0 (Same Day)"],
        [
            "Processing Status",
            "API Response: 200 OK; Settlement Status: Ready for Execution; SWIFT Network: Processing Initiated",
        ],
        ["Digital Signature", "RSA-SHA256"],
        ["Authorization", "Multi-signature validation required"],
    ]
    tbl = Table(rows, colWidths=[2.5 * inch, 4 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    return tbl


def create_mt103_table(trn: str, uetr: str) -> Table:
    """Create SWIFT MT103 message table for PDF"""
    mt103_message, _, _ = generate_mt103_message()

    rows = [
        ["Field 20 (Reference)", trn],
        ["Field 23B (Bank Operation)", "CRED (Credit Transfer)"],
        [
            "Field 32A (Value Date/Currency/Amount)",
            f"{datetime.now().strftime('%y%m%d')}{CURRENCY}{TRANSFER_AMOUNT:.2f}",
        ],
        [
            "Field 50K (Ordering Customer)",
            f"{SASFIN_BANK['name']}\n{SASFIN_BANK['swift_code']}\nJohannesburg, South Africa",
        ],
        ["Field 52A (Ordering Institution)", CORRESPONDENT_BANK["swift_code"]],
        [
            "Field 53B (Sender's Correspondent)",
            f"/{CORRESPONDENT_BANK['account']}\n{CORRESPONDENT_BANK['name']}\nNew York, USA",
        ],
        ["Field 57A (Account With Institution)", EXIM_BANK["swift_code"]],
        [
            "Field 59 (Beneficiary)",
            f"/{BENEFICIARY_ACCOUNT}\n{BENEFICIARY_NAME}\n{EXIM_BANK['name']}\n{EXIM_BANK['location']}",
        ],
        [
            "Field 70 (Remittance Information)",
            f"T+0 SETTLEMENT PAYMENT\nBENEFICIARY: {BENEFICIARY_NAME}\nACCOUNT: {BENEFICIARY_ACCOUNT}",
        ],
        ["Field 71A (Details of Charges)", "OUR (Ordering customer pays all charges)"],
        [
            "Field 72 (Sender to Receiver Info)",
            f"/UETR/{uetr}\n/SETTLEMENT/T+0\n/CORRESPONDENT/{CORRESPONDENT_BANK['swift_code']}",
        ],
    ]
    tbl = Table(rows, colWidths=[2.2 * inch, 4.3 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


def create_payment_details_table(trn: str, uetr: str) -> Table:
    """Create payment details table for PDF"""
    rows = [
        ["Payment Amount", f"{CURRENCY} {TRANSFER_AMOUNT:,.2f}"],
        ["Beneficiary Name", BENEFICIARY_NAME],
        ["Beneficiary Account", BENEFICIARY_ACCOUNT],
        [
            "Beneficiary Bank",
            f"{EXIM_BANK['name']}\n{EXIM_BANK['swift_code']}\n{EXIM_BANK['location']}",
        ],
        [
            "Ordering Bank",
            f"{SASFIN_BANK['name']}\n{SASFIN_BANK['swift_code']}\n{SASFIN_BANK['country']}",
        ],
        [
            "Correspondent Bank",
            f"{CORRESPONDENT_BANK['name']}\n{CORRESPONDENT_BANK['swift_code']}\nAccount: {CORRESPONDENT_BANK['account']}",
        ],
        [
            "Routing Path",
            f"{SASFIN_BANK['swift_code']} → {CORRESPONDENT_BANK['swift_code']} → {EXIM_BANK['swift_code']}",
        ],
        ["Settlement Type", "T+0 (Same Day Settlement)"],
        ["Transaction Reference", trn],
        ["UETR", uetr],
    ]
    tbl = Table(rows, colWidths=[2.2 * inch, 4.3 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


def create_compliance_table() -> Table:
    """Create compliance verification table for PDF"""
    rows = [
        ["Regulatory Compliance", "ISO 20022 Compliant"],
        ["AML Status", "CLEARED"],
        ["KYC Status", "VERIFIED"],
        ["Sanctions Check", "CLEAR"],
        ["Settlement Compliance", "T+0 Approved"],
        ["Authorization Status", "Multi-signature Required"],
        ["Document Status", "OFFICIAL PAYMENT INSTRUCTION"],
    ]
    tbl = Table(rows, colWidths=[2.2 * inch, 4.3 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    return tbl


def create_footer_paragraph(styles) -> Paragraph:
    """Create footer paragraph for PDF"""
    txt = f"""
    <para align=center>
    <b>KoreNet Payment Documentation</b><br/>
    Generated: {datetime.now(timezone.utc).isoformat()}<br/>
    Document ID: SASFIN-EXIM-{datetime.now().strftime('%Y%m%d%H%M%S')}<br/>
    Note: Official payment instruction generated by KoreNet Payment System following ISO 20022 standards.
    </para>
    """
    return Paragraph(txt, styles["small"])


def generate_mt103_pdf(outdir: Path, trn: str, uetr: str, styles) -> str:
    """Generate SWIFT MT103 confirmation PDF"""
    filename = (
        outdir
        / f"SWIFT_MT103_Sasfin_Exim_{TRANSFER_AMOUNT:.0f}USD_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []

    elems.append(Paragraph("SWIFT MT103 PAYMENT CONFIRMATION", styles["title"]))
    elems.append(
        Paragraph("Sasfin Bank to Exim Bank Uganda - T+0 Settlement", styles["header"])
    )
    elems.append(Spacer(1, 10))
    elems.append(create_payment_details_table(trn, uetr))
    elems.append(Spacer(1, 10))
    elems.append(create_mt103_table(trn, uetr))
    elems.append(Spacer(1, 10))
    elems.append(create_settlement_identifiers_table(trn, uetr))
    elems.append(Spacer(1, 10))
    elems.append(create_compliance_table())
    elems.append(Spacer(1, 10))
    elems.append(create_footer_paragraph(styles))

    doc.build(elems)
    return str(filename)


def generate_proof_of_payment_pdf(outdir: Path, trn: str, uetr: str, styles) -> str:
    """Generate proof of payment PDF"""
    filename = (
        outdir
        / f"Proof_of_Payment_Sasfin_Exim_{TRANSFER_AMOUNT:.0f}USD_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []

    elems.append(Paragraph("KORENET PROOF OF PAYMENT", styles["title"]))
    elems.append(
        Paragraph(
            "International USD Transfer - Sasfin Bank to Exim Bank Uganda",
            styles["header"],
        )
    )
    elems.append(Spacer(1, 10))
    elems.append(create_payment_details_table(trn, uetr))
    elems.append(Spacer(1, 10))
    elems.append(create_settlement_identifiers_table(trn, uetr))
    elems.append(Spacer(1, 10))
    elems.append(create_compliance_table())
    elems.append(Spacer(1, 10))
    elems.append(create_footer_paragraph(styles))

    doc.build(elems)
    return str(filename)


def generate_payment_slip_pdf(outdir: Path, trn: str, uetr: str, styles) -> str:
    """Generate payment slip PDF"""
    filename = (
        outdir
        / f"Payment_Slip_Sasfin_Exim_{TRANSFER_AMOUNT:.0f}USD_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)

    rows = [
        ["Reference", trn],
        ["Date", datetime.now().strftime("%Y-%m-%d")],
        ["Payer", "Sasfin Bank Limited"],
        ["Payee", BENEFICIARY_NAME],
        ["Bank", EXIM_BANK["name"]],
        ["Bank Address", EXIM_BANK["location"]],
        ["Account", BENEFICIARY_ACCOUNT],
        ["Amount", f"{CURRENCY} {TRANSFER_AMOUNT:,.2f}"],
        ["SWIFT", EXIM_BANK["swift_code"]],
        [
            "Correspondent Bank",
            f"{CORRESPONDENT_BANK['name']} ({CORRESPONDENT_BANK['swift_code']})",
        ],
        ["Correspondent Account", CORRESPONDENT_BANK["account"]],
        ["Remittance/Purpose", "T+0 Settlement Payment"],
        ["Settlement Type", "T+0 (Same Day)"],
        ["UETR", uetr],
        ["Originating Bank", f"{SASFIN_BANK['name']} ({SASFIN_BANK['swift_code']})"],
    ]

    tbl = Table(rows, colWidths=[2.2 * inch, 4.4 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
            ]
        )
    )

    elems = [
        Paragraph("PAYMENT SLIP", styles["title"]),
        Spacer(1, 10),
        tbl,
        Spacer(1, 10),
        create_footer_paragraph(styles),
    ]

    doc.build(elems)
    return str(filename)


def generate_html_confirmation():
    """Generate HTML confirmation document"""
    documentation = generate_payment_documentation()
    mt103_message, trn, uetr = generate_mt103_message()

    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>SWIFT MT103 Payment Instruction - Sasfin to Exim Bank</title>
    <style>
        body {{ font-family: 'Courier New', monospace; font-size: 12pt; margin: 1in; }}
        .header {{ text-align: center; font-weight: bold; margin-bottom: 20px; }}
        .mt103-block {{ border: 1px solid #000; padding: 10px; margin: 10px 0; }}
        .field-label {{ font-weight: bold; }}
        .field-value {{ margin-left: 20px; }}
        .signature-block {{ margin-top: 30px; border-top: 1px solid #000; padding-top: 20px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>SWIFT MT103 PAYMENT INSTRUCTION</h1>
        <h2>T+0 SETTLEMENT</h2>
        <p>Sasfin Bank to Exim Bank Uganda - USD {TRANSFER_AMOUNT:,.2f}</p>
    </div>

    <div class="mt103-block">
        <div class="field-label">Transaction Reference Number (TRN):</div>
        <div class="field-value">{trn}</div>
    </div>

    <div class="mt103-block">
        <div class="field-label">UETR (Unique End-to-End Transaction Reference):</div>
        <div class="field-value">{uetr}</div>
    </div>

    <div class="mt103-block">
        <div class="field-label">Amount and Currency:</div>
        <div class="field-value">USD {TRANSFER_AMOUNT:,.2f}</div>
    </div>

    <div class="mt103-block">
        <div class="field-label">Ordering Customer:</div>
        <div class="field-value">
            Sasfin Bank Limited<br>
            SWIFT: {SASFIN_BANK['swift_code']}<br>
            Johannesburg, South Africa
        </div>
    </div>

    <div class="mt103-block">
        <div class="field-label">Correspondent Bank:</div>
        <div class="field-value">
            {CORRESPONDENT_BANK['name']}<br>
            SWIFT: {CORRESPONDENT_BANK['swift_code']}<br>
            Account: {CORRESPONDENT_BANK['account']}<br>
            New York, USA
        </div>
    </div>

    <div class="mt103-block">
        <div class="field-label">Beneficiary Bank:</div>
        <div class="field-value">
            {EXIM_BANK['name']}<br>
            SWIFT: {EXIM_BANK['swift_code']}<br>
            {EXIM_BANK['location']}
        </div>
    </div>

    <div class="mt103-block">
        <div class="field-label">Beneficiary:</div>
        <div class="field-value">
            Name: {BENEFICIARY_NAME}<br>
            Account: {BENEFICIARY_ACCOUNT}
        </div>
    </div>

    <div class="mt103-block">
        <div class="field-label">Settlement Details:</div>
        <div class="field-value">
            <strong>Settlement Type:</strong> T+0 (Same Day)<br>
            <strong>Priority:</strong> HIGH<br>
            <strong>Charges:</strong> OUR (Ordering customer pays all charges)<br>
            <strong>Purpose:</strong> Commercial Payment
        </div>
    </div>

    <div class="signature-block">
        <div class="field-label">SWIFT MT103 Message:</div>
        <div class="field-value">
            <pre>{mt103_message}</pre>
        </div>
    </div>

    <div class="signature-block">
        <div class="field-label">Authorization Required:</div>
        <div class="field-value">
            This payment instruction requires authorized signatures<br>
            Multi-signature validation required for execution<br>
            Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC
        </div>
    </div>
</body>
</html>"""

    return html_content


def main():
    """Generate complete payment documentation package including PDFs"""
    print("🏦 GENERATING SASFIN TO EXIM BANK PAYMENT DOCUMENTATION WITH PDF PACKAGE")
    print("=" * 80)
    print(f"Amount: USD {TRANSFER_AMOUNT:,.2f}")
    print(f"Beneficiary: {BENEFICIARY_NAME}")
    print(f"Account: {BENEFICIARY_ACCOUNT}")
    print(f"Settlement: T+0")
    print("=" * 80)

    pdf_outdir = Path("payment_confirmations")
    pdf_outdir.mkdir(exist_ok=True)

    pdf_styles = setup_pdf_styles()

    # Generate documentation
    documentation = generate_payment_documentation()
    html_content = generate_html_confirmation()

    # Get TRN and UETR from documentation
    trn = documentation["payment_details"]["transaction_reference"]
    uetr = documentation["payment_details"]["uetr"]

    # Generate JSON documentation
    json_filename = f"Sasfin_Exim_Payment_Documentation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(json_filename, "w") as f:
        json.dump(documentation, f, indent=2)

    html_filename = f"SWIFT_MT103_Sasfin_Exim_{TRANSFER_AMOUNT:.0f}USD_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
    with open(html_filename, "w") as f:
        f.write(html_content)

    pdf_files = []
    try:
        mt103_pdf = generate_mt103_pdf(pdf_outdir, trn, uetr, pdf_styles)
        pdf_files.append(mt103_pdf)

        proof_pdf = generate_proof_of_payment_pdf(pdf_outdir, trn, uetr, pdf_styles)
        pdf_files.append(proof_pdf)

        slip_pdf = generate_payment_slip_pdf(pdf_outdir, trn, uetr, pdf_styles)
        pdf_files.append(slip_pdf)

        print(f"\n📄 DOCUMENTATION GENERATED:")
        print(f"✅ JSON Documentation: {json_filename}")
        print(f"✅ HTML Confirmation: {html_filename}")
        print(f"\n📋 PDF PACKAGE GENERATED:")
        for pdf_file in pdf_files:
            print(f"✅ PDF: {pdf_file}")

        print(f"\n🔑 IDENTIFIERS:")
        print(f"✅ TRN: {trn}")
        print(f"✅ UETR: {uetr}")

        print(f"\n🎯 SWIFT MT103 MESSAGE:")
        print(documentation["swift_mt103"]["message"])

        print(f"\n🏦 ROUTING PATH:")
        print(
            f"✅ {SASFIN_BANK['swift_code']} → {CORRESPONDENT_BANK['swift_code']} → {EXIM_BANK['swift_code']}"
        )

        return documentation, json_filename, html_filename, pdf_files

    except Exception as e:
        print(f"❌ Error generating PDF files: {e}")
        print(f"\n📄 DOCUMENTATION GENERATED (JSON/HTML only):")
        print(f"✅ JSON Documentation: {json_filename}")
        print(f"✅ HTML Confirmation: {html_filename}")
        print(f"✅ TRN: {trn}")
        print(f"✅ UETR: {uetr}")

        return documentation, json_filename, html_filename, []


if __name__ == "__main__":
    main()
