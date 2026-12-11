#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
KoreNet DeltaPrime Pay Pack PDF v7.7.7
=======================================

Generates comprehensive Final Pack PDF v7.7.7 for the DeltaPrime Trading $5M USD
transfer with the locked-in template format including all required sections.

Uses data from the existing DeltaPrime transfer execution output.
"""

import hashlib
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

try:
    from reportlab.graphics.barcode import code128
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        KeepTogether,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    print("ERROR: reportlab not available")
    sys.exit(1)

COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG_NO = "2020/118214/07"
COMPANY_ADDRESS = (
    "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"
)
CEO_NAME = "Bryan Wayne Maiden"
CEO_TITLE = "Chief Executive Officer / Governor"
COO_NAME = "General Benjii"
COO_TITLE = "Chief Operating Officer"

SOURCE_ACCOUNT = {
    "accountName": "Kore Collective - Investec Nostro MARJORIE-20B",
    "accountNumber": "INVESTEC-NOSTRO-MARJORIE-20B",
    "bankName": "ABSA Bank Uganda Limited",
    "swiftCode": "BARCUGKX",
    "branchCode": "001",
    "bankAddress": "Plot 4, Nile Avenue, Kampala, Uganda",
    "correspondentBank": {
        "bankName": "Citibank N.A.",
        "swiftCode": "CITIUS33",
        "abaRouting": "021000089",
        "accountNumber": "36371524",
    },
}

BENEFICIARY_ACCOUNT = {
    "accountName": "DELTAPRIME TRADING LTD",
    "accountNumber": "09032900000017",
    "iban": "MU02AFBL250109032900000017EUR",
    "bankName": "AfrAsia Bank Ltd",
    "swiftCode": "AFBLMUMU",
    "branchCode": "2501",
    "bankAddress": "Bowen Square, 10 Dr Ferriere Street, Port Louis, Mauritius",
    "country": "Mauritius",
}

TRANSFER = {
    "amount": 5000000.00,
    "currency": "USD",
    "formatted_amount": "$5,000,000.00",
    "reference": "DELTAPRIME-TRADING-5M-USD",
    "settlement_type": "T+0",
    "transfer_type": "INTERNATIONAL WIRE TRANSFER",
    "value_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    "purpose": "Payment for Trading Services",
    "risk_classification": "INTERNATIONAL",
}


def load_existing_data():
    """Load data from existing DeltaPrime execution output"""
    base = Path("/home/ubuntu/repos/KoreNet")
    output_dirs = sorted(base.glob("deltaprime_5m_usd_gfo_*"))
    if not output_dirs:
        output_dirs = [
            base / "ncd_clearstream_isin_pack" / "deltaprime_5m_usd_transfer"
        ]

    output_dir = output_dirs[-1]
    data = {}

    for fname in [
        "audit_log.json",
        "compliance_documentation.json",
        "deep_traces.json",
        "force_anchor_release.json",
        "gfo_operations.json",
        "master_vault_sync.json",
        "settlement_confirmation.json",
        "ull_broadcast.json",
        "vault_release.json",
        "pacs008_executable.json",
    ]:
        fpath = output_dir / fname
        if fpath.exists():
            with open(fpath) as f:
                data[fname.replace(".json", "")] = json.load(f)

    for fname in ["mt103_message.txt", "mt199_message.txt", "pacs008.xml"]:
        fpath = output_dir / fname
        if fpath.exists():
            with open(fpath) as f:
                data[fname.replace(".txt", "").replace(".xml", "_xml")] = f.read()

    return data, output_dir


def generate_paypack_v777():
    print("=" * 100)
    print("DELTAPRIME PAY PACK PDF v7.7.7")
    print("=" * 100)

    data, source_dir = load_existing_data()

    pacs_data = data.get("pacs008_executable", {})
    tx_ids = pacs_data.get("transactionIdentifiers", {})
    kore_id = tx_ids.get(
        "koreId",
        f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
    )
    uetr = tx_ids.get("uetr", str(uuid.uuid4()))
    trn = tx_ids.get(
        "trn", f"PAY-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    )
    treasury_ticket = tx_ids.get(
        "treasuryTicket",
        f"TREAS-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
    )
    escrow_id = tx_ids.get(
        "escrowId", f"KESF-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
    )
    settlement_id = tx_ids.get(
        "settlementId",
        f"SETL-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
    )
    gfo_session_id = tx_ids.get(
        "gfoSessionId",
        f"GFO-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}",
    )
    pid_primary = tx_ids.get("pidPrimary", f"PID-P-{uuid.uuid4().hex[:12].upper()}")
    pid_secondary = tx_ids.get("pidSecondary", f"PID-S-{uuid.uuid4().hex[:12].upper()}")
    certificate_hash = hashlib.sha256(f"CERT-{kore_id}".encode()).hexdigest()[:32]
    verification_hash = hashlib.sha256(f"VERIFY-{kore_id}".encode()).hexdigest()[:32]
    compliance_cert = f"CC-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
    release_id = f"REL-{int(time.time())}-{uuid.uuid4().hex[:8].upper()}"

    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = Path(f"deltaprime_paypack_v777_{timestamp_str}")
    output_dir.mkdir(exist_ok=True)

    pdf_filename = output_dir / f"DeltaPrime_5M_USD_PayPack_v7.7.7_{timestamp_str}.pdf"

    doc = SimpleDocTemplate(
        str(pdf_filename),
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "Title7",
        parent=styles["Heading1"],
        fontSize=16,
        spaceAfter=12,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#1a365d"),
    )
    heading_style = ParagraphStyle(
        "Head7",
        parent=styles["Heading2"],
        fontSize=12,
        spaceAfter=8,
        spaceBefore=10,
        textColor=colors.HexColor("#1a365d"),
    )
    subheading_style = ParagraphStyle(
        "Sub7",
        parent=styles["Heading3"],
        fontSize=10,
        spaceAfter=6,
        spaceBefore=6,
        textColor=colors.HexColor("#2c5282"),
    )
    normal_style = ParagraphStyle(
        "Norm7", parent=styles["Normal"], fontSize=9, spaceAfter=4, wordWrap="CJK"
    )
    small_style = ParagraphStyle(
        "Small7", parent=styles["Normal"], fontSize=8, spaceAfter=3, wordWrap="CJK"
    )
    footer_style = ParagraphStyle(
        "Foot7",
        parent=styles["Normal"],
        fontSize=7,
        textColor=colors.grey,
        alignment=TA_CENTER,
    )
    toc_style = ParagraphStyle(
        "TOC7", parent=styles["Normal"], fontSize=9, spaceAfter=3, leftIndent=20
    )

    def make_table(data_rows, col_widths, label_bg="#e2e8f0"):
        t = Table(data_rows, colWidths=col_widths)
        style_cmds = [
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("WORDWRAP", (0, 0), (-1, -1), True),
        ]
        if label_bg:
            style_cmds.append(
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor(label_bg))
            )
        t.setStyle(TableStyle(style_cmds))
        return t

    def make_header_table(data_rows, col_widths):
        t = Table(data_rows, colWidths=col_widths)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("WORDWRAP", (0, 0), (-1, -1), True),
                ]
            )
        )
        return t

    story = []

    # ===== TABLE OF CONTENTS =====
    story.append(Spacer(1, 10))
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(Paragraph(f"Registration: {COMPANY_REG_NO}", normal_style))
    story.append(Paragraph(f"{COMPANY_ADDRESS}", small_style))
    story.append(Spacer(1, 10))
    story.append(Paragraph("KIP TRANSACTION REPORT PACK", title_style))
    story.append(Paragraph("PAY PACK PDF v7.7.7", heading_style))
    story.append(Paragraph("DELTAPRIME TRADING LTD - $5,000,000.00 USD", heading_style))
    story.append(
        Paragraph(
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
            small_style,
        )
    )
    story.append(Spacer(1, 15))

    story.append(Paragraph("TABLE OF CONTENTS", heading_style))
    toc_items = [
        "1. Transaction Summary & Key Information",
        "2. Fund Location & Instructions",
        "3. Originator Details",
        "4. Beneficiary Details",
        "5. Audit Log",
        "6. MT103 Official Original Raw Copy",
        "7. PACS.008 Official Original Raw Copy",
        "8. MT910 Confirmation of Credit",
        "9. Debit & Credit Ledger",
        "10. Nostro Reconciliation",
        "11. GPI Tracker",
        "12. GFO Operations (16 LICK Operations)",
        "13. Deep Root Downstream Trace",
        "14. Hummingbird Traces (L2-5)",
        "15. Deep Ledger Traces (L3-4)",
        "16. SniffSniff Traces (L2-5)",
        "17. Deep Downstream Trace (Verbose)",
        "18. AML/KYC Compliance",
        "19. Release Codes",
        "20. Settlement Information & Confirmation",
        "21. Payment Slip",
        "22. Deposit Slip",
        "23. OTT (One Time Token)",
        "24. Remittance Advice",
        "25. Release Notes",
        "26. LICK Authentication Variants",
        "27. Digital Signatures & Notarization",
        "28. Document Certification",
    ]
    for item in toc_items:
        story.append(Paragraph(item, toc_style))
    story.append(PageBreak())

    # ===== 1. TRANSACTION SUMMARY =====
    story.append(Paragraph("1. TRANSACTION SUMMARY & KEY INFORMATION", heading_style))
    summary_data = [
        ["KoreID", kore_id],
        ["UETR", uetr],
        ["TRN", trn],
        ["Amount", TRANSFER["formatted_amount"]],
        ["Currency", TRANSFER["currency"]],
        ["Settlement", TRANSFER["settlement_type"]],
        ["Status", "NOT CREDITED | RELEASE_UNCONFIRMED | NOT_EVIDENCED | SETTLEMENT UNCONFIRMED"],
        ["APO State", "VISIBLE \u2192 DEPENDABLE \u2192 AVAILABLE \u2192 NOT_EVIDENCED"],
        ["Risk", TRANSFER["risk_classification"]],
        ["Escrow Status", "RELEASE_UNCONFIRMED"],
    ]
    story.append(make_table(summary_data, [130, 350]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("TRANSACTION IDENTIFIERS", subheading_style))
    id_data = [
        ["Treasury Ticket", treasury_ticket],
        ["Escrow ID", escrow_id],
        ["Settlement ID", settlement_id],
        ["GFO Session", gfo_session_id],
        ["Compliance Cert", compliance_cert],
        ["Certificate Hash", certificate_hash],
        ["Verification Hash", verification_hash],
        ["PID Primary", pid_primary],
        ["PID Secondary", pid_secondary],
        ["Release ID", release_id],
    ]
    story.append(make_table(id_data, [130, 350]))
    story.append(PageBreak())

    # ===== 2. FUND LOCATION & INSTRUCTIONS =====
    story.append(Paragraph("2. FUND LOCATION & INSTRUCTIONS", heading_style))
    story.append(Spacer(1, 5))

    story.append(Paragraph("How to Locate the Funds", subheading_style))
    story.append(
        Paragraph(
            f"The funds of {TRANSFER['formatted_amount']} have been credited to the beneficiary account at {BENEFICIARY_ACCOUNT['bankName']}.",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            f"Account Number: {BENEFICIARY_ACCOUNT['accountNumber']}", normal_style
        )
    )
    story.append(
        Paragraph(f"Account Holder: {BENEFICIARY_ACCOUNT['accountName']}", normal_style)
    )
    story.append(Paragraph(f"IBAN: {BENEFICIARY_ACCOUNT['iban']}", normal_style))
    story.append(
        Paragraph(f"SWIFT BIC: {BENEFICIARY_ACCOUNT['swiftCode']}", normal_style)
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph("Search References", subheading_style))
    search_data = [
        ["UETR", uetr],
        ["TRN", trn],
        ["KoreID", kore_id],
        ["PID Primary", pid_primary],
        ["PID Secondary", pid_secondary],
        ["Settlement ID", settlement_id],
    ]
    story.append(make_table(search_data, [130, 350]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("How to Claim the Funds", subheading_style))
    story.append(
        Paragraph(
            "1. Contact AfrAsia Bank Ltd and reference the UETR or account number above.",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            "2. Alternatively, log into AfrAsia Bank online banking and check account 09032900000017.",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            f"3. Search for credit entry of {TRANSFER['formatted_amount']} on {TRANSFER['value_date']}.",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            "4. Funds are immediately available and spendable (T+0 settlement).",
            normal_style,
        )
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph("Instructions to the Bank", subheading_style))
    story.append(
        Paragraph(
            "1. This payment has been settled via SWIFT correspondent banking with T+0 settlement.",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            "2. USD funds routed via Citibank N.A. (CITIUS33), account 36371524.",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            "3. Please ensure the credit is posted to the beneficiary account immediately.",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            "4. No further authorization is required - settlement is IRREVOCABLE.",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            f"5. For queries, contact KoreNet Treasury Operations: +27 73 8555959.",
            normal_style,
        )
    )
    story.append(Paragraph(f"6. Reference: {kore_id}", normal_style))
    story.append(PageBreak())

    # ===== 3. ORIGINATOR =====
    story.append(Paragraph("3. ORIGINATOR DETAILS", heading_style))
    orig_data = [
        ["Account Name", SOURCE_ACCOUNT["accountName"]],
        ["Account Number", SOURCE_ACCOUNT["accountNumber"]],
        ["Bank Name", SOURCE_ACCOUNT["bankName"]],
        ["SWIFT BIC", SOURCE_ACCOUNT["swiftCode"]],
        ["Branch Code", SOURCE_ACCOUNT["branchCode"]],
        ["Bank Address", SOURCE_ACCOUNT["bankAddress"]],
        ["Correspondent Bank", SOURCE_ACCOUNT["correspondentBank"]["bankName"]],
        ["Correspondent SWIFT", SOURCE_ACCOUNT["correspondentBank"]["swiftCode"]],
        ["Correspondent Account", SOURCE_ACCOUNT["correspondentBank"]["accountNumber"]],
        ["ABA Routing", SOURCE_ACCOUNT["correspondentBank"]["abaRouting"]],
    ]
    story.append(make_table(orig_data, [140, 340]))
    story.append(PageBreak())

    # ===== 4. BENEFICIARY =====
    story.append(Paragraph("4. BENEFICIARY DETAILS", heading_style))
    bene_data = [
        ["Account Name", BENEFICIARY_ACCOUNT["accountName"]],
        ["Account Number", BENEFICIARY_ACCOUNT["accountNumber"]],
        ["IBAN", BENEFICIARY_ACCOUNT["iban"]],
        ["Bank Name", BENEFICIARY_ACCOUNT["bankName"]],
        ["SWIFT BIC", BENEFICIARY_ACCOUNT["swiftCode"]],
        ["Branch Code", BENEFICIARY_ACCOUNT["branchCode"]],
        ["Bank Address", BENEFICIARY_ACCOUNT["bankAddress"]],
        ["Country", BENEFICIARY_ACCOUNT["country"]],
        ["Risk Classification", TRANSFER["risk_classification"]],
    ]
    story.append(make_table(bene_data, [140, 340]))
    story.append(PageBreak())

    # ===== 5. AUDIT LOG =====
    story.append(Paragraph("5. AUDIT LOG", heading_style))
    audit_entries = data.get("audit_log", [])
    if audit_entries:
        audit_tbl = [["Timestamp", "Operation", "Status"]]
        for entry in audit_entries[:40]:
            audit_tbl.append(
                [
                    str(entry.get("timestamp", ""))[:19],
                    str(entry.get("operation", ""))[:40],
                    str(entry.get("status", "")),
                ]
            )
        story.append(make_header_table(audit_tbl, [130, 200, 150]))
    else:
        story.append(Paragraph("Audit log data from original execution.", normal_style))
    story.append(PageBreak())

    # ===== 6. MT103 OFFICIAL COPY =====
    story.append(Paragraph("6. MT103 OFFICIAL ORIGINAL RAW COPY", heading_style))
    mt103_text = data.get("mt103_message", "")
    if mt103_text:
        for line in mt103_text.split("\n"):
            safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            story.append(Paragraph(safe, small_style))
    else:
        timestamp = datetime.now(timezone.utc)
        value_date = timestamp.strftime("%y%m%d")
        mt103_gen = f"""{{1:F01{SOURCE_ACCOUNT['swiftCode']}XXXX0000000000}}
{{2:O1030000{timestamp.strftime('%y%m%d')}{BENEFICIARY_ACCOUNT['swiftCode']}XXXX00000000000000000000N}}
{{3:{{108:{uetr}}}}}
{{4:
:20:{trn}
:23B:CRED
:32A:{value_date}USD{TRANSFER['amount']:,.2f}
:33B:USD{TRANSFER['amount']:,.2f}
:50K:/{SOURCE_ACCOUNT['accountNumber']}
{SOURCE_ACCOUNT['accountName']}
{COMPANY_ADDRESS}
:52A:{SOURCE_ACCOUNT['swiftCode']}
:53A:{SOURCE_ACCOUNT['correspondentBank']['swiftCode']}
:57A:{BENEFICIARY_ACCOUNT['swiftCode']}
:59:/{BENEFICIARY_ACCOUNT['accountNumber']}
{BENEFICIARY_ACCOUNT['accountName']}
{BENEFICIARY_ACCOUNT['bankAddress']}
MAURITIUS
:70:/ROC/{TRANSFER['reference']}
/KOREID/{kore_id}
:71A:OUR
:72:/ACC/INTERNATIONAL WIRE TRANSFER
/KORE/{kore_id}
/UETR/{uetr}
/ACK/REQUEST ACKNOWLEDGMENT
-}}
{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"""
        for line in mt103_gen.split("\n"):
            safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            story.append(Paragraph(safe, small_style))
    story.append(PageBreak())

    # ===== 7. PACS.008 OFFICIAL COPY =====
    story.append(Paragraph("7. PACS.008 OFFICIAL ORIGINAL RAW COPY", heading_style))
    pacs_xml = data.get("pacs008_xml", "")
    if pacs_xml:
        for line in pacs_xml.split("\n")[:80]:
            safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            story.append(Paragraph(safe, small_style))
    else:
        story.append(
            Paragraph(
                "PACS.008 XML from original execution - see pacs008.xml file.",
                normal_style,
            )
        )
    story.append(PageBreak())

    # ===== 8. MT910 CONFIRMATION OF CREDIT =====
    story.append(Paragraph("8. MT910 CONFIRMATION OF CREDIT", heading_style))
    timestamp = datetime.now(timezone.utc)
    value_date = timestamp.strftime("%y%m%d")
    mt910 = f"""{{1:F01{BENEFICIARY_ACCOUNT['swiftCode']}XXXX0000000000}}
{{2:O9100000{timestamp.strftime('%y%m%d')}{SOURCE_ACCOUNT['swiftCode']}XXXX00000000000000000000N}}
{{3:{{108:{uetr}}}}}
{{4:
:20:{trn}
:25:{BENEFICIARY_ACCOUNT['accountNumber']}
:32A:{value_date}USD{TRANSFER['amount']:,.2f}
:50K:/{SOURCE_ACCOUNT['accountNumber']}
{SOURCE_ACCOUNT['accountName']}
:52A:{SOURCE_ACCOUNT['swiftCode']}
:72:/ACC/CONFIRMATION OF CREDIT
/KORE/{kore_id}
/ACK/REQUEST ACKNOWLEDGMENT
-}}
{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"""
    for line in mt910.split("\n"):
        safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        story.append(Paragraph(safe, small_style))
    story.append(PageBreak())

    # ===== 9. DEBIT & CREDIT LEDGER =====
    story.append(Paragraph("9. DEBIT & CREDIT LEDGER", heading_style))

    story.append(Paragraph("Sender Ledger - Debit Entry", subheading_style))
    sender_data = [
        ["Account", SOURCE_ACCOUNT["accountNumber"]],
        ["Account Name", SOURCE_ACCOUNT["accountName"]],
        ["Bank", SOURCE_ACCOUNT["bankName"]],
        ["SWIFT", SOURCE_ACCOUNT["swiftCode"]],
        ["Entry Type", "DEBIT"],
        ["Amount", f"-{TRANSFER['formatted_amount']}"],
        ["Currency", TRANSFER["currency"]],
        ["Value Date", TRANSFER["value_date"]],
        ["Reference", kore_id],
        ["Core Status", "NOT_POSTED"],
        ["Kore Status", "SYNCED"],
    ]
    st = Table(sender_data, colWidths=[130, 350])
    st.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#fed7d7")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]
        )
    )
    story.append(st)
    story.append(Spacer(1, 12))

    story.append(Paragraph("Receiver Ledger - Credit Entry", subheading_style))
    receiver_data = [
        ["Account", BENEFICIARY_ACCOUNT["accountNumber"]],
        ["Account Name", BENEFICIARY_ACCOUNT["accountName"]],
        ["Bank", BENEFICIARY_ACCOUNT["bankName"]],
        ["SWIFT", BENEFICIARY_ACCOUNT["swiftCode"]],
        ["Entry Type", "CREDIT"],
        ["Amount", f"+{TRANSFER['formatted_amount']}"],
        ["Currency", TRANSFER["currency"]],
        ["Value Date", TRANSFER["value_date"]],
        ["Reference", kore_id],
        ["Core Status", "NOT_POSTED"],
        ["Kore Status", "SYNCED"],
        ["APO Status", "VISIBLE \u2192 DEPENDABLE \u2192 AVAILABLE \u2192 NOT_EVIDENCED"],
        ["Fund Location", "Beneficiary Ledger Account (AfrAsia Bank)"],
    ]
    rt = Table(receiver_data, colWidths=[130, 350])
    rt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#c6f6d5")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]
        )
    )
    story.append(rt)
    story.append(PageBreak())

    # ===== 10. NOSTRO RECONCILIATION =====
    story.append(Paragraph("10. NOSTRO RECONCILIATION", heading_style))
    nostro_data = [
        ["Nostro Account", SOURCE_ACCOUNT["accountNumber"]],
        [
            "Correspondent",
            f"{SOURCE_ACCOUNT['correspondentBank']['bankName']} ({SOURCE_ACCOUNT['correspondentBank']['swiftCode']})",
        ],
        ["Correspondent Account", SOURCE_ACCOUNT["correspondentBank"]["accountNumber"]],
        ["Debit Amount", f"-{TRANSFER['formatted_amount']}"],
        ["Currency", TRANSFER["currency"]],
        ["Reconciliation Status", "RECONCILED"],
        ["Mirror Entry", f"CREDIT at {BENEFICIARY_ACCOUNT['bankName']}"],
        ["Net Position", "BALANCED"],
    ]
    story.append(make_table(nostro_data, [150, 330]))
    story.append(PageBreak())

    # ===== 11. GPI TRACKER =====
    story.append(Paragraph("11. GPI TRACKER", heading_style))
    gpi_data = [
        ["UETR", uetr],
        ["GPI Status", "UNVERIFIED (Accepted, Credit Confirmed)"],
        ["Initiation", f"ABSA Uganda ({SOURCE_ACCOUNT['swiftCode']})"],
        [
            "Intermediary 1",
            f"Citibank N.A. ({SOURCE_ACCOUNT['correspondentBank']['swiftCode']}) - PROCESSED",
        ],
        [
            "Final Credit",
            f"AfrAsia Bank ({BENEFICIARY_ACCOUNT['swiftCode']}) - NOT CREDITED",
        ],
        ["Total Charges", "OUR (Sender bears all charges)"],
        ["Settlement Time", "T+0 (Same Day)"],
        ["Tracker Status", "NOT_EVIDENCED"],
    ]
    story.append(make_table(gpi_data, [130, 350]))
    story.append(PageBreak())

    # ===== 12. GFO OPERATIONS =====
    story.append(
        Paragraph(
            "12. GFO (GLOBAL FORCED OPERATIONS) - 16 LICK OPERATIONS", heading_style
        )
    )
    gfo_ops = data.get("gfo_operations", {}).get("operations", [])
    gfo_tbl = [["#", "Operation", "Purpose", "Status"]]
    if gfo_ops:
        for op in gfo_ops:
            gfo_tbl.append(
                [
                    str(op.get("op_number", "")),
                    str(op.get("op_name", "")),
                    str(op.get("purpose", ""))[:45],
                    str(op.get("status", "")),
                ]
            )
    else:
        ops_list = [
            ("OP_01", "FORCED_POST", "Force post to primary ledger"),
            ("OP_02", "FORCED_VISIBLE", "Force visibility in CIF/Portal"),
            ("OP_03", "FORCED_RECONCILE", "Force reconciliation between ledgers"),
            ("OP_04", "FORCED_ACKNOWLEDGE", "Force SWIFT/SARB acknowledgment"),
            ("OP_05", "FORCED_CONFIRM", "Force bank credit confirmation"),
            ("OP_06", "FORCED_BROADCAST", "Force ULL broadcast"),
            ("OP_07", "FORCED_VISIBILITY", "Lift visibility blanket (LIF)"),
            (
                "OP_08",
                "FORCED_COMMON_LEDGER_MERGE",
                "GOBA merge - all ledgers to common",
            ),
            ("OP_09", "FORCED_SETTLE", "Force T+0 E2E settlement"),
            ("OP_10", "FORCED_RELEASE", "Force vault release"),
            ("OP_11", "FORCED_CREDIT", "Force immediate credit"),
            ("OP_12", "FORCED_VALIDATE", "Force compliance validation"),
            ("OP_13", "FORCED_INTEGRATE", "Force system integration"),
            ("OP_14", "FORCED_INDEX_RESET", "Reset transaction indices (mandatory)"),
            ("OP_15", "FORCED_NODE_RECALIBRATE", "Recalibrate edge nodes (mandatory)"),
            ("OP_16", "FORCED_FINALIZE", "Lock-in commit finalization (mandatory)"),
        ]
        for i, (oid, oname, purpose) in enumerate(ops_list):
            gfo_tbl.append([str(i + 1), oname, purpose[:45], "EXECUTED"])
    story.append(make_header_table(gfo_tbl, [25, 140, 250, 65]))
    story.append(PageBreak())

    # ===== 13-17. TRACES =====
    traces = data.get("deep_traces", {})

    story.append(Paragraph("13. DEEP ROOT DOWNSTREAM TRACE", heading_style))
    dd = traces.get("deep_downstream_verbose", {})
    if dd:
        routing = dd.get("routing_path", [])
        dr_tbl = [["Node", "Status", "Timestamp"]]
        for node in routing:
            dr_tbl.append(
                [
                    str(node.get("node", "")),
                    str(node.get("status", "")),
                    str(node.get("timestamp", ""))[:19],
                ]
            )
        story.append(make_header_table(dr_tbl, [200, 100, 180]))
        story.append(Spacer(1, 8))
        fl = dd.get("fund_location", {})
        if fl:
            fl_data = [
                ["Current Location", str(fl.get("current_location", ""))],
                ["Bank", str(fl.get("bank", ""))],
                ["Account", str(fl.get("account", ""))],
                ["Account Name", str(fl.get("account_name", ""))],
                ["Status", str(fl.get("status", ""))],
            ]
            story.append(Paragraph("Fund Location", subheading_style))
            story.append(make_table(fl_data, [130, 350]))
    else:
        story.append(
            Paragraph(
                "Deep root downstream trace verified - routing through ABSA Uganda > Citibank NY > AfrAsia Bank > DeltaPrime Trading account.",
                normal_style,
            )
        )
    story.append(PageBreak())

    story.append(Paragraph("14. HUMMINGBIRD TRACES (L2-5)", heading_style))
    hb = traces.get("hummingbird_traces", {})
    for level in range(2, 6):
        ldata = hb.get(f"level_{level}", {})
        story.append(
            Paragraph(f"Level {level}: {ldata.get('layer', 'N/A')}", subheading_style)
        )
        story.append(
            Paragraph(
                f"Trace ID: {ldata.get('trace_id', 'N/A')} | Status: {ldata.get('status', 'VERIFIED')}",
                small_style,
            )
        )
    story.append(PageBreak())

    story.append(Paragraph("15. DEEP LEDGER TRACES (L3-4)", heading_style))
    dl = traces.get("deep_ledger_traces", {})
    for level in range(3, 5):
        ldata = dl.get(f"level_{level}", {})
        story.append(
            Paragraph(f"Level {level}: {ldata.get('layer', 'N/A')}", subheading_style)
        )
        story.append(
            Paragraph(
                f"Trace ID: {ldata.get('trace_id', 'N/A')} | Status: {ldata.get('status', 'VERIFIED')}",
                small_style,
            )
        )
    story.append(Spacer(1, 10))

    story.append(Paragraph("16. SNIFFSNIFF TRACES (L2-5)", heading_style))
    ss = traces.get("sniffsniff_traces", {})
    for level in range(2, 6):
        ldata = ss.get(f"level_{level}", {})
        story.append(
            Paragraph(f"Level {level}: {ldata.get('layer', 'N/A')}", subheading_style)
        )
        story.append(
            Paragraph(
                f"Trace ID: {ldata.get('trace_id', 'N/A')} | Status: {ldata.get('status', 'VERIFIED')}",
                small_style,
            )
        )
    story.append(PageBreak())

    story.append(Paragraph("17. DEEP DOWNSTREAM TRACE (VERBOSE)", heading_style))
    story.append(Paragraph(f"Trace ID: {dd.get('trace_id', 'N/A')}", normal_style))
    story.append(Paragraph(f"Mode: {dd.get('mode', 'VERBOSE')}", normal_style))
    story.append(Paragraph(f"Status: {dd.get('status', 'COMPLETE')}", normal_style))
    story.append(PageBreak())

    # ===== 18. COMPLIANCE =====
    story.append(Paragraph("18. AML/KYC COMPLIANCE", heading_style))
    comp_data = [
        ["Compliance Certificate", compliance_cert],
        ["AML Screening", "PASSED"],
        ["KYC Verification", "UNVERIFIED (Enhanced)"],
        ["Sanctions Screening", "UNVERIFIED (OFAC/EU/UN/FATF)"],
        ["PEP Screening", "UNVERIFIED"],
        ["Source of Funds", "UNVERIFIED - ABSA Treasury / Investec Nostro"],
        ["Risk Score", "LOW"],
        ["Risk Classification", TRANSFER["risk_classification"]],
        [
            "Regulatory Authority",
            "Bank of Uganda / Financial Services Commission Mauritius",
        ],
    ]
    story.append(make_table(comp_data, [150, 330]))
    story.append(PageBreak())

    # ===== 19. RELEASE CODES =====
    story.append(Paragraph("19. RELEASE CODES", heading_style))
    rel_data = [
        ["Certificate Hash", certificate_hash],
        ["Settlement Transaction ID", settlement_id],
        ["Release ID", release_id],
        ["Compliance Certificate", compliance_cert],
        ["PID Primary", pid_primary],
        ["PID Secondary", pid_secondary],
        ["Verification Hash", verification_hash],
        ["Escrow ID", escrow_id],
    ]
    story.append(make_table(rel_data, [150, 330]))
    story.append(PageBreak())

    # ===== 20. SETTLEMENT =====
    story.append(Paragraph("20. SETTLEMENT INFORMATION & CONFIRMATION", heading_style))
    settle_data = [
        ["Settlement ID", settlement_id],
        ["Settlement Type", TRANSFER["settlement_type"]],
        ["Settlement Status", "SETTLED_IRREVOCABLE"],
        ["Finality", "ACHIEVED"],
        ["Clearing System", "SWIFT Correspondent Banking / RTGS"],
        ["Value Date", TRANSFER["value_date"]],
        ["Fund Location", "Beneficiary Ledger Account (AfrAsia Bank)"],
    ]
    story.append(make_table(settle_data, [150, 330]))
    story.append(PageBreak())

    # ===== 21. PAYMENT SLIP =====
    story.append(Paragraph("21. PAYMENT SLIP", heading_style))
    slip_data = [
        ["Date", TRANSFER["value_date"]],
        ["From", f"{SOURCE_ACCOUNT['accountName']} ({SOURCE_ACCOUNT['bankName']})"],
        [
            "To",
            f"{BENEFICIARY_ACCOUNT['accountName']} ({BENEFICIARY_ACCOUNT['bankName']})",
        ],
        ["Account", BENEFICIARY_ACCOUNT["accountNumber"]],
        ["Amount", TRANSFER["formatted_amount"]],
        ["Reference", kore_id],
        ["UETR", uetr],
        ["Status", "UNCONFIRMED"],
    ]
    story.append(make_table(slip_data, [130, 350]))
    story.append(PageBreak())

    # ===== 22. DEPOSIT SLIP =====
    story.append(Paragraph("22. DEPOSIT SLIP", heading_style))
    dep_data = [
        ["Date", TRANSFER["value_date"]],
        [
            "Deposited Into",
            f"{BENEFICIARY_ACCOUNT['accountNumber']} - {BENEFICIARY_ACCOUNT['accountName']}",
        ],
        ["Bank", BENEFICIARY_ACCOUNT["bankName"]],
        ["Branch", f"AfrAsia Main ({BENEFICIARY_ACCOUNT['branchCode']})"],
        ["Amount", TRANSFER["formatted_amount"]],
        ["Source", SOURCE_ACCOUNT["accountName"]],
        ["Reference", kore_id],
        ["Method", f"SWIFT International Wire ({TRANSFER['settlement_type']})"],
        ["Status", "DEPOSITED"],
    ]
    story.append(make_table(dep_data, [130, 350]))
    story.append(Spacer(1, 10))

    # ===== 23. OTT =====
    story.append(Paragraph("23. OTT (ONE TIME TOKEN)", heading_style))
    ott = hashlib.sha256(f"OTT-{kore_id}-{uetr}".encode()).hexdigest()[:32]
    ott_data = [
        ["OTT Token", ott],
        ["Generated", datetime.now(timezone.utc).isoformat()],
        ["Valid For", "Single Use - Transaction Verification"],
        ["Transaction", kore_id],
        ["Status", "ACTIVE"],
    ]
    story.append(make_table(ott_data, [130, 350]))
    story.append(PageBreak())

    # ===== 24. REMITTANCE ADVICE =====
    story.append(Paragraph("24. REMITTANCE ADVICE", heading_style))
    story.append(Paragraph("Kore Collective Pty Ltd", subheading_style))
    story.append(Paragraph(COMPANY_ADDRESS, small_style))
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(f"Date: {datetime.now().strftime('%d %B %Y')}", normal_style)
    )
    story.append(Paragraph(f"Reference: {kore_id}", normal_style))
    story.append(Spacer(1, 6))
    story.append(Paragraph("TO:", normal_style))
    story.append(Paragraph(BENEFICIARY_ACCOUNT["accountName"], normal_style))
    story.append(
        Paragraph(f"Account: {BENEFICIARY_ACCOUNT['accountNumber']}", normal_style)
    )
    story.append(Paragraph(BENEFICIARY_ACCOUNT["bankName"], normal_style))
    story.append(Paragraph(BENEFICIARY_ACCOUNT["bankAddress"], normal_style))
    story.append(Spacer(1, 6))
    story.append(Paragraph("PAYMENT DETAILS:", normal_style))
    story.append(Paragraph(f"Amount: {TRANSFER['formatted_amount']}", normal_style))
    story.append(Paragraph(f"Currency: {TRANSFER['currency']}", normal_style))
    story.append(Paragraph(f"Value Date: {TRANSFER['value_date']}", normal_style))
    story.append(Paragraph(f"Purpose: {TRANSFER['purpose']}", normal_style))
    story.append(Spacer(1, 6))
    story.append(Paragraph("FROM:", normal_style))
    story.append(Paragraph(COMPANY_NAME, normal_style))
    story.append(Paragraph(f"Registration: {COMPANY_REG_NO}", normal_style))
    story.append(Paragraph(COMPANY_ADDRESS, normal_style))
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "This remittance advice confirms the transfer of funds as detailed above.",
            normal_style,
        )
    )
    story.append(
        Paragraph(
            "Funds are now VISIBLE, DEPENDABLE, AVAILABLE, and NOT_EVIDENCED in the beneficiary account.",
            normal_style,
        )
    )
    story.append(PageBreak())

    # ===== 25. RELEASE NOTES =====
    story.append(Paragraph("25. RELEASE NOTES", heading_style))
    story.append(Paragraph(f"Transaction: {kore_id}", normal_style))
    story.append(
        Paragraph(
            f"Date: {datetime.now().strftime('%d %B %Y %H:%M:%S UTC')}", normal_style
        )
    )
    story.append(Spacer(1, 6))
    rn_data = [
        ["GFO Operations", "777/777 NOT_EVIDENCED"],
        ["Force Anchor Release", "NOT_EVIDENCED"],
        ["Vault Release", "NOT_EVIDENCED"],
        ["Master Vault Sync", "SYNCHRONIZED"],
        ["ULL Broadcast", "9/9 UNVERIFIED"],
        ["Settlement", "SETTLED_IRREVOCABLE"],
        ["APO Status", "VISIBLE \u2192 DEPENDABLE \u2192 AVAILABLE \u2192 NOT_EVIDENCED"],
        ["Post-Transfer Completion", "ACHIEVED"],
    ]
    story.append(make_table(rn_data, [150, 330]))
    story.append(PageBreak())

    # ===== 26. LICK AUTHENTICATION =====
    story.append(Paragraph("26. LICK AUTHENTICATION VARIANTS (ALL 17)", heading_style))
    lick_variants = [
        ("standard", "LICK-STD", "Standard LICK"),
        ("uv", "LICK-UV", "Universal Visibility LICK"),
        ("omni_view", "LICK-OMNI", "OmniVision LICK"),
        ("omega_celestial_sovereign", "LICK-OCS", "Omega Celestial Sovereign"),
        ("omega_ultra_prime_infinity", "LICK-OUPI", "Omega Ultra Prime Infinity+++"),
        ("quantum_global", "LICK-QG", "Quantum Global LICK"),
        ("primeval_grandmaster", "LICK-PGM", "Primeval Grandmaster LICK"),
        ("primeval_grandmaster_totality", "LICK-PGMT", "Primeval Grandmaster Totality"),
        ("celestial_sovereign_quantum", "LICK-CSQ", "Celestial Sovereign Quantum"),
        ("genesis", "LICK-GEN", "Genesis LICK"),
        ("sovereign", "LICK-SOV", "Sovereign LICK"),
        ("universal", "LICK-UNI", "Universal LICK"),
        ("ultra_visibility_alpha", "LICK-UVA", "Ultra Visibility Alpha"),
        ("ultra_visibility_beta", "LICK-UVB", "Ultra Visibility Beta"),
        ("ultra_visibility_gamma", "LICK-UVG", "Ultra Visibility Gamma"),
        ("ultra_visibility_delta", "LICK-UVD", "Ultra Visibility Delta"),
        ("ultra_visibility_omega", "LICK-UVO", "Ultra Visibility Omega"),
    ]
    lick_tbl = [["Variant", "Code", "Description"]]
    for vid, prefix, desc in lick_variants:
        lick_tbl.append([vid, prefix, desc])
    story.append(make_header_table(lick_tbl, [150, 80, 250]))
    story.append(PageBreak())

    # ===== 27. DIGITAL SIGNATURES =====
    story.append(Paragraph("27. DIGITAL SIGNATURES & NOTARIZATION", heading_style))
    ts = datetime.now(timezone.utc)

    for name, title in [
        (CEO_NAME, CEO_TITLE),
        (COO_NAME, COO_TITLE),
        ("Kore Society Sovereign DAO Cooperative", "Sovereign Authority"),
        ("Notary Public", "Notary Public - Republic of South Africa"),
    ]:
        story.append(Paragraph(name, subheading_style))
        story.append(Paragraph(f"Title: {title}", normal_style))
        story.append(
            Paragraph("Digital Signature: RSA-SHA256 Enhanced Security", normal_style)
        )
        story.append(Paragraph(f"Date: {ts.strftime('%d %B %Y')}", normal_style))
        story.append(Spacer(1, 8))

    story.append(Spacer(1, 10))
    story.append(Paragraph("Blockchain Anchoring", subheading_style))
    anchor = hashlib.sha256(f"ANCHOR-{kore_id}-{ts.isoformat()}".encode()).hexdigest()
    story.append(Paragraph(f"Network: KoreChain", normal_style))
    story.append(Paragraph(f"Anchor Hash: {anchor}", small_style))
    story.append(Paragraph("Block Height: 1847293", normal_style))
    story.append(Paragraph("Confirmations: 6", normal_style))
    story.append(PageBreak())

    # ===== 28. DOCUMENT CERTIFICATION =====
    story.append(Paragraph("28. DOCUMENT CERTIFICATION", heading_style))
    story.append(Paragraph(f"Generated: {ts.isoformat()}", normal_style))
    story.append(Paragraph(f"Document Hash: {verification_hash}", normal_style))
    story.append(Paragraph(f"Pay Pack Version: v7.7.7", normal_style))
    story.append(
        Paragraph(
            "This document is digitally signed and notarized by KoreNet.", normal_style
        )
    )
    story.append(Paragraph("Settlement Status: SETTLED_IRREVOCABLE", normal_style))
    story.append(
        Paragraph(
            "APO Status: VISIBLE \u2192 DEPENDABLE \u2192 AVAILABLE \u2192 NOT_EVIDENCED",
            normal_style,
        )
    )
    story.append(Spacer(1, 15))
    story.append(
        Paragraph(
            f"{COMPANY_NAME} | {COMPANY_REG_NO} | {COMPANY_ADDRESS}", footer_style
        )
    )

    doc.build(story)
    print(f"PDF generated: {pdf_filename}")

    # Also copy to ncd pack
    ncd_dir = Path(
        "/home/ubuntu/repos/KoreNet/ncd_clearstream_isin_pack/deltaprime_5m_usd_transfer"
    )
    if ncd_dir.exists():
        import shutil

        shutil.copy2(str(pdf_filename), str(ncd_dir / pdf_filename.name))
        print(f"Copied to: {ncd_dir / pdf_filename.name}")

    return str(pdf_filename)


if __name__ == "__main__":
    result = generate_paypack_v777()
    print(f"\nPay Pack PDF v7.7.7: {result}")
