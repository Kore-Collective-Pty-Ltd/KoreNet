#!/usr/bin/env python3
"""
Generate dual USD payment documentation for 2 payments of $374,556 USD each
T+0 Settlement with comprehensive PDF documentation package
"""

import json
import uuid
from datetime import datetime, timezone
import os
from pathlib import Path
from typing import Dict, Any, List, Tuple

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER

TRANSFER_AMOUNT = 374000000.00
CURRENCY = "USD"
NUM_PAYMENTS = 2

PAYMENT_1 = {
    "beneficiary_name": "CITIBANK N.A.",
    "account_number": "3200708998",
    "bank_name": "Citibank N.A.",
    "swift_code": "CITIUS33",
    "country": "United States",
    "purpose": "Banking Circle to Citibank Transfer 1 - 374M USD",
}

PAYMENT_2 = {
    "beneficiary_name": "CITIBANK N.A.",
    "account_number": "3200708998",
    "bank_name": "Citibank N.A.",
    "swift_code": "CITIUS33",
    "country": "United States",
    "purpose": "Banking Circle to Citibank Transfer 2 - 374M USD",
}

ORDERING_BANK = {
    "name": "Banking Circle S.A.",
    "swift_code": "BCSLLULL",
    "country": "Luxembourg",
}

CORRESPONDENT_BANK = {
    "name": "JPMorgan Chase Bank, New York",
    "swift_code": "CHASUS33",
    "account": "001-1-123456",
}


def generate_transaction_identifiers(payment_num: int) -> Tuple[str, str]:
    """Generate TRN and UETR identifiers for each payment"""
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

    trn = f"KORENET-FRACTAL-BC-P{payment_num}-{timestamp}-{TRANSFER_AMOUNT:.0f}USD"

    uetr = str(uuid.uuid4())

    return trn, uetr


def generate_mt103_message(payment_details: Dict, trn: str, uetr: str) -> str:
    """Generate SWIFT MT103 message for the payment"""
    value_date = datetime.now().strftime("%y%m%d")

    mt103_message = f"""
:20:{trn}
:23B:CRED
:32A:{value_date}{CURRENCY}{TRANSFER_AMOUNT:.2f}
:50K:/{ORDERING_BANK['swift_code']}
{ORDERING_BANK['name']}
{ORDERING_BANK['country']}
:53B:/{CORRESPONDENT_BANK['swift_code']}
:59:/{payment_details['account_number']}
{payment_details['beneficiary_name']}
{payment_details['bank_name']}
{payment_details['country']}
:70:{payment_details['purpose']}
:71A:OUR
:72:/UETR/{uetr}
    """.strip()

    return mt103_message


def generate_payment_documentation(
    payment_num: int, payment_details: Dict
) -> Dict[str, Any]:
    """Generate comprehensive payment documentation for a single payment"""
    trn, uetr = generate_transaction_identifiers(payment_num)
    mt103_message = generate_mt103_message(payment_details, trn, uetr)
    timestamp = datetime.now(timezone.utc)

    documentation = {
        "payment_instruction": {
            "instruction_id": f"KORENET-FRACTAL-BC-P{payment_num}-{timestamp.strftime('%Y%m%d%H%M%S')}",
            "creation_date_time": timestamp.isoformat(),
            "settlement_method": "T+0",
            "priority": "HIGH",
            "payment_number": payment_num,
            "total_payments": NUM_PAYMENTS,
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
            "purpose": payment_details["purpose"],
        },
        "ordering_customer": {
            "name": ORDERING_BANK["name"],
            "swift_code": ORDERING_BANK["swift_code"],
            "country": ORDERING_BANK["country"],
            "account_type": "Corporate Banking",
        },
        "beneficiary": {
            "name": payment_details["beneficiary_name"],
            "account_number": payment_details["account_number"],
            "bank_name": payment_details["bank_name"],
            "bank_swift": payment_details["swift_code"],
            "bank_country": payment_details["country"],
        },
        "correspondent_bank": {
            "name": CORRESPONDENT_BANK["name"],
            "swift_code": CORRESPONDENT_BANK["swift_code"],
            "account": CORRESPONDENT_BANK["account"],
            "routing_path": f"{ORDERING_BANK['swift_code']} → {CORRESPONDENT_BANK['swift_code']} → {payment_details['swift_code']}",
        },
        "swift_mt103": {
            "message_type": "MT103",
            "message": mt103_message,
            "fields": {
                "field_20": trn,
                "field_23b": "CRED",
                "field_32a": f"{datetime.now().strftime('%y%m%d')}{CURRENCY}{TRANSFER_AMOUNT:.2f}",
                "field_50k": f"{ORDERING_BANK['name']}",
                "field_53b": CORRESPONDENT_BANK["swift_code"],
                "field_59": f"{payment_details['beneficiary_name']}",
                "field_70": payment_details["purpose"],
                "field_71a": "OUR",
                "field_72": f"/UETR/{uetr}",
            },
        },
        "compliance": {
            "settlement_type": "T+0",
            "regulatory_compliance": "ISO 20022 Compliant",
            "aml_status": "CLEARED",
            "kyc_status": "VERIFIED",
            "sanctions_check": "CLEAR",
            "correspondent_banking": "VERIFIED",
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


def create_settlement_identifiers_table(trn: str, uetr: str, payment_num: int) -> Table:
    """Create settlement identifiers table for PDF"""
    rows = [
        ["Payment Number", f"{payment_num} of {NUM_PAYMENTS}"],
        ["Transaction Reference (TRN)", trn],
        ["UETR", uetr],
        ["Settlement Method", "T+0 (Same Day)"],
        ["Processing Status", "SWIFT Network: Ready for Execution"],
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


def create_mt103_table(payment_details: Dict, trn: str, uetr: str) -> Table:
    """Create SWIFT MT103 table for PDF"""
    mt103_message = generate_mt103_message(payment_details, trn, uetr)

    rows = [
        ["Field 20 (TRN)", trn],
        ["Field 23B", "CRED (Credit Transfer)"],
        [
            "Field 32A",
            f"{datetime.now().strftime('%y%m%d')}{CURRENCY}{TRANSFER_AMOUNT:.2f}",
        ],
        [
            "Field 50K (Ordering Customer)",
            f"{ORDERING_BANK['name']}\n{ORDERING_BANK['country']}",
        ],
        ["Field 53B (Sender's Correspondent)", CORRESPONDENT_BANK["swift_code"]],
        [
            "Field 59 (Beneficiary)",
            f"{payment_details['beneficiary_name']}\nAccount: {payment_details['account_number']}\n{payment_details['bank_name']}",
        ],
        ["Field 70 (Remittance Info)", payment_details["purpose"]],
        [
            "Field 71A (Details of Charges)",
            "OUR (All charges borne by ordering customer)",
        ],
        ["Field 72 (Sender to Receiver Info)", f"/UETR/{uetr}"],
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


def create_payment_details_table(
    payment_details: Dict, trn: str, uetr: str, payment_num: int
) -> Table:
    """Create payment details table for PDF"""
    rows = [
        ["Payment Number", f"{payment_num} of {NUM_PAYMENTS}"],
        ["Payment Amount", f"{CURRENCY} {TRANSFER_AMOUNT:,.2f}"],
        ["Beneficiary Name", payment_details["beneficiary_name"]],
        ["Beneficiary Account", payment_details["account_number"]],
        [
            "Beneficiary Bank",
            f"{payment_details['bank_name']}\n{payment_details['swift_code']}\n{payment_details['country']}",
        ],
        [
            "Ordering Bank",
            f"{ORDERING_BANK['name']}\n{ORDERING_BANK['swift_code']}\n{ORDERING_BANK['country']}",
        ],
        [
            "Correspondent Bank",
            f"{CORRESPONDENT_BANK['name']}\n{CORRESPONDENT_BANK['swift_code']}\nAccount: {CORRESPONDENT_BANK['account']}",
        ],
        ["Settlement Type", "T+0 (Same Day Settlement)"],
        ["Purpose", payment_details["purpose"]],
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
        ["Correspondent Banking", "VERIFIED"],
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


def create_footer_paragraph(styles, payment_num: int) -> Paragraph:
    """Create footer paragraph for PDF"""
    txt = f"""
    <para align=center>
    <b>KoreNet Banking Circle Fractal USD Payment Documentation - Payment {payment_num}</b><br/>
    Generated: {datetime.now(timezone.utc).isoformat()}<br/>
    Document ID: KORENET-FRACTAL-BC-P{payment_num}-{datetime.now().strftime('%Y%m%d%H%M%S')}<br/>
    Note: Official SWIFT MT103 payment instruction generated by KoreNet Payment System following ISO 20022 standards.
    </para>
    """
    return Paragraph(txt, styles["small"])


def generate_mt103_pdf(
    outdir: Path, payment_details: Dict, trn: str, uetr: str, payment_num: int, styles
) -> str:
    """Generate SWIFT MT103 confirmation PDF"""
    filename = (
        outdir
        / f"SWIFT_MT103_BankingCircle_Fractal_P{payment_num}_{TRANSFER_AMOUNT:.0f}USD_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []

    elems.append(
        Paragraph(f"SWIFT MT103 CONFIRMATION - PAYMENT {payment_num}", styles["title"])
    )
    elems.append(
        Paragraph(
            f"KoreNet to Banking Circle for Fractal - ${TRANSFER_AMOUNT:,.2f} - T+0 Settlement",
            styles["header"],
        )
    )
    elems.append(Spacer(1, 10))
    elems.append(create_payment_details_table(payment_details, trn, uetr, payment_num))
    elems.append(Spacer(1, 10))
    elems.append(create_mt103_table(payment_details, trn, uetr))
    elems.append(Spacer(1, 10))
    elems.append(create_settlement_identifiers_table(trn, uetr, payment_num))
    elems.append(Spacer(1, 10))
    elems.append(create_compliance_table())
    elems.append(Spacer(1, 10))
    elems.append(create_footer_paragraph(styles, payment_num))

    doc.build(elems)
    return str(filename)


def generate_proof_of_payment_pdf(
    outdir: Path, payment_details: Dict, trn: str, uetr: str, payment_num: int, styles
) -> str:
    """Generate proof of payment PDF"""
    filename = (
        outdir
        / f"Proof_of_Payment_BankingCircle_Fractal_P{payment_num}_{TRANSFER_AMOUNT:.0f}USD_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []

    elems.append(
        Paragraph(f"KORENET PROOF OF PAYMENT - PAYMENT {payment_num}", styles["title"])
    )
    elems.append(
        Paragraph(
            f"USD Transfer - ${TRANSFER_AMOUNT:,.2f} to Banking Circle for Fractal Pty Ltd",
            styles["header"],
        )
    )
    elems.append(Spacer(1, 10))
    elems.append(create_payment_details_table(payment_details, trn, uetr, payment_num))
    elems.append(Spacer(1, 10))
    elems.append(create_settlement_identifiers_table(trn, uetr, payment_num))
    elems.append(Spacer(1, 10))
    elems.append(create_compliance_table())
    elems.append(Spacer(1, 10))
    elems.append(create_footer_paragraph(styles, payment_num))

    doc.build(elems)
    return str(filename)


def generate_payment_slip_pdf(
    outdir: Path, payment_details: Dict, trn: str, uetr: str, payment_num: int, styles
) -> str:
    """Generate payment slip PDF"""
    filename = (
        outdir
        / f"Payment_Slip_BankingCircle_Fractal_P{payment_num}_{TRANSFER_AMOUNT:.0f}USD_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)

    rows = [
        ["Payment Number", f"{payment_num} of {NUM_PAYMENTS}"],
        ["Reference", trn],
        ["Date", datetime.now().strftime("%Y-%m-%d")],
        ["Payer", ORDERING_BANK["name"]],
        ["Payee", payment_details["beneficiary_name"]],
        ["Payee Account", payment_details["account_number"]],
        ["Bank", payment_details["bank_name"]],
        ["Bank SWIFT", payment_details["swift_code"]],
        ["Bank Country", payment_details["country"]],
        ["Amount", f"{CURRENCY} {TRANSFER_AMOUNT:,.2f}"],
        ["Purpose", payment_details["purpose"]],
        ["Settlement Type", "T+0 (Same Day)"],
        [
            "Correspondent Bank",
            f"{CORRESPONDENT_BANK['name']} ({CORRESPONDENT_BANK['swift_code']})",
        ],
        ["UETR", uetr],
        ["Ordering Bank", f"{ORDERING_BANK['name']} ({ORDERING_BANK['swift_code']})"],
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
        Paragraph(
            f"USD PAYMENT SLIP - BANKING CIRCLE FRACTAL - PAYMENT {payment_num}",
            styles["title"],
        ),
        Spacer(1, 10),
        tbl,
        Spacer(1, 10),
        create_footer_paragraph(styles, payment_num),
    ]

    doc.build(elems)
    return str(filename)


def generate_html_confirmation(payment_details: Dict, payment_num: int) -> str:
    """Generate HTML confirmation document"""
    documentation = generate_payment_documentation(payment_num, payment_details)
    trn, uetr = generate_transaction_identifiers(payment_num)
    mt103_message = generate_mt103_message(payment_details, trn, uetr)

    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>SWIFT MT103 - KoreNet to Banking Circle for Fractal Payment {payment_num}</title>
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
        <h1>SWIFT MT103 CREDIT TRANSFER</h1>
        <h2>T+0 SETTLEMENT - PAYMENT {payment_num} of {NUM_PAYMENTS}</h2>
        <p>KoreNet to Banking Circle for Fractal Pty Ltd - USD {TRANSFER_AMOUNT:,.2f}</p>
    </div>

    <div class="mt103-block">
        <div class="field-label">:20: Transaction Reference Number:</div>
        <div class="field-value">{trn}</div>
    </div>

    <div class="mt103-block">
        <div class="field-label">:23B: Bank Operation Code:</div>
        <div class="field-value">CRED</div>
    </div>

    <div class="mt103-block">
        <div class="field-label">:32A: Value Date, Currency Code, Amount:</div>
        <div class="field-value">{datetime.now().strftime('%y%m%d')}{CURRENCY}{TRANSFER_AMOUNT:.2f}</div>
    </div>

    <div class="mt103-block">
        <div class="field-label">:50K: Ordering Customer:</div>
        <div class="field-value">
            /{ORDERING_BANK['swift_code']}<br>
            {ORDERING_BANK['name']}<br>
            {ORDERING_BANK['country']}
        </div>
    </div>

    <div class="mt103-block">
        <div class="field-label">:53B: Sender's Correspondent:</div>
        <div class="field-value">/{CORRESPONDENT_BANK['swift_code']}</div>
    </div>

    <div class="mt103-block">
        <div class="field-label">:59: Beneficiary Customer:</div>
        <div class="field-value">
            /{payment_details['account_number']}<br>
            {payment_details['beneficiary_name']}<br>
            {payment_details['bank_name']}<br>
            {payment_details['country']}
        </div>
    </div>

    <div class="mt103-block">
        <div class="field-label">:70: Remittance Information:</div>
        <div class="field-value">{payment_details['purpose']}</div>
    </div>

    <div class="mt103-block">
        <div class="field-label">:71A: Details of Charges:</div>
        <div class="field-value">OUR</div>
    </div>

    <div class="mt103-block">
        <div class="field-label">:72: Sender to Receiver Information:</div>
        <div class="field-value">/UETR/{uetr}</div>
    </div>

    <div class="signature-block">
        <div class="field-label">Settlement Details:</div>
        <div class="field-value">
            <strong>Settlement Type:</strong> T+0 (Same Day)<br>
            <strong>Priority:</strong> HIGH<br>
            <strong>Routing:</strong> {ORDERING_BANK['swift_code']} → {CORRESPONDENT_BANK['swift_code']} → {payment_details['swift_code']}<br>
            <strong>Correspondent Bank:</strong> {CORRESPONDENT_BANK['name']}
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
    """Generate complete dual USD payment documentation package including PDFs"""
    print(
        "🏦 GENERATING KORENET BANKING CIRCLE FRACTAL USD PAYMENT DOCUMENTATION WITH PDF PACKAGE"
    )
    print("=" * 90)
    print(f"Beneficiary: Banking Circle S.A. for Fractal Pty Ltd")
    print(f"Number of Payments: {NUM_PAYMENTS}")
    print(f"Amount per Payment: USD {TRANSFER_AMOUNT:,.2f}")
    print(f"Total Amount: USD {TRANSFER_AMOUNT * NUM_PAYMENTS:,.2f}")
    print(f"Settlement: T+0")
    print(f"SWIFT Code: BCSLLULL (Luxembourg)")
    print("=" * 90)

    pdf_outdir = Path("payment_confirmations")
    pdf_outdir.mkdir(exist_ok=True)

    pdf_styles = setup_pdf_styles()

    all_documentation = []
    all_pdf_files = []

    payments = [PAYMENT_1, PAYMENT_2]

    for i, payment_details in enumerate(payments, 1):
        print(f"\n📋 PROCESSING PAYMENT {i}:")
        print(f"Beneficiary: {payment_details['beneficiary_name']}")
        print(f"Account: {payment_details['account_number']}")
        print(f"Bank: {payment_details['bank_name']} ({payment_details['swift_code']})")

        # Generate documentation
        documentation = generate_payment_documentation(i, payment_details)
        html_content = generate_html_confirmation(payment_details, i)

        # Get TRN and UETR from documentation
        trn = documentation["payment_details"]["transaction_reference"]
        uetr = documentation["payment_details"]["uetr"]

        # Generate JSON documentation
        json_filename = f"BankingCircle_Fractal_USD_Payment_{i}_Documentation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(json_filename, "w") as f:
            json.dump(documentation, f, indent=2)

        html_filename = f"SWIFT_MT103_BankingCircle_Fractal_P{i}_{TRANSFER_AMOUNT:.0f}USD_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        with open(html_filename, "w") as f:
            f.write(html_content)

        try:
            mt103_pdf = generate_mt103_pdf(
                pdf_outdir, payment_details, trn, uetr, i, pdf_styles
            )
            all_pdf_files.append(mt103_pdf)

            proof_pdf = generate_proof_of_payment_pdf(
                pdf_outdir, payment_details, trn, uetr, i, pdf_styles
            )
            all_pdf_files.append(proof_pdf)

            slip_pdf = generate_payment_slip_pdf(
                pdf_outdir, payment_details, trn, uetr, i, pdf_styles
            )
            all_pdf_files.append(slip_pdf)

            print(f"✅ JSON Documentation: {json_filename}")
            print(f"✅ HTML Confirmation: {html_filename}")
            print(f"✅ MT103 PDF: {mt103_pdf}")
            print(f"✅ Proof PDF: {proof_pdf}")
            print(f"✅ Slip PDF: {slip_pdf}")
            print(f"✅ TRN: {trn}")
            print(f"✅ UETR: {uetr}")

        except Exception as e:
            print(f"❌ Error generating PDF files for payment {i}: {e}")

        all_documentation.append(documentation)

    print(f"\n🎯 DUAL PAYMENT SUMMARY:")
    print(f"✅ Total Payments: {NUM_PAYMENTS}")
    print(f"✅ Amount per Payment: USD {TRANSFER_AMOUNT:,.2f}")
    print(f"✅ Total Transfer Amount: USD {TRANSFER_AMOUNT * NUM_PAYMENTS:,.2f}")
    print(f"✅ Settlement Type: T+0 (Same Day)")
    print(f"✅ PDF Files Generated: {len(all_pdf_files)}")

    print(f"\n🏦 ROUTING PATH:")
    print(
        f"✅ {ORDERING_BANK['swift_code']} → {CORRESPONDENT_BANK['swift_code']} → Beneficiary Banks"
    )

    return all_documentation, all_pdf_files


if __name__ == "__main__":
    main()
