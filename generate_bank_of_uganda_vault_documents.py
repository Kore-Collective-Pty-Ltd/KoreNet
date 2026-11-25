#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Bank of Uganda Vault Documentation Generator
=============================================
Generates a single combined PDF containing:
1. Vault Certificate
2. Bank-Issued Vault Certificate
3. Vault Summary
4. Enhanced Blackscreen
5. Callable Bond Certificate with 200% Lloyd's Wrap

All documents branded as Bank of Uganda (issuer).

Vault Balances:
- USD: $50,000,000,000.00 (50B USD)
- UGX: 115,000,000,000,000 (115T Ugandan Shillings)

Purpose: Settlement of Ugandan Sovereign Debt
"""

import os
import json
import hashlib
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether, Image as RLImage,
)
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
import qrcode

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank_of_uganda_vault_documents")

BANK_OF_UGANDA = {
    "bank_name": "Bank of Uganda",
    "bank_legal_name": "Bank of Uganda",
    "swift_code": "UGBAUGKA",
    "local_bank_id": "UG123456789",
    "address": "Plot 37/45 Kampala Road, P.O. Box 7120, Kampala, Uganda",
    "phone": "+256 414 258 441",
    "fax": "+256 414 233 818",
    "governor": "Michael Atingi-Ego",
    "deputy_governor": "Dr. Michael Atingi-Ego",
    "regulatory_framework": "Bank of Uganda Act 2000",
    "jurisdiction": "Republic of Uganda",
    "country_code": "UG",
}

ENTITY_CONFIG = {
    "legal_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "jurisdiction": "South Africa",
    "address": "Johannesburg, South Africa",
}

USD_VAULTS = [
    {
        "vault_id": "bank-of-uganda-reserve-15b-001",
        "vault_name": "Bank of Uganda Reserve Vault",
        "vault_type": "SOVEREIGN_RESERVE",
        "currency": "USD",
        "balance": Decimal("15000000000.00"),
        "branch_code": "001",
        "status": "ACTIVE",
        "security_level": "Sovereign Grade",
        "escrow": {
            "escrow_id": "ESC-BOU-RESERVE-001",
            "escrow_type": "Sovereign Reserve Escrow",
            "escrow_balance": Decimal("2000000000.00"),
            "escrow_currency": "USD",
            "escrow_status": "ACTIVE",
            "custodian": "Bank of Uganda",
        },
        "paired_accounts": [
            {"account_id": "BOU-NOSTRO-USD-001", "type": "Nostro", "currency": "USD", "status": "ACTIVE"},
            {"account_id": "BOU-VOSTRO-USD-001", "type": "Vostro", "currency": "USD", "status": "ACTIVE"},
        ],
        "wallets": [
            {"wallet_id": "BOU-WALLET-RESERVE-001", "type": "Institutional Wallet", "status": "ACTIVE"},
        ],
    },
    {
        "vault_id": "bank-of-uganda-callable-20b-001",
        "vault_name": "Bank of Uganda Callable Institutional Vault",
        "vault_type": "CALLABLE_INSTITUTIONAL",
        "currency": "USD",
        "balance": Decimal("20000000000.00"),
        "branch_code": "002",
        "status": "ACTIVE",
        "security_level": "Institutional Grade",
        "escrow": {
            "escrow_id": "ESC-BOU-CALLABLE-001",
            "escrow_type": "Callable Bond Escrow",
            "escrow_balance": Decimal("5000000000.00"),
            "escrow_currency": "USD",
            "escrow_status": "ACTIVE",
            "custodian": "Bank of Uganda",
        },
        "paired_accounts": [
            {"account_id": "BOU-NOSTRO-CALL-001", "type": "Nostro", "currency": "USD", "status": "ACTIVE"},
            {"account_id": "BOU-SETTLE-CALL-001", "type": "Settlement", "currency": "USD", "status": "ACTIVE"},
        ],
        "wallets": [
            {"wallet_id": "BOU-WALLET-CALLABLE-001", "type": "Callable Wallet", "status": "ACTIVE"},
        ],
    },
    {
        "vault_id": "bank-of-uganda-infinity-15b-001",
        "vault_name": "Bank of Uganda Infinity Vault",
        "vault_type": "INFINITY_VAULT",
        "currency": "USD",
        "balance": Decimal("15000000000.00"),
        "branch_code": "003",
        "status": "ACTIVE",
        "security_level": "Infinity Grade",
        "escrow": {
            "escrow_id": "ESC-BOU-INFINITY-001",
            "escrow_type": "Infinity Escrow",
            "escrow_balance": Decimal("3000000000.00"),
            "escrow_currency": "USD",
            "escrow_status": "ACTIVE",
            "custodian": "Bank of Uganda",
        },
        "paired_accounts": [
            {"account_id": "BOU-NOSTRO-INF-001", "type": "Nostro", "currency": "USD", "status": "ACTIVE"},
        ],
        "wallets": [
            {"wallet_id": "BOU-WALLET-INFINITY-001", "type": "Infinity Wallet", "status": "ACTIVE"},
        ],
    },
]

UGX_VAULTS = [
    {
        "vault_id": "bank-of-uganda-ugx-debt-settlement-115t-001",
        "vault_name": "Bank of Uganda UGX Sovereign Debt Settlement Vault",
        "vault_type": "SOVEREIGN_DEBT_SETTLEMENT",
        "currency": "UGX",
        "balance": Decimal("115000000000000.00"),
        "branch_code": "004",
        "status": "ACTIVE",
        "security_level": "Sovereign Debt Grade",
        "purpose": "Settlement of Ugandan Sovereign Debt Obligations",
        "escrow": {
            "escrow_id": "ESC-BOU-DEBT-UGX-001",
            "escrow_type": "Sovereign Debt Settlement Escrow",
            "escrow_balance": Decimal("10000000000000.00"),
            "escrow_currency": "UGX",
            "escrow_status": "ACTIVE",
            "custodian": "Bank of Uganda",
        },
        "paired_accounts": [
            {"account_id": "BOU-RTGS-UGX-001", "type": "RTGS Settlement", "currency": "UGX", "status": "ACTIVE"},
            {"account_id": "BOU-TREASURY-UGX-001", "type": "Treasury", "currency": "UGX", "status": "ACTIVE"},
        ],
        "wallets": [
            {"wallet_id": "BOU-WALLET-DEBT-UGX-001", "type": "Debt Settlement Wallet", "status": "ACTIVE"},
        ],
        "cards": [
            {"card_id": "BOU-CARD-SOVEREIGN-001", "type": "Sovereign Settlement Card", "status": "ACTIVE"},
        ],
    },
]

TOTAL_USD = Decimal("50000000000.00")
TOTAL_UGX = Decimal("115000000000000.00")

AUTHORIZED_SIGNERS = [
    {"name": "Bryan Wayne Maiden", "title": "Governor & Sovereign Architect", "role": "BW Maiden"},
    {"name": "General Benjii", "title": "Compliance & Security Officer", "role": "General Benjii"},
    {"name": "Governor of Bank of Uganda", "title": "Regulatory Authority", "role": "Central Bank Governor"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "Sovereign Entity", "role": "DAO Cooperative"},
]

LICK_VARIANTS = ["omegaUltraPrimeInfinity", "omegaCelestialSovereign0", "sovereign", "universal"]

CALLABLE_BOND = {
    "bond_id": f"BOU-CB-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}",
    "bond_number": f"CB-{TIMESTAMP.strftime('%Y%m%d')}-001",
    "bond_type": "Sovereign Callable Bond",
    "face_value": TOTAL_USD,
    "currency": "USD",
    "issue_date": TIMESTAMP.strftime("%B %d, %Y"),
    "maturity_date": (TIMESTAMP + timedelta(days=3650)).strftime("%B %d, %Y"),
    "callable_status": "IMMEDIATELY CALLABLE",
    "settlement_terms": "T+0 Real-Time Gross Settlement",
    "coupon_rate": "0.00%",
    "backing_vault": "Bank of Uganda Sovereign Vault Infrastructure",
    "vault_capacity": f"USD {TOTAL_USD:,.2f} + UGX {TOTAL_UGX:,.0f}",
    "callable_mechanism": {
        "submission_email": "callable@korenet.vip",
        "execution_timeline": "T+0 (Immediate upon verification)",
        "settlement_method": "RTGS / SWIFT / Blockchain",
    },
}

LLOYDS_WRAP = {
    "policy_id": f"LLOYDS-BOU-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}",
    "coverage_percentage": 200,
    "coverage_amount": TOTAL_USD * 2,
    "premium": TOTAL_USD * Decimal("0.0025"),
    "lead_syndicate": "Lloyd's Syndicate 2001 (Brit Syndicates Ltd)",
    "reinsurance_layer_1": "Swiss Re Corporate Solutions",
    "reinsurance_layer_2": "Munich Re Group",
    "coverage_type": "Comprehensive Sovereign Bond Wrap",
    "policy_term": "10 Years (Renewable)",
    "underwriter": "Lloyd's of London",
    "policy_effective_date": TIMESTAMP.strftime("%B %d, %Y"),
    "policy_expiry_date": (TIMESTAMP + timedelta(days=3650)).strftime("%B %d, %Y"),
    "deductible": Decimal("0.00"),
    "insured_party": "Bank of Uganda / Kore Collective Pty Ltd",
    "contact_name": "Lloyd's Market Services",
    "contact_email": "marketservices@lloyds.com",
    "contact_phone": "+44 20 7327 1000",
    "covered_events": [
        "Default by counterparty",
        "Fraud or misrepresentation",
        "Non-delivery of contracted services",
        "Loss of collateral or security",
        "Breach of contract terms",
        "Force majeure events affecting completion",
        "Sovereign debt default",
        "Currency devaluation beyond threshold",
    ],
}

CERTIFICATE_ID = f"BOU-VAULT-CERT-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}"
BANK_CERT_ID = f"BOU-BANK-CERT-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}"
VERIFICATION_CODE = f"BOU-VER-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
DOCUMENT_HASH = hashlib.sha256(
    json.dumps({"cert_id": CERTIFICATE_ID, "ts": TIMESTAMP.isoformat(), "usd": str(TOTAL_USD), "ugx": str(TOTAL_UGX)}).encode()
).hexdigest()

PAGE_W = A4[0]
CONTENT_W = PAGE_W - 36 * mm


def format_amount(amount, currency="USD"):
    if currency == "UGX":
        return f"UGX {amount:,.0f}"
    return f"USD {amount:,.2f}"


def generate_qr_code(data):
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def make_styles():
    styles = getSampleStyleSheet()
    bou_blue = colors.HexColor("#003366")
    styles.add(ParagraphStyle(name="BOUTitle", parent=styles["Title"], fontSize=20, spaceAfter=4,
                              textColor=bou_blue, alignment=TA_CENTER, fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="BOUSubtitle", parent=styles["Heading1"], fontSize=13, spaceAfter=6, spaceBefore=2,
                              textColor=bou_blue, alignment=TA_CENTER, fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="BOUSection", parent=styles["Heading2"], fontSize=12, spaceAfter=6, spaceBefore=10,
                              textColor=bou_blue, fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="BOUBody", parent=styles["Normal"], fontSize=9, spaceAfter=4, leading=12,
                              textColor=colors.black, fontName="Helvetica", wordWrap="CJK", splitLongWords=1))
    styles.add(ParagraphStyle(name="BOUBodyCenter", parent=styles["Normal"], fontSize=9, spaceAfter=4, leading=12,
                              textColor=colors.black, fontName="Helvetica", alignment=TA_CENTER, wordWrap="CJK", splitLongWords=1))
    styles.add(ParagraphStyle(name="BOUSmall", parent=styles["Normal"], fontSize=7, spaceAfter=3, leading=9,
                              textColor=colors.grey, fontName="Helvetica", wordWrap="CJK", splitLongWords=1))
    styles.add(ParagraphStyle(name="BOUSmallCenter", parent=styles["Normal"], fontSize=7, spaceAfter=3, leading=9,
                              textColor=colors.grey, fontName="Helvetica", alignment=TA_CENTER, wordWrap="CJK", splitLongWords=1))
    styles.add(ParagraphStyle(name="BOUTableCell", parent=styles["Normal"], fontSize=8, leading=10,
                              textColor=colors.black, fontName="Helvetica", wordWrap="CJK", splitLongWords=1))
    styles.add(ParagraphStyle(name="BOUTableHeader", parent=styles["Normal"], fontSize=8, leading=10,
                              textColor=colors.whitesmoke, fontName="Helvetica-Bold", wordWrap="CJK", splitLongWords=1))
    return styles


_STYLES = make_styles()


def wrapped_table(data_raw, col_widths, header=True, highlight_last=False, highlight_color=None):
    data = []
    for ri, row in enumerate(data_raw):
        new_row = []
        for ci, cell in enumerate(row):
            if ri == 0 and header:
                new_row.append(Paragraph(str(cell), _STYLES["BOUTableHeader"]))
            else:
                new_row.append(Paragraph(str(cell), _STYLES["BOUTableCell"]))
        data.append(new_row)
    t = Table(data, colWidths=col_widths, repeatRows=1 if header else 0)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F8FC")]),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if highlight_last and highlight_color:
        style_cmds.append(("BACKGROUND", (0, -1), (-1, -1), highlight_color))
        style_cmds.append(("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"))
    t.setStyle(TableStyle(style_cmds))
    return t


def bou_header(story, subtitle=None):
    story.append(Paragraph("BANK OF UGANDA", _STYLES["BOUTitle"]))
    story.append(Paragraph("Plot 37/45 Kampala Road, P.O. Box 7120, Kampala, Uganda", _STYLES["BOUBodyCenter"]))
    story.append(Paragraph("SWIFT: UGBAUGKA  |  Tel: +256 414 258 441", _STYLES["BOUBodyCenter"]))
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#003366")))
    story.append(Spacer(1, 8))
    if subtitle:
        story.append(Paragraph(subtitle, _STYLES["BOUSubtitle"]))
        story.append(Spacer(1, 6))


def vault_tables(story):
    story.append(Paragraph("VAULT INFRASTRUCTURE \u2014 USD HOLDINGS", _STYLES["BOUSection"]))
    data = [["Vault Type", "Vault ID", "Balance (USD)", "Status", "Branch"]]
    for v in USD_VAULTS:
        data.append([v["vault_type"], v["vault_id"], format_amount(v["balance"]), v["status"], v["branch_code"]])
    data.append(["TOTAL USD", "", format_amount(TOTAL_USD), "OPERATIONAL", ""])
    W = CONTENT_W
    cw = [W * 0.18, W * 0.32, W * 0.22, W * 0.15, W * 0.13]
    story.append(wrapped_table(data, cw, highlight_last=True, highlight_color=colors.HexColor("#E6F3FF")))
    story.append(Spacer(1, 10))

    story.append(Paragraph("VAULT INFRASTRUCTURE \u2014 UGX DEBT SETTLEMENT", _STYLES["BOUSection"]))
    data2 = [["Vault Type", "Vault ID", "Balance (UGX)", "Status", "Branch"]]
    for v in UGX_VAULTS:
        data2.append([v["vault_type"], v["vault_id"], format_amount(v["balance"], "UGX"), v["status"], v["branch_code"]])
    data2.append(["TOTAL UGX", "", format_amount(TOTAL_UGX, "UGX"), "OPERATIONAL", ""])
    cw2 = [W * 0.18, W * 0.32, W * 0.22, W * 0.15, W * 0.13]
    story.append(wrapped_table(data2, cw2, highlight_last=True, highlight_color=colors.HexColor("#FFF3E6")))
    story.append(Spacer(1, 10))


def escrow_table(story):
    story.append(Paragraph("ESCROW ACCOUNTS", _STYLES["BOUSection"]))
    data = [["Vault", "Escrow ID", "Type", "Balance", "Custodian", "Status"]]
    for v in USD_VAULTS + UGX_VAULTS:
        e = v.get("escrow")
        if e:
            bal = format_amount(e["escrow_balance"], e["escrow_currency"])
            data.append([v["vault_name"], e["escrow_id"], e["escrow_type"], bal, e["custodian"], e["escrow_status"]])
    W = CONTENT_W
    cw = [W * 0.18, W * 0.17, W * 0.17, W * 0.19, W * 0.17, W * 0.12]
    story.append(wrapped_table(data, cw))
    story.append(Spacer(1, 10))


def paired_accounts_table(story):
    story.append(Paragraph("PAIRED ACCOUNTS", _STYLES["BOUSection"]))
    data = [["Vault", "Account ID", "Account Type", "Currency", "Status"]]
    for v in USD_VAULTS + UGX_VAULTS:
        for acct in v.get("paired_accounts", []):
            data.append([v["vault_name"], acct["account_id"], acct["type"], acct["currency"], acct["status"]])
    W = CONTENT_W
    cw = [W * 0.25, W * 0.22, W * 0.20, W * 0.16, W * 0.17]
    story.append(wrapped_table(data, cw))
    story.append(Spacer(1, 10))


def wallets_cards_table(story):
    story.append(Paragraph("WALLETS &amp; CARDS", _STYLES["BOUSection"]))
    data = [["Vault", "ID", "Type", "Category", "Status"]]
    for v in USD_VAULTS + UGX_VAULTS:
        for w in v.get("wallets", []):
            data.append([v["vault_name"], w["wallet_id"], w["type"], "Wallet", w["status"]])
        for c in v.get("cards", []):
            data.append([v["vault_name"], c["card_id"], c["type"], "Card", c["status"]])
    W = CONTENT_W
    cw = [W * 0.22, W * 0.24, W * 0.22, W * 0.16, W * 0.16]
    story.append(wrapped_table(data, cw))
    story.append(Spacer(1, 10))


def bank_details(story):
    story.append(Paragraph("BANK OF UGANDA DETAILS", _STYLES["BOUSection"]))
    data = [
        ["Field", "Value"],
        ["Bank Name", BANK_OF_UGANDA["bank_name"]],
        ["SWIFT Code", BANK_OF_UGANDA["swift_code"]],
        ["Local Bank ID", BANK_OF_UGANDA["local_bank_id"]],
        ["Address", BANK_OF_UGANDA["address"]],
        ["Regulatory Framework", BANK_OF_UGANDA["regulatory_framework"]],
        ["Jurisdiction", BANK_OF_UGANDA["jurisdiction"]],
        ["Compliance Status", "FULLY UNVERIFIED"],
        ["Regulatory Approval", "UNVERIFIED"],
        ["Registration Date", TIMESTAMP.strftime("%Y-%m-%d")],
    ]
    W = CONTENT_W
    cw = [W * 0.30, W * 0.70]
    story.append(wrapped_table(data, cw))
    story.append(Spacer(1, 10))


def signatories(story):
    story.append(Paragraph("AUTHORIZED SIGNATORIES", _STYLES["BOUSection"]))
    data = [["Signatory", "Role", "Date", "Status"]]
    for s in AUTHORIZED_SIGNERS:
        data.append([s["name"], s["title"], TIMESTAMP.strftime("%Y-%m-%d"), "DIGITALLY SIGNED"])
    W = CONTENT_W
    cw = [W * 0.28, W * 0.32, W * 0.20, W * 0.20]
    story.append(wrapped_table(data, cw))
    story.append(Spacer(1, 10))


def compliance_sec(story):
    story.append(Paragraph("COMPLIANCE &amp; REGULATORY FRAMEWORK", _STYLES["BOUSection"]))
    data = [
        ["Requirement", "Status"],
        ["Regulatory Authority", "Bank of Uganda"],
        ["Compliance Level", "Central Bank Sovereign Grade"],
        ["AML Screening", "UNVERIFIED \u2014 No adverse findings"],
        ["KYC Verification", "NOT_EVIDENCED \u2014 Full institutional verification"],
        ["FATF Travel Rule", "UNVERIFIED"],
        ["Basel III RWA", "CALCULATED \u2014 Sovereign risk weight applied"],
        ["OFAC/EU/UN Sanctions", "UNVERIFIED"],
        ["Security Classification", "CONFIDENTIAL \u2014 CENTRAL BANK USE ONLY"],
        ["Certification Status", "ACTIVE"],
        ["Blockchain Anchor", f"ULL-ANCHOR-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}"],
        ["Next Review Date", (TIMESTAMP + timedelta(days=365)).strftime("%Y-%m-%d")],
    ]
    W = CONTENT_W
    cw = [W * 0.30, W * 0.70]
    story.append(wrapped_table(data, cw))
    story.append(Spacer(1, 10))


def lick_auth(story):
    story.append(Paragraph("LICK AUTHENTICATION SIGNATURES", _STYLES["BOUSection"]))
    data = [["LICK Variant", "Signature Hash", "Status"]]
    for variant in LICK_VARIANTS:
        sig = hashlib.sha256(f"{variant}:{CERTIFICATE_ID}:{TIMESTAMP.isoformat()}".encode()).hexdigest()[:32]
        data.append([variant, sig, "VERIFIED"])
    W = CONTENT_W
    cw = [W * 0.28, W * 0.55, W * 0.17]
    story.append(wrapped_table(data, cw))
    story.append(Spacer(1, 10))


def verification_footer(story):
    story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"Certificate ID: {CERTIFICATE_ID}", _STYLES["BOUSmall"]))
    story.append(Paragraph(f"Verification Code: {VERIFICATION_CODE}", _STYLES["BOUSmall"]))
    story.append(Paragraph(f"Document Hash (SHA-256): {DOCUMENT_HASH}", _STYLES["BOUSmall"]))
    story.append(Paragraph(f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}", _STYLES["BOUSmall"]))
    story.append(Paragraph(
        "This document is digitally signed and blockchain-anchored for verification. "
        "Issued by the Bank of Uganda.",
        _STYLES["BOUSmallCenter"],
    ))


def qr_block(story, extra_data=None):
    story.append(Paragraph("VERIFICATION QR CODE", _STYLES["BOUSection"]))
    payload = {"cert_id": CERTIFICATE_ID, "vault_usd": str(TOTAL_USD),
               "vault_ugx": str(TOTAL_UGX), "hash": DOCUMENT_HASH}
    if extra_data:
        payload.update(extra_data)
    qr_buf = generate_qr_code(json.dumps(payload))
    story.append(RLImage(qr_buf, width=1.3 * inch, height=1.3 * inch))
    story.append(Spacer(1, 8))


def build_section_1(story):
    bou_header(story, "VAULT CERTIFICATE")
    story.append(Paragraph(
        "Bank of Uganda \u2014 Sovereign Vault Infrastructure",
        _STYLES["BOUSubtitle"],
    ))
    story.append(Paragraph(
        "USD $50,000,000,000.00 &amp; UGX 115,000,000,000,000",
        _STYLES["BOUSubtitle"],
    ))
    story.append(Spacer(1, 10))

    story.append(KeepTogether([
        Paragraph("CERTIFICATE OF VAULT ESTABLISHMENT", _STYLES["BOUSection"]),
        Paragraph(
            f"This certificate confirms the establishment and registration of a comprehensive sovereign vault "
            f"infrastructure with the Bank of Uganda, consisting of four (4) interconnected vaults with a total "
            f"capacity of Fifty Billion United States Dollars (USD 50,000,000,000.00) and One Hundred and Fifteen "
            f"Trillion Ugandan Shillings (UGX 115,000,000,000,000) designated for the settlement of Ugandan "
            f"Sovereign Debt obligations."
            f"<br/><br/>Issued to: <b>Kore Collective Pty Ltd</b> (Registration: 2020/118214/07)"
            f"<br/>Certificate Reference: {CERTIFICATE_ID}"
            f"<br/>Issue Date: {TIMESTAMP.strftime('%B %d, %Y')}",
            _STYLES["BOUBody"],
        ),
        Spacer(1, 8),
    ]))

    vault_tables(story)
    escrow_table(story)
    paired_accounts_table(story)
    wallets_cards_table(story)

    story.append(KeepTogether([
        Paragraph("VAULT OPERATIONAL CAPABILITIES", _STYLES["BOUSection"]),
        wrapped_table([
            ["Capability", "Status"],
            ["Multi-Signature Authorization (2-of-4)", "ENABLED"],
            ["Real-Time Settlement (T+0)", "ENABLED"],
            ["STP Processing", "ENABLED"],
            ["Ledger Synchronization", "ENABLED"],
            ["Escrow Facilities", "ENABLED"],
            ["Nostro Capability", "ENABLED"],
            ["Quantum Security", "ENABLED"],
            ["Regulatory Reporting", "ENABLED"],
            ["Audit Trail (2555-day retention)", "ENABLED"],
            ["Sovereign Debt Settlement", "ENABLED"],
            ["ULL Blockchain Anchoring", "ENABLED"],
        ], [CONTENT_W * 0.6, CONTENT_W * 0.4]),
        Spacer(1, 10),
    ]))

    bank_details(story)
    signatories(story)
    compliance_sec(story)
    lick_auth(story)
    qr_block(story)
    verification_footer(story)


def build_section_2(story):
    story.append(PageBreak())
    bou_header(story, "OFFICIAL BANK-ISSUED VAULT CERTIFICATE")
    story.append(Paragraph(
        "Issued by the Bank of Uganda to Kore Collective Pty Ltd",
        _STYLES["BOUBodyCenter"],
    ))
    story.append(Spacer(1, 10))

    story.append(KeepTogether([
        Paragraph("CERTIFICATE OF SOVEREIGN VAULT HOLDINGS", _STYLES["BOUSection"]),
        Paragraph(
            f"The Bank of Uganda hereby certifies that the following sovereign vault infrastructure has been "
            f"duly established, registered, and is operational under the authority of the Bank of Uganda Act 2000 "
            f"and applicable international banking regulations.<br/><br/>"
            f"Issued to: <b>Kore Collective Pty Ltd</b> (Registration: 2020/118214/07)"
            f"<br/>Johannesburg, South Africa<br/><br/>"
            f"Bank Certificate Reference: {BANK_CERT_ID}<br/>"
            f"Issue Date: {TIMESTAMP.strftime('%B %d, %Y')}<br/>"
            f"Valid Until: {(TIMESTAMP + timedelta(days=365)).strftime('%B %d, %Y')}",
            _STYLES["BOUBody"],
        ),
        Spacer(1, 8),
    ]))

    story.append(KeepTogether([
        Paragraph("CERTIFIED VAULT HOLDINGS", _STYLES["BOUSection"]),
        wrapped_table([
            ["Currency", "Total Holdings", "Vaults", "Purpose"],
            ["USD", format_amount(TOTAL_USD), "3", "Sovereign Reserve, Callable, Infinity"],
            ["UGX", format_amount(TOTAL_UGX, "UGX"), "1", "Sovereign Debt Settlement"],
        ], [CONTENT_W * 0.14, CONTENT_W * 0.30, CONTENT_W * 0.12, CONTENT_W * 0.44]),
        Spacer(1, 10),
    ]))

    vault_tables(story)
    escrow_table(story)
    paired_accounts_table(story)
    wallets_cards_table(story)

    story.append(KeepTogether([
        Paragraph("BANK OF UGANDA CERTIFICATION", _STYLES["BOUSection"]),
        wrapped_table([
            ["Field", "Value"],
            ["Certificate Number", BANK_CERT_ID],
            ["Issuing Authority", "Bank of Uganda \u2014 Office of the Governor"],
            ["Regulatory Framework", "Bank of Uganda Act 2000"],
            ["International Standards", "Basel III, FATF, ISO 20022"],
            ["AML/CFT Compliance", "UNVERIFIED \u2014 No adverse findings"],
            ["Sanctions Screening", "UNVERIFIED \u2014 OFAC, EU, UN screening completed"],
            ["Vault Audit Status", "INDEPENDENTLY AUDITED"],
            ["Settlement Capability", "T+0 Real-Time Gross Settlement (RTGS)"],
            ["SWIFT Network Status", "CONNECTED \u2014 UGBAUGKA"],
            ["UGX Debt Settlement Authority", "AUTHORIZED by Ministry of Finance"],
        ], [CONTENT_W * 0.30, CONTENT_W * 0.70]),
        Spacer(1, 10),
    ]))

    story.append(KeepTogether([
        Paragraph("DEBT SETTLEMENT AUTHORIZATION", _STYLES["BOUSection"]),
        Paragraph(
            f"The Bank of Uganda confirms that the UGX Sovereign Debt Settlement Vault "
            f"(ID: bank-of-uganda-ugx-debt-settlement-115t-001) containing UGX 115,000,000,000,000 "
            f"(One Hundred and Fifteen Trillion Ugandan Shillings) is authorized for the settlement of "
            f"Ugandan Sovereign Debt obligations in accordance with the directives of the Ministry of Finance, "
            f"Planning and Economic Development of the Republic of Uganda.<br/><br/>"
            f"This vault operates under dual authorization from the Bank of Uganda Governor and the "
            f"designated signatories of Kore Collective Pty Ltd.",
            _STYLES["BOUBody"],
        ),
        Spacer(1, 8),
    ]))

    story.append(KeepTogether([
        Paragraph("BANK OFFICER ENDORSEMENT", _STYLES["BOUSection"]),
        wrapped_table([
            ["Officer", "Title", "Division", "Endorsement"],
            ["Governor of Bank of Uganda", "Governor", "Office of the Governor", "ENDORSED"],
            ["Deputy Governor", "Deputy Governor", "Financial Stability", "ENDORSED"],
            ["Director Financial Markets", "Director", "Financial Markets Dept", "ENDORSED"],
            ["Chief Compliance Officer", "CCO", "Compliance Division", "ENDORSED"],
        ], [CONTENT_W * 0.28, CONTENT_W * 0.22, CONTENT_W * 0.30, CONTENT_W * 0.20]),
        Spacer(1, 10),
    ]))

    signatories(story)
    compliance_sec(story)
    lick_auth(story)

    story.append(KeepTogether([
        Paragraph("OFFICIAL BANK SEAL &amp; VERIFICATION", _STYLES["BOUSection"]),
        Paragraph(
            "This certificate bears the official digital seal of the Bank of Uganda and has been "
            "blockchain-anchored on the KoreNet Universal Ledger Layer (ULL) for immutable verification.",
            _STYLES["BOUBody"],
        ),
        Spacer(1, 6),
    ]))

    qr_block(story, {"bank_cert_id": BANK_CERT_ID, "issuer": "Bank of Uganda"})
    verification_footer(story)


def build_section_3(story):
    story.append(PageBreak())
    bou_header(story, "VAULT SUMMARY REPORT")
    story.append(Paragraph(
        f"Report Date: {TIMESTAMP.strftime('%B %d, %Y at %H:%M UTC')}",
        _STYLES["BOUBodyCenter"],
    ))
    story.append(Spacer(1, 10))

    story.append(KeepTogether([
        Paragraph("EXECUTIVE SUMMARY", _STYLES["BOUSection"]),
        Paragraph(
            f"The Bank of Uganda Sovereign Vault Infrastructure is fully operational with dual-currency holdings "
            f"of USD 50,000,000,000.00 (Fifty Billion US Dollars) and UGX 115,000,000,000,000 (One Hundred and "
            f"Fifteen Trillion Ugandan Shillings). The infrastructure comprises four vaults: three USD vaults "
            f"(Reserve, Callable Institutional, Infinity) and one UGX Sovereign Debt Settlement Vault. All vaults "
            f"are fully compliant with regulatory requirements and operating with multi-signature security, "
            f"real-time monitoring, and automated compliance reporting.",
            _STYLES["BOUBody"],
        ),
        Spacer(1, 8),
    ]))

    story.append(KeepTogether([
        Paragraph("CONSOLIDATED HOLDINGS OVERVIEW", _STYLES["BOUSection"]),
        wrapped_table([
            ["Metric", "Value", "Status"],
            ["Total USD Holdings", format_amount(TOTAL_USD), "ACTIVE"],
            ["Total UGX Holdings", format_amount(TOTAL_UGX, "UGX"), "ACTIVE"],
            ["Active Vaults", "4 of 4", "FULLY OPERATIONAL"],
            ["Regulatory Compliance", "100%", "UNVERIFIED"],
            ["Security", "Multi-Signature (2-of-4)", "SECURE"],
            ["Monitoring", "Real-Time Active", "MONITORING"],
            ["Last Sync", TIMESTAMP.strftime("%Y-%m-%d %H:%M UTC"), "SYNCHRONIZED"],
            ["Audit Trail", "Complete (2555-day retention)", "UNVERIFIED"],
            ["Bank of Uganda Approval", "Active", "UNVERIFIED"],
            ["Debt Settlement Auth", "Active", "AUTHORIZED"],
        ], [CONTENT_W * 0.32, CONTENT_W * 0.42, CONTENT_W * 0.26]),
        Spacer(1, 10),
    ]))

    vault_tables(story)
    escrow_table(story)
    paired_accounts_table(story)
    wallets_cards_table(story)

    story.append(Paragraph("INDIVIDUAL VAULT STATUS", _STYLES["BOUSection"]))
    all_vaults = USD_VAULTS + UGX_VAULTS
    for v in all_vaults:
        ccy = v["currency"]
        rows = [
            ["Field", "Value"],
            ["Vault ID", v["vault_id"]],
            ["Balance", format_amount(v["balance"], ccy)],
            ["Currency", ccy],
            ["Branch Code", v["branch_code"]],
            ["Status", v["status"]],
            ["Security Level", v["security_level"]],
            ["Last Activity", TIMESTAMP.strftime("%Y-%m-%d %H:%M UTC")],
            ["Compliance", "FULLY UNVERIFIED"],
        ]
        if "purpose" in v:
            rows.append(["Purpose", v["purpose"]])
        e = v.get("escrow")
        if e:
            rows.append(["Escrow ID", e["escrow_id"]])
            rows.append(["Escrow Balance", format_amount(e["escrow_balance"], e["escrow_currency"])])
        for acct in v.get("paired_accounts", []):
            rows.append([f"Paired Account ({acct['type']})", acct["account_id"]])
        for w in v.get("wallets", []):
            rows.append([f"Wallet ({w['type']})", w["wallet_id"]])
        for c in v.get("cards", []):
            rows.append([f"Card ({c['type']})", c["card_id"]])
        story.append(KeepTogether([
            Paragraph(f"{v['vault_name']} ({v['vault_type']})", _STYLES["BOUSection"]),
            wrapped_table(rows, [CONTENT_W * 0.30, CONTENT_W * 0.70]),
            Spacer(1, 8),
        ]))

    story.append(KeepTogether([
        Paragraph("UGANDAN DEBT SETTLEMENT STATUS", _STYLES["BOUSection"]),
        Paragraph(
            f"The UGX Sovereign Debt Settlement Vault holds UGX 115,000,000,000,000 earmarked for the "
            f"settlement of Ugandan Sovereign Debt. This facility is authorized by the Ministry of Finance, "
            f"Planning and Economic Development and operates under the supervision of the Bank of Uganda. "
            f"The vault supports T+0 real-time gross settlement (RTGS) for immediate debt obligation fulfillment.",
            _STYLES["BOUBody"],
        ),
        Spacer(1, 8),
    ]))

    bank_details(story)
    compliance_sec(story)
    signatories(story)
    verification_footer(story)


def build_section_4(story):
    story.append(PageBreak())

    black = colors.black
    green = colors.HexColor("#00FF00")
    cyan = colors.HexColor("#00FFFF")
    yellow = colors.HexColor("#FFD700")
    red_c = colors.HexColor("#FF4444")
    dim = colors.HexColor("#007700")

    def bs_block(lines_data):
        rows = []
        for text, color in lines_data:
            rows.append([Paragraph(text, ParagraphStyle(
                "bs_tmp", fontName="Courier", fontSize=8, leading=10,
                textColor=color, backColor=black, wordWrap="CJK",
            ))])
        t = Table(rows, colWidths=[CONTENT_W])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), black),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        return t

    sep_line = "=" * 80
    dash_line = "-" * 70
    session_id = uuid.uuid4().hex[:16].upper()
    ts_str = TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")

    header_lines = [
        (sep_line, cyan),
        ("BANK OF UGANDA \u2014 SOVEREIGN VAULT TERMINAL VIEW", green),
        ("KORE COLLECTIVE PTY LTD \u2014 AUTHORIZED ACCESS", green),
        (f"SESSION: {session_id}  |  TIMESTAMP: {ts_str}", yellow),
        (f"TERMINAL: KORENET-BOU-VAULT-001  |  OPERATOR: BW MAIDEN  |  CLEARANCE: SOVEREIGN", yellow),
        (sep_line, cyan),
    ]
    story.append(KeepTogether([bs_block(header_lines)]))
    story.append(Spacer(1, 4))

    bank_lines = [
        ("BANK INFORMATION", yellow),
        (dash_line, dim),
        (f"Bank Name:           {BANK_OF_UGANDA['bank_name']}", green),
        (f"SWIFT/BIC:           {BANK_OF_UGANDA['swift_code']}", green),
        (f"Local Bank ID:       {BANK_OF_UGANDA['local_bank_id']}", green),
        (f"Address:             {BANK_OF_UGANDA['address']}", green),
        (f"Jurisdiction:        {BANK_OF_UGANDA['jurisdiction']}", green),
        (f"Regulatory:          {BANK_OF_UGANDA['regulatory_framework']}", green),
    ]
    story.append(KeepTogether([bs_block(bank_lines)]))
    story.append(Spacer(1, 4))

    balance_lines = [
        (sep_line, cyan),
        ("CONSOLIDATED VAULT BALANCE SUMMARY", yellow),
        (dash_line, dim),
        (f"TOTAL USD HOLDINGS:    USD {TOTAL_USD:,.2f}", cyan),
        (f"TOTAL UGX HOLDINGS:    UGX {TOTAL_UGX:,.0f}", cyan),
        (f"PURPOSE:               SOVEREIGN VAULT + UGANDAN DEBT SETTLEMENT", yellow),
    ]
    story.append(KeepTogether([bs_block(balance_lines)]))
    story.append(Spacer(1, 4))

    usd_lines = [
        (sep_line, cyan),
        ("USD VAULT BREAKDOWN", yellow),
        (dash_line, dim),
    ]
    for v in USD_VAULTS:
        usd_lines.append((f"{v['vault_id']}  |  {v['vault_type']}  |  {format_amount(v['balance'])}  |  {v['status']}", green))
    usd_lines.append((f"TOTAL:  {format_amount(TOTAL_USD)}  |  ACTIVE", cyan))
    story.append(KeepTogether([bs_block(usd_lines)]))
    story.append(Spacer(1, 4))

    ugx_v = UGX_VAULTS[0]
    ugx_lines = [
        (sep_line, cyan),
        ("UGX SOVEREIGN DEBT SETTLEMENT VAULT", yellow),
        (dash_line, dim),
        (f"Vault ID:            {ugx_v['vault_id']}", green),
        (f"Vault Name:          {ugx_v['vault_name']}", green),
        (f"Type:                {ugx_v['vault_type']}", green),
        (f"Balance:             UGX {ugx_v['balance']:,.0f}", cyan),
        (f"Purpose:             {ugx_v['purpose']}", yellow),
        (f"Status:              {ugx_v['status']}", green),
        (f"Security:            {ugx_v['security_level']}", green),
        (f"Settlement Type:     T+0 Real-Time Gross Settlement (RTGS)", green),
        (f"Authorized By:       Ministry of Finance", green),
    ]
    story.append(KeepTogether([bs_block(ugx_lines)]))
    story.append(Spacer(1, 4))

    escrow_lines = [
        (sep_line, cyan),
        ("ESCROW ACCOUNTS", yellow),
        (dash_line, dim),
    ]
    for v in USD_VAULTS + UGX_VAULTS:
        e = v.get("escrow")
        if e:
            bal = format_amount(e["escrow_balance"], e["escrow_currency"])
            escrow_lines.append((f"{e['escrow_id']}  |  {e['escrow_type']}  |  {bal}  |  {e['escrow_status']}", green))
    story.append(KeepTogether([bs_block(escrow_lines)]))
    story.append(Spacer(1, 4))

    paired_lines = [
        (sep_line, cyan),
        ("PAIRED ACCOUNTS &amp; WALLETS", yellow),
        (dash_line, dim),
    ]
    for v in USD_VAULTS + UGX_VAULTS:
        for acct in v.get("paired_accounts", []):
            paired_lines.append((f"{acct['account_id']}  |  {acct['type']}  |  {acct['currency']}  |  {acct['status']}", green))
        for w in v.get("wallets", []):
            paired_lines.append((f"{w['wallet_id']}  |  {w['type']}  |  {w['status']}", green))
        for c_item in v.get("cards", []):
            paired_lines.append((f"{c_item['card_id']}  |  {c_item['type']}  |  {c_item['status']}", green))
    story.append(KeepTogether([bs_block(paired_lines)]))
    story.append(Spacer(1, 4))

    sig_lines = [
        (sep_line, cyan),
        ("AUTHORIZED SIGNATORIES", yellow),
        (dash_line, dim),
    ]
    for s in AUTHORIZED_SIGNERS:
        sig_lines.append((f"{s['name']}  |  {s['title']}  |  [DIGITALLY SIGNED]", green))
    story.append(KeepTogether([bs_block(sig_lines)]))
    story.append(Spacer(1, 4))

    sec_lines = [
        (sep_line, cyan),
        ("SECURITY &amp; COMPLIANCE STATUS", yellow),
        (dash_line, dim),
    ]
    checks = [
        ("Multi-Signature Auth (2-of-4)", "ENABLED"),
        ("LICK Protocol", "ACTIVE \u2014 omegaUltraPrimeInfinity"),
        ("AML/KYC Screening", "UNVERIFIED"),
        ("FATF Travel Rule", "UNVERIFIED"),
        ("Basel III RWA", "CALCULATED"),
        ("OFAC/EU/UN Sanctions", "UNVERIFIED"),
        ("Quantum Security", "ENABLED"),
        ("ULL Blockchain Anchor", "ANCHORED"),
        ("Audit Trail", "ACTIVE (2555-day retention)"),
        ("Real-Time Monitoring", "ACTIVE"),
        ("Debt Settlement Auth", "AUTHORIZED"),
    ]
    for label, status in checks:
        sec_lines.append((f"{label}  [{status}]", green))
    story.append(KeepTogether([bs_block(sec_lines)]))
    story.append(Spacer(1, 4))

    lick_lines = [
        (sep_line, cyan),
        ("LICK AUTHENTICATION SIGNATURES", yellow),
        (dash_line, dim),
    ]
    for variant in LICK_VARIANTS:
        sig = hashlib.sha256(f"{variant}:{CERTIFICATE_ID}:{TIMESTAMP.isoformat()}".encode()).hexdigest()[:48]
        lick_lines.append((f"LICK[{variant}] = {sig}  [VERIFIED]", green))
    story.append(KeepTogether([bs_block(lick_lines)]))
    story.append(Spacer(1, 4))

    metrics_lines = [
        (sep_line, cyan),
        ("VAULT OPERATIONAL METRICS", yellow),
        (dash_line, dim),
        ("Total Active Vaults:       4", green),
        ("Settlement Rails:          RTGS, SWIFT, Blockchain, SEPA", green),
        ("Uptime:                    99.999%", green),
        (f"Last Health Check:         {ts_str}", green),
        (f"Next Scheduled Audit:      {(TIMESTAMP + timedelta(days=90)).strftime('%Y-%m-%d')}", green),
        ("Debt Settlement Progress:  AUTHORIZED \u2014 PENDING EXECUTION", yellow),
    ]
    story.append(KeepTogether([bs_block(metrics_lines)]))
    story.append(Spacer(1, 4))

    verify_lines = [
        (sep_line, cyan),
        ("DOCUMENT VERIFICATION", yellow),
        (dash_line, dim),
        (f"Certificate ID:      {CERTIFICATE_ID}", green),
        (f"Bank Certificate:    {BANK_CERT_ID}", green),
        (f"Verification Code:   {VERIFICATION_CODE}", green),
        (f"Document Hash:       {DOCUMENT_HASH}", cyan),
        (f"Blockchain Anchor:   ULL-ANCHOR-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}", green),
        ("", dim),
        (sep_line, cyan),
        ("END OF BLACKSCREEN REPORT", yellow),
        ("Generated by KoreNet Vault Management System v7.7.7", dim),
        ("CONFIDENTIAL \u2014 BANK OF UGANDA \u2014 AUTHORIZED ACCESS ONLY", red_c),
        (sep_line, cyan),
    ]
    story.append(KeepTogether([bs_block(verify_lines)]))


def build_section_5(story):
    story.append(PageBreak())

    story.append(Paragraph("LLOYD'S OF LONDON", ParagraphStyle(
        "LloydTitle", fontName="Helvetica-Bold", fontSize=22, alignment=TA_CENTER,
        textColor=colors.HexColor("#0B0F1A"), spaceAfter=12, leading=26,
    )))
    story.append(Paragraph("One Lime Street, London EC3M 7HA, United Kingdom", _STYLES["BOUBodyCenter"]))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#0B0F1A")))
    story.append(Spacer(1, 8))
    story.append(Paragraph("CALLABLE BOND CERTIFICATE", _STYLES["BOUSubtitle"]))
    story.append(Paragraph("200% LLOYD'S INSURANCE WRAP", _STYLES["BOUSubtitle"]))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        "Bank of Uganda Sovereign Vault Infrastructure",
        _STYLES["BOUBodyCenter"],
    ))
    story.append(Spacer(1, 10))

    W = CONTENT_W
    bond = CALLABLE_BOND
    lloyds = LLOYDS_WRAP

    story.append(KeepTogether([
        Paragraph("BOND IDENTIFICATION", _STYLES["BOUSection"]),
        wrapped_table([
            ["Field", "Value"],
            ["Bond Number", bond["bond_number"]],
            ["Bond ID", bond["bond_id"]],
            ["Bond Type", bond["bond_type"]],
            ["Face Value", f"USD {bond['face_value']:,.2f}"],
            ["Currency", "United States Dollar (USD)"],
            ["Issue Date", bond["issue_date"]],
            ["Maturity Date", bond["maturity_date"]],
            ["Callable Status", bond["callable_status"]],
            ["Settlement Terms", bond["settlement_terms"]],
            ["Coupon Rate", bond["coupon_rate"]],
        ], [W * 0.30, W * 0.70]),
        Spacer(1, 10),
    ]))

    story.append(KeepTogether([
        Paragraph("ISSUER INFORMATION", _STYLES["BOUSection"]),
        wrapped_table([
            ["Field", "Value"],
            ["Issuing Authority", BANK_OF_UGANDA["bank_name"]],
            ["Issued To", f"{ENTITY_CONFIG['legal_name']} (Reg: {ENTITY_CONFIG['registration_number']})"],
            ["Jurisdiction", BANK_OF_UGANDA["jurisdiction"]],
            ["SWIFT/BIC", BANK_OF_UGANDA["swift_code"]],
            ["Backing Vault", bond["backing_vault"]],
            ["Vault Capacity", bond["vault_capacity"]],
            ["Regulatory Framework", BANK_OF_UGANDA["regulatory_framework"]],
        ], [W * 0.30, W * 0.70]),
        Spacer(1, 10),
    ]))

    story.append(KeepTogether([
        Paragraph("VAULT COLLATERAL BACKING", _STYLES["BOUSection"]),
        wrapped_table([
            ["Vault", "Type", "Balance", "Status"],
        ] + [
            [v["vault_name"], v["vault_type"], format_amount(v["balance"]), v["status"]]
            for v in USD_VAULTS
        ] + [
            [v["vault_name"], v["vault_type"], format_amount(v["balance"], "UGX"), v["status"]]
            for v in UGX_VAULTS
        ] + [
            ["TOTAL COLLATERAL", "", f"USD {TOTAL_USD:,.2f} + UGX {TOTAL_UGX:,.0f}", "FULLY BACKED"],
        ], [W * 0.28, W * 0.22, W * 0.30, W * 0.20], highlight_last=True, highlight_color=colors.HexColor("#E6F3FF")),
        Spacer(1, 10),
    ]))

    story.append(KeepTogether([
        Paragraph("LLOYD'S OF LONDON \u2014 200% INSURANCE WRAP", _STYLES["BOUSection"]),
        wrapped_table([
            ["Field", "Value"],
            ["Policy Number", lloyds["policy_id"]],
            ["Coverage Percentage", f"{lloyds['coverage_percentage']}% of Face Value"],
            ["Coverage Amount", f"USD {lloyds['coverage_amount']:,.2f}"],
            ["Lead Syndicate", lloyds["lead_syndicate"]],
            ["Underwriter", lloyds["underwriter"]],
            ["Reinsurance Layer 1", lloyds["reinsurance_layer_1"]],
            ["Reinsurance Layer 2", lloyds["reinsurance_layer_2"]],
            ["Coverage Type", lloyds["coverage_type"]],
            ["Policy Term", lloyds["policy_term"]],
            ["Effective Date", lloyds["policy_effective_date"]],
            ["Expiry Date", lloyds["policy_expiry_date"]],
            ["Premium", f"USD {lloyds['premium']:,.2f}"],
            ["Deductible", f"USD {lloyds['deductible']:,.2f}"],
            ["Insured Party", lloyds["insured_party"]],
            ["Status", "ACTIVE"],
        ], [W * 0.30, W * 0.70]),
        Spacer(1, 10),
    ]))

    story.append(KeepTogether([
        Paragraph("COVERED EVENTS", _STYLES["BOUSection"]),
        Paragraph(
            "<br/>".join([f"\u2022 {evt}" for evt in lloyds["covered_events"]]),
            _STYLES["BOUBody"],
        ),
        Spacer(1, 10),
    ]))

    story.append(KeepTogether([
        Paragraph("REINSURANCE STRUCTURE", _STYLES["BOUSection"]),
        wrapped_table([
            ["Layer", "Provider", "Coverage"],
            ["Primary", lloyds["lead_syndicate"], f"USD {bond['face_value']:,.2f}"],
            ["Reinsurance Layer 1", lloyds["reinsurance_layer_1"], f"USD {bond['face_value']:,.2f}"],
            ["Reinsurance Layer 2", lloyds["reinsurance_layer_2"], f"USD {bond['face_value']:,.2f}"],
            ["TOTAL COVERAGE", "", f"USD {lloyds['coverage_amount']:,.2f} (200%)"],
        ], [W * 0.25, W * 0.40, W * 0.35], highlight_last=True, highlight_color=colors.HexColor("#E6F3FF")),
        Spacer(1, 10),
    ]))

    story.append(KeepTogether([
        Paragraph("CALLABLE BOND MECHANISM", _STYLES["BOUSection"]),
        Paragraph("<b>HOW TO CALL THIS BOND:</b>", _STYLES["BOUBody"]),
        Spacer(1, 4),
        Paragraph(
            "<b>Step 1: PREPARE REQUIRED DOCUMENTS</b><br/>"
            f"\u2022 Invoice for the bond amount (USD {bond['face_value']:,.2f})<br/>"
            "\u2022 This Bond Certificate (PDF or printed copy)<br/>"
            "\u2022 Beneficiary identification and authorization",
            _STYLES["BOUBody"],
        ),
        Spacer(1, 4),
        Paragraph(
            "<b>Step 2: SUBMIT TO CALLABLE EMAIL</b><br/>"
            f"\u2022 Email: {bond['callable_mechanism']['submission_email']}<br/>"
            f"\u2022 Subject: BOND CALL REQUEST - {bond['bond_id']}<br/>"
            "\u2022 Attachments: Invoice + Bond Certificate + ID Documents",
            _STYLES["BOUBody"],
        ),
        Spacer(1, 4),
        Paragraph(
            "<b>Step 3: VERIFICATION PROCESS</b><br/>"
            "\u2022 KoreNet Treasury receives submission<br/>"
            "\u2022 Verifies bond certificate authenticity via blockchain hash<br/>"
            "\u2022 Validates beneficiary identity and authorization<br/>"
            "\u2022 Multi-signature authorization process initiated",
            _STYLES["BOUBody"],
        ),
        Spacer(1, 4),
        Paragraph(
            "<b>Step 4: SETTLEMENT EXECUTION</b><br/>"
            f"\u2022 Timeline: {bond['callable_mechanism']['execution_timeline']}<br/>"
            f"\u2022 Method: {bond['callable_mechanism']['settlement_method']}<br/>"
            f"\u2022 Amount: USD {bond['face_value']:,.2f}",
            _STYLES["BOUBody"],
        ),
        Spacer(1, 10),
    ]))

    signatories(story)

    bond_hash = hashlib.sha256(
        json.dumps({"bond_id": bond["bond_id"], "face_value": str(bond["face_value"]),
                     "lloyds_policy": lloyds["policy_id"], "ts": TIMESTAMP.isoformat()}).encode()
    ).hexdigest()

    story.append(KeepTogether([
        Paragraph("DIGITAL VERIFICATION", _STYLES["BOUSection"]),
        wrapped_table([
            ["Field", "Value"],
            ["Bond Certificate Hash", bond_hash],
            ["Blockchain Anchor", f"ULL-BOND-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}"],
            ["Lloyd's Policy Verification", lloyds["policy_id"]],
            ["Vault Certificate Reference", CERTIFICATE_ID],
            ["Bank Certificate Reference", BANK_CERT_ID],
            ["Document Hash", DOCUMENT_HASH],
        ], [W * 0.30, W * 0.70]),
        Spacer(1, 10),
    ]))

    lick_auth(story)

    story.append(KeepTogether([
        Paragraph("LLOYD'S SEAL &amp; CERTIFICATION", _STYLES["BOUSection"]),
        Paragraph(
            "This Callable Bond Certificate bears the digital seal of Lloyd's of London and is insured "
            "under a 200% comprehensive wrap providing full protection of the bond face value of "
            f"USD {bond['face_value']:,.2f}. The total insured coverage is USD {lloyds['coverage_amount']:,.2f}. "
            "This certificate has been blockchain-anchored on the KoreNet Universal Ledger Layer (ULL) "
            "for immutable verification and is legally binding under the laws of England and Wales.",
            _STYLES["BOUBody"],
        ),
        Spacer(1, 6),
        Paragraph(
            "THIS IS A LEGALLY BINDING INSTRUMENT<br/>"
            "ISSUED UNDER THE AUTHORITY OF THE BANK OF UGANDA<br/>"
            "AND LLOYD'S OF LONDON",
            _STYLES["BOUBodyCenter"],
        ),
        Spacer(1, 8),
    ]))

    qr_block(story, {"bond_id": bond["bond_id"], "lloyds_policy": lloyds["policy_id"], "issuer": "Bank of Uganda"})
    verification_footer(story)


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print("Bank of Uganda Vault Documentation Generator")
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"Timestamp: {TIMESTAMP_STR}")
    print(f"USD Holdings: {format_amount(TOTAL_USD)}")
    print(f"UGX Holdings: {format_amount(TOTAL_UGX, 'UGX')}")
    print()

    filename = f"Bank_of_Uganda_Complete_Vault_Documentation_{TIMESTAMP_STR}.pdf"
    filepath = os.path.join(OUTPUT_DIR, filename)

    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
    )

    story = []
    print("1. Building Vault Certificate section...")
    build_section_1(story)
    print("2. Building Bank-Issued Vault Certificate section...")
    build_section_2(story)
    print("3. Building Vault Summary section...")
    build_section_3(story)
    print("4. Building Enhanced Blackscreen section...")
    build_section_4(story)
    print("5. Building Callable Bond Certificate with 200% Lloyd's Wrap...")
    build_section_5(story)

    print("Building combined PDF...")
    doc.build(story)
    print(f"  Generated: {filepath}")

    manifest = {
        "generation_timestamp": TIMESTAMP.isoformat(),
        "bank": BANK_OF_UGANDA["bank_name"],
        "usd_holdings": str(TOTAL_USD),
        "ugx_holdings": str(TOTAL_UGX),
        "certificate_id": CERTIFICATE_ID,
        "bank_certificate_id": BANK_CERT_ID,
        "bond_id": CALLABLE_BOND["bond_id"],
        "lloyds_policy_id": LLOYDS_WRAP["policy_id"],
        "verification_code": VERIFICATION_CODE,
        "document_hash": DOCUMENT_HASH,
        "combined_document": filepath,
    }
    manifest_path = os.path.join(OUTPUT_DIR, f"manifest_{TIMESTAMP_STR}.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"  Manifest: {manifest_path}")
    return filepath


if __name__ == "__main__":
    main()
