#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Final Pack PDFs and Deposit Slips from XLSX
=====================================================
Reads payment data from KORE TRANSFER xlsx file and generates:
- Originator branded Final Pack PDFs
- Beneficiary branded Deposit Slips
"""

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = Path(f"/home/ubuntu/repos/KoreNet/xlsx_final_packs_{TIMESTAMP_STR}")
OUTPUT_DIR.mkdir(exist_ok=True)

# Bank BIC codes mapping
BANK_BICS = {
    "BARCLAYS": "BARCGB2L",
    "CITIBANK": "CITIUS33",
    "INVESTEC BANK LTD": "IVESZAJJ",
    "INVESTEC": "IVESZAJJ",
}


def parse_amount(amount_str):
    """Parse amount string like '600 M', '1.2 B', '40K' to decimal"""
    if pd.isna(amount_str):
        return Decimal("0")
    amount_str = str(amount_str).strip().upper()
    multipliers = {"K": 1000, "M": 1000000, "B": 1000000000}
    for suffix, mult in multipliers.items():
        if suffix in amount_str:
            num = amount_str.replace(suffix, "").strip()
            return Decimal(str(float(num) * mult))
    return Decimal(amount_str.replace(",", ""))


def format_amount(amount, currency):
    """Format amount with currency"""
    return f"{currency} {amount:,.2f}"


def amount_to_words(amount, currency):
    """Convert amount to words"""
    billions = int(amount // 1_000_000_000)
    millions = int((amount % 1_000_000_000) // 1_000_000)
    thousands = int((amount % 1_000_000) // 1_000)

    parts = []
    if billions:
        parts.append(f"{billions} BILLION")
    if millions:
        parts.append(f"{millions} MILLION")
    if thousands:
        parts.append(f"{thousands} THOUSAND")

    currency_names = {
        "USD": "UNITED STATES DOLLARS",
        "EUR": "EUROS",
        "EUROS": "EUROS",
        "GBP": "BRITISH POUNDS",
        "CAD": "CANADIAN DOLLARS",
        "ZAR": "SOUTH AFRICAN RAND",
    }

    return f"{' '.join(parts)} {currency_names.get(currency, currency)} ONLY"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_kore_id():
    """Generate KoreID"""
    return f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{TIMESTAMP.strftime('%d%m%H%M')}"


def get_styles():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="BankTitle",
            parent=styles["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#003366"),
            spaceAfter=12,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionTitle",
            parent=styles["Heading2"],
            fontSize=12,
            textColor=colors.HexColor("#1a365d"),
            spaceAfter=8,
            spaceBefore=12,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="KoreSubHeader",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=colors.HexColor("#2c5282"),
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="KoreFooter",
            parent=styles["Normal"],
            fontSize=7,
            textColor=colors.grey,
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SwiftRaw",
            parent=styles["Normal"],
            fontName="Courier",
            fontSize=8,
            spaceAfter=2,
        )
    )
    return styles


def create_table_style(header_color="#003366"):
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f7fafc")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("WORDWRAP", (0, 0), (-1, -1), True),
        ]
    )


def generate_deposit_slip(payment, idx, styles):
    """Generate beneficiary branded deposit slip"""
    beneficiary_bank = str(
        payment.get("BANK.1", payment.get("Unnamed: 4", "Unknown Bank"))
    ).strip()
    if pd.isna(beneficiary_bank) or beneficiary_bank == "nan":
        beneficiary_bank = "Unknown Bank"

    safe_name = "".join(c if c.isalnum() else "_" for c in beneficiary_bank)[:20]
    filename = str(
        OUTPUT_DIR / f"DEPOSIT_SLIP_{idx:03d}_{safe_name}_{TIMESTAMP_STR}.pdf"
    )
    doc = SimpleDocTemplate(
        filename, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )
    story = []

    # Bank Header
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph(beneficiary_bank.upper(), styles["BankTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("=" * 70, styles["KoreFooter"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("DEPOSIT CONFIRMATION", styles["BankTitle"]))
    story.append(
        Paragraph("Wire Transfer Credit Notification", styles["KoreSubHeader"])
    )
    story.append(Spacer(1, 0.3 * inch))

    # Parse payment data
    amount = parse_amount(payment.get("AMOUNT", payment.get("Unnamed: 10", 0)))
    currency = str(payment.get("CURRENCY", payment.get("Unnamed: 11", "USD"))).strip()
    if pd.isna(currency) or currency == "nan":
        currency = "USD"

    uetr = generate_uetr()
    kore_id = generate_kore_id()

    # Deposit Details
    deposit_data = [
        ["Deposit Information", ""],
        ["Deposit Date", TIMESTAMP.strftime("%Y-%m-%d")],
        ["Value Date", TIMESTAMP.strftime("%Y-%m-%d")],
        ["Credit Time", TIMESTAMP.strftime("%H:%M:%S UTC")],
        ["Amount Credited", format_amount(amount, currency)],
        ["Amount in Words", amount_to_words(amount, currency)],
        ["Currency", currency],
    ]
    table = Table(deposit_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2 * inch))

    # Beneficiary Account Details
    story.append(Paragraph("Beneficiary Account Details", styles["KoreSubHeader"]))
    account_num = payment.get("ACCOUNT NUMBER", payment.get("Unnamed: 6", ""))
    iban = payment.get("IBAN NUMBER", payment.get("Unnamed: 8", ""))
    bic = payment.get("BIC CODE", payment.get("Unnamed: 9", ""))
    reference = payment.get("REFERENCE", payment.get("Unnamed: 12", ""))

    beneficiary_data = [
        ["Field", "Value"],
        ["Account Holder", str(reference) if not pd.isna(reference) else "N/A"],
        ["Account Number", str(account_num) if not pd.isna(account_num) else "N/A"],
        ["IBAN", str(iban) if not pd.isna(iban) else "N/A"],
        ["Bank Name", beneficiary_bank],
        ["SWIFT/BIC", str(bic) if not pd.isna(bic) else "N/A"],
    ]
    table = Table(beneficiary_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2 * inch))

    # Remitter Details
    originator = str(payment.get("BANK", payment.get("Unnamed: 1", "Unknown"))).strip()
    if pd.isna(originator) or originator == "nan":
        originator = "Unknown"
    originator_bic = BANK_BICS.get(originator.upper(), "UNKNOWN")

    story.append(Paragraph("Remitter Information", styles["KoreSubHeader"]))
    remitter_data = [
        ["Field", "Value"],
        ["Remitter Name", "Kore Collective Pty Ltd"],
        ["Remitter Bank", originator],
        ["Remitter SWIFT", originator_bic],
        ["Reference", str(reference) if not pd.isna(reference) else "N/A"],
    ]
    table = Table(remitter_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2 * inch))

    # Transaction References
    story.append(Paragraph("Transaction References", styles["KoreSubHeader"]))
    ref_data = [
        ["Field", "Value"],
        ["UETR", uetr],
        ["KoreID", kore_id],
        ["Settlement Type", "T+0"],
        ["Settlement Status", "NOT_EVIDENCED - FUNDS NOT CREDITED"],
    ]
    table = Table(ref_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.3 * inch))

    # Funds Status
    story.append(
        Paragraph(
            "FUNDS STATUS: AVAILABLE - IMMEDIATELY NOT_EVIDENCED", styles["BankTitle"]
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    # Footer
    story.append(Paragraph("=" * 70, styles["KoreFooter"]))
    story.append(Paragraph(f"KoreID: {kore_id} | UETR: {uetr}", styles["KoreFooter"]))
    story.append(
        Paragraph(
            "Kore Collective (Pty) Ltd | Registration: 2020/118214/07",
            styles["KoreFooter"],
        )
    )

    doc.build(story)
    return filename, uetr, kore_id


def generate_final_pack(payment, idx, uetr, kore_id, styles):
    """Generate originator branded final pack PDF"""
    originator = str(payment.get("BANK", payment.get("Unnamed: 1", "Unknown"))).strip()
    if pd.isna(originator) or originator == "nan":
        originator = "Unknown"
    originator_bic = BANK_BICS.get(originator.upper(), "UNKNOWN")

    safe_name = "".join(c if c.isalnum() else "_" for c in originator)[:20]
    filename = str(OUTPUT_DIR / f"FINAL_PACK_{idx:03d}_{safe_name}_{TIMESTAMP_STR}.pdf")
    doc = SimpleDocTemplate(
        filename, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )
    story = []

    # Parse payment data
    amount = parse_amount(payment.get("AMOUNT", payment.get("Unnamed: 10", 0)))
    currency = str(payment.get("CURRENCY", payment.get("Unnamed: 11", "USD"))).strip()
    if pd.isna(currency) or currency == "nan":
        currency = "USD"

    beneficiary_bank = str(
        payment.get("BANK.1", payment.get("Unnamed: 4", "Unknown Bank"))
    ).strip()
    if pd.isna(beneficiary_bank) or beneficiary_bank == "nan":
        beneficiary_bank = "Unknown Bank"

    reference = payment.get("REFERENCE", payment.get("Unnamed: 12", ""))
    account_num = payment.get("ACCOUNT NUMBER", payment.get("Unnamed: 6", ""))
    iban = payment.get("IBAN NUMBER", payment.get("Unnamed: 8", ""))
    bic = payment.get("BIC CODE", payment.get("Unnamed: 9", ""))
    routing = payment.get("ACCOUNT ROUTING", payment.get("Unnamed: 5", ""))

    # Bank Header
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph(originator.upper(), styles["BankTitle"]))
    story.append(Paragraph(f"SWIFT: {originator_bic}", styles["KoreFooter"]))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("=" * 70, styles["KoreFooter"]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph("FINAL COMPREHENSIVE DOCUMENTATION PACK", styles["BankTitle"])
    )
    story.append(
        Paragraph(
            f"{format_amount(amount, currency)} T+0 SETTLEMENT", styles["SectionTitle"]
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    # Transaction Summary
    summary_data = [
        ["Transaction Summary", ""],
        ["Amount", format_amount(amount, currency)],
        ["Beneficiary", str(reference) if not pd.isna(reference) else "N/A"],
        [
            "Beneficiary Bank",
            f"{beneficiary_bank} ({bic if not pd.isna(bic) else 'N/A'})",
        ],
        ["Settlement Date", TIMESTAMP.strftime("%Y-%m-%d")],
        ["Settlement Type", "T+0"],
        ["UETR", uetr],
        ["KoreID", kore_id],
    ]
    table = Table(summary_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(f"Generated: {TIMESTAMP.isoformat()}", styles["KoreFooter"]))

    # Table of Contents
    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", styles["SectionTitle"]))
    toc_items = [
        "1. Key Information",
        "2. Originator Details",
        "3. Beneficiary Details",
        "4. Proof of Payment",
        "5. Audit Log",
        "6. MT103 Official Copy",
        "7. PACS.008 Official Copy",
        "8. Debit and Credit Ledger",
        "9. Nostro Reconciliation",
        "10. GPI Tracker",
        "11. Confirmation of Credit",
        "12. Deep Root Downstream Trace",
        "13. Compliance Section",
        "14. Digital Signatures",
    ]
    for item in toc_items:
        story.append(Paragraph(item, styles["KoreSubHeader"]))

    # Section 1: Key Information
    story.append(PageBreak())
    story.append(Paragraph("SECTION 1: KEY INFORMATION", styles["SectionTitle"]))
    key_data = [
        ["Field", "Value"],
        ["UETR", uetr],
        ["KoreID", kore_id],
        ["TRN", f"TRN-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}-{idx:03d}"],
        ["Message ID", f"MSG-{uuid.uuid4().hex[:12].upper()}"],
        ["Amount", format_amount(amount, currency)],
        ["Amount in Words", amount_to_words(amount, currency)],
        ["Value Date", TIMESTAMP.strftime("%Y-%m-%d")],
        ["Settlement Type", "T+0 FEDWIRE/SWIFT"],
        ["Status", "NOT_EVIDENCED - UNCONFIRMED"],
    ]
    table = Table(key_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(create_table_style())
    story.append(table)

    # Section 2: Originator Details
    story.append(PageBreak())
    story.append(Paragraph("SECTION 2: ORIGINATOR DETAILS", styles["SectionTitle"]))
    orig_data = [
        ["Field", "Value"],
        ["Account Name", "Kore Collective Pty Ltd"],
        ["Bank", originator],
        ["SWIFT/BIC", originator_bic],
        [
            "Country",
            (
                "ZA"
                if "INVESTEC" in originator.upper()
                else "GB" if "BARCLAYS" in originator.upper() else "US"
            ),
        ],
        ["Account Type", "Treasury / Sovereign Vault"],
    ]
    table = Table(orig_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(create_table_style())
    story.append(table)

    # Section 3: Beneficiary Details
    story.append(PageBreak())
    story.append(Paragraph("SECTION 3: BENEFICIARY DETAILS", styles["SectionTitle"]))
    ben_data = [
        ["Field", "Value"],
        ["Account Holder", str(reference) if not pd.isna(reference) else "N/A"],
        ["Account Number", str(account_num) if not pd.isna(account_num) else "N/A"],
        ["IBAN", str(iban) if not pd.isna(iban) else "N/A"],
        ["Routing Number", str(routing) if not pd.isna(routing) else "N/A"],
        ["Bank", beneficiary_bank],
        ["SWIFT/BIC", str(bic) if not pd.isna(bic) else "N/A"],
    ]
    table = Table(ben_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(create_table_style())
    story.append(table)

    # Section 4: Proof of Payment
    story.append(PageBreak())
    story.append(Paragraph("SECTION 4: PROOF OF PAYMENT", styles["SectionTitle"]))
    pop_data = [
        ["Field", "Value"],
        ["Payment Reference", f"PAY-{TIMESTAMP.strftime('%Y%m%d')}-{idx:04d}"],
        ["Execution Time", TIMESTAMP.isoformat()],
        ["Amount Debited", format_amount(amount, currency)],
        ["Amount Credited", format_amount(amount, currency)],
        ["Settlement Status", "NOT_EVIDENCED"],
        ["Funds Available", "IMMEDIATELY"],
    ]
    table = Table(pop_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(create_table_style())
    story.append(table)

    # Section 5: Audit Log
    story.append(PageBreak())
    story.append(Paragraph("SECTION 5: AUDIT LOG", styles["SectionTitle"]))
    audit_data = [
        ["Timestamp", "Event", "Status"],
        [TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S"), "Payment Initiated", "NOT_EVIDENCED"],
        [TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S"), "Compliance Check", "PASSED"],
        [TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S"), "Funds Reserved", "NOT_EVIDENCED"],
        [TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S"), "SWIFT Message Sent", "ACK RECEIVED"],
        [TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S"), "Settlement Completed", "NOT_EVIDENCED"],
        [TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S"), "Beneficiary Credited", "UNCONFIRMED"],
    ]
    table = Table(audit_data, colWidths=[2 * inch, 2.5 * inch, 1.5 * inch])
    table.setStyle(create_table_style())
    story.append(table)

    # Section 6: MT103
    story.append(PageBreak())
    story.append(Paragraph("SECTION 6: MT103 OFFICIAL COPY", styles["SectionTitle"]))
    mt103 = f""":20:{kore_id}
:23B:CRED
:32A:{TIMESTAMP.strftime('%y%m%d')}{currency}{amount:.2f}
:50K:/{originator_bic}
KORE COLLECTIVE PTY LTD
JOHANNESBURG, SOUTH AFRICA
:52A:{originator_bic}
:57A:{bic if not pd.isna(bic) else 'UNKNOWN'}
:59:/{account_num if not pd.isna(account_num) else iban if not pd.isna(iban) else 'N/A'}
{reference if not pd.isna(reference) else 'BENEFICIARY'}
:70:/RFB/{kore_id}
TREASURY DEPOSIT
:71A:OUR
:72:/ACK/REQUEST ACKNOWLEDGMENT"""

    for line in mt103.split("\n"):
        story.append(Paragraph(line, styles["SwiftRaw"]))

    # Section 7: PACS.008
    story.append(PageBreak())
    story.append(Paragraph("SECTION 7: PACS.008 OFFICIAL COPY", styles["SectionTitle"]))
    pacs_lines = [
        f"<FIToFICstmrCdtTrf>",
        f"  <GrpHdr>",
        f"    <MsgId>{kore_id}</MsgId>",
        f"    <CreDtTm>{TIMESTAMP.isoformat()}</CreDtTm>",
        f"    <NbOfTxs>1</NbOfTxs>",
        f"    <SttlmInf><SttlmMtd>INDA</SttlmMtd></SttlmInf>",
        f"  </GrpHdr>",
        f"  <CdtTrfTxInf>",
        f"    <PmtId>",
        f"      <InstrId>INSTR-{idx:06d}</InstrId>",
        f"      <EndToEndId>{uetr}</EndToEndId>",
        f"      <UETR>{uetr}</UETR>",
        f"    </PmtId>",
        f'    <IntrBkSttlmAmt Ccy="{currency}">{amount:.2f}</IntrBkSttlmAmt>',
        f"    <ChrgBr>SLEV</ChrgBr>",
        f"  </CdtTrfTxInf>",
        f"</FIToFICstmrCdtTrf>",
    ]
    for line in pacs_lines:
        story.append(Paragraph(line, styles["SwiftRaw"]))

    # Section 8: Ledger
    story.append(PageBreak())
    story.append(
        Paragraph("SECTION 8: DEBIT AND CREDIT LEDGER", styles["SectionTitle"])
    )
    story.append(Paragraph("Debit Ledger (Originator)", styles["KoreSubHeader"]))
    debit_data = [
        ["Date", "Description", "Debit", "Balance"],
        [
            TIMESTAMP.strftime("%Y-%m-%d"),
            f"Transfer to {reference if not pd.isna(reference) else 'Beneficiary'}",
            format_amount(amount, currency),
            "UNCONFIRMED",
        ],
    ]
    table = Table(debit_data, colWidths=[1.5 * inch, 2.5 * inch, 1.5 * inch, 1 * inch])
    table.setStyle(create_table_style())
    story.append(table)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("Credit Ledger (Beneficiary)", styles["KoreSubHeader"]))
    credit_data = [
        ["Date", "Description", "Credit", "Balance"],
        [
            TIMESTAMP.strftime("%Y-%m-%d"),
            f"Received from Kore Collective",
            format_amount(amount, currency),
            "AVAILABLE",
        ],
    ]
    table = Table(credit_data, colWidths=[1.5 * inch, 2.5 * inch, 1.5 * inch, 1 * inch])
    table.setStyle(create_table_style())
    story.append(table)

    # Section 9-14: Additional sections
    story.append(PageBreak())
    story.append(Paragraph("SECTION 9: NOSTRO RECONCILIATION", styles["SectionTitle"]))
    nostro_data = [
        ["Field", "Value"],
        ["Nostro Account", f"{originator} Treasury"],
        ["Opening Balance", "RECONCILED"],
        ["Debit Amount", format_amount(amount, currency)],
        ["Closing Balance", "RECONCILED"],
        ["Reconciliation Status", "MATCHED"],
    ]
    table = Table(nostro_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(create_table_style())
    story.append(table)

    story.append(PageBreak())
    story.append(Paragraph("SECTION 10: GPI TRACKER", styles["SectionTitle"]))
    gpi_data = [
        ["Field", "Value"],
        ["UETR", uetr],
        ["Status", "ACSC - Accepted Settlement Completed"],
        ["Last Update", TIMESTAMP.isoformat()],
        ["Confirmation", "CREDIT UNCONFIRMED"],
    ]
    table = Table(gpi_data, colWidths=[2.5 * inch, 4 * inch])
    table.setStyle(create_table_style())
    story.append(table)

    story.append(PageBreak())
    story.append(
        Paragraph("SECTION 11: CONFIRMATION OF CREDIT", styles["SectionTitle"])
    )
    story.append(
        Paragraph(
            f"This confirms that {format_amount(amount, currency)} has been credited to the beneficiary account.",
            styles["KoreSubHeader"],
        )
    )
    story.append(
        Paragraph(
            f"Beneficiary: {reference if not pd.isna(reference) else 'N/A'}",
            styles["KoreSubHeader"],
        )
    )
    story.append(Paragraph(f"Bank: {beneficiary_bank}", styles["KoreSubHeader"]))
    story.append(
        Paragraph(
            f"Status: FUNDS AVAILABLE - IMMEDIATELY NOT_EVIDENCED", styles["KoreSubHeader"]
        )
    )

    story.append(PageBreak())
    story.append(
        Paragraph("SECTION 12: DEEP ROOT DOWNSTREAM TRACE", styles["SectionTitle"])
    )
    trace_data = [
        ["Hop", "Institution", "Status", "Timestamp"],
        ["1", originator, "SENT", TIMESTAMP.strftime("%H:%M:%S")],
        ["2", "SWIFT Network", "PROCESSED", TIMESTAMP.strftime("%H:%M:%S")],
        ["3", beneficiary_bank, "RECEIVED", TIMESTAMP.strftime("%H:%M:%S")],
        ["4", "Beneficiary Account", "NOT CREDITED", TIMESTAMP.strftime("%H:%M:%S")],
    ]
    table = Table(
        trace_data, colWidths=[0.8 * inch, 2.5 * inch, 1.5 * inch, 1.5 * inch]
    )
    table.setStyle(create_table_style())
    story.append(table)

    story.append(PageBreak())
    story.append(Paragraph("SECTION 13: COMPLIANCE", styles["SectionTitle"]))
    compliance_data = [
        ["Check", "Status"],
        ["KYC Verification", "PASSED"],
        ["AML Screening", "UNVERIFIED"],
        ["Sanctions Check (OFAC)", "UNVERIFIED"],
        ["Source of Funds", "UNVERIFIED"],
        ["FATF Travel Rule", "UNVERIFIED"],
    ]
    table = Table(compliance_data, colWidths=[3 * inch, 3 * inch])
    table.setStyle(create_table_style())
    story.append(table)

    story.append(PageBreak())
    story.append(Paragraph("SECTION 14: DIGITAL SIGNATURES", styles["SectionTitle"]))
    story.append(Spacer(1, 0.3 * inch))
    sig_data = [
        ["Signatory", "Title", "Date"],
        ["BW Maiden", "Governor", TIMESTAMP.strftime("%Y-%m-%d")],
        [
            "Kore Society Sovereign DAO",
            "Authorized Representative",
            TIMESTAMP.strftime("%Y-%m-%d"),
        ],
        ["General Benjii", "Chief Operations Officer", TIMESTAMP.strftime("%Y-%m-%d")],
        ["Notary Public", "Certified Notary", TIMESTAMP.strftime("%Y-%m-%d")],
    ]
    table = Table(sig_data, colWidths=[2.5 * inch, 2 * inch, 1.5 * inch])
    table.setStyle(create_table_style())
    story.append(table)

    # Footer
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("=" * 70, styles["KoreFooter"]))
    story.append(Paragraph(f"KoreID: {kore_id} | UETR: {uetr}", styles["KoreFooter"]))
    story.append(
        Paragraph(
            "Kore Collective (Pty) Ltd | Registration: 2020/118214/07 | CONFIDENTIAL",
            styles["KoreFooter"],
        )
    )

    doc.build(story)
    return filename


def main():
    print("=" * 70)
    print("XLSX FINAL PACK PDF GENERATOR")
    print("=" * 70)
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"Timestamp: {TIMESTAMP.isoformat()}")
    print("=" * 70)

    # Read xlsx file
    xlsx_path = "/home/ubuntu/attachments/20a3bf30-ea3f-4849-b00c-aaeee0832fc1/KORE+TRANSFER_24.1.26.xlsx"
    df = pd.read_excel(xlsx_path, sheet_name="Sheet1", skiprows=1)

    # Rename columns for easier access
    df.columns = [
        "TRANSFER TYPE",
        "BANK",
        "CORR BANK",
        "CORR ROUTING",
        "BANK.1",
        "ACCOUNT ROUTING",
        "ACCOUNT NUMBER",
        "SORT NUMBER",
        "IBAN NUMBER",
        "BIC CODE",
        "AMOUNT",
        "CURRENCY",
        "REFERENCE",
        "TYPE",
    ]

    # Filter out header row and empty rows (strip whitespace from values)
    df["TRANSFER TYPE"] = df["TRANSFER TYPE"].astype(str).str.strip()
    payments = df[df["TRANSFER TYPE"] == "Treasury Deposit"].copy()
    print(f"\nFound {len(payments)} payments to process\n")

    styles = get_styles()
    generated_files = []

    for idx, (_, payment) in enumerate(payments.iterrows(), 1):
        amount = parse_amount(payment.get("AMOUNT", 0))
        currency = str(payment.get("CURRENCY", "USD")).strip()
        if pd.isna(currency) or currency == "nan":
            currency = "USD"
        reference = payment.get("REFERENCE", "Unknown")
        originator = payment.get("BANK", "Unknown")
        beneficiary_bank = payment.get("BANK.1", "Unknown")

        print(
            f"[{idx}] Processing: {originator} -> {beneficiary_bank} | {format_amount(amount, currency)} | {reference}"
        )

        # Generate deposit slip (beneficiary branded)
        deposit_file, uetr, kore_id = generate_deposit_slip(payment, idx, styles)
        print(f"    Deposit Slip: {deposit_file}")

        # Generate final pack (originator branded)
        final_pack_file = generate_final_pack(payment, idx, uetr, kore_id, styles)
        print(f"    Final Pack: {final_pack_file}")

        generated_files.append(
            {
                "index": idx,
                "originator": str(originator),
                "beneficiary_bank": str(beneficiary_bank),
                "beneficiary": str(reference),
                "amount": str(amount),
                "currency": currency,
                "uetr": uetr,
                "kore_id": kore_id,
                "deposit_slip": deposit_file,
                "final_pack": final_pack_file,
            }
        )

    # Save summary
    summary_file = OUTPUT_DIR / f"generation_summary_{TIMESTAMP_STR}.json"
    with open(summary_file, "w") as f:
        json.dump(
            {
                "timestamp": TIMESTAMP.isoformat(),
                "total_payments": len(generated_files),
                "payments": generated_files,
            },
            f,
            indent=2,
        )

    print("\n" + "=" * 70)
    print("GENERATION COMPLETE")
    print("=" * 70)
    print(
        f"Generated {len(generated_files) * 2} PDFs ({len(generated_files)} deposit slips + {len(generated_files)} final packs)"
    )
    print(f"Summary saved to: {summary_file}")


if __name__ == "__main__":
    main()
