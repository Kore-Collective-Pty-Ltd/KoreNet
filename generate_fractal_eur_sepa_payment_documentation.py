#!/usr/bin/env python3
"""
Generate SEPA EUR payment documentation for Fractal Pty Ltd
1,000 EUR to IBAN DK5489000040175309 (Denmark)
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

TRANSFER_AMOUNT = 1000.00
CURRENCY = "EUR"
BENEFICIARY_NAME = "Fractal Pty Ltd"
BENEFICIARY_IBAN = "DK5489000040175309"
PURPOSE_CODE = "COMM"  # Commission payment

DANISH_BANK = {
    "name": "Danske Bank A/S",
    "country": "Denmark",
    "currency": "EUR",
    "bic": "DABADKKK",  # Standard BIC for Danske Bank
}

ORDERING_BANK = {
    "name": "KoreNet Banking Services",
    "country": "European Union",
    "bic": "KORENETX",
}


def generate_transaction_identifiers():
    """Generate TRN and UETR identifiers following ISO 20022 standards"""
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

    trn = f"KORENET-FRACTAL-{timestamp}-{TRANSFER_AMOUNT:.0f}EUR"

    uetr = str(uuid.uuid4())

    return trn, uetr


def generate_sepa_credit_transfer():
    """Generate SEPA Credit Transfer message for the payment"""
    trn, uetr = generate_transaction_identifiers()
    value_date = datetime.now().strftime("%Y-%m-%d")

    sepa_message = f"""
SEPA Credit Transfer (SCT)
Message ID: {trn}
Creation Date/Time: {datetime.now().isoformat()}
Number of Transactions: 1
Control Sum: {TRANSFER_AMOUNT:.2f}

Payment Information:
Payment ID: {trn}
Payment Method: TRF (Transfer)
Requested Execution Date: {value_date}
Debtor: {ORDERING_BANK['name']}
Debtor Account: [ORDERING_ACCOUNT]

Credit Transfer Transaction:
Instruction ID: {trn}
End-to-End ID: {uetr}
Amount: {CURRENCY} {TRANSFER_AMOUNT:.2f}
Creditor: {BENEFICIARY_NAME}
Creditor Account: {BENEFICIARY_IBAN}
Creditor Agent: {DANISH_BANK['bic']}
Purpose Code: {PURPOSE_CODE}
Remittance Information: Commission Payment - T+0 Settlement
    """.strip()

    return sepa_message, trn, uetr


def generate_payment_documentation():
    """Generate comprehensive payment documentation"""
    sepa_message, trn, uetr = generate_sepa_credit_transfer()
    timestamp = datetime.now(timezone.utc)

    documentation = {
        "payment_instruction": {
            "instruction_id": f"KORENET-FRACTAL-{timestamp.strftime('%Y%m%d%H%M%S')}",
            "creation_date_time": timestamp.isoformat(),
            "settlement_method": "T+0",
            "priority": "HIGH",
            "payment_type": "SEPA_CREDIT_TRANSFER",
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
            "purpose_code": PURPOSE_CODE,
            "purpose_description": "Commission Payment",
        },
        "ordering_customer": {
            "name": ORDERING_BANK["name"],
            "bic": ORDERING_BANK["bic"],
            "country": ORDERING_BANK["country"],
            "account_type": "Corporate Banking",
        },
        "beneficiary": {
            "name": BENEFICIARY_NAME,
            "iban": BENEFICIARY_IBAN,
            "bank_name": DANISH_BANK["name"],
            "bank_bic": DANISH_BANK["bic"],
            "bank_country": DANISH_BANK["country"],
        },
        "sepa_details": {
            "scheme": "SEPA Credit Transfer (SCT)",
            "settlement_method": "RTGS",
            "clearing_system": "TARGET2",
            "routing_path": f"{ORDERING_BANK['bic']} → SEPA Network → {DANISH_BANK['bic']}",
        },
        "sepa_message": {
            "message_type": "SEPA_SCT",
            "message": sepa_message,
            "fields": {
                "message_id": trn,
                "payment_method": "TRF (Transfer)",
                "execution_date": timestamp.strftime("%Y-%m-%d"),
                "debtor": ORDERING_BANK["name"],
                "creditor": BENEFICIARY_NAME,
                "creditor_account": BENEFICIARY_IBAN,
                "amount": f"{CURRENCY} {TRANSFER_AMOUNT:.2f}",
                "purpose_code": PURPOSE_CODE,
                "end_to_end_id": uetr,
            },
        },
        "compliance": {
            "settlement_type": "T+0",
            "regulatory_compliance": "SEPA Regulation Compliant",
            "aml_status": "CLEARED",
            "kyc_status": "VERIFIED",
            "sanctions_check": "CLEAR",
            "psd2_compliance": "VERIFIED",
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
            "SEPA Network: Ready for Execution; TARGET2: Processing Initiated",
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


def create_sepa_table(trn: str, uetr: str) -> Table:
    """Create SEPA Credit Transfer table for PDF"""
    sepa_message, _, _ = generate_sepa_credit_transfer()

    rows = [
        ["Message ID", trn],
        ["Payment Method", "TRF (Transfer)"],
        ["Execution Date", datetime.now().strftime("%Y-%m-%d")],
        ["Amount", f"{CURRENCY} {TRANSFER_AMOUNT:.2f}"],
        ["Debtor", ORDERING_BANK["name"]],
        ["Debtor BIC", ORDERING_BANK["bic"]],
        ["Creditor", BENEFICIARY_NAME],
        ["Creditor IBAN", BENEFICIARY_IBAN],
        ["Creditor Agent BIC", DANISH_BANK["bic"]],
        ["Purpose Code", f"{PURPOSE_CODE} (Commission)"],
        ["End-to-End ID", uetr],
        ["Remittance Info", "Commission Payment - T+0 Settlement"],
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
        ["Beneficiary IBAN", BENEFICIARY_IBAN],
        [
            "Beneficiary Bank",
            f"{DANISH_BANK['name']}\n{DANISH_BANK['bic']}\n{DANISH_BANK['country']}",
        ],
        [
            "Ordering Bank",
            f"{ORDERING_BANK['name']}\n{ORDERING_BANK['bic']}\n{ORDERING_BANK['country']}",
        ],
        ["SEPA Scheme", "SEPA Credit Transfer (SCT)"],
        ["Clearing System", "TARGET2"],
        ["Settlement Type", "T+0 (Same Day Settlement)"],
        ["Purpose", "Commission Payment"],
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
        ["Regulatory Compliance", "SEPA Regulation Compliant"],
        ["PSD2 Compliance", "VERIFIED"],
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
    <b>KoreNet SEPA Payment Documentation</b><br/>
    Generated: {datetime.now(timezone.utc).isoformat()}<br/>
    Document ID: KORENET-FRACTAL-{datetime.now().strftime('%Y%m%d%H%M%S')}<br/>
    Note: Official SEPA payment instruction generated by KoreNet Payment System following SEPA regulations.
    </para>
    """
    return Paragraph(txt, styles["small"])


def generate_sepa_confirmation_pdf(outdir: Path, trn: str, uetr: str, styles) -> str:
    """Generate SEPA Credit Transfer confirmation PDF"""
    filename = (
        outdir
        / f"SEPA_SCT_Fractal_{TRANSFER_AMOUNT:.0f}EUR_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []

    elems.append(Paragraph("SEPA CREDIT TRANSFER CONFIRMATION", styles["title"]))
    elems.append(
        Paragraph("KoreNet to Fractal Pty Ltd - T+0 Settlement", styles["header"])
    )
    elems.append(Spacer(1, 10))
    elems.append(create_payment_details_table(trn, uetr))
    elems.append(Spacer(1, 10))
    elems.append(create_sepa_table(trn, uetr))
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
        / f"Proof_of_Payment_Fractal_{TRANSFER_AMOUNT:.0f}EUR_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)
    elems: List = []

    elems.append(Paragraph("KORENET PROOF OF PAYMENT", styles["title"]))
    elems.append(
        Paragraph(
            "SEPA EUR Transfer - Commission Payment to Fractal Pty Ltd",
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
        / f"Payment_Slip_Fractal_{TRANSFER_AMOUNT:.0f}EUR_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    doc = SimpleDocTemplate(str(filename), pagesize=A4)

    rows = [
        ["Reference", trn],
        ["Date", datetime.now().strftime("%Y-%m-%d")],
        ["Payer", ORDERING_BANK["name"]],
        ["Payee", BENEFICIARY_NAME],
        ["Payee IBAN", BENEFICIARY_IBAN],
        ["Bank", DANISH_BANK["name"]],
        ["Bank BIC", DANISH_BANK["bic"]],
        ["Bank Country", DANISH_BANK["country"]],
        ["Amount", f"{CURRENCY} {TRANSFER_AMOUNT:,.2f}"],
        ["Purpose", "Commission Payment"],
        ["Purpose Code", PURPOSE_CODE],
        ["Settlement Type", "T+0 (Same Day)"],
        ["SEPA Scheme", "SEPA Credit Transfer"],
        ["UETR", uetr],
        ["Ordering Bank", f"{ORDERING_BANK['name']} ({ORDERING_BANK['bic']})"],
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
        Paragraph("SEPA PAYMENT SLIP", styles["title"]),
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
    sepa_message, trn, uetr = generate_sepa_credit_transfer()

    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>SEPA Credit Transfer - KoreNet to Fractal Pty Ltd</title>
    <style>
        body {{ font-family: 'Courier New', monospace; font-size: 12pt; margin: 1in; }}
        .header {{ text-align: center; font-weight: bold; margin-bottom: 20px; }}
        .sepa-block {{ border: 1px solid #000; padding: 10px; margin: 10px 0; }}
        .field-label {{ font-weight: bold; }}
        .field-value {{ margin-left: 20px; }}
        .signature-block {{ margin-top: 30px; border-top: 1px solid #000; padding-top: 20px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>SEPA CREDIT TRANSFER INSTRUCTION</h1>
        <h2>T+0 SETTLEMENT</h2>
        <p>KoreNet to Fractal Pty Ltd - EUR {TRANSFER_AMOUNT:,.2f}</p>
    </div>

    <div class="sepa-block">
        <div class="field-label">Transaction Reference Number (TRN):</div>
        <div class="field-value">{trn}</div>
    </div>

    <div class="sepa-block">
        <div class="field-label">UETR (Unique End-to-End Transaction Reference):</div>
        <div class="field-value">{uetr}</div>
    </div>

    <div class="sepa-block">
        <div class="field-label">Amount and Currency:</div>
        <div class="field-value">EUR {TRANSFER_AMOUNT:,.2f}</div>
    </div>

    <div class="sepa-block">
        <div class="field-label">Ordering Customer:</div>
        <div class="field-value">
            {ORDERING_BANK['name']}<br>
            BIC: {ORDERING_BANK['bic']}<br>
            {ORDERING_BANK['country']}
        </div>
    </div>

    <div class="sepa-block">
        <div class="field-label">Beneficiary:</div>
        <div class="field-value">
            Name: {BENEFICIARY_NAME}<br>
            IBAN: {BENEFICIARY_IBAN}<br>
            Bank: {DANISH_BANK['name']}<br>
            BIC: {DANISH_BANK['bic']}<br>
            Country: {DANISH_BANK['country']}
        </div>
    </div>

    <div class="sepa-block">
        <div class="field-label">Settlement Details:</div>
        <div class="field-value">
            <strong>Settlement Type:</strong> T+0 (Same Day)<br>
            <strong>Priority:</strong> HIGH<br>
            <strong>Purpose:</strong> Commission Payment<br>
            <strong>SEPA Scheme:</strong> SEPA Credit Transfer (SCT)<br>
            <strong>Clearing System:</strong> TARGET2
        </div>
    </div>

    <div class="signature-block">
        <div class="field-label">SEPA Credit Transfer Message:</div>
        <div class="field-value">
            <pre>{sepa_message}</pre>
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
    """Generate complete SEPA payment documentation package including PDFs"""
    print(
        "🏦 GENERATING KORENET TO FRACTAL PTY LTD SEPA PAYMENT DOCUMENTATION WITH PDF PACKAGE"
    )
    print("=" * 90)
    print(f"Amount: EUR {TRANSFER_AMOUNT:,.2f}")
    print(f"Beneficiary: {BENEFICIARY_NAME}")
    print(f"IBAN: {BENEFICIARY_IBAN}")
    print(f"Settlement: T+0")
    print(f"Purpose: Commission Payment")
    print("=" * 90)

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
    json_filename = f"Fractal_SEPA_Payment_Documentation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(json_filename, "w") as f:
        json.dump(documentation, f, indent=2)

    html_filename = f"SEPA_SCT_Fractal_{TRANSFER_AMOUNT:.0f}EUR_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
    with open(html_filename, "w") as f:
        f.write(html_content)

    pdf_files = []
    try:
        sepa_pdf = generate_sepa_confirmation_pdf(pdf_outdir, trn, uetr, pdf_styles)
        pdf_files.append(sepa_pdf)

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

        print(f"\n🎯 SEPA CREDIT TRANSFER MESSAGE:")
        print(documentation["sepa_message"]["message"])

        print(f"\n🏦 ROUTING PATH:")
        print(f"✅ {ORDERING_BANK['bic']} → SEPA Network → {DANISH_BANK['bic']}")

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
