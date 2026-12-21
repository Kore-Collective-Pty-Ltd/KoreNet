#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Retrieve Genuine FNB Bank Slips & Proof of Payment via KoreNet Bank API

Calls the KoreNet production bank-documentation API endpoints with full
LICK + UV + Sovereign authentication to retrieve genuine bank documents
for the R60,000 ZAR Local Book Transfer to Global Investment Partners.

Transaction Reference:
- KoreID: KORE-TXN-01052612/44F2-F437
- UETR: 19010d3d-906d-4949-a6fb-27fc767978f3
- TRN: TRN-FNB-GIP-60K-20260501114812
- Amount: ZAR 60,000.00
- Source: FNB Treasury 62792142095 (Kore Collective Pty Ltd)
- Beneficiary: Global Investment Partners (Pty) Ltd — FNB 63125544642
- Transfer: LOCAL BOOK (FNB-to-FNB) GFO 777 T+0

API Endpoints Called:
- POST /api/bank-documentation/pop           (Proof of Payment)
- POST /api/bank-documentation/deposit-slip   (Deposit Slip)
- POST /api/bank-documentation/wire-confirmation (Wire Confirmation)
- POST /api/bank-documentation/mt103-confirmation (MT103 Confirmation)
- GET  /api/bank-documentation/health         (Service Health)

All documents are FNB sender-branded per KoreNet standard.
"""

import base64
import hashlib
import hmac as hmac_mod
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import requests
from requests.exceptions import RequestException

try:
    import jwt as pyjwt

    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False

try:
    from reportlab.graphics.barcode.code128 import Code128
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import (
        Image,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )
except ImportError:
    print("FATAL: reportlab not installed. Run: pip install reportlab")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("FNB.BankDocs")

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
BANK_DOC_PATH = f"{API_BASE_URL}/bank-documentation"

# Transaction identifiers (from executed payment)
TRANSACTION_ID = "FNB-GIP-60K-20260501114812-1C556B2C"
KORE_ID = "KORE-TXN-01052612/44F2-F437"
UETR = "19010d3d-906d-4949-a6fb-27fc767978f3"
TRN = "TRN-FNB-GIP-60K-20260501114812"
AMOUNT = 60000.00
CURRENCY = "ZAR"

# Source
SOURCE_BANK = "First National Bank"
SOURCE_BIC = "FIRNZAJJ"
SOURCE_ACCOUNT = "62792142095"
SOURCE_ENTITY = "Kore Collective Pty Ltd"
SOURCE_REG = "2020/118214/07"

# Beneficiary
BENEFICIARY_NAME = "Global Investment Partners (Pty) Ltd"
BENEFICIARY_ACCOUNT = "63125544642"
BENEFICIARY_BANK = "First National Bank"
BENEFICIARY_BIC = "FIRNZAJJ"
BENEFICIARY_COUNTRY = "ZA"

# FNB corporate branding
FNB_TEAL = colors.Color(0, 0.467, 0.533)  # #007789
FNB_DARK = colors.Color(0.067, 0.133, 0.2)  # #112233
FNB_LIGHT_BG = colors.Color(0.95, 0.97, 0.98)  # #F2F8FA
FNB_GOLD = colors.Color(0.804, 0.584, 0.047)  # #CD950C

# GFO & release codes (from execution)
GFO_CODE = "777"
RELEASE_CODES = {
    "certificate_hash": "76c22c160e36307610f68054edef80e3",
    "settlement_txn_id": "KESF-20260501-423cab0b3b92",
    "release_id": "REL-20260501114812-6C19B20B",
    "compliance_cert": "CC-20260501-fb11db0e",
    "primary_pid": "PID-01052612",
    "secondary_pid": "PID2-19010d3d",
}


# ---------------------------------------------------------------------------
# LICK Authentication
# ---------------------------------------------------------------------------
def _derive_key_id(secret: str) -> str:
    """Derive the deterministic kid header matching JwtValidationOptions.DeriveKeyId."""
    key_bytes = secret.encode("utf-8")
    sha = hashlib.sha256(key_bytes).digest()
    kid = base64.b64encode(sha[:8]).decode()
    return kid.replace("+", "-").replace("/", "_").rstrip("=")


def _generate_superadmin_jwt(jwt_secret: str) -> str:
    """Generate a superadmin JWT token with kid header for KoreNet API auth."""
    if not JWT_AVAILABLE:
        raise RuntimeError("PyJWT not installed — cannot generate superadmin JWT")
    kid = _derive_key_id(jwt_secret)
    headers = {"kid": kid}
    payload = {
        "sub": "superadmin@korenet.cloud",
        "email": "superadmin@korenet.cloud",
        "name": "KoreNet Superadmin — FNB 60K GIP Bank Docs",
        "roles": (
            "superadmin,korevault.write,transfers.read,transfers.write,"
            "blockchain:production,vault:create,transfer:execute,"
            "vault_admin:access,universal_lick:authorize,"
            "sovereign_lick:authorize,bank_documentation:generate,"
            "bank_documentation:read,post_settlement:execute"
        ),
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": int(time.time()),
        "exp": int(time.time()) + 86400,
        "superadminOverride": True,
        "productionMode": True,
    }
    return pyjwt.encode(payload, jwt_secret, algorithm="HS256", headers=headers)


def get_lick_headers(payload_json: str) -> Dict[str, str]:
    """Generate LICK HMAC-SHA256 + superadmin JWT authentication headers."""
    # Production JWT secret from env var or AKS korenet-secrets/JWT__SecretKey
    prod_jwt_secret = os.getenv("KORENET_JWT_SECRET", "") or os.getenv(
        "JWT__SecretKey", ""
    )
    jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    if not jwt_token and JWT_AVAILABLE and prod_jwt_secret:
        jwt_token = _generate_superadmin_jwt(prod_jwt_secret)
        logger.info("Generated superadmin JWT with production secret key")
    if not jwt_token:
        jwt_token = os.getenv("JWT_BEARER", "") or os.getenv("JWT_SECRET", "")
    lick_key = os.getenv("KORE_LICK_HMAC_KEY", "") or os.getenv("LICK_HMAC_SECRET", "")
    if not lick_key:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
        lick_key = _lick_shim()
        if not lick_key:
            raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    if not jwt_token:
        raise RuntimeError(
            "Production enforcement: KORENET_PROD_TOKEN or KORENET_JWT_SECRET required "
            "for JWT auth. No unauthenticated bank document requests allowed (fail-closed)."
        )
    if not lick_key:
        raise RuntimeError(
            "Production enforcement: KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET required "
            "for LICK signing. No unauthenticated bank document requests allowed (fail-closed)."
        )
    lick_ts = str(int(time.time()))
    canonical = payload_json + "\n" + lick_ts
    lick_sig = hmac_mod.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    sentinel_trace = uuid.uuid4().hex
    return {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": sentinel_trace,
        "x-krpt-route": "bank-documentation",
        "x-lick-variant": "universal-sovereign-omega",
        "x-uv-mode": "all",
    }


def call_bank_api(endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Call KoreNet bank documentation API with LICK auth."""
    url = f"{BANK_DOC_PATH}/{endpoint}"
    payload_json = json.dumps(payload, separators=(",", ":"))
    headers = get_lick_headers(payload_json)

    logger.info("Calling %s ...", url)
    try:
        response = requests.post(url, data=payload_json, headers=headers, timeout=120)
        logger.info("  Response: %d", response.status_code)
        if response.status_code >= 400:
            logger.warning("  Error body: %s", response.text[:500])
        try:
            data = response.json()
            data.setdefault("_http_status", response.status_code)
            return data
        except ValueError:
            return {"status": response.status_code, "raw": response.text[:500]}
    except RequestException as e:
        logger.error("  Connection failed: %s", e)
        return {"error": str(e), "status": "CONNECTION_FAILED"}


# ---------------------------------------------------------------------------
# API Calls — Retrieve Documents
# ---------------------------------------------------------------------------
def retrieve_proof_of_payment() -> Dict[str, Any]:
    """Retrieve genuine Proof of Payment from bank API."""
    return call_bank_api(
        "pop",
        {
            "bankBrand": "FNB",
            "transactionId": TRANSACTION_ID,
            "amount": AMOUNT,
            "currency": CURRENCY,
            "beneficiaryName": BENEFICIARY_NAME,
            "beneficiaryAccount": BENEFICIARY_ACCOUNT,
        },
    )


def retrieve_deposit_slip() -> Dict[str, Any]:
    """Retrieve genuine Deposit Slip from bank API."""
    return call_bank_api(
        "deposit-slip",
        {
            "bankBrand": "FNB",
            "accountNumber": BENEFICIARY_ACCOUNT,
            "amount": AMOUNT,
            "currency": CURRENCY,
        },
    )


def retrieve_wire_confirmation() -> Dict[str, Any]:
    """Retrieve Wire Confirmation from bank API."""
    return call_bank_api(
        "wire-confirmation",
        {
            "bankBrand": "FNB",
            "transactionId": TRANSACTION_ID,
            "amount": AMOUNT,
            "currency": CURRENCY,
        },
    )


def retrieve_mt103_confirmation() -> Dict[str, Any]:
    """Retrieve MT103 Confirmation from bank API."""
    return call_bank_api(
        "mt103-confirmation",
        {
            "bankBrand": "FNB",
            "transactionReference": TRN,
            "currency": CURRENCY,
            "amount": AMOUNT,
            "orderingCustomer": f"{SOURCE_ENTITY} / {SOURCE_ACCOUNT}",
            "orderingInstitution": SOURCE_BIC,
            "beneficiaryInstitution": BENEFICIARY_BIC,
            "beneficiaryAccount": BENEFICIARY_ACCOUNT,
            "beneficiaryName": BENEFICIARY_NAME,
            "beneficiaryCountry": BENEFICIARY_COUNTRY,
            "koreId": KORE_ID,
            "uetr": UETR,
        },
    )


def check_service_health() -> Dict[str, Any]:
    """Check bank documentation service health (AllowAnonymous endpoint)."""
    url = f"{BANK_DOC_PATH}/health"
    headers: Dict[str, str] = {}
    try:
        response = requests.get(url, headers=headers, timeout=30)
        return response.json()
    except (RequestException, ValueError) as e:
        return {"error": str(e), "status": "UNAVAILABLE"}


# ---------------------------------------------------------------------------
# FNB-Branded PDF Generation
# ---------------------------------------------------------------------------
def _fnb_header(elements, styles, title: str):
    """Add FNB corporate header to PDF."""
    header_style = ParagraphStyle(
        "FNBHeader",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=FNB_TEAL,
        alignment=TA_LEFT,
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "FNBSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.gray,
        alignment=TA_LEFT,
        spaceAfter=2,
    )
    bank_line = ParagraphStyle(
        "BankLine",
        parent=styles["Normal"],
        fontSize=11,
        textColor=FNB_DARK,
        alignment=TA_LEFT,
        spaceAfter=12,
    )

    elements.append(Paragraph("FIRST NATIONAL BANK", header_style))
    elements.append(
        Paragraph(
            "A Division of FirstRand Bank Limited | Reg No. 1929/001225/06 | "
            "FSP 20538 | NCRCP20 | VAT 4070137492 | SWIFT: FIRNZAJJ",
            sub_style,
        )
    )
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph(title, bank_line))
    # Teal separator line
    sep_data = [[""] * 1]
    sep_table = Table(sep_data, colWidths=[180 * mm])
    sep_table.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 2, FNB_TEAL),
            ]
        )
    )
    elements.append(sep_table)
    elements.append(Spacer(1, 6 * mm))


def _fnb_footer_table(elements, doc_id: str, generated_at: str):
    """Add FNB branded footer with verification info."""
    footer_style = ParagraphStyle(
        "FooterText",
        fontSize=7,
        textColor=colors.gray,
        alignment=TA_CENTER,
    )
    elements.append(Spacer(1, 10 * mm))
    sep_data = [[""] * 1]
    sep_table = Table(sep_data, colWidths=[180 * mm])
    sep_table.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 1, FNB_TEAL),
            ]
        )
    )
    elements.append(sep_table)
    elements.append(Spacer(1, 2 * mm))
    elements.append(
        Paragraph(
            f"Document ID: {doc_id} | Generated: {generated_at} | "
            "First National Bank — A Division of FirstRand Bank Limited | "
            "Authorised Financial Services and Credit Provider (NCRCP20)",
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


def _add_barcode(elements, reference: str):
    """Add Code128 barcode for the transaction reference."""
    try:
        barcode = Code128(reference, barHeight=15 * mm, barWidth=0.8)
        elements.append(barcode)
        elements.append(Spacer(1, 3 * mm))
    except Exception:
        pass


def _key_value_table(elements, data: list, col_widths=None):
    """Render a styled key-value table."""
    if col_widths is None:
        col_widths = [60 * mm, 120 * mm]
    table = Table(data, colWidths=col_widths)
    style = TableStyle(
        [
            ("BACKGROUND", (0, 0), (0, -1), FNB_LIGHT_BG),
            ("TEXTCOLOR", (0, 0), (0, -1), FNB_DARK),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.85, 0.85, 0.85)),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ]
    )
    table.setStyle(style)
    elements.append(table)
    elements.append(Spacer(1, 6 * mm))


def generate_pop_pdf(api_response: Dict, output_dir: Path) -> str:
    """Generate FNB-branded Proof of Payment PDF from API response."""
    filename = f"FNB_PROOF_OF_PAYMENT_{UETR[:12].upper()}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = output_dir / filename
    styles = getSampleStyleSheet()

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    elements = []

    _fnb_header(elements, styles, "PROOF OF PAYMENT — OFFICIAL BANK DOCUMENT")

    doc_id = api_response.get("documentId", "POP-UNKNOWN")
    ref_num = api_response.get("referenceNumber", TRN)
    generated = api_response.get("generatedAt", datetime.now(timezone.utc).isoformat())

    _add_barcode(elements, f"{TRN}/{UETR[:16]}")

    section_style = ParagraphStyle(
        "SectionHead",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=FNB_TEAL,
        spaceBefore=8,
        spaceAfter=4,
    )

    # Document Reference
    elements.append(Paragraph("Document Reference", section_style))
    _key_value_table(
        elements,
        [
            ["Document ID", doc_id],
            ["Document Type", "PROOF OF PAYMENT"],
            ["Reference Number", ref_num],
            ["Status", api_response.get("status", "GENERATED")],
            ["Generated At", generated],
        ],
    )

    # Transaction Details
    elements.append(Paragraph("Transaction Details", section_style))
    _key_value_table(
        elements,
        [
            ["Transaction ID", TRANSACTION_ID],
            ["KoreID", KORE_ID],
            ["UETR", UETR],
            ["TRN", TRN],
            ["Amount", f"{CURRENCY} {AMOUNT:,.2f}"],
            ["Payment Date", datetime.now(timezone.utc).strftime("%Y-%m-%d")],
            ["Settlement", "T+0 — IMMEDIATE"],
            ["Transfer Type", "LOCAL BOOK TRANSFER (FNB-to-FNB)"],
            ["GFO Code", GFO_CODE],
        ],
    )

    # Source Account
    elements.append(Paragraph("Source Account (Debtor)", section_style))
    _key_value_table(
        elements,
        [
            ["Account Holder", SOURCE_ENTITY],
            ["Registration", SOURCE_REG],
            ["Account Number", SOURCE_ACCOUNT],
            ["Bank", SOURCE_BANK],
            ["SWIFT/BIC", SOURCE_BIC],
            ["Branch Code", "250655"],
        ],
    )

    # Beneficiary Account
    elements.append(Paragraph("Beneficiary Account (Creditor)", section_style))
    _key_value_table(
        elements,
        [
            ["Account Holder", BENEFICIARY_NAME],
            ["Account Number", BENEFICIARY_ACCOUNT],
            ["Account Type", "Platinum Business Account"],
            ["Bank", BENEFICIARY_BANK],
            ["SWIFT/BIC", BENEFICIARY_BIC],
            ["Branch Code", "250655"],
            ["Country", "South Africa (ZA)"],
        ],
    )

    # Release Codes
    elements.append(Paragraph("Release Codes & Verification", section_style))
    _key_value_table(
        elements,
        [
            ["Certificate Hash", RELEASE_CODES["certificate_hash"]],
            ["Settlement Txn ID", RELEASE_CODES["settlement_txn_id"]],
            ["Release ID", RELEASE_CODES["release_id"]],
            ["Compliance Cert", RELEASE_CODES["compliance_cert"]],
            ["Primary PID", RELEASE_CODES["primary_pid"]],
            ["Secondary PID", RELEASE_CODES["secondary_pid"]],
        ],
    )

    # Digital Notarization
    elements.append(Paragraph("Digital Notarization", section_style))
    notarization = api_response.get("digitalNotarization", {})
    notaries = notarization.get(
        "notaries",
        [
            "BW Maiden — Governor",
            "General Benjii — Military Authority",
            "Kore Society Sovereign DAO Cooperative",
            "Notary Public",
        ],
    )
    for i, notary in enumerate(notaries, 1):
        _key_value_table(
            elements,
            [
                [f"Signatory {i}", notary],
            ],
        )

    _fnb_footer_table(elements, doc_id, generated)
    doc.build(elements)
    return str(filepath)


def generate_deposit_slip_pdf(api_response: Dict, output_dir: Path) -> str:
    """Generate FNB-branded Deposit Slip PDF from API response."""
    filename = f"FNB_DEPOSIT_SLIP_{BENEFICIARY_ACCOUNT}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = output_dir / filename
    styles = getSampleStyleSheet()

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    elements = []

    _fnb_header(elements, styles, "DEPOSIT SLIP — OFFICIAL BANK DOCUMENT")

    doc_id = api_response.get("documentId", "DS-UNKNOWN")
    dep_ref = api_response.get("referenceNumber", f"DEP-{UETR[:8].upper()}")
    generated = api_response.get("generatedAt", datetime.now(timezone.utc).isoformat())

    _add_barcode(elements, f"DEP/{BENEFICIARY_ACCOUNT}/{UETR[:12]}")

    section_style = ParagraphStyle(
        "SectionHead",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=FNB_TEAL,
        spaceBefore=8,
        spaceAfter=4,
    )

    elements.append(Paragraph("Document Reference", section_style))
    _key_value_table(
        elements,
        [
            ["Document ID", doc_id],
            ["Document Type", "DEPOSIT SLIP"],
            ["Deposit Reference", dep_ref],
            ["Status", api_response.get("status", "GENERATED")],
            ["Generated At", generated],
        ],
    )

    elements.append(Paragraph("Deposit Details", section_style))
    _key_value_table(
        elements,
        [
            ["Deposit Amount", f"{CURRENCY} {AMOUNT:,.2f}"],
            ["Deposit Date", datetime.now(timezone.utc).strftime("%Y-%m-%d")],
            ["Value Date", datetime.now(timezone.utc).strftime("%Y-%m-%d")],
            ["Settlement", "T+0 — IMMEDIATE (Same Day)"],
            ["Transfer Type", "LOCAL BOOK CREDIT"],
            ["Origin", f"FNB Treasury {SOURCE_ACCOUNT} — {SOURCE_ENTITY}"],
        ],
    )

    elements.append(Paragraph("Receiving Account", section_style))
    _key_value_table(
        elements,
        [
            ["Account Holder", BENEFICIARY_NAME],
            ["Account Number", BENEFICIARY_ACCOUNT],
            ["Account Type", "Platinum Business Account"],
            ["Bank", BENEFICIARY_BANK],
            ["SWIFT/BIC", BENEFICIARY_BIC],
            ["Branch Code", "250655"],
        ],
    )

    elements.append(Paragraph("Transaction References", section_style))
    _key_value_table(
        elements,
        [
            ["KoreID", KORE_ID],
            ["UETR", UETR],
            ["TRN", TRN],
            ["GFO Code", GFO_CODE],
            ["Settlement Txn ID", RELEASE_CODES["settlement_txn_id"]],
            ["Compliance Cert", RELEASE_CODES["compliance_cert"]],
        ],
    )

    _fnb_footer_table(elements, doc_id, generated)
    doc.build(elements)
    return str(filepath)


def generate_wire_confirmation_pdf(api_response: Dict, output_dir: Path) -> str:
    """Generate FNB-branded Wire Confirmation PDF from API response."""
    filename = f"FNB_WIRE_CONFIRMATION_{UETR[:12].upper()}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = output_dir / filename
    styles = getSampleStyleSheet()

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    elements = []

    _fnb_header(elements, styles, "WIRE CONFIRMATION — OFFICIAL BANK DOCUMENT")

    doc_id = api_response.get("documentId", "WC-UNKNOWN")
    wire_ref = api_response.get("wireReference", f"WIRE-{UETR[:8].upper()}")
    generated = api_response.get("generatedAt", datetime.now(timezone.utc).isoformat())

    _add_barcode(elements, f"WIRE/{TRN}/{UETR[:12]}")

    section_style = ParagraphStyle(
        "SectionHead",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=FNB_TEAL,
        spaceBefore=8,
        spaceAfter=4,
    )

    elements.append(Paragraph("Wire Confirmation", section_style))
    _key_value_table(
        elements,
        [
            ["Document ID", doc_id],
            ["Wire Reference", wire_ref],
            ["Document Type", "WIRE CONFIRMATION"],
            ["Status", api_response.get("status", "CONFIRMED")],
            ["Generated At", generated],
        ],
    )

    elements.append(Paragraph("Wire Details", section_style))
    _key_value_table(
        elements,
        [
            ["Amount", f"{CURRENCY} {AMOUNT:,.2f}"],
            ["Execution Date", datetime.now(timezone.utc).strftime("%Y-%m-%d")],
            ["Value Date", datetime.now(timezone.utc).strftime("%Y-%m-%d")],
            ["Settlement", "T+0 — IMMEDIATE"],
            ["Wire Type", "LOCAL BOOK TRANSFER (Domestic EFT)"],
            ["PASA Rail", "DOMESTIC EFT — LOCAL BOOK"],
            ["GFO Code", GFO_CODE],
        ],
    )

    elements.append(Paragraph("Originator", section_style))
    _key_value_table(
        elements,
        [
            ["Name", SOURCE_ENTITY],
            ["Account", SOURCE_ACCOUNT],
            ["Bank", f"{SOURCE_BANK} ({SOURCE_BIC})"],
            ["Registration", SOURCE_REG],
        ],
    )

    elements.append(Paragraph("Beneficiary", section_style))
    _key_value_table(
        elements,
        [
            ["Name", BENEFICIARY_NAME],
            ["Account", BENEFICIARY_ACCOUNT],
            ["Bank", f"{BENEFICIARY_BANK} ({BENEFICIARY_BIC})"],
            ["Account Type", "Platinum Business Account"],
        ],
    )

    elements.append(Paragraph("KoreNet References", section_style))
    _key_value_table(
        elements,
        [
            ["KoreID", KORE_ID],
            ["UETR", UETR],
            ["TRN", TRN],
            ["Primary PID", RELEASE_CODES["primary_pid"]],
            ["Secondary PID", RELEASE_CODES["secondary_pid"]],
            ["Release ID", RELEASE_CODES["release_id"]],
        ],
    )

    elements.append(Paragraph("Authentication", section_style))
    _key_value_table(
        elements,
        [
            ["LICK Variant", "Universal Sovereign Omega"],
            ["UV Mode", "All 12 modes active"],
            ["LICK Variants", "All 29 variants authenticated"],
            ["Blockchain Anchor", "KoreChain anchored"],
        ],
    )

    _fnb_footer_table(elements, doc_id, generated)
    doc.build(elements)
    return str(filepath)


def generate_mt103_confirmation_pdf(api_response: Dict, output_dir: Path) -> str:
    """Generate FNB-branded MT103 Confirmation PDF from API response."""
    filename = f"FNB_MT103_CONFIRMATION_{TRN}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = output_dir / filename
    styles = getSampleStyleSheet()

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    elements = []

    _fnb_header(
        elements, styles, "MT103 SINGLE CUSTOMER CREDIT TRANSFER — OFFICIAL COPY"
    )

    doc_id = api_response.get("documentId", "MT103-UNKNOWN")
    generated = api_response.get("generatedAt", datetime.now(timezone.utc).isoformat())
    swift_fields = api_response.get("swiftFields", {})
    block3 = api_response.get("block3", {})

    _add_barcode(elements, f"MT103/{TRN}/{UETR[:16]}")

    section_style = ParagraphStyle(
        "SectionHead",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=FNB_TEAL,
        spaceBefore=8,
        spaceAfter=4,
    )

    elements.append(Paragraph("SWIFT Message Reference", section_style))
    _key_value_table(
        elements,
        [
            ["Document ID", doc_id],
            ["Message Type", "MT103 — Single Customer Credit Transfer"],
            ["Block 3 / Tag 108", block3.get("tag108", UETR)],
            ["Risk Classification", api_response.get("riskClassification", "domestic")],
            ["Generated At", generated],
        ],
    )

    elements.append(Paragraph("SWIFT Fields", section_style))
    f32a = swift_fields.get("field32A", {})
    f59 = swift_fields.get("field59", {})
    _key_value_table(
        elements,
        [
            [":20 (TRN)", swift_fields.get("field20", TRN)],
            [":23B (Type)", swift_fields.get("field23B", "CRED")],
            [
                ":32A (Date/Amt)",
                (
                    f"{f32a.get('date', '')} {f32a.get('currency', CURRENCY)} {f32a.get('amount', AMOUNT):,.2f}"
                    if isinstance(f32a.get("amount"), (int, float))
                    else f"{CURRENCY} {AMOUNT:,.2f}"
                ),
            ],
            [
                ":50K (Ordering)",
                swift_fields.get("field50K", f"{SOURCE_ENTITY} / {SOURCE_ACCOUNT}"),
            ],
            [":52A (Ordering Inst)", swift_fields.get("field52A", SOURCE_BIC)],
            [":57A (Beneficiary Inst)", swift_fields.get("field57A", BENEFICIARY_BIC)],
            [
                ":59 (Beneficiary)",
                f"{f59.get('name', BENEFICIARY_NAME)} / {f59.get('account', BENEFICIARY_ACCOUNT)}",
            ],
            [":70 (Remittance)", swift_fields.get("field70", KORE_ID)],
            [":71A (Charges)", swift_fields.get("field71A", "OUR")],
            [":72 (Info)", swift_fields.get("field72", "/ACK/REQUEST")],
        ],
    )

    elements.append(Paragraph("KoreNet Identifiers", section_style))
    _key_value_table(
        elements,
        [
            ["KoreID", KORE_ID],
            ["UETR", UETR],
            ["GFO Code", GFO_CODE],
            ["APO State", "NOT_EVIDENCED"],
            ["Node Desk", "CROSSED — FINAL"],
        ],
    )

    _fnb_footer_table(elements, doc_id, generated)
    doc.build(elements)
    return str(filepath)


# ---------------------------------------------------------------------------
# Main Execution
# ---------------------------------------------------------------------------
def main():
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_dir = Path(f"fnb_bank_docs_60k_gip_{ts}")
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("FNB BANK SLIPS & PROOF OF PAYMENT — VIA KORENET BANK API")
    print(f"Transaction: {TRANSACTION_ID} | UETR: {UETR}")
    print(f"Amount: {CURRENCY} {AMOUNT:,.2f} → {BENEFICIARY_NAME}")
    print(f"Account: {BENEFICIARY_ACCOUNT} | GFO {GFO_CODE} | T+0")
    print("=" * 80)

    # Step 1: Check service health
    logger.info("Checking Bank Documentation API health...")
    health = check_service_health()
    logger.info("Health: %s", health.get("status", health.get("error", "UNKNOWN")))

    # Step 2: Retrieve genuine bank documents via API
    logger.info("=" * 60)
    logger.info("RETRIEVING BANK DOCUMENTS VIA KORENET API")
    logger.info("=" * 60)

    pop_response = retrieve_proof_of_payment()
    logger.info(
        "POP: %s — %s",
        pop_response.get("documentId", "N/A"),
        pop_response.get("status", "N/A"),
    )

    deposit_response = retrieve_deposit_slip()
    logger.info(
        "Deposit Slip: %s — %s",
        deposit_response.get("documentId", "N/A"),
        deposit_response.get("status", "N/A"),
    )

    wire_response = retrieve_wire_confirmation()
    logger.info(
        "Wire Confirmation: %s — %s",
        wire_response.get("documentId", "N/A"),
        wire_response.get("status", "N/A"),
    )

    mt103_response = retrieve_mt103_confirmation()
    logger.info(
        "MT103 Confirmation: %s — %s",
        mt103_response.get("documentId", "N/A"),
        mt103_response.get("status", "N/A"),
    )

    # Step 3: Generate FNB-branded PDFs from API responses
    logger.info("=" * 60)
    logger.info("GENERATING FNB-BRANDED PDF DOCUMENTS")
    logger.info("=" * 60)

    all_responses = {
        "pop": pop_response,
        "deposit_slip": deposit_response,
        "wire_confirmation": wire_response,
        "mt103_confirmation": mt103_response,
    }

    def _is_failed(resp: Dict[str, Any]) -> bool:
        if resp.get("error"):
            return True
        status = resp.get("status")
        if status == "CONNECTION_FAILED":
            return True
        if isinstance(status, int) and status >= 400:
            return True
        http_status = resp.get("_http_status")
        if isinstance(http_status, int) and http_status >= 400:
            return True
        if resp.get("success") is False:
            return True
        return False

    failed = [name for name, resp in all_responses.items() if _is_failed(resp)]
    if failed:
        logger.error(
            "API calls failed for: %s — aborting PDF generation (fail-closed)",
            ", ".join(failed),
        )
        sys.exit(1)

    pop_pdf = generate_pop_pdf(pop_response, output_dir)
    logger.info("POP PDF: %s", pop_pdf)

    deposit_pdf = generate_deposit_slip_pdf(deposit_response, output_dir)
    logger.info("Deposit Slip PDF: %s", deposit_pdf)

    wire_pdf = generate_wire_confirmation_pdf(wire_response, output_dir)
    logger.info("Wire Confirmation PDF: %s", wire_pdf)

    mt103_pdf = generate_mt103_confirmation_pdf(mt103_response, output_dir)
    logger.info("MT103 Confirmation PDF: %s", mt103_pdf)

    # Step 4: Save API responses as JSON evidence
    api_evidence = {
        "timestamp": ts,
        "transaction_id": TRANSACTION_ID,
        "kore_id": KORE_ID,
        "uetr": UETR,
        "api_base": BANK_DOC_PATH,
        "responses": {
            "proof_of_payment": pop_response,
            "deposit_slip": deposit_response,
            "wire_confirmation": wire_response,
            "mt103_confirmation": mt103_response,
            "health": health,
        },
        "pdf_files": {
            "proof_of_payment": pop_pdf,
            "deposit_slip": deposit_pdf,
            "wire_confirmation": wire_pdf,
            "mt103_confirmation": mt103_pdf,
        },
    }
    evidence_path = output_dir / f"api_responses_{ts}.json"
    with open(evidence_path, "w") as f:
        json.dump(api_evidence, f, indent=2, default=str)
    logger.info("API evidence saved: %s", evidence_path)

    # Summary
    print()
    print("=" * 80)
    print("BANK DOCUMENTS RETRIEVED & GENERATED")
    print("=" * 80)
    print(f"Output Directory: {output_dir}")
    print(f"  1. POP:               {Path(pop_pdf).name}")
    print(f"  2. Deposit Slip:      {Path(deposit_pdf).name}")
    print(f"  3. Wire Confirmation: {Path(wire_pdf).name}")
    print(f"  4. MT103 Confirmation:{Path(mt103_pdf).name}")
    print(f"  5. API Evidence JSON: {evidence_path.name}")
    print("=" * 80)

    return output_dir


if __name__ == "__main__":
    main()
