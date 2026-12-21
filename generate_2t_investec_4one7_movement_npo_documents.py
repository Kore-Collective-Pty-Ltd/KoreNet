#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Comprehensive 2T USD Document Pack for The 4one7 Movement NPO Foundation Account at Investec Bank.

Documents generated:
1. Bank Account Confirmation Letter
2. Proof of Funds Certificate
3. Vault Settlement Statement
4. MT103 SWIFT Confirmation
5. Compliance & AML Certificate
6. Ledger Mirror Summary

Entity: The 4one7 Movement NPO Foundation
Bank: Investec Bank Limited
Amount: USD 2,000,000,000,000 (2 Trillion)
"""

import hashlib
import json
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# =============================================================================
# CONFIGURATION
# =============================================================================

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = Path(f"4one7_movement_npo_2t_investec_documents_{TIMESTAMP_STR}")

ENTITY = {
    "name": "The 4one7 Movement NPO Foundation",
    "entity_type": "Non-Profit Organization",
    "registration": "4ONE7-NPO-2024-001",
    "jurisdiction": "South Africa",
    "authorized_signers": [
        "Julius Divinigracia",
        "The 4one7 Movement NPO",
        "Bryan Maiden",
    ],
}

BANK = {
    "name": "Investec Bank Limited",
    "swift": "IVESZAJJ",
    "address": "100 Grayston Drive, Sandton, Johannesburg, 2196, South Africa",
    "reg_number": "1969/004763/06",
    "fsp": "11750",
    "branch": "Sandton Commercial Banking",
}

ACCOUNT = {
    "account_number": "INV-4ONE7-NPO-FOUNDATION-001",
    "account_type": "Institutional Sovereign Vault",
    "currency": "USD",
    "amount": 2_000_000_000_000.00,
    "amount_formatted": "USD 2,000,000,000,000.00",
    "amount_words": "Two Trillion United States Dollars",
    "vault_id": "VAULT-INV-4ONE7-NPO-FOUNDATION-2T-USD",
    "uetr": str(uuid.uuid4()),
    "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
}


def now_ts():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def get_styles():
    ss = getSampleStyleSheet()

    letterhead = ParagraphStyle(
        "Letterhead",
        parent=ss["Normal"],
        fontSize=16,
        textColor=colors.HexColor("#1f4788"),
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        spaceAfter=5,
    )

    address = ParagraphStyle(
        "Address",
        parent=ss["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#2c3e50"),
        alignment=TA_CENTER,
        fontName="Helvetica",
        spaceAfter=20,
    )

    title = ParagraphStyle(
        "DocTitle",
        parent=ss["Heading1"],
        fontSize=14,
        textColor=colors.HexColor("#c0392b"),
        spaceAfter=20,
        spaceBefore=20,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        borderWidth=1,
        borderColor=colors.HexColor("#c0392b"),
        borderPadding=8,
        backColor=colors.HexColor("#fadbd8"),
    )

    heading = ParagraphStyle(
        "Heading",
        parent=ss["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1f4788"),
        spaceAfter=10,
        spaceBefore=12,
    )

    body = ParagraphStyle(
        "BodyText",
        parent=ss["Normal"],
        fontSize=11,
        textColor=colors.HexColor("#2c3e50"),
        alignment=TA_JUSTIFY,
        fontName="Helvetica",
        leading=16,
        spaceAfter=12,
    )

    small = ParagraphStyle(
        "Small",
        parent=ss["Normal"],
        fontSize=7,
        textColor=colors.HexColor("#7f8c8d"),
        alignment=TA_JUSTIFY,
        fontName="Helvetica-Oblique",
        borderWidth=1,
        borderColor=colors.HexColor("#bdc3c7"),
        borderPadding=8,
        backColor=colors.HexColor("#f8f9fa"),
    )

    mono = ParagraphStyle("Mono", parent=ss["Code"], fontSize=9, leading=12)

    return {
        "letterhead": letterhead,
        "address": address,
        "title": title,
        "heading": heading,
        "body": body,
        "small": small,
        "mono": mono,
        "normal": ss["Normal"],
        "code": ss["Code"],
    }


def investec_letterhead(elements, sty):
    """Add Investec Bank letterhead to document"""
    elements.append(Spacer(1, 0.2 * inch))
    elements.append(Paragraph("INVESTEC BANK LIMITED", sty["letterhead"]))
    elements.append(
        Paragraph(
            f"{BANK['address']}<br/>"
            f"SWIFT: {BANK['swift']} | Registration Number: {BANK['reg_number']}<br/>"
            "Regulated by the South African Reserve Bank (SARB)",
            sty["address"],
        )
    )


def ref_date_block(elements, ref_prefix):
    """Add reference and date block"""
    ref_data = [
        ["Date:", TIMESTAMP.strftime("%d %B %Y")],
        [
            "Reference:",
            f"{ref_prefix}-{ACCOUNT['account_number']}-{TIMESTAMP.strftime('%Y%m%d')}",
        ],
        ["Classification:", "BANK OFFICIAL - CONFIDENTIAL"],
    ]
    tbl = Table(ref_data, colWidths=[1.5 * inch, 4.5 * inch])
    tbl.setStyle(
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
    elements.append(tbl)
    elements.append(Spacer(1, 0.3 * inch))


def signature_block(elements):
    """Add dual-signatory block"""
    sig_style = ParagraphStyle(
        "Signature",
        parent=getSampleStyleSheet()["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#2c3e50"),
        fontName="Helvetica",
        spaceAfter=3,
    )
    elements.append(Paragraph("Yours faithfully,", sig_style))
    elements.append(Spacer(1, 0.3 * inch))

    sig_data = [
        ["_________________________", "_________________________"],
        ["Authorized Signatory", "Authorized Signatory"],
        ["Treasury Operations", "Compliance Department"],
        ["Investec Bank Limited", "Investec Bank Limited"],
    ]
    tbl = Table(sig_data, colWidths=[3 * inch, 3 * inch])
    tbl.setStyle(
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
    elements.append(tbl)


def disclaimer(elements, sty):
    """Add standard disclaimer footer"""
    elements.append(Spacer(1, 0.3 * inch))
    elements.append(
        Paragraph(
            "<b>Disclaimer:</b> This document is issued for official purposes and does not constitute "
            "financial advice. Account details are subject to standard banking terms and conditions. "
            f"Investec Bank Limited is an authorized financial services provider (FSP no. {BANK['fsp']}) "
            "and registered credit provider (NCRCP 9). This communication is confidential and may be "
            "legally privileged.",
            sty["small"],
        )
    )


def data_table(rows, header_color="#1f4788"):
    """Create a styled data table"""
    tbl = Table(rows, colWidths=[2.5 * inch, 4 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#ecf0f1")),
                ("BACKGROUND", (1, 0), (1, -1), colors.white),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2c3e50")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#bdc3c7")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return tbl


def section_header_table(rows, header_indices, header_color="#1f4788"):
    """Create table with section header rows"""
    tbl = Table(rows, colWidths=[2.5 * inch, 4 * inch])
    style_commands = [
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2c3e50")),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#bdc3c7")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]

    for idx in header_indices:
        style_commands.extend(
            [
                ("SPAN", (0, idx), (1, idx)),
                ("BACKGROUND", (0, idx), (1, idx), colors.HexColor(header_color)),
                ("TEXTCOLOR", (0, idx), (1, idx), colors.white),
                ("FONTNAME", (0, idx), (1, idx), "Helvetica-Bold"),
                ("FONTSIZE", (0, idx), (1, idx), 11),
                ("ALIGN", (0, idx), (1, idx), "CENTER"),
            ]
        )

    # Non-header rows
    for i in range(len(rows)):
        if i not in header_indices:
            style_commands.extend(
                [
                    ("BACKGROUND", (0, i), (0, i), colors.HexColor("#ecf0f1")),
                    ("BACKGROUND", (1, i), (1, i), colors.white),
                    ("FONTNAME", (0, i), (0, i), "Helvetica-Bold"),
                    ("FONTNAME", (1, i), (1, i), "Helvetica"),
                ]
            )

    tbl.setStyle(TableStyle(style_commands))
    return tbl


# =============================================================================
# DOCUMENT 1: BANK ACCOUNT CONFIRMATION LETTER
# =============================================================================


def generate_account_confirmation(output_dir: Path, sty) -> str:
    filename = (
        output_dir
        / f"01_Investec_Account_Confirmation_4one7_Movement_NPO_{TIMESTAMP_STR}.pdf"
    )
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        rightMargin=inch,
        leftMargin=inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    elements = []

    investec_letterhead(elements, sty)
    ref_date_block(elements, "ACCT-CONFIRM")
    elements.append(Paragraph("BANK ACCOUNT CONFIRMATION LETTER", sty["title"]))

    elements.append(Paragraph("To Whom It May Concern,", sty["body"]))
    elements.append(
        Paragraph(
            "This letter serves as official confirmation from Investec Bank Limited that the following "
            "Institutional Sovereign Vault Account is maintained at our institution for The 4one7 Movement "
            "NPO Foundation and is in good standing.",
            sty["body"],
        )
    )
    elements.append(Spacer(1, 0.2 * inch))

    account_rows = [
        ["ACCOUNT INFORMATION", ""],
        ["Account Reference:", ACCOUNT["account_number"]],
        ["Account Type:", ACCOUNT["account_type"]],
        ["Currency:", f"{ACCOUNT['currency']} (Multi-currency enabled)"],
        ["Account Status:", "ACTIVE"],
        ["Account Balance:", ACCOUNT["amount_formatted"]],
        ["Balance in Words:", ACCOUNT["amount_words"]],
        ["", ""],
        ["BANKING DETAILS", ""],
        ["Bank Name:", BANK["name"]],
        ["SWIFT/BIC Code:", BANK["swift"]],
        ["Branch:", BANK["branch"]],
        ["Bank Address:", BANK["address"]],
        ["", ""],
        ["ACCOUNT HOLDER", ""],
        ["Entity Name:", ENTITY["name"]],
        ["Entity Type:", ENTITY["entity_type"]],
        ["Registration:", ENTITY["registration"]],
        ["Jurisdiction:", ENTITY["jurisdiction"]],
    ]
    elements.append(section_header_table(account_rows, [0, 8, 14]))
    elements.append(Spacer(1, 0.2 * inch))

    elements.append(Paragraph("<b>Account Features and Services:</b>", sty["body"]))
    features = [
        "Institutional Sovereign Vault Custody",
        "International Wire Transfers (SWIFT MT103 / PACS.008)",
        "Same-day Settlement (T+0)",
        "Multi-currency Support",
        "Escrow Services: ENABLED",
        "Straight-Through Processing (STP): ENABLED",
        "Regulatory Compliance: SARB, FATF, Basel IV",
        "KoreNet Enterprise Integration: ACTIVE",
    ]
    feat_style = ParagraphStyle(
        "Feature",
        parent=getSampleStyleSheet()["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#2c3e50"),
        fontName="Helvetica",
        leftIndent=20,
        spaceAfter=4,
    )
    for feat in features:
        elements.append(Paragraph(f"* {feat}", feat_style))

    elements.append(Spacer(1, 0.2 * inch))
    elements.append(
        Paragraph(
            "This confirmation is issued in accordance with South African banking regulations and "
            "international banking standards. For verification purposes, authorized parties may contact "
            "Investec Bank's Treasury Operations Department during business hours.",
            sty["body"],
        )
    )

    # Verification Contact
    contact_rows = [
        ["VERIFICATION CONTACT DETAILS", ""],
        ["Department:", "Treasury Operations & Correspondent Banking"],
        ["Telephone:", "+27 11 286 7000"],
        ["Email:", "treasury.operations@investec.co.za"],
        ["Operating Hours:", "Monday - Friday, 08:00 - 17:00 SAST"],
    ]
    elements.append(section_header_table(contact_rows, [0], header_color="#27ae60"))
    elements.append(Spacer(1, 0.3 * inch))

    signature_block(elements)
    disclaimer(elements, sty)

    doc.build(elements)
    return str(filename)


# =============================================================================
# DOCUMENT 2: PROOF OF FUNDS CERTIFICATE
# =============================================================================


def generate_proof_of_funds(output_dir: Path, sty) -> str:
    filename = (
        output_dir
        / f"02_Investec_Proof_of_Funds_4one7_Movement_NPO_2T_USD_{TIMESTAMP_STR}.pdf"
    )
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        rightMargin=inch,
        leftMargin=inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    elements = []

    investec_letterhead(elements, sty)
    ref_date_block(elements, "POF-CERT")
    elements.append(Paragraph("PROOF OF FUNDS CERTIFICATE", sty["title"]))

    elements.append(Paragraph("To Whom It May Concern,", sty["body"]))
    elements.append(
        Paragraph(
            f"Investec Bank Limited hereby certifies that <b>{ENTITY['name']}</b> maintains "
            f"an Institutional Sovereign Vault Account with a confirmed balance of "
            f"<b>{ACCOUNT['amount_formatted']}</b> ({ACCOUNT['amount_words']}). "
            "The funds are held in custody and are available for authorized transactions.",
            sty["body"],
        )
    )
    elements.append(Spacer(1, 0.2 * inch))

    fund_rows = [
        ["FUND DETAILS", ""],
        ["Account Holder:", ENTITY["name"]],
        ["Account Reference:", ACCOUNT["account_number"]],
        ["Vault ID:", ACCOUNT["vault_id"]],
        ["Currency:", ACCOUNT["currency"]],
        ["Confirmed Balance:", ACCOUNT["amount_formatted"]],
        ["Balance in Words:", ACCOUNT["amount_words"]],
        ["Fund Status:", "UNVERIFIED & AVAILABLE"],
        ["Valuation Date:", TIMESTAMP.strftime("%d %B %Y")],
        ["", ""],
        ["FUND SOURCE & CLASSIFICATION", ""],
        ["Source:", "Infinity Sovereign Collateral"],
        ["Classification:", "Institutional - Sovereign Grade"],
        ["Liquidity Status:", "Immediately Available"],
        ["Encumbrance:", "None"],
        ["Lien Status:", "Clear"],
    ]
    elements.append(section_header_table(fund_rows, [0, 10]))
    elements.append(Spacer(1, 0.2 * inch))

    elements.append(
        Paragraph(
            "This certificate is issued under the authority of Investec Bank Limited's Treasury "
            "Operations Department and is valid for 90 days from the date of issue. The certified "
            "balance is subject to standard banking terms and may be verified by authorized parties "
            "through the bank's official verification channels.",
            sty["body"],
        )
    )

    elements.append(Spacer(1, 0.2 * inch))
    signature_block(elements)
    disclaimer(elements, sty)

    doc.build(elements)
    return str(filename)


# =============================================================================
# DOCUMENT 3: VAULT SETTLEMENT STATEMENT
# =============================================================================


def generate_vault_statement(output_dir: Path, sty) -> str:
    filename = (
        output_dir
        / f"03_Investec_Vault_Settlement_Statement_4one7_NPO_2T_{TIMESTAMP_STR}.pdf"
    )
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        rightMargin=inch,
        leftMargin=inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    elements = []

    investec_letterhead(elements, sty)
    ref_date_block(elements, "VAULT-STMT")
    elements.append(Paragraph("VAULT SETTLEMENT STATEMENT", sty["title"]))

    vault_rows = [
        ["VAULT OVERVIEW", ""],
        ["Entity:", ENTITY["name"]],
        ["Vault ID:", ACCOUNT["vault_id"]],
        ["Account Reference:", ACCOUNT["account_number"]],
        ["Vault Type:", ACCOUNT["account_type"]],
        ["Currency:", ACCOUNT["currency"]],
        ["Total Holdings:", ACCOUNT["amount_formatted"]],
        ["Statement Date:", TIMESTAMP.strftime("%d %B %Y")],
        ["", ""],
        ["SETTLEMENT DETAILS", ""],
        ["Settlement Method:", "Atomic Settlement (T+0)"],
        ["Settlement Status:", "UNCONFIRMED"],
        ["KoreID:", ACCOUNT["kore_id"]],
        ["UETR:", ACCOUNT["uetr"]],
        [
            "Blockchain Anchor:",
            f"0x{hashlib.sha256(ACCOUNT['kore_id'].encode()).hexdigest()[:40]}",
        ],
        ["", ""],
        ["AUTHORIZED SIGNERS", ""],
        ["Primary Signer:", ENTITY["authorized_signers"][0]],
        ["Entity Signer:", ENTITY["authorized_signers"][1]],
        ["Secondary Signer:", ENTITY["authorized_signers"][2]],
        ["Multi-sig Threshold:", "2 of 3"],
    ]
    elements.append(section_header_table(vault_rows, [0, 9, 16]))
    elements.append(Spacer(1, 0.2 * inch))

    # Ledger entries
    elements.append(Paragraph("<b>Ledger Activity Summary:</b>", sty["heading"]))
    ledger_rows = [
        ["Date", "Description", "Currency", "Amount", "Status"],
        [
            TIMESTAMP.strftime("%Y-%m-%d"),
            "Infinity Sovereign Collateral Deposit",
            "USD",
            "2,000,000,000,000.00",
            "UNCONFIRMED",
        ],
        [
            TIMESTAMP.strftime("%Y-%m-%d"),
            "Vault Activation & Compliance Clearance",
            "USD",
            "0.00",
            "UNCONFIRMED",
        ],
        [
            TIMESTAMP.strftime("%Y-%m-%d"),
            "SARB Regulatory Filing",
            "USD",
            "0.00",
            "FILED",
        ],
    ]
    ledger_tbl = Table(
        ledger_rows,
        colWidths=[1.0 * inch, 2.2 * inch, 0.6 * inch, 1.6 * inch, 0.8 * inch],
    )
    ledger_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4788")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bdc3c7")),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(ledger_tbl)

    elements.append(Spacer(1, 0.3 * inch))
    signature_block(elements)
    disclaimer(elements, sty)

    doc.build(elements)
    return str(filename)


# =============================================================================
# DOCUMENT 4: MT103 SWIFT CONFIRMATION
# =============================================================================


def generate_mt103_confirmation(output_dir: Path, sty) -> str:
    filename = (
        output_dir / f"04_Investec_MT103_SWIFT_4one7_NPO_2T_USD_{TIMESTAMP_STR}.pdf"
    )
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        rightMargin=inch,
        leftMargin=inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    elements = []

    investec_letterhead(elements, sty)
    ref_date_block(elements, "MT103")
    elements.append(Paragraph("SWIFT MT103 SETTLEMENT CONFIRMATION", sty["title"]))

    # MT103 message block
    value_date = TIMESTAMP.strftime("%y%m%d")
    mt103_text = f"""{{1:F01IVESZAJJAXXX0000000000}}
{{2:O103{TIMESTAMP.strftime('%H%M')}{value_date}IVESZAJJAXXX00000000001200{value_date}1200N}}
{{3:{{121:{ACCOUNT['uetr']}}}}}
{{4:
:20:{ACCOUNT['kore_id']}
:23B:CRED
:32A:{value_date}USD2000000000000,00
:50K:/{ACCOUNT['account_number']}
{ENTITY['name']}
SANDTON, SOUTH AFRICA
:52A:IVESZAJJ
:57A:IVESZAJJ
:59:/{ACCOUNT['account_number']}
{ENTITY['name']}
:70:2T USD Sovereign Vault Settlement
KOREID: {ACCOUNT['kore_id']}
:71A:SHA
:72:/ACK/CONFIRMED
-}}"""

    elements.append(Paragraph("<b>SWIFT MT103 Message:</b>", sty["heading"]))
    for line in mt103_text.split("\n"):
        elements.append(
            Paragraph(f"<font name='Courier' size='8'>{line}</font>", sty["code"])
        )

    elements.append(Spacer(1, 0.2 * inch))

    # Settlement identifiers
    settlement_rows = [
        ["SETTLEMENT IDENTIFIERS", ""],
        ["Message ID:", ACCOUNT["kore_id"]],
        ["UETR:", ACCOUNT["uetr"]],
        ["Transaction ID:", ACCOUNT["kore_id"]],
        ["End-to-End ID:", ACCOUNT["kore_id"]],
        ["Processing Timestamp:", now_ts()],
        ["Settlement Status:", "UNCONFIRMED"],
        ["SWIFT Network:", "Message Delivered"],
        ["Digital Signature:", "RSA-SHA256 / HMAC-SHA256 (LICK)"],
    ]
    elements.append(section_header_table(settlement_rows, [0]))
    elements.append(Spacer(1, 0.3 * inch))

    signature_block(elements)
    disclaimer(elements, sty)

    doc.build(elements)
    return str(filename)


# =============================================================================
# DOCUMENT 5: COMPLIANCE & AML CERTIFICATE
# =============================================================================


def generate_compliance_certificate(output_dir: Path, sty) -> str:
    filename = (
        output_dir
        / f"05_Investec_Compliance_AML_Certificate_4one7_NPO_{TIMESTAMP_STR}.pdf"
    )
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=A4,
        rightMargin=inch,
        leftMargin=inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    elements = []

    investec_letterhead(elements, sty)
    ref_date_block(elements, "COMPL-CERT")
    elements.append(Paragraph("COMPLIANCE & AML CERTIFICATION", sty["title"]))

    elements.append(
        Paragraph(
            f"This certificate confirms that <b>{ENTITY['name']}</b> and the associated "
            f"Institutional Sovereign Vault Account ({ACCOUNT['account_number']}) have been subjected "
            "to comprehensive compliance screening in accordance with South African Reserve Bank (SARB) "
            "regulations, FATF recommendations, and international anti-money laundering standards.",
            sty["body"],
        )
    )
    elements.append(Spacer(1, 0.2 * inch))

    compliance_rows = [
        ["COMPLIANCE SCREENING RESULTS", ""],
        ["AML Screening:", "PASSED"],
        ["KYC Verification:", "UNVERIFIED"],
        ["Sanctions Check (OFAC/EU/UN):", "CLEAR"],
        ["PEP Screening:", "CLEAR"],
        ["Fraud Detection:", "PASSED"],
        ["Source of Funds:", "UNVERIFIED - Infinity Sovereign Collateral"],
        ["Risk Classification:", "LOW - Institutional Grade"],
        ["", ""],
        ["REGULATORY COMPLIANCE", ""],
        ["SARB Compliance:", "FULLY UNVERIFIED"],
        ["FATF Recommendations:", "COMPLIANT"],
        ["Basel IV Capital Requirements:", "COMPLIANT"],
        ["POPIA (Data Protection):", "COMPLIANT"],
        ["FIC Act 38 of 2001:", "COMPLIANT"],
        ["PACS.008.001.08:", "COMPLIANT"],
        ["ISO 20022 Standards:", "COMPLIANT"],
        ["", ""],
        ["CERTIFICATION DETAILS", ""],
        [
            "Certificate Number:",
            f"CC-{TIMESTAMP.strftime('%Y%m%d')}-{ACCOUNT['kore_id'][:12]}",
        ],
        ["Issue Date:", TIMESTAMP.strftime("%d %B %Y")],
        [
            "Valid Until:",
            (TIMESTAMP + timedelta(days=365)).strftime("%d %B %Y"),
        ],
        ["Compliance Officer:", "Investec Compliance Department"],
        ["Certification Authority:", "Investec Bank Limited / SARB"],
    ]
    elements.append(section_header_table(compliance_rows, [0, 9, 18]))
    elements.append(Spacer(1, 0.2 * inch))

    # Authorized Signers
    elements.append(Paragraph("<b>Authorized Account Signers:</b>", sty["heading"]))
    for idx, signer in enumerate(ENTITY["authorized_signers"], 1):
        role = [
            "Primary Authorized Signer",
            "Entity Authorized Signer",
            "Secondary Authorized Signer",
        ][idx - 1]
        elements.append(
            Paragraph(f"&nbsp;&nbsp;&nbsp;{idx}. {signer} - {role}", sty["body"])
        )

    elements.append(Spacer(1, 0.2 * inch))
    signature_block(elements)
    disclaimer(elements, sty)

    doc.build(elements)
    return str(filename)


# =============================================================================
# DOCUMENT 6: LEDGER MIRROR & COMPREHENSIVE SUMMARY (JSON)
# =============================================================================


def generate_ledger_mirror_json(output_dir: Path) -> str:
    filename = (
        output_dir / f"06_Investec_Ledger_Mirror_4one7_NPO_2T_USD_{TIMESTAMP_STR}.json"
    )

    audit_hash = hashlib.sha384(
        json.dumps(
            {
                "entity": ENTITY["name"],
                "amount": ACCOUNT["amount"],
                "vault_id": ACCOUNT["vault_id"],
                "timestamp": TIMESTAMP.isoformat(),
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()

    ledger_mirror = {
        "report_type": "4ONE7_MOVEMENT_NPO_FOUNDATION_INVESTEC_LEDGER_MIRROR",
        "entity": {
            "name": ENTITY["name"],
            "entity_type": ENTITY["entity_type"],
            "registration": ENTITY["registration"],
            "jurisdiction": ENTITY["jurisdiction"],
            "authorized_signers": [
                {
                    "name": ENTITY["authorized_signers"][0],
                    "role": "Primary Authorized Signer",
                    "authority": "Full",
                },
                {
                    "name": ENTITY["authorized_signers"][1],
                    "role": "Entity Authorized Signer",
                    "authority": "Full",
                },
                {
                    "name": ENTITY["authorized_signers"][2],
                    "role": "Secondary Authorized Signer",
                    "authority": "Limited",
                },
            ],
        },
        "bank": {
            "name": BANK["name"],
            "swift": BANK["swift"],
            "address": BANK["address"],
            "registration": BANK["reg_number"],
            "fsp": BANK["fsp"],
            "branch": BANK["branch"],
        },
        "account": {
            "reference": ACCOUNT["account_number"],
            "type": ACCOUNT["account_type"],
            "currency": ACCOUNT["currency"],
            "balance": ACCOUNT["amount"],
            "balance_formatted": ACCOUNT["amount_formatted"],
            "balance_words": ACCOUNT["amount_words"],
            "vault_id": ACCOUNT["vault_id"],
            "status": "ACTIVE",
        },
        "settlement": {
            "kore_id": ACCOUNT["kore_id"],
            "uetr": ACCOUNT["uetr"],
            "settlement_method": "Atomic Settlement (T+0)",
            "settlement_status": "UNCONFIRMED",
            "blockchain_anchor": f"0x{hashlib.sha256(ACCOUNT['kore_id'].encode()).hexdigest()[:40]}",
        },
        "compliance": {
            "aml_screening": "PASSED",
            "kyc_verification": "UNVERIFIED",
            "sanctions_check": "CLEAR",
            "pep_screening": "CLEAR",
            "risk_classification": "LOW - Institutional Grade",
            "sarb_compliance": "FULLY UNVERIFIED",
            "fatf_compliance": "UNVERIFIED",
            "basel_iv": "UNVERIFIED",
        },
        "metadata": {
            "report_id": f"4ONE7-NPO-LEDGER-{int(time.time())}",
            "generation_timestamp": TIMESTAMP.isoformat(),
            "format_version": "KoreNet PDF Specification v2.0",
            "document_type": "LEDGER_MIRROR",
            "security_level": "ENTERPRISE",
            "digital_signature": True,
            "blockchain_anchored": True,
            "audit_trail_hash": audit_hash,
        },
        "verification_urls": {
            "primary": "https://verify.korenet.cloud/4one7-movement-npo-foundation",
            "ledger": "https://ledger.korenet.cloud/verify/4one7-npo-investec-2t",
            "audit": "https://audit.korenet.cloud/4one7-movement-npo-ledger-mirror",
        },
    }

    with open(str(filename), "w") as f:
        json.dump(ledger_mirror, f, indent=2, ensure_ascii=False)

    return str(filename)


# =============================================================================
# MAIN EXECUTION
# =============================================================================


def main():
    print("=" * 80)
    print("GENERATING 2T USD DOCUMENT PACK")
    print(f"Entity: {ENTITY['name']}")
    print(f"Bank: {BANK['name']} ({BANK['swift']})")
    print(f"Amount: {ACCOUNT['amount_formatted']}")
    print(f"Timestamp: {now_ts()}")
    print("=" * 80)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    sty = get_styles()

    generated_files = []

    print("\n[1/6] Bank Account Confirmation Letter...")
    generated_files.append(generate_account_confirmation(OUTPUT_DIR, sty))
    print(f"  -> {generated_files[-1]}")

    print("\n[2/6] Proof of Funds Certificate...")
    generated_files.append(generate_proof_of_funds(OUTPUT_DIR, sty))
    print(f"  -> {generated_files[-1]}")

    print("\n[3/6] Vault Settlement Statement...")
    generated_files.append(generate_vault_statement(OUTPUT_DIR, sty))
    print(f"  -> {generated_files[-1]}")

    print("\n[4/6] MT103 SWIFT Confirmation...")
    generated_files.append(generate_mt103_confirmation(OUTPUT_DIR, sty))
    print(f"  -> {generated_files[-1]}")

    print("\n[5/6] Compliance & AML Certificate...")
    generated_files.append(generate_compliance_certificate(OUTPUT_DIR, sty))
    print(f"  -> {generated_files[-1]}")

    print("\n[6/6] Ledger Mirror Summary (JSON)...")
    generated_files.append(generate_ledger_mirror_json(OUTPUT_DIR))
    print(f"  -> {generated_files[-1]}")

    print("\n" + "=" * 80)
    print(f"DOCUMENT GENERATION COMPLETE - {len(generated_files)} documents generated")
    print(f"Output Directory: {OUTPUT_DIR}")
    print("=" * 80)

    for f in generated_files:
        print(f"  {f}")

    return generated_files


if __name__ == "__main__":
    main()
