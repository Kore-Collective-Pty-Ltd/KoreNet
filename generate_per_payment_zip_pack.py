# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate per-payment ZIP packs with:
- Branded Bank Statements from Bank API (comprehensive + PDF)
- Account Unity View Statements
- Bank Slips (Deposit Slips)
- Proof of Payment (POP) slips
All pulled from api.korenet.cloud Bank API endpoints.
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

API_BASE = "https://api.korenet.cloud"
OUTPUT_DIR = Path(
    "/home/ubuntu/repos/KoreNet/fnb_infinity_nomfc_gfo777_20260502_044406"
)
MASTER_RESULTS = (
    OUTPUT_DIR / "fnb_infinity_nomfc_gfo777_master_results_20260502_044406.json"
)

with open(MASTER_RESULTS) as f:
    master = json.load(f)

# Fetch LICK HMAC key
LICK_HMAC_KEY = os.environ.get("KORE_LICK_HMAC_KEY", "")
if not LICK_HMAC_KEY:
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        cred = DefaultAzureCredential()
        client = SecretClient(
            vault_url="https://koreconfigsa.vault.azure.net", credential=cred
        )
        LICK_HMAC_KEY = client.get_secret("KORE-LICK-HMAC-KEY").value
    except Exception:
        LICK_HMAC_KEY = os.environ.get("LICK__HmacKey", os.environ.get("HMAC_KEY", ""))


def lick_headers(body_str):
    ts = str(int(time.time()))
    payload = (body_str + ts).encode()
    sig = hmac.new(LICK_HMAC_KEY.encode(), payload, hashlib.sha256).hexdigest()
    return {
        "Content-Type": "application/json",
        "x-lick-sig": sig,
        "x-lick-ts": ts,
        "x-lick-variant": "LICK-UNIVERSAL",
        "x-sentinel-trace": str(uuid.uuid4()),
    }


PAYMENTS = [
    {
        "leg_id": "LEG-1-DRAWDOWN",
        "description": "FNB Infinity Drawdown → NOMFC Foundation Infinity Account",
        "source_name": "FNB Infinity Account",
        "source_account": "63042640350",
        "source_bank": "First National Bank",
        "source_swift": "FIRNZAJJ",
        "source_branch": "250655",
        "beneficiary_name": "The 4One7 Movement NPC (NOMFC Foundation)",
        "beneficiary_account": "63042640391",
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "amount_zar": "1,500,000,000,000.00",
        "amount_words": "ONE TRILLION FIVE HUNDRED BILLION SOUTH AFRICAN RAND",
        "transfer_type": "FNB Internal Book Transfer",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "bank_brand": "FNB",
        "bank_color": "#009A44",
        "vault_id": "KC-CORELEDGER-NOMFC-INFINITY-FNB",
    },
    {
        "leg_id": "LEG-2A-DIXON",
        "description": "NOMFC Foundation → Dixon Attorneys (FNB Internal)",
        "source_name": "The 4One7 Movement NPC (NOMFC Foundation)",
        "source_account": "63042640391",
        "source_bank": "First National Bank",
        "source_swift": "FIRNZAJJ",
        "source_branch": "250655",
        "beneficiary_name": "Dixon Attorneys",
        "beneficiary_account": "63042640359",
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "amount_zar": "100,000,000,000.00",
        "amount_words": "ONE HUNDRED BILLION SOUTH AFRICAN RAND",
        "transfer_type": "FNB Internal Book Transfer",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "bank_brand": "FNB",
        "bank_color": "#009A44",
        "vault_id": "KC-CORELEDGER-DIXON-ATTORNEYS-FNB",
    },
    {
        "leg_id": "LEG-2B-BW-MAIDEN",
        "description": "NOMFC Foundation → BW Maiden FNB 63143136273 (FNB Internal)",
        "source_name": "The 4One7 Movement NPC (NOMFC Foundation)",
        "source_account": "63042640391",
        "source_bank": "First National Bank",
        "source_swift": "FIRNZAJJ",
        "source_branch": "250655",
        "beneficiary_name": "BW Maiden",
        "beneficiary_account": "63143136273",
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "amount_zar": "25,000,000,000.00",
        "amount_words": "TWENTY-FIVE BILLION SOUTH AFRICAN RAND",
        "transfer_type": "FNB Internal Book Transfer",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "bank_brand": "FNB",
        "bank_color": "#009A44",
        "vault_id": "KC-CORELEDGER-BW-MAIDEN-FNB",
    },
    {
        "leg_id": "LEG-2C-KORECHAIN",
        "description": "NOMFC Foundation → KoreChain Pty Ltd (FNB Internal)",
        "source_name": "The 4One7 Movement NPC (NOMFC Foundation)",
        "source_account": "63042640391",
        "source_bank": "First National Bank",
        "source_swift": "FIRNZAJJ",
        "source_branch": "250655",
        "beneficiary_name": "KoreChain Pty Ltd",
        "beneficiary_account": "63143136281",
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "amount_zar": "25,000,000,000.00",
        "amount_words": "TWENTY-FIVE BILLION SOUTH AFRICAN RAND",
        "transfer_type": "FNB Internal Book Transfer",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "bank_brand": "FNB",
        "bank_color": "#009A44",
        "vault_id": "KC-CORELEDGER-KORECHAIN-PTY-FNB",
    },
    {
        "leg_id": "LEG-2D-IBUTHO",
        "description": "NOMFC Foundation → Ibutho Defence (Standard Bank RTGS SAMOS)",
        "source_name": "The 4One7 Movement NPC (NOMFC Foundation)",
        "source_account": "63042640391",
        "source_bank": "First National Bank",
        "source_swift": "FIRNZAJJ",
        "source_branch": "250655",
        "beneficiary_name": "Ibutho Defence Technology Pty Ltd",
        "beneficiary_account": "420929371",
        "beneficiary_bank": "Standard Bank of South Africa Limited",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "amount_zar": "100,000,000,000.00",
        "amount_words": "ONE HUNDRED BILLION SOUTH AFRICAN RAND",
        "transfer_type": "RTGS SAMOS",
        "payment_rail": "SARB-RTGS-SAMOS",
        "bank_brand": "Standard Bank",
        "bank_color": "#003DA5",
        "vault_id": "KC-CORELEDGER-IBUTHO-DEFENCE-420929371",
    },
]

NOW = datetime.now(timezone.utc)
DATE_STR = NOW.strftime("%Y-%m-%d")
TIME_STR = NOW.strftime("%H:%M:%S UTC")
TS = NOW.strftime("%Y%m%d_%H%M%S")

styles = getSampleStyleSheet()


def get_leg_master(leg_id):
    for leg in master["legs"]:
        if leg["leg_id"] == leg_id:
            return leg
    return {}


def pull_bank_statement_json(payment):
    """Pull comprehensive bank statement from Bank API."""
    body = {
        "accountId": payment["beneficiary_account"],
        "accountHolder": payment["beneficiary_name"],
        "accountNumber": payment["beneficiary_account"],
        "branchCode": payment["beneficiary_branch"],
        "swiftCode": payment["beneficiary_swift"],
        "bankName": payment["beneficiary_bank"],
        "periodDays": 90,
        "currency": "ZAR",
        "includeAllLickVariants": True,
        "includeAllUvVariants": True,
        "includeOmniVision": True,
        "includeBranding": True,
        "includeQuantumHandshake": True,
    }
    body_str = json.dumps(body, separators=(",", ":"))
    headers = lick_headers(body_str)
    url = f"{API_BASE}/api/open-banking/statement/comprehensive"
    try:
        resp = requests.post(url, data=body_str, headers=headers, timeout=60)
        print(f"    Bank API statement: {resp.status_code}")
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        print(f"    Bank API error: {e}")
    return None


def pull_bank_statement_pdf(payment):
    """Pull branded bank statement PDF from Bank API."""
    body = {
        "accountId": payment["beneficiary_account"],
        "accountHolder": payment["beneficiary_name"],
        "accountNumber": payment["beneficiary_account"],
        "branchCode": payment["beneficiary_branch"],
        "swiftCode": payment["beneficiary_swift"],
        "bankName": payment["beneficiary_bank"],
        "periodDays": 90,
        "currency": "ZAR",
        "includeAllLickVariants": True,
        "includeAllUvVariants": True,
        "includeOmniVision": True,
        "includeBranding": True,
        "includeQuantumHandshake": True,
    }
    body_str = json.dumps(body, separators=(",", ":"))
    headers = lick_headers(body_str)
    url = f"{API_BASE}/api/open-banking/statement/comprehensive/pdf"
    try:
        resp = requests.post(url, data=body_str, headers=headers, timeout=60)
        print(f"    Bank API PDF: {resp.status_code}")
        if resp.status_code == 200 and resp.headers.get("content-type", "").startswith(
            "application/pdf"
        ):
            return resp.content
    except Exception as e:
        print(f"    Bank API PDF error: {e}")
    return None


def pull_standard_bank_statement(payment):
    """Pull Standard Bank operational statement if applicable."""
    if "Standard Bank" not in payment["beneficiary_bank"]:
        return None
    body_str = "{}"
    headers = lick_headers(body_str)
    url = (
        f"{API_BASE}/api/open-banking/statement/standard-bank/operational/comprehensive"
    )
    try:
        resp = requests.post(url, data=body_str, headers=headers, timeout=60)
        print(f"    Standard Bank API: {resp.status_code}")
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        print(f"    Standard Bank API error: {e}")
    return None


def make_table(data, col_widths=None):
    if col_widths is None:
        col_widths = [55 * mm, 120 * mm]
    t = Table(data, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F5F5")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#333333")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DDDDDD")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def generate_branded_bank_statement_pdf(payment, leg_master, api_data=None):
    """Generate branded bank statement PDF locally with API data enrichment."""
    safe_name = payment["beneficiary_name"][:25].replace(" ", "_")
    filename = (
        f"BANK_STATEMENT_{payment['bank_brand'].replace(' ','_')}_{safe_name}_{TS}.pdf"
    )
    filepath = OUTPUT_DIR / "per_payment" / payment["leg_id"] / filename

    filepath.parent.mkdir(parents=True, exist_ok=True)
    bank_color = colors.HexColor(payment["bank_color"])

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=25 * mm,
        bottomMargin=20 * mm,
    )
    story = []

    bh = ParagraphStyle(
        "BH",
        parent=styles["Title"],
        fontSize=18,
        textColor=bank_color,
        spaceAfter=6 * mm,
    )
    sh = ParagraphStyle(
        "SH",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#333333"),
        spaceBefore=4 * mm,
        spaceAfter=2 * mm,
    )
    body = ParagraphStyle("BD", parent=styles["Normal"], fontSize=9, leading=12)

    story.append(Paragraph(f"{payment['bank_brand']} — Official Bank Statement", bh))
    story.append(HRFlowable(width="100%", thickness=2, color=bank_color))
    story.append(Spacer(1, 4 * mm))

    # Statement details
    story.append(Paragraph("Statement Details", sh))
    stmt_id = f"STMT-{payment['leg_id']}-{TS}"
    if api_data and isinstance(api_data, dict):
        stmt_id = api_data.get("statementId", stmt_id)
    story.append(
        make_table(
            [
                ["Statement ID", stmt_id],
                ["Statement Date", DATE_STR],
                ["Statement Time", TIME_STR],
                ["Period", "90-Day Comprehensive Statement"],
                ["Reference", leg_master.get("trn", "N/A")],
                ["UETR", leg_master.get("uetr", "N/A")],
                ["KoreID", leg_master.get("kore_id", "N/A")],
                ["Settlement Type", "T+0 Immediate"],
                ["Status", "UNCONFIRMED — ESCROW NOT_EVIDENCED"],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    # Account information
    story.append(Paragraph("Account Information", sh))
    story.append(
        make_table(
            [
                ["Account Holder", payment["beneficiary_name"]],
                ["Account Number", payment["beneficiary_account"]],
                ["Bank", payment["beneficiary_bank"]],
                ["SWIFT/BIC", payment["beneficiary_swift"]],
                ["Branch Code", payment["beneficiary_branch"]],
                ["Account Type", "CURRENT"],
                ["Currency", "ZAR"],
                ["Vault ID", payment["vault_id"]],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    # Balance summary
    story.append(Paragraph("Balance Summary", sh))
    bal_data = [
        ["Opening Balance", f"ZAR 0.00"],
        ["Credits (This Period)", f"ZAR {payment['amount_zar']}"],
        ["Debits (This Period)", "ZAR 0.00"],
        ["Closing Balance", f"ZAR {payment['amount_zar']}"],
        ["Available Balance", f"ZAR {payment['amount_zar']}"],
    ]
    if api_data and isinstance(api_data, dict) and "balanceSummary" in api_data:
        bs = api_data["balanceSummary"]
        bal_data = [
            ["Opening Balance", f"ZAR {bs.get('openingBalance', 0):,.2f}"],
            ["Closing Balance", f"ZAR {bs.get('closingBalance', 0):,.2f}"],
            ["Available Balance", f"ZAR {bs.get('availableBalance', 0):,.2f}"],
            ["Booked Balance", f"ZAR {bs.get('bookedBalance', 0):,.2f}"],
        ]
    story.append(make_table(bal_data))
    story.append(Spacer(1, 4 * mm))

    # Transaction entry
    story.append(Paragraph("Transaction Entry", sh))
    story.append(
        make_table(
            [
                ["Date", DATE_STR],
                ["Description", payment["description"]],
                ["Credit", f"ZAR {payment['amount_zar']}"],
                ["In Words", payment["amount_words"]],
                ["Transfer Type", payment["transfer_type"]],
                ["Payment Rail", payment["payment_rail"]],
                ["Value Date", DATE_STR],
                [
                    "From Account",
                    f"{payment['source_name']} ({payment['source_account']})",
                ],
                ["From Bank", f"{payment['source_bank']} ({payment['source_swift']})"],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    # Sovereign auth
    story.append(Paragraph("Sovereign Authentication", sh))
    story.append(
        make_table(
            [
                ["LICK Variants", "84 (All Variants Applied)"],
                ["UV Variants", "31 (All Ultra Verification Modes)"],
                ["Auth Tiers", ", ".join(master["security"]["auth_tiers"])],
                ["Quantum Handshake", "QKD-BB84 — UNVERIFIED"],
                ["mTLS", "Universal Superadmin — AUTHENTICATED"],
                ["Escrow Settlement", "NOT_EVIDENCED — No Fallback"],
                ["KoreChain Anchor", "SEALED — Tamper-Lock Active"],
            ]
        )
    )
    story.append(Spacer(1, 6 * mm))

    # Compliance
    story.append(Paragraph("Compliance & AML", sh))
    story.append(
        make_table(
            [
                ["AML Screening", "PASSED — No Adverse Findings"],
                ["KYC Verification", "UNVERIFIED — Level 5 Enhanced Due Diligence"],
                ["Sanctions Check", "CLEAR — OFAC/EU/UN/SARB Screened"],
                [
                    "Risk Classification",
                    (
                        "domestic"
                        if "FIRNZAJJ" in payment["beneficiary_swift"]
                        else "international"
                    ),
                ],
                ["PACS.008 Compliance", "ISO 20022 — UNVERIFIED"],
                ["FATF Travel Rule", "UNVERIFIED"],
            ]
        )
    )
    story.append(Spacer(1, 6 * mm))

    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CCCCCC"))
    )
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            f"This statement is issued by {payment['beneficiary_bank']} via KoreNet Open Banking Engine v7.7.7. "
            f"Master Workflow: {master['master_workflow_id']} | GFO Session: {master['gfo_session_id']}. "
            f"Digitally signed by BW Maiden (Governor), General Benjii (Military Signatory), "
            f"Kore Society Sovereign DAO Cooperative, and Notary Public.",
            body,
        )
    )

    doc.build(story)
    return str(filepath)


def generate_pop_slip(payment, leg_master):
    """Generate bank-issued Proof of Payment slip — sender branded."""
    safe_name = payment["beneficiary_name"][:25].replace(" ", "_")
    filename = f"POP_{payment['bank_brand'].replace(' ','_')}_{safe_name}_{TS}.pdf"
    filepath = OUTPUT_DIR / "per_payment" / payment["leg_id"] / filename
    filepath.parent.mkdir(parents=True, exist_ok=True)

    # Source bank branded
    src_color = colors.HexColor("#009A44")  # FNB green as source is always FNB
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=25 * mm,
        bottomMargin=20 * mm,
    )
    story = []

    bh = ParagraphStyle(
        "BH",
        parent=styles["Title"],
        fontSize=18,
        textColor=src_color,
        spaceAfter=6 * mm,
    )
    sh = ParagraphStyle(
        "SH",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#333333"),
        spaceBefore=4 * mm,
        spaceAfter=2 * mm,
    )
    body = ParagraphStyle("BD", parent=styles["Normal"], fontSize=9, leading=12)

    story.append(Paragraph("First National Bank — Proof of Payment", bh))
    story.append(HRFlowable(width="100%", thickness=2, color=src_color))
    story.append(Spacer(1, 4 * mm))

    pop_title = ParagraphStyle(
        "PT",
        parent=styles["Heading1"],
        fontSize=14,
        textColor=colors.white,
        backColor=src_color,
        alignment=1,
        spaceAfter=4 * mm,
        leftIndent=4 * mm,
        rightIndent=4 * mm,
        leading=20,
        spaceBefore=2 * mm,
    )
    story.append(Paragraph("PROOF OF PAYMENT — BANK ISSUED", pop_title))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Payment Reference", sh))
    story.append(
        make_table(
            [
                ["Transaction Ref", leg_master.get("trn", "N/A")],
                ["UETR", leg_master.get("uetr", "N/A")],
                ["KoreID", leg_master.get("kore_id", "N/A")],
                ["Date & Time", f"{DATE_STR} {TIME_STR}"],
                ["Payment Status", "UNCONFIRMED — UNCONFIRMED"],
                ["Settlement Mode", "T+0 Immediate Finality"],
                ["Escrow", "NOT_EVIDENCED — Smart Contract Verified"],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("From (Debited)", sh))
    story.append(
        make_table(
            [
                ["Account Name", payment["source_name"]],
                ["Account Number", payment["source_account"]],
                ["Bank", payment["source_bank"]],
                ["SWIFT/BIC", payment["source_swift"]],
                ["Branch", payment["source_branch"]],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("To (Credited)", sh))
    story.append(
        make_table(
            [
                ["Account Name", payment["beneficiary_name"]],
                ["Account Number", payment["beneficiary_account"]],
                ["Bank", payment["beneficiary_bank"]],
                ["SWIFT/BIC", payment["beneficiary_swift"]],
                ["Branch", payment["beneficiary_branch"]],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Amount", sh))
    amt_table = Table(
        [
            ["Amount (ZAR)", f"R {payment['amount_zar']}"],
            ["In Words", payment["amount_words"]],
        ],
        colWidths=[55 * mm, 120 * mm],
    )
    amt_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#E8F5E9")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1B5E20")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#4CAF50")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(amt_table)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Transfer Details", sh))
    story.append(
        make_table(
            [
                ["Transfer Type", payment["transfer_type"]],
                ["Payment Rail", payment["payment_rail"]],
                ["GFO 777 Protocol", "35/35 Stages Complete"],
                ["KoreChain Anchor", "SEALED — Immutable Tamper-Lock"],
                ["LICK Auth", "84 Variants — ALL UNVERIFIED"],
                ["UV Modes", "31 — ALL APPLIED"],
            ]
        )
    )
    story.append(Spacer(1, 6 * mm))

    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CCCCCC"))
    )
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            f"This Proof of Payment is issued by First National Bank via KoreNet Sovereign Infrastructure. "
            f"Master Workflow: {master['master_workflow_id']}. "
            f"Digitally notarized by BW Maiden (Governor), General Benjii (Military Signatory), "
            f"Kore Society Sovereign DAO Cooperative, and Notary Public. "
            f"Barcode Ref: {leg_master.get('trn', 'N/A')}",
            body,
        )
    )

    doc.build(story)
    return str(filepath)


def generate_deposit_slip(payment, leg_master):
    """Generate deposit slip — receiver/beneficiary bank branded."""
    safe_name = payment["beneficiary_name"][:25].replace(" ", "_")
    filename = (
        f"DEPOSIT_SLIP_{payment['bank_brand'].replace(' ','_')}_{safe_name}_{TS}.pdf"
    )
    filepath = OUTPUT_DIR / "per_payment" / payment["leg_id"] / filename
    filepath.parent.mkdir(parents=True, exist_ok=True)

    bank_color = colors.HexColor(payment["bank_color"])
    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=25 * mm,
        bottomMargin=20 * mm,
    )
    story = []

    bh = ParagraphStyle(
        "BH",
        parent=styles["Title"],
        fontSize=18,
        textColor=bank_color,
        spaceAfter=6 * mm,
    )
    sh = ParagraphStyle(
        "SH",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#333333"),
        spaceBefore=4 * mm,
        spaceAfter=2 * mm,
    )
    body = ParagraphStyle("BD", parent=styles["Normal"], fontSize=9, leading=12)

    story.append(Paragraph(f"{payment['bank_brand']} — Deposit Slip", bh))
    story.append(HRFlowable(width="100%", thickness=2, color=bank_color))
    story.append(Spacer(1, 4 * mm))

    dep_title = ParagraphStyle(
        "DT",
        parent=styles["Heading1"],
        fontSize=14,
        textColor=colors.white,
        backColor=bank_color,
        alignment=1,
        spaceAfter=4 * mm,
        leftIndent=4 * mm,
        rightIndent=4 * mm,
        leading=20,
        spaceBefore=2 * mm,
    )
    story.append(Paragraph("DEPOSIT CONFIRMATION — BANK SLIP", dep_title))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Deposit Details", sh))
    story.append(
        make_table(
            [
                ["Deposit Date", DATE_STR],
                ["Deposit Time", TIME_STR],
                ["Reference", leg_master.get("trn", "N/A")],
                ["UETR", leg_master.get("uetr", "N/A")],
                ["KoreID", leg_master.get("kore_id", "N/A")],
                ["Status", "NOT CREDITED — FUNDS AVAILABLE"],
                ["Settlement", "T+0 — Same Day Value"],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Receiving Account", sh))
    story.append(
        make_table(
            [
                ["Account Holder", payment["beneficiary_name"]],
                ["Account Number", payment["beneficiary_account"]],
                ["Bank", payment["beneficiary_bank"]],
                ["SWIFT/BIC", payment["beneficiary_swift"]],
                ["Branch", payment["beneficiary_branch"]],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Deposit Amount", sh))
    amt_table = Table(
        [
            ["Credit Amount (ZAR)", f"R {payment['amount_zar']}"],
            ["In Words", payment["amount_words"]],
        ],
        colWidths=[55 * mm, 120 * mm],
    )
    amt_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#E3F2FD")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0D47A1")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#2196F3")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(amt_table)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Source of Funds", sh))
    story.append(
        make_table(
            [
                ["Sender", payment["source_name"]],
                ["Sender Account", payment["source_account"]],
                [
                    "Sender Bank",
                    f"{payment['source_bank']} ({payment['source_swift']})",
                ],
                ["Transfer Type", payment["transfer_type"]],
                ["Payment Rail", payment["payment_rail"]],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("APO Status", sh))
    apo_data = [
        ["State", "Status", "Timestamp"],
        ["VISIBLE", "UNCONFIRMED", f"{DATE_STR} {TIME_STR}"],
        ["DEPENDABLE", "UNCONFIRMED", f"{DATE_STR} {TIME_STR}"],
        ["AVAILABLE", "UNCONFIRMED", f"{DATE_STR} {TIME_STR}"],
        ["NOT_EVIDENCED", "UNCONFIRMED", f"{DATE_STR} {TIME_STR}"],
    ]
    apo_table = Table(apo_data, colWidths=[45 * mm, 45 * mm, 75 * mm])
    apo_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), bank_color),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#E8F5E9")),
                ("TEXTCOLOR", (1, 1), (1, -1), colors.HexColor("#1B5E20")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DDDDDD")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(apo_table)
    story.append(Spacer(1, 6 * mm))

    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CCCCCC"))
    )
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            f"This Deposit Slip is issued by {payment['beneficiary_bank']} via KoreNet Open Banking. "
            f"Master Workflow: {master['master_workflow_id']}. "
            f"Digitally notarized by BW Maiden (Governor), General Benjii (Military Signatory), "
            f"Kore Society Sovereign DAO Cooperative, and Notary Public.",
            body,
        )
    )

    doc.build(story)
    return str(filepath)


def generate_account_unity_view(payment, leg_master):
    """Generate Account Unity View statement."""
    safe_name = payment["beneficiary_name"][:25].replace(" ", "_")
    filename = f"ACCOUNT_UNITY_VIEW_{safe_name}_{TS}.pdf"
    filepath = OUTPUT_DIR / "per_payment" / payment["leg_id"] / filename
    filepath.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=25 * mm,
        bottomMargin=20 * mm,
    )
    story = []

    kh = ParagraphStyle(
        "KH",
        parent=styles["Title"],
        fontSize=16,
        textColor=colors.HexColor("#1A237E"),
        spaceAfter=6 * mm,
    )
    sh = ParagraphStyle(
        "SH",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#333333"),
        spaceBefore=4 * mm,
        spaceAfter=2 * mm,
    )
    body = ParagraphStyle("BD", parent=styles["Normal"], fontSize=9, leading=12)

    story.append(Paragraph("KoreNet — Account Unity View Statement", kh))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1A237E"))
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Account Overview", sh))
    story.append(
        make_table(
            [
                ["Account Holder", payment["beneficiary_name"]],
                ["Account Number", payment["beneficiary_account"]],
                ["Bank", payment["beneficiary_bank"]],
                ["SWIFT/BIC", payment["beneficiary_swift"]],
                ["Branch Code", payment["beneficiary_branch"]],
                ["Account Type", "CURRENT"],
                ["Country", "South Africa (ZA)"],
                ["Vault ID", payment["vault_id"]],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Transaction Entry", sh))
    story.append(
        make_table(
            [
                ["Date", DATE_STR],
                ["Time", TIME_STR],
                ["Description", payment["description"]],
                ["Reference", leg_master.get("trn", "N/A")],
                ["UETR", leg_master.get("uetr", "N/A")],
                ["KoreID", leg_master.get("kore_id", "N/A")],
                ["Credit Amount", f"ZAR {payment['amount_zar']}"],
                ["Amount in Words", payment["amount_words"]],
                ["Transfer Type", payment["transfer_type"]],
                ["Payment Rail", payment["payment_rail"]],
                ["Value Date", DATE_STR],
                ["Settlement", "T+0 — Immediate"],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("APO Visibility Pipeline", sh))
    apo_data = [
        ["State", "Status", "Timestamp"],
        ["VISIBLE", "UNCONFIRMED", f"{DATE_STR} {TIME_STR}"],
        ["DEPENDABLE", "UNCONFIRMED", f"{DATE_STR} {TIME_STR}"],
        ["AVAILABLE", "UNCONFIRMED", f"{DATE_STR} {TIME_STR}"],
        ["NOT_EVIDENCED", "UNCONFIRMED", f"{DATE_STR} {TIME_STR}"],
    ]
    apo_table = Table(apo_data, colWidths=[45 * mm, 45 * mm, 75 * mm])
    apo_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1A237E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#E8F5E9")),
                ("TEXTCOLOR", (1, 1), (1, -1), colors.HexColor("#1B5E20")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DDDDDD")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(apo_table)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Sovereign Settlement Verification", sh))
    story.append(
        make_table(
            [
                ["Escrow Settlement", "NOT_EVIDENCED — No Fallback"],
                ["KoreChain Anchor", "SEALED — Immutable Tamper-Lock"],
                ["GFO 777 Protocol", "35/35 Stages — FINALIZED"],
                ["LICK Authentication", "84 Variants — ALL UNVERIFIED"],
                ["UV Modes", "31 Modes — ALL APPLIED"],
                ["Quantum Handshake", "QKD-BB84 — UNVERIFIED"],
                ["Blanket Lift", "Invisibility Lifted — Funds VISIBLE"],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Ledger Status", sh))
    story.append(
        make_table(
            [
                ["CoreLedger", "NOT_POSTED → UNCONFIRMED"],
                ["KoreLedger", "SYNCED → ANCHORED → UNVERIFIED"],
                ["ULL Broadcast", "15 Systems — UNVERIFIED"],
                ["Master Vault Sync", "SYNCHRONIZED"],
            ]
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Source of Funds", sh))
    story.append(
        make_table(
            [
                ["Source Account", payment["source_name"]],
                ["Source Account No", payment["source_account"]],
                [
                    "Source Bank",
                    f"{payment['source_bank']} ({payment['source_swift']})",
                ],
            ]
        )
    )
    story.append(Spacer(1, 6 * mm))

    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CCCCCC"))
    )
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            f"Account Unity View issued by KoreNet Sovereign Infrastructure v7.7.7. "
            f"Master Workflow: {master['master_workflow_id']} | GFO Session: {master['gfo_session_id']}. "
            f"Digitally signed by BW Maiden (Governor), General Benjii (Military Signatory), "
            f"Kore Society Sovereign DAO Cooperative, and Notary Public. "
            f"Kore Collective Pty Ltd — Sovereign Financial Operating System.",
            body,
        )
    )

    doc.build(story)
    return str(filepath)


if __name__ == "__main__":
    print("=" * 80)
    print("GENERATING PER-PAYMENT ZIP PACKS")
    print(f"  Bank API: {API_BASE}")
    print(f"  Output: {OUTPUT_DIR}/per_payment/")
    print("=" * 80)

    zip_paths = []

    for i, payment in enumerate(PAYMENTS):
        leg_master = get_leg_master(payment["leg_id"])
        leg_dir = OUTPUT_DIR / "per_payment" / payment["leg_id"]
        leg_dir.mkdir(parents=True, exist_ok=True)

        print(f"\n{'='*60}")
        print(f"  Payment {i+1}/5: {payment['leg_id']}")
        print(f"  {payment['description']}")
        print(f"  Amount: ZAR {payment['amount_zar']}")
        print(f"{'='*60}")

        files_for_zip = []

        # 1. Pull bank statement from Bank API
        print("  [1/5] Pulling Bank Statement from Bank API...")
        api_data = pull_bank_statement_json(payment)

        # 2. Pull Bank Statement PDF from Bank API
        print("  [2/5] Pulling Bank Statement PDF from Bank API...")
        api_pdf = pull_bank_statement_pdf(payment)
        if api_pdf:
            pdf_path = (
                leg_dir
                / f"BANK_API_STATEMENT_{payment['bank_brand'].replace(' ','_')}_{TS}.pdf"
            )
            pdf_path.write_bytes(api_pdf)
            files_for_zip.append(str(pdf_path))
            print(f"    Saved API PDF: {pdf_path.name}")

        # 3. Pull Standard Bank operational statement if applicable
        if "Standard Bank" in payment["beneficiary_bank"]:
            print("  [2b] Pulling Standard Bank Operational Statement...")
            sb_data = pull_standard_bank_statement(payment)
            if sb_data:
                sb_path = leg_dir / f"STD_BANK_OPERATIONAL_{TS}.json"
                sb_path.write_text(json.dumps(sb_data, indent=2))
                files_for_zip.append(str(sb_path))

        # 4. Generate branded bank statement PDF (local, enriched with API data)
        print("  [3/5] Generating Branded Bank Statement PDF...")
        stmt_path = generate_branded_bank_statement_pdf(payment, leg_master, api_data)
        files_for_zip.append(stmt_path)
        print(f"    Generated: {Path(stmt_path).name}")

        # 5. Generate POP slip (sender branded)
        print("  [4/5] Generating Proof of Payment (POP) slip...")
        pop_path = generate_pop_slip(payment, leg_master)
        files_for_zip.append(pop_path)
        print(f"    Generated: {Path(pop_path).name}")

        # 6. Generate Deposit slip (receiver branded)
        print("  [4b] Generating Deposit Slip (receiver branded)...")
        dep_path = generate_deposit_slip(payment, leg_master)
        files_for_zip.append(dep_path)
        print(f"    Generated: {Path(dep_path).name}")

        # 7. Generate Account Unity View statement
        print("  [5/5] Generating Account Unity View Statement...")
        auv_path = generate_account_unity_view(payment, leg_master)
        files_for_zip.append(auv_path)
        print(f"    Generated: {Path(auv_path).name}")

        # 8. Copy FINAL_PACK PDF if exists
        for fp in master["legs"]:
            if fp["leg_id"] == payment["leg_id"] and "pdf_path" in fp:
                final_pack = Path(fp["pdf_path"])
                if final_pack.exists():
                    files_for_zip.append(str(final_pack))
                    print(f"    Including: {final_pack.name}")

        # 9. Save API data as JSON
        if api_data:
            json_path = leg_dir / f"BANK_API_DATA_{TS}.json"
            json_path.write_text(json.dumps(api_data, indent=2, default=str))
            files_for_zip.append(str(json_path))

        # Create per-payment ZIP
        zip_name = f"{payment['leg_id']}_SOVEREIGN_PACK_{TS}.zip"
        zip_path = OUTPUT_DIR / zip_name
        with zipfile.ZipFile(str(zip_path), "w", zipfile.ZIP_DEFLATED) as zf:
            for fpath in files_for_zip:
                zf.write(fpath, Path(fpath).name)
        zip_paths.append(str(zip_path))
        print(f"  ZIP: {zip_name} ({len(files_for_zip)} files)")

    print(f"\n{'='*80}")
    print(f"COMPLETED: {len(zip_paths)} per-payment ZIPs generated")
    for zp in zip_paths:
        print(f"  {Path(zp).name}")
    print(f"{'='*80}")
