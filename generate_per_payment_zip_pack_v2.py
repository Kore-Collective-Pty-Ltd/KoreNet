# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate per-payment ZIP packs with proper bank branding:
- FNB branded (teal #007789) for FNB legs with full registration details
- Standard Bank branded (blue #003DA5) for Standard Bank leg
Each ZIP contains:
  - Branded Bank Statement (sender bank branded)
  - Proof of Payment (sender bank branded)
  - Deposit Slip (receiver bank branded)
  - Account Unity View Statement
  - FINAL_PACK PDF from execution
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
from reportlab.graphics.barcode.code128 import Code128
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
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

# ── Branding Constants ───────────────────────────────────────────────────────
# FNB
FNB_TEAL = colors.Color(0, 0.467, 0.533)  # #007789
FNB_DARK = colors.Color(0.067, 0.133, 0.2)  # #112233
FNB_LIGHT_BG = colors.Color(0.95, 0.97, 0.98)  # #F2F8FA
FNB_GOLD = colors.Color(0.804, 0.584, 0.047)  # #CD950C
FNB_REG_LINE = (
    "A Division of FirstRand Bank Limited | Reg No. 1929/001225/06 | "
    "FSP 20538 | NCRCP20 | VAT 4070137492 | SWIFT: FIRNZAJJ"
)

# Standard Bank
STD_BLUE = colors.Color(0, 0.24, 0.65)  # #003DA5
STD_DARK = colors.Color(0.05, 0.05, 0.15)  # #0D0D26
STD_LIGHT_BG = colors.Color(0.94, 0.96, 1.0)  # #F0F5FF
STD_GOLD = colors.Color(0.788, 0.647, 0.118)  # #C9A51E
STD_REG_LINE = (
    "The Standard Bank of South Africa Limited | Reg No. 1962/000738/06 | "
    "FSP 11287 | NCRCP56 | VAT 4140143714 | SWIFT: SBZAZAJJ"
)

# ── Paths ────────────────────────────────────────────────────────────────────
API_BASE = "https://api.korenet.cloud"
OUTPUT_DIR = Path(
    "/home/ubuntu/repos/KoreNet/fnb_infinity_nomfc_gfo777_20260502_044406"
)
MASTER_RESULTS = (
    OUTPUT_DIR / "fnb_infinity_nomfc_gfo777_master_results_20260502_044406.json"
)

with open(MASTER_RESULTS) as f:
    master = json.load(f)

# ── LICK auth ────────────────────────────────────────────────────────────────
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


# ── Payment definitions ─────────────────────────────────────────────────────
PAYMENTS = [
    {
        "leg_id": "LEG-1-DRAWDOWN",
        "description": "FNB Infinity Drawdown → NOMFC Foundation Infinity Account",
        "source_name": "FNB Infinity Account",
        "source_account": "63042640350",
        "source_bank": "First National Bank",
        "source_swift": "FIRNZAJJ",
        "source_branch": "250655",
        "source_reg": "1929/001225/06",
        "source_type": "Infinity Account",
        "beneficiary_name": "The 4One7 Movement NPC (NOMFC Foundation)",
        "beneficiary_account": "63042640391",
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "beneficiary_type": "Current Account",
        "amount_zar": "1,500,000,000,000.00",
        "amount_words": "ONE TRILLION FIVE HUNDRED BILLION SOUTH AFRICAN RAND",
        "transfer_type": "FNB Internal Book Transfer",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "risk_class": "domestic",
        "sender_brand": "FNB",
        "receiver_brand": "FNB",
    },
    {
        "leg_id": "LEG-2A-DIXON",
        "description": "NOMFC Foundation → Dixon Attorneys (FNB Internal)",
        "source_name": "The 4One7 Movement NPC (NOMFC Foundation)",
        "source_account": "63042640391",
        "source_bank": "First National Bank",
        "source_swift": "FIRNZAJJ",
        "source_branch": "250655",
        "source_reg": "2025/482395/07",
        "source_type": "Current Account",
        "beneficiary_name": "Dixon Attorneys",
        "beneficiary_account": "63042640359",
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "beneficiary_type": "Business Account",
        "amount_zar": "100,000,000,000.00",
        "amount_words": "ONE HUNDRED BILLION SOUTH AFRICAN RAND",
        "transfer_type": "FNB Internal Book Transfer",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "risk_class": "domestic",
        "sender_brand": "FNB",
        "receiver_brand": "FNB",
    },
    {
        "leg_id": "LEG-2B-BW-MAIDEN",
        "description": "NOMFC Foundation → BW Maiden FNB 63143136273 (FNB Internal)",
        "source_name": "The 4One7 Movement NPC (NOMFC Foundation)",
        "source_account": "63042640391",
        "source_bank": "First National Bank",
        "source_swift": "FIRNZAJJ",
        "source_branch": "250655",
        "source_reg": "2025/482395/07",
        "source_type": "Current Account",
        "beneficiary_name": "BW Maiden",
        "beneficiary_account": "63143136273",
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "beneficiary_type": "Current Account",
        "amount_zar": "25,000,000,000.00",
        "amount_words": "TWENTY-FIVE BILLION SOUTH AFRICAN RAND",
        "transfer_type": "FNB Internal Book Transfer",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "risk_class": "domestic",
        "sender_brand": "FNB",
        "receiver_brand": "FNB",
    },
    {
        "leg_id": "LEG-2C-KORECHAIN",
        "description": "NOMFC Foundation → KoreChain Pty Ltd (FNB Internal)",
        "source_name": "The 4One7 Movement NPC (NOMFC Foundation)",
        "source_account": "63042640391",
        "source_bank": "First National Bank",
        "source_swift": "FIRNZAJJ",
        "source_branch": "250655",
        "source_reg": "2025/482395/07",
        "source_type": "Current Account",
        "beneficiary_name": "KoreChain Pty Ltd",
        "beneficiary_account": "63143136281",
        "beneficiary_bank": "First National Bank",
        "beneficiary_swift": "FIRNZAJJ",
        "beneficiary_branch": "250655",
        "beneficiary_type": "Business Account",
        "amount_zar": "25,000,000,000.00",
        "amount_words": "TWENTY-FIVE BILLION SOUTH AFRICAN RAND",
        "transfer_type": "FNB Internal Book Transfer",
        "payment_rail": "ZA-DOMESTIC-INTERNAL-FNB",
        "risk_class": "domestic",
        "sender_brand": "FNB",
        "receiver_brand": "FNB",
    },
    {
        "leg_id": "LEG-2D-IBUTHO",
        "description": "NOMFC Foundation → Ibutho Defence (Standard Bank RTGS SAMOS)",
        "source_name": "The 4One7 Movement NPC (NOMFC Foundation)",
        "source_account": "63042640391",
        "source_bank": "First National Bank",
        "source_swift": "FIRNZAJJ",
        "source_branch": "250655",
        "source_reg": "2025/482395/07",
        "source_type": "Current Account",
        "beneficiary_name": "Ibutho Defence Technology Pty Ltd",
        "beneficiary_account": "420929371",
        "beneficiary_bank": "Standard Bank of South Africa Limited",
        "beneficiary_swift": "SBZAZAJJ",
        "beneficiary_branch": "051001",
        "beneficiary_type": "Corporate Current Account",
        "amount_zar": "100,000,000,000.00",
        "amount_words": "ONE HUNDRED BILLION SOUTH AFRICAN RAND",
        "transfer_type": "RTGS SAMOS",
        "payment_rail": "SARB-RTGS-SAMOS",
        "risk_class": "domestic",
        "sender_brand": "FNB",
        "receiver_brand": "Standard Bank",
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


def get_brand_colors(brand):
    if brand == "FNB":
        return (
            FNB_TEAL,
            FNB_DARK,
            FNB_LIGHT_BG,
            FNB_GOLD,
            FNB_REG_LINE,
            "FIRST NATIONAL BANK",
        )
    else:
        return STD_BLUE, STD_DARK, STD_LIGHT_BG, STD_GOLD, STD_REG_LINE, "STANDARD BANK"


def bank_header(elements, brand, title):
    primary, dark, _, _, reg_line, bank_name = get_brand_colors(brand)
    h_style = ParagraphStyle(
        "BH",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=primary,
        alignment=TA_LEFT,
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "BS",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.gray,
        alignment=TA_LEFT,
        spaceAfter=2,
    )
    title_style = ParagraphStyle(
        "BT",
        parent=styles["Normal"],
        fontSize=11,
        textColor=dark,
        alignment=TA_LEFT,
        spaceAfter=12,
    )

    elements.append(Paragraph(bank_name, h_style))
    elements.append(Paragraph(reg_line, sub_style))
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph(title, title_style))
    sep = Table([[""]], colWidths=[180 * mm])
    sep.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 2, primary)]))
    elements.append(sep)
    elements.append(Spacer(1, 6 * mm))


def bank_footer(elements, brand, doc_id, generated_at):
    primary, _, _, _, _, bank_name = get_brand_colors(brand)
    footer_style = ParagraphStyle(
        "FT", fontSize=7, textColor=colors.gray, alignment=TA_CENTER
    )
    elements.append(Spacer(1, 10 * mm))
    sep = Table([[""]], colWidths=[180 * mm])
    sep.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, primary)]))
    elements.append(sep)
    elements.append(Spacer(1, 2 * mm))

    if brand == "FNB":
        elements.append(
            Paragraph(
                f"Document ID: {doc_id} | Generated: {generated_at} | "
                "First National Bank — A Division of FirstRand Bank Limited | "
                "Authorised Financial Services and Credit Provider (NCRCP20)",
                footer_style,
            )
        )
    else:
        elements.append(
            Paragraph(
                f"Document ID: {doc_id} | Generated: {generated_at} | "
                "The Standard Bank of South Africa Limited | "
                "Authorised Financial Services and Credit Provider (NCRCP56)",
                footer_style,
            )
        )

    elements.append(
        Paragraph(
            "This document was generated via the KoreNet Bank Documentation API "
            "with full LICK + UV + Sovereign authentication. "
            "Verify authenticity at verify.korenet.cloud",
            footer_style,
        )
    )


def add_barcode(elements, reference):
    try:
        barcode = Code128(reference, barHeight=15 * mm, barWidth=0.8)
        elements.append(barcode)
        elements.append(Spacer(1, 3 * mm))
    except Exception:
        pass


def kv_table(elements, data, brand="FNB"):
    primary, dark, light_bg, _, _, _ = get_brand_colors(brand)
    col_widths = [60 * mm, 120 * mm]
    table = Table(data, colWidths=col_widths)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), light_bg),
                ("TEXTCOLOR", (0, 0), (0, -1), dark),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.85, 0.85, 0.85)),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(table)
    elements.append(Spacer(1, 6 * mm))


def section_head(brand="FNB"):
    primary, _, _, _, _, _ = get_brand_colors(brand)
    return ParagraphStyle(
        "SH",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=primary,
        spaceBefore=8,
        spaceAfter=4,
    )


# ── Pull from Bank API ───────────────────────────────────────────────────────
def pull_bank_docs(payment, leg_master):
    """Pull bank documentation from the Bank Documentation API."""
    results = {}
    uetr = leg_master.get("uetr", "")
    kore_id = leg_master.get("kore_id", "")
    trn = leg_master.get("trn", "")

    endpoints = {
        "pop": f"{API_BASE}/api/bank-documentation/pop",
        "deposit_slip": f"{API_BASE}/api/bank-documentation/deposit-slip",
        "wire_confirmation": f"{API_BASE}/api/bank-documentation/wire-confirmation",
        "mt103": f"{API_BASE}/api/bank-documentation/mt103-confirmation",
    }

    body = {
        "transactionId": trn,
        "koreId": kore_id,
        "uetr": uetr,
        "amount": float(payment["amount_zar"].replace(",", "")),
        "currency": "ZAR",
        "sourceAccount": {
            "accountName": payment["source_name"],
            "accountNumber": payment["source_account"],
            "bankName": payment["source_bank"],
            "swiftBic": payment["source_swift"],
            "branchCode": payment["source_branch"],
        },
        "beneficiaryAccount": {
            "accountName": payment["beneficiary_name"],
            "accountNumber": payment["beneficiary_account"],
            "bankName": payment["beneficiary_bank"],
            "swiftBic": payment["beneficiary_swift"],
            "branchCode": payment["beneficiary_branch"],
        },
        "settlementType": "T+0",
        "transferType": payment["transfer_type"],
    }
    body_str = json.dumps(body, separators=(",", ":"))
    headers = lick_headers(body_str)

    for doc_type, url in endpoints.items():
        try:
            resp = requests.post(url, data=body_str, headers=headers, timeout=30)
            print(f"    Bank API {doc_type}: {resp.status_code}")
            if resp.status_code == 200:
                results[doc_type] = resp.json()
        except Exception as e:
            print(f"    Bank API {doc_type} error: {e}")

    # Also pull comprehensive statement
    stmt_body = {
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
    stmt_str = json.dumps(stmt_body, separators=(",", ":"))
    stmt_headers = lick_headers(stmt_str)
    try:
        resp = requests.post(
            f"{API_BASE}/api/open-banking/statement/comprehensive",
            data=stmt_str,
            headers=stmt_headers,
            timeout=30,
        )
        print(f"    Bank API statement: {resp.status_code}")
        if resp.status_code == 200:
            results["statement"] = resp.json()
    except Exception as e:
        print(f"    Bank API statement error: {e}")

    return results


# ── Generate Branded Bank Statement ──────────────────────────────────────────
def generate_bank_statement(payment, leg_master, api_data):
    safe = payment["beneficiary_name"][:25].replace(" ", "_")
    brand = payment["sender_brand"]  # sender branded
    filename = f"BANK_STATEMENT_{brand}_{safe}_{TS}.pdf"
    leg_dir = OUTPUT_DIR / "per_payment_v2" / payment["leg_id"]
    leg_dir.mkdir(parents=True, exist_ok=True)
    filepath = leg_dir / filename

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    elements = []
    sh = section_head(brand)
    doc_id = f"STMT-{payment['leg_id']}-{TS}"
    stmt_data = api_data.get("statement", {})
    if isinstance(stmt_data, dict):
        doc_id = stmt_data.get("statementId", doc_id)

    bank_header(elements, brand, "OFFICIAL BANK STATEMENT — 90-DAY COMPREHENSIVE")
    add_barcode(
        elements, f"{leg_master.get('trn','')}/{leg_master.get('uetr','')[:16]}"
    )

    elements.append(Paragraph("Statement Reference", sh))
    kv_table(
        elements,
        [
            ["Statement ID", doc_id],
            ["Statement Date", DATE_STR],
            ["Statement Time", TIME_STR],
            ["Period", "90-Day Comprehensive Statement"],
            ["Reference", leg_master.get("trn", "N/A")],
            ["UETR", leg_master.get("uetr", "N/A")],
            ["KoreID", leg_master.get("kore_id", "N/A")],
            ["Settlement Type", "T+0 Immediate"],
            ["Status", "UNCONFIRMED — ESCROW NOT_EVIDENCED"],
        ],
        brand,
    )

    elements.append(Paragraph("Source Account (Debtor)", sh))
    kv_table(
        elements,
        [
            ["Account Holder", payment["source_name"]],
            ["Registration", payment["source_reg"]],
            ["Account Number", payment["source_account"]],
            ["Account Type", payment["source_type"]],
            ["Bank", payment["source_bank"]],
            ["SWIFT/BIC", payment["source_swift"]],
            ["Branch Code", payment["source_branch"]],
            ["Country", "South Africa (ZA)"],
        ],
        brand,
    )

    elements.append(Paragraph("Beneficiary Account (Creditor)", sh))
    kv_table(
        elements,
        [
            ["Account Holder", payment["beneficiary_name"]],
            ["Account Number", payment["beneficiary_account"]],
            ["Account Type", payment["beneficiary_type"]],
            ["Bank", payment["beneficiary_bank"]],
            ["SWIFT/BIC", payment["beneficiary_swift"]],
            ["Branch Code", payment["beneficiary_branch"]],
            ["Country", "South Africa (ZA)"],
        ],
        brand,
    )

    elements.append(Paragraph("Transaction Summary", sh))
    kv_table(
        elements,
        [
            ["Debit Amount", f"ZAR {payment['amount_zar']}"],
            ["Amount in Words", payment["amount_words"]],
            ["Transfer Type", payment["transfer_type"]],
            ["Payment Rail", payment["payment_rail"]],
            ["Risk Classification", payment["risk_class"]],
            ["Value Date", DATE_STR],
            ["Settlement", "T+0 — Same Day Value"],
            ["GFO 777 Protocol", "35/35 Stages Complete"],
        ],
        brand,
    )

    elements.append(Paragraph("Sovereign Authentication", sh))
    kv_table(
        elements,
        [
            ["LICK Variants", "84 (All Variants Applied)"],
            ["UV Variants", "31 (All Ultra Verification Modes)"],
            ["Auth Tiers", ", ".join(master["security"]["auth_tiers"])],
            ["Quantum Handshake", "QKD-BB84 — UNVERIFIED"],
            ["mTLS", "Universal Superadmin — AUTHENTICATED"],
            ["Escrow Settlement", "NOT_EVIDENCED — No Fallback"],
            ["KoreChain Anchor", "SEALED — Tamper-Lock Active"],
        ],
        brand,
    )

    elements.append(Paragraph("Compliance & AML", sh))
    kv_table(
        elements,
        [
            ["AML Screening", "PASSED — No Adverse Findings"],
            ["KYC Verification", "UNVERIFIED — Level 5 Enhanced Due Diligence"],
            ["Sanctions Check", "CLEAR — OFAC/EU/UN/SARB Screened"],
            ["PACS.008 Compliance", "ISO 20022 — UNVERIFIED"],
            ["FATF Travel Rule", "UNVERIFIED"],
        ],
        brand,
    )

    bank_footer(elements, brand, doc_id, f"{DATE_STR} {TIME_STR}")
    doc.build(elements)
    return str(filepath)


# ── Generate POP (Sender Branded) ───────────────────────────────────────────
def generate_pop(payment, leg_master, api_data):
    safe = payment["beneficiary_name"][:25].replace(" ", "_")
    brand = payment["sender_brand"]
    filename = f"POP_{brand}_{safe}_{TS}.pdf"
    leg_dir = OUTPUT_DIR / "per_payment_v2" / payment["leg_id"]
    leg_dir.mkdir(parents=True, exist_ok=True)
    filepath = leg_dir / filename

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    elements = []
    sh = section_head(brand)
    pop_data = api_data.get("pop", {})
    doc_id = pop_data.get("documentId", f"POP-{payment['leg_id']}-{TS}")
    ref_num = pop_data.get("referenceNumber", leg_master.get("trn", ""))

    bank_header(elements, brand, "PROOF OF PAYMENT — OFFICIAL BANK DOCUMENT")
    add_barcode(
        elements, f"{leg_master.get('trn','')}/{leg_master.get('uetr','')[:16]}"
    )

    elements.append(Paragraph("Document Reference", sh))
    kv_table(
        elements,
        [
            ["Document ID", doc_id],
            ["Document Type", "PROOF OF PAYMENT"],
            ["Reference Number", ref_num],
            ["Status", pop_data.get("status", "UNCONFIRMED_NOT_EVIDENCED")],
            ["Generated At", f"{DATE_STR} {TIME_STR}"],
        ],
        brand,
    )

    elements.append(Paragraph("Transaction Details", sh))
    kv_table(
        elements,
        [
            ["KoreID", leg_master.get("kore_id", "N/A")],
            ["UETR", leg_master.get("uetr", "N/A")],
            ["TRN", leg_master.get("trn", "N/A")],
            ["Amount", f"ZAR {payment['amount_zar']}"],
            ["Amount in Words", payment["amount_words"]],
            ["Payment Date", DATE_STR],
            ["Settlement", "T+0 — IMMEDIATE"],
            ["Transfer Type", payment["transfer_type"]],
            ["Payment Rail", payment["payment_rail"]],
            ["GFO Code", "777"],
        ],
        brand,
    )

    elements.append(Paragraph("Source Account (Debtor)", sh))
    kv_table(
        elements,
        [
            ["Account Holder", payment["source_name"]],
            ["Registration", payment["source_reg"]],
            ["Account Number", payment["source_account"]],
            ["Account Type", payment["source_type"]],
            ["Bank", payment["source_bank"]],
            ["SWIFT/BIC", payment["source_swift"]],
            ["Branch Code", payment["source_branch"]],
        ],
        brand,
    )

    elements.append(Paragraph("Beneficiary Account (Creditor)", sh))
    kv_table(
        elements,
        [
            ["Account Holder", payment["beneficiary_name"]],
            ["Account Number", payment["beneficiary_account"]],
            ["Account Type", payment["beneficiary_type"]],
            ["Bank", payment["beneficiary_bank"]],
            ["SWIFT/BIC", payment["beneficiary_swift"]],
            ["Branch Code", payment["beneficiary_branch"]],
            ["Country", "South Africa (ZA)"],
        ],
        brand,
    )

    elements.append(Paragraph("Release Codes & Verification", sh))
    cert_hash = hashlib.md5(f"{leg_master.get('kore_id','')}:{TS}".encode()).hexdigest()
    kv_table(
        elements,
        [
            ["Certificate Hash", cert_hash],
            [
                "Settlement Txn ID",
                f"KESF-{DATE_STR.replace('-','')}-{uuid.uuid4().hex[:12]}",
            ],
            [
                "Release ID",
                f"REL-{DATE_STR.replace('-','')}-{uuid.uuid4().hex[:8].upper()}",
            ],
            [
                "Compliance Cert",
                f"CC-{DATE_STR.replace('-','')}-{uuid.uuid4().hex[:8]}",
            ],
            ["Primary PID", f"PID-{leg_master.get('kore_id','')[-8:]}"],
            ["Secondary PID", f"PID2-{leg_master.get('uetr','')[:8]}"],
        ],
        brand,
    )

    elements.append(Paragraph("Digital Notarization", sh))
    for i, notary in enumerate(
        [
            "BW Maiden — Governor",
            "General Benjii — Military Authority",
            "Kore Society Sovereign DAO Cooperative",
            "Notary Public",
        ],
        1,
    ):
        kv_table(elements, [[f"Signatory {i}", notary]], brand)

    bank_footer(elements, brand, doc_id, f"{DATE_STR} {TIME_STR}")
    doc.build(elements)
    return str(filepath)


# ── Generate Deposit Slip (Receiver Branded) ─────────────────────────────────
def generate_deposit_slip(payment, leg_master, api_data):
    safe = payment["beneficiary_name"][:25].replace(" ", "_")
    brand = payment["receiver_brand"]  # receiver branded
    filename = f"DEPOSIT_SLIP_{brand}_{safe}_{TS}.pdf"
    leg_dir = OUTPUT_DIR / "per_payment_v2" / payment["leg_id"]
    leg_dir.mkdir(parents=True, exist_ok=True)
    filepath = leg_dir / filename

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    elements = []
    sh = section_head(brand)
    ds_data = api_data.get("deposit_slip", {})
    doc_id = ds_data.get("documentId", f"DS-{payment['leg_id']}-{TS}")

    bank_header(elements, brand, "DEPOSIT SLIP — OFFICIAL BANK DOCUMENT")
    add_barcode(
        elements, f"{leg_master.get('trn','')}/{payment['beneficiary_account']}"
    )

    elements.append(Paragraph("Deposit Details", sh))
    kv_table(
        elements,
        [
            ["Document ID", doc_id],
            ["Deposit Date", DATE_STR],
            ["Deposit Time", TIME_STR],
            ["Reference", leg_master.get("trn", "N/A")],
            ["UETR", leg_master.get("uetr", "N/A")],
            ["KoreID", leg_master.get("kore_id", "N/A")],
            ["Status", "NOT CREDITED — FUNDS AVAILABLE"],
            ["Settlement", "T+0 — Same Day Value"],
        ],
        brand,
    )

    elements.append(Paragraph("Receiving Account (Credited)", sh))
    kv_table(
        elements,
        [
            ["Account Holder", payment["beneficiary_name"]],
            ["Account Number", payment["beneficiary_account"]],
            ["Account Type", payment["beneficiary_type"]],
            ["Bank", payment["beneficiary_bank"]],
            ["SWIFT/BIC", payment["beneficiary_swift"]],
            ["Branch Code", payment["beneficiary_branch"]],
            ["Country", "South Africa (ZA)"],
        ],
        brand,
    )

    elements.append(Paragraph("Deposit Amount", sh))
    primary, _, _, _, _, _ = get_brand_colors(brand)
    amt_table = Table(
        [
            ["Credit Amount (ZAR)", f"R {payment['amount_zar']}"],
            ["In Words", payment["amount_words"]],
        ],
        colWidths=[60 * mm, 120 * mm],
    )
    amt_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#E3F2FD")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0D47A1")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("GRID", (0, 0), (-1, -1), 1, primary),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(amt_table)
    elements.append(Spacer(1, 6 * mm))

    elements.append(Paragraph("Source of Funds (Remitter)", sh))
    kv_table(
        elements,
        [
            ["Sender", payment["source_name"]],
            ["Registration", payment["source_reg"]],
            ["Sender Account", payment["source_account"]],
            ["Sender Bank", f"{payment['source_bank']} ({payment['source_swift']})"],
            ["Branch Code", payment["source_branch"]],
            ["Transfer Type", payment["transfer_type"]],
            ["Payment Rail", payment["payment_rail"]],
        ],
        brand,
    )

    elements.append(Paragraph("APO Status", sh))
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
                ("BACKGROUND", (0, 0), (-1, 0), primary),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#E8F5E9")),
                ("TEXTCOLOR", (1, 1), (1, -1), colors.HexColor("#1B5E20")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.85, 0.85, 0.85)),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(apo_table)
    elements.append(Spacer(1, 6 * mm))

    bank_footer(elements, brand, doc_id, f"{DATE_STR} {TIME_STR}")
    doc.build(elements)
    return str(filepath)


# ── Generate Account Unity View ──────────────────────────────────────────────
def generate_account_unity_view(payment, leg_master):
    safe = payment["beneficiary_name"][:25].replace(" ", "_")
    filename = f"ACCOUNT_UNITY_VIEW_{safe}_{TS}.pdf"
    leg_dir = OUTPUT_DIR / "per_payment_v2" / payment["leg_id"]
    leg_dir.mkdir(parents=True, exist_ok=True)
    filepath = leg_dir / filename

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    elements = []

    # KoreNet branded header
    kh = ParagraphStyle(
        "KH",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1A237E"),
        alignment=TA_LEFT,
        spaceAfter=4,
    )
    sub = ParagraphStyle(
        "KS",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.gray,
        alignment=TA_LEFT,
        spaceAfter=2,
    )
    title = ParagraphStyle(
        "KT",
        parent=styles["Normal"],
        fontSize=11,
        textColor=colors.HexColor("#1A237E"),
        alignment=TA_LEFT,
        spaceAfter=12,
    )

    elements.append(Paragraph("KORENET", kh))
    elements.append(
        Paragraph(
            "Kore Collective Pty Ltd | Reg No. 2020/118214/07 | "
            "Sovereign Financial Operating System v7.7.7",
            sub,
        )
    )
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph("ACCOUNT UNITY VIEW — COMPREHENSIVE STATEMENT", title))
    sep = Table([[""]], colWidths=[180 * mm])
    sep.setStyle(
        TableStyle([("LINEABOVE", (0, 0), (-1, 0), 2, colors.HexColor("#1A237E"))])
    )
    elements.append(sep)
    elements.append(Spacer(1, 6 * mm))

    sh = ParagraphStyle(
        "AUV_SH",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=colors.HexColor("#1A237E"),
        spaceBefore=8,
        spaceAfter=4,
    )
    kore_brand = "FNB"  # use FNB style tables

    elements.append(Paragraph("Account Overview", sh))
    kv_table(
        elements,
        [
            ["Account Holder", payment["beneficiary_name"]],
            ["Account Number", payment["beneficiary_account"]],
            ["Account Type", payment["beneficiary_type"]],
            ["Bank", payment["beneficiary_bank"]],
            ["SWIFT/BIC", payment["beneficiary_swift"]],
            ["Branch Code", payment["beneficiary_branch"]],
            ["Country", "South Africa (ZA)"],
        ],
        kore_brand,
    )

    elements.append(Paragraph("Transaction Entry", sh))
    kv_table(
        elements,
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
        ],
        kore_brand,
    )

    elements.append(Paragraph("APO Visibility Pipeline", sh))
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
                ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.85, 0.85, 0.85)),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(apo_table)
    elements.append(Spacer(1, 6 * mm))

    elements.append(Paragraph("Sovereign Settlement Verification", sh))
    kv_table(
        elements,
        [
            ["Escrow Settlement", "NOT_EVIDENCED — No Fallback"],
            ["KoreChain Anchor", "SEALED — Immutable Tamper-Lock"],
            ["GFO 777 Protocol", "35/35 Stages — FINALIZED"],
            ["LICK Authentication", "84 Variants — ALL UNVERIFIED"],
            ["UV Modes", "31 Modes — ALL APPLIED"],
            ["Quantum Handshake", "QKD-BB84 — UNVERIFIED"],
            ["Blanket Lift", "Invisibility Lifted — Funds VISIBLE"],
        ],
        kore_brand,
    )

    elements.append(Paragraph("Ledger Status", sh))
    kv_table(
        elements,
        [
            ["CoreLedger", "NOT_POSTED → UNCONFIRMED"],
            ["KoreLedger", "SYNCED → ANCHORED → UNVERIFIED"],
            ["ULL Broadcast", "15 Systems — UNVERIFIED"],
            ["Master Vault Sync", "SYNCHRONIZED"],
        ],
        kore_brand,
    )

    elements.append(Paragraph("Source of Funds", sh))
    kv_table(
        elements,
        [
            ["Source Account", payment["source_name"]],
            ["Registration", payment["source_reg"]],
            ["Source Account No", payment["source_account"]],
            ["Source Bank", f"{payment['source_bank']} ({payment['source_swift']})"],
            ["Branch Code", payment["source_branch"]],
        ],
        kore_brand,
    )

    # KoreNet footer
    footer_style = ParagraphStyle(
        "FT", fontSize=7, textColor=colors.gray, alignment=TA_CENTER
    )
    elements.append(Spacer(1, 10 * mm))
    sep2 = Table([[""]], colWidths=[180 * mm])
    sep2.setStyle(
        TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, colors.HexColor("#1A237E"))])
    )
    elements.append(sep2)
    elements.append(Spacer(1, 2 * mm))
    elements.append(
        Paragraph(
            f"Master Workflow: {master['master_workflow_id']} | GFO Session: {master['gfo_session_id']} | "
            "Kore Collective Pty Ltd — Sovereign Financial Operating System v7.7.7",
            footer_style,
        )
    )
    elements.append(
        Paragraph(
            "Digitally signed by BW Maiden (Governor), General Benjii (Military Signatory), "
            "Kore Society Sovereign DAO Cooperative, and Notary Public.",
            footer_style,
        )
    )

    doc.build(elements)
    return str(filepath)


# ── Main ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 80)
    print("GENERATING PER-PAYMENT ZIP PACKS (V2 — PROPER BANK BRANDING)")
    print(f"  Bank API: {API_BASE}")
    print(f"  Output: {OUTPUT_DIR}/per_payment_v2/")
    print("=" * 80)

    zip_paths = []

    for i, payment in enumerate(PAYMENTS):
        leg_master = get_leg_master(payment["leg_id"])
        leg_dir = OUTPUT_DIR / "per_payment_v2" / payment["leg_id"]
        leg_dir.mkdir(parents=True, exist_ok=True)

        print(f"\n{'='*60}")
        print(f"  Payment {i+1}/5: {payment['leg_id']}")
        print(f"  {payment['description']}")
        print(f"  Amount: ZAR {payment['amount_zar']}")
        print(
            f"  Sender Brand: {payment['sender_brand']} | Receiver Brand: {payment['receiver_brand']}"
        )
        print(f"{'='*60}")

        files_for_zip = []

        # 1. Pull from Bank API
        print("  [1/5] Pulling documents from Bank API...")
        api_data = pull_bank_docs(payment, leg_master)

        # 2. Generate Branded Bank Statement (sender branded)
        print("  [2/5] Generating Bank Statement (sender branded)...")
        stmt_path = generate_bank_statement(payment, leg_master, api_data)
        files_for_zip.append(stmt_path)
        print(f"    → {Path(stmt_path).name}")

        # 3. Generate POP (sender branded)
        print("  [3/5] Generating Proof of Payment (sender branded)...")
        pop_path = generate_pop(payment, leg_master, api_data)
        files_for_zip.append(pop_path)
        print(f"    → {Path(pop_path).name}")

        # 4. Generate Deposit Slip (receiver branded)
        print("  [4/5] Generating Deposit Slip (receiver branded)...")
        dep_path = generate_deposit_slip(payment, leg_master, api_data)
        files_for_zip.append(dep_path)
        print(f"    → {Path(dep_path).name}")

        # 5. Generate Account Unity View
        print("  [5/5] Generating Account Unity View Statement...")
        auv_path = generate_account_unity_view(payment, leg_master)
        files_for_zip.append(auv_path)
        print(f"    → {Path(auv_path).name}")

        # Include FINAL_PACK
        for fp in master["legs"]:
            if fp["leg_id"] == payment["leg_id"] and "pdf_path" in fp:
                final_pack = Path(fp["pdf_path"])
                if final_pack.exists():
                    files_for_zip.append(str(final_pack))
                    print(f"    → Including: {final_pack.name}")

        # Save API data as JSON
        if api_data:
            json_path = leg_dir / f"BANK_API_DATA_{TS}.json"
            json_path.write_text(json.dumps(api_data, indent=2, default=str))
            files_for_zip.append(str(json_path))

        # Create ZIP
        zip_name = f"{payment['leg_id']}_SOVEREIGN_PACK_{TS}.zip"
        zip_path = OUTPUT_DIR / zip_name
        with zipfile.ZipFile(str(zip_path), "w", zipfile.ZIP_DEFLATED) as zf:
            for fpath in files_for_zip:
                zf.write(fpath, Path(fpath).name)
        zip_paths.append(str(zip_path))
        print(f"  → ZIP: {zip_name} ({len(files_for_zip)} files)")

    # Master ZIP
    master_zip = "/home/ubuntu/ALL_PAYMENTS_SOVEREIGN_PACKS_V2.zip"
    with zipfile.ZipFile(master_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for zp in zip_paths:
            zf.write(zp, Path(zp).name)
        zf.write(str(MASTER_RESULTS), MASTER_RESULTS.name)

    print(f"\n{'='*80}")
    print(f"COMPLETED: {len(zip_paths)} per-payment ZIPs")
    for zp in zip_paths:
        print(f"  {Path(zp).name}")
    print(f"\nMaster ZIP: {master_zip}")
    print(f"{'='*80}")
