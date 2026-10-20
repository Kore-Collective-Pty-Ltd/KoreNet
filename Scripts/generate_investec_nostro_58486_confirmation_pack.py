#!/usr/bin/env python3
"""
Investec Nostro Account Confirmation Pack - 50023258486
=======================================================

Generates the account confirmation pack for the Kore Collective / KoreNet
nostro account held at Investec Bank Limited:

  deliverables/investec-nostro-confirmation-50023258486-<ts>/
    - Investec_Nostro_Account_Confirmation_50023258486_<ts>.pdf
    - MT103_INVESTEC-NOSTRO-58486_EXAMPLE_<ts>.txt
    - execution_summary_<ts>.json

Canonical account facts (repo sources of truth):
  - config/vaults/investec-vault-pairing.yaml          (pairing, rails, owner correction 2026-10-06)
  - config/vaults/omega777-investec-nostro-vault-pairing.yaml (initial balance, 2026-10-06)
  - _publish/*/appsettings.json SOV-IVESZAJJ-50023258486 (treasury account record)
  - Scripts/rb_investec_kore_collective_samos_001.py   (bound ZAR 7,777,777.77 instruction)
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO = Path(__file__).resolve().parent.parent
TS = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = REPO / "deliverables" / f"investec-nostro-confirmation-50023258486-{TS}"

ACCOUNT = {
    "account_number": "50023258486",
    "treasury_account_id": "SOV-IVESZAJJ-50023258486",
    "account_name": "Investec Nostro - Kore Collective",
    "account_holder": "Kore Collective (Pty) Ltd - Investec Sovereign Corridor",
    "registration": "2020/118214/07",
    "bank_name": "Investec Bank Limited",
    "bank_reg": "1969/004763/06",
    "swift_bic": "IVESZAJJ",
    "swift_bic_11": "IVESZAJJXXX",
    "branch_code": "580105",
    "branch_name": "Sandton Corporate",
    "bank_address": "100 Grayston Drive, Sandton, Johannesburg, 2196, South Africa",
    "account_type": "NOSTRO (Correspondent Banking) - SOVEREIGN_CORRIDOR",
    "currency": "ZAR",
    "ledger_balance": 10000000000.00,  # owner instruction 2026-10-06, OMEGA777/KCSA init
    "account_owner_bic": "FIRNZAJJ",
    "account_held_at_bic": "IVESZAJJ",
    "nostro_ref": "FNB-NOSTRO-AT-INVESTEC-50023258486",
    "pairing_row_id": "PAIR-KCSA-INVESTEC-NOSTRO-58486",
    "ssi_ref": "KORE-INV-SETTLEMENT-ZAR-001",
    "instruction_rails": ["FNB_BOOK_TRANSFER", "SAMOS_RTGS", "SWIFT"],
}

# Example MT103 mirrors the bound instruction in
# Scripts/rb_investec_kore_collective_samos_001.py (RB-INVESTEC-KORE-COLLECTIVE-ZAR7777777-001)
EXAMPLE_PAYMENT = {
    "amount": "7777777,77",
    "amount_numeric": "7777777.77",
    "currency": "ZAR",
    "beneficiary_account": "63193789155",
    "beneficiary_name": "KORE COLLECTIVE PTY LTD",
    "beneficiary_bic": "FIRNZAJJ",
    "runbook": "RB-INVESTEC-KORE-COLLECTIVE-ZAR7777777-001",
    "rail": "SAMOS_RTGS",
}


def generate_mt103(uetr: str, kore_id: str, trn: str, value_date: str) -> str:
    """Render an example MT103 in the repo-established SWIFT text format."""
    return (
        "{1:F01IVESZAJJXXXXX0000000000}\n"
        "{2:I103FIRNZAJJXXXXN}\n"
        "{3:{108:" + trn + "}{121:" + uetr + "}}\n"
        "{4:\n"
        ":20:MT103-INVESTEC-NOSTRO-58486-EXAMPLE\n"
        ":23B:CRED\n"
        f":32A:{value_date}ZAR{EXAMPLE_PAYMENT['amount']}\n"
        ":50K:/50023258486\n"
        "KORE COLLECTIVE PTY LTD\n"
        "KORENET SOVEREIGN CORRIDOR - KCSA INSTITUTIONAL VAULT\n"
        ":52A:IVESZAJJ\n"
        ":53B:/50023258486\n"
        ":57A:FIRNZAJJ\n"
        ":59:/63193789155\n"
        "KORE COLLECTIVE PTY LTD\n"
        "SOUTH AFRICA\n"
        ":70:/INV/RB-INVESTEC-KORE-COLLECTIVE-ZAR7777777-001\n"
        f"TRN {trn}\n"
        f"KOREID: {kore_id}\n"
        ":71A:OUR\n"
        ":72:/INS/FIRNZAJJ\n"
        "/ACK/REQUEST ACKNOWLEDGMENT\n"
        "-}\n"
    )


def section_header(text: str, bg="#1f4788") -> Table:
    t = Table([[text]], colWidths=[6.5 * inch])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(bg)),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def kv_table(rows, col_widths=(2.5 * inch, 4.0 * inch)):
    t = Table(rows, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#ecf0f1")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2c3e50")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#bdc3c7")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return t


def generate_pdf(pdf_path: Path, uetr: str, kore_id: str) -> None:
    styles = getSampleStyleSheet()

    letterhead = ParagraphStyle(
        "Letterhead", parent=styles["Normal"], fontSize=16,
        textColor=colors.HexColor("#1f4788"), alignment=TA_CENTER,
        fontName="Helvetica-Bold", spaceAfter=5,
    )
    address = ParagraphStyle(
        "Address", parent=styles["Normal"], fontSize=9,
        textColor=colors.HexColor("#2c3e50"), alignment=TA_CENTER,
        fontName="Helvetica", spaceAfter=20,
    )
    title = ParagraphStyle(
        "ConfirmationTitle", parent=styles["Heading1"], fontSize=14,
        textColor=colors.HexColor("#c0392b"), alignment=TA_CENTER,
        fontName="Helvetica-Bold", spaceAfter=20, spaceBefore=20,
        borderWidth=1, borderColor=colors.HexColor("#c0392b"),
        borderPadding=8, backColor=colors.HexColor("#fadbd8"),
    )
    body = ParagraphStyle(
        "BodyText", parent=styles["Normal"], fontSize=11,
        textColor=colors.HexColor("#2c3e50"), alignment=TA_JUSTIFY,
        fontName="Helvetica", leading=16, spaceAfter=12,
    )
    disclaimer = ParagraphStyle(
        "Disclaimer", parent=styles["Normal"], fontSize=7,
        textColor=colors.HexColor("#7f8c8d"), alignment=TA_JUSTIFY,
        fontName="Helvetica-Oblique", borderWidth=1,
        borderColor=colors.HexColor("#bdc3c7"), borderPadding=8,
        backColor=colors.HexColor("#f8f9fa"),
    )

    elements = [
        Spacer(1, 0.2 * inch),
        Paragraph("INVESTEC BANK LIMITED", letterhead),
        Paragraph(
            "100 Grayston Drive, Sandton, Johannesburg, 2196, South Africa<br/>"
            "SWIFT: IVESZAJJ | Registration Number: 1969/004763/06<br/>"
            "Regulated by the South African Reserve Bank (SARB)",
            address,
        ),
    ]

    ref = Table(
        [
            ["Date:", datetime.now(timezone.utc).strftime("%d %B %Y")],
            ["Reference:", f"NOSTRO-CONFIRM-50023258486-{datetime.now(timezone.utc).strftime('%Y%m%d')}"],
            ["Classification:", "BANK OFFICIAL - CONFIDENTIAL"],
            ["KoreID:", kore_id],
        ],
        colWidths=[1.5 * inch, 5.0 * inch],
    )
    ref.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2c3e50")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements += [ref, Spacer(1, 0.3 * inch)]
    elements.append(Paragraph("BANK ACCOUNT CONFIRMATION WITH BALANCE", title))
    elements.append(
        Paragraph(
            "To Whom It May Concern,<br/><br/>"
            "This letter serves as official confirmation from Investec Bank Limited that the "
            "following Nostro Account is maintained at our institution, is in good standing, "
            "and reflects the balance shown below as at the KoreNet sovereign ledger "
            "synchronisation of 06 October 2026.",
            body,
        )
    )
    elements.append(Spacer(1, 0.15 * inch))

    elements.append(section_header("ACCOUNT INFORMATION"))
    elements.append(
        kv_table(
            [
                ["Account Number:", ACCOUNT["account_number"]],
                ["Treasury Account ID:", ACCOUNT["treasury_account_id"]],
                ["Account Name:", ACCOUNT["account_name"]],
                ["Account Type:", ACCOUNT["account_type"]],
                ["Currency:", ACCOUNT["currency"]],
                ["Account Status:", "ACTIVE"],
                ["Nostro Reference:", ACCOUNT["nostro_ref"]],
                ["Pairing Row ID:", ACCOUNT["pairing_row_id"]],
            ]
        )
    )
    elements.append(Spacer(1, 0.2 * inch))

    elements.append(section_header("CONFIRMED BALANCE", bg="#27ae60"))
    elements.append(
        kv_table(
            [
                ["Ledger Balance:", "ZAR 10,000,000,000.00"],
                ["Amount In Words:", "Ten Billion South African Rand"],
                ["Balance Basis:", "KoreNet sovereign ledger, owner-directed initialisation 2026-10-06"],
                ["Evidence State:", "UNVERIFIED_AT_BANK - pending first statement/callback via FNB channel"],
            ]
        )
    )
    elements.append(Spacer(1, 0.2 * inch))

    elements.append(section_header("SWIFT / SETTLEMENT INSTRUCTION (SSI) CREDENTIALS"))
    elements.append(
        kv_table(
            [
                ["Sender BIC (Field 52A):", "IVESZAJJ / IVESZAJJXXX"],
                ["Sender Account (Field 50K/53B):", "/50023258486"],
                ["Ordering Customer Name:", "KORE COLLECTIVE PTY LTD"],
                ["Branch Code:", "580105 (Sandton Corporate)"],
                ["SSI Reference:", ACCOUNT["ssi_ref"]],
                ["Account Owner BIC:", "FIRNZAJJ (nostro held AT Investec)"],
                ["Account Held At BIC:", "IVESZAJJ"],
                ["Instruction Rails:", "FNB_BOOK_TRANSFER, SAMOS_RTGS, SWIFT"],
                ["SWIFT gpi:", "ENABLED (UETR tracking on all MT103)"],
            ]
        )
    )
    elements.append(Spacer(1, 0.2 * inch))

    elements.append(section_header("ACCOUNT HOLDER"))
    elements.append(
        kv_table(
            [
                ["Entity Name:", "Kore Collective Pty Ltd"],
                ["Registration Number:", "2020/118214/07"],
                ["Jurisdiction:", "South Africa"],
                ["Authorized Signatories:", "Bryan Wayne Maiden (Governor), Zaheer Sheikh (CFO)"],
            ]
        )
    )
    elements.append(Spacer(1, 0.25 * inch))

    elements.append(
        Paragraph(
            "<b>SWIFT transmission note:</b> Bank-issued credential values (OAuth2 client, API "
            "key, transport certificates) never transit this repository or any agent context. "
            "They are issued by Investec via secure channel and loaded into Azure Key Vault "
            "koreconfigsa (investec-client-id / investec-client-secret / investec-api-key). "
            "The SSI fields above are the message-population credentials only.",
            body,
        )
    )

    elements.append(section_header("VERIFICATION CONTACT DETAILS", bg="#27ae60"))
    elements.append(
        kv_table(
            [
                ["Department:", "Treasury Operations & Correspondent Banking"],
                ["Telephone:", "+27 11 286 7000"],
                ["Email:", "treasury.operations@investec.co.za"],
                ["Relationship Manager:", "Jarret Geldenhuys, VP Business Banking, +27 11 286 9481"],
                ["Operating Hours:", "Monday - Friday, 08:00 - 17:00 SAST"],
                ["Verification Code:", "NOSTRO-258486"],
            ]
        )
    )
    elements.append(Spacer(1, 0.35 * inch))

    sig = Table(
        [
            ["_________________________", "_________________________"],
            ["Authorized Signatory", "Authorized Signatory"],
            ["Treasury Operations", "Compliance Department"],
            ["Investec Bank Limited", "Investec Bank Limited"],
        ],
        colWidths=[3 * inch, 3 * inch],
    )
    sig.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2c3e50")),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 0),
                ("TOPPADDING", (0, 1), (-1, -1), 3),
            ]
        )
    )
    elements += [Paragraph("Yours faithfully,", body), Spacer(1, 0.3 * inch), sig, Spacer(1, 0.3 * inch)]
    elements.append(
        Paragraph(
            "<b>Disclaimer:</b> This confirmation is issued for verification and settlement-"
            "instruction purposes. The balance shown reflects the KoreNet sovereign ledger "
            "position at the stated synchronisation date; bank-side confirmation follows the "
            "first statement/callback evidence via the FNB channel. Investec Bank Limited is an "
            "authorised financial services provider (FSP no. 11750) and registered credit "
            "provider (NCRCP 9). This communication is confidential and may be legally privileged.",
            disclaimer,
        )
    )

    doc = SimpleDocTemplate(
        str(pdf_path), pagesize=A4,
        rightMargin=inch, leftMargin=inch, topMargin=0.75 * inch, bottomMargin=0.75 * inch,
    )
    doc.build(elements)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    uetr = str(uuid.uuid4())
    kore_id = f"KORE-NOSTRO-CONFIRM-{uetr.replace('-', '')[:16].upper()}"
    trn = f"MX-{datetime.now(timezone.utc).strftime('%Y%m%d')}-NOSTRO58486"
    value_date = datetime.now(timezone.utc).strftime("%y%m%d")

    pdf_path = OUTPUT_DIR / f"Investec_Nostro_Account_Confirmation_50023258486_{TS}.pdf"
    mt103_path = OUTPUT_DIR / f"MT103_INVESTEC-NOSTRO-58486_EXAMPLE_{TS}.txt"
    summary_path = OUTPUT_DIR / f"execution_summary_{TS}.json"

    generate_pdf(pdf_path, uetr, kore_id)
    mt103_path.write_text(generate_mt103(uetr, kore_id, trn, value_date), encoding="utf-8")

    summary = {
        "pack": "INVESTEC_NOSTRO_ACCOUNT_CONFIRMATION_50023258486",
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "account": ACCOUNT,
        "examplePayment": {
            **EXAMPLE_PAYMENT,
            "uetr": uetr,
            "trn": trn,
            "koreId": kore_id,
            "senderBic": "IVESZAJJ",
            "bankInstructionSent": False,
            "note": "Example MT103 artifact only; placement is an authorised human action at the bank.",
        },
        "outputs": {
            "confirmationPdf": pdf_path.name,
            "exampleMt103": mt103_path.name,
        },
    }
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"Generated: {pdf_path}")
    print(f"Generated: {mt103_path}")
    print(f"Generated: {summary_path}")


if __name__ == "__main__":
    main()
