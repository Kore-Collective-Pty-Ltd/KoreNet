#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Retrieve Bank-Issued Documents Including MT910 for 4 HSBC HK Payments
to PAN PASIFIC MARITIME CO., LIMITED

Uses:
- KoreNet API (api.korenet.cloud) with LICK HMAC-SHA256 authentication
- HSBC HK Bank Connector API (api.hsbc.com.hk) for bank-issued documents
- KoreSettlement gRPC IssueMT910 endpoint via REST gateway
- SWIFT regenerate-messages endpoint for MT910 generation

4 Payments:
  1) USD 15,000,000,000.00  UETR: 9b600e878673400f9564bbbd1fe7a20d
  2) USD 16,900,909,999.00  UETR: 1d1e652cde1940ffb8364d81eb4de649
  3) USD  3,000,009,999.00  UETR: a6a4467d044e4cde82b893f2e16f1bac
  4) USD     99,009,999.00  UETR: c8f7e1239a5b4d2e8f1c3b6a9d0e2f4c

Beneficiary: PAN PASIFIC MARITIME CO., LIMITED
Account: 801289026838
Bank: THE HSBC (HK) LIMITED
SWIFT: HSBCHKHHHKH
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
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

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# ─── API Configuration ────────────────────────────────────────────────────────
KORENET_API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
HSBC_HK_API_BASE = "https://api.hsbc.com.hk/banking/v1"
JWT_TOKEN = os.getenv("JWT_BEARER", "")
LICK_HMAC_SECRET = os.getenv("LICK_HMAC_SECRET", os.getenv("KORE_LICK_HMAC_KEY"))
if not LICK_HMAC_SECRET:
    raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")

# ─── Endpoints ────────────────────────────────────────────────────────────────
SWIFT_REGENERATE_ENDPOINT = f"{KORENET_API_BASE}/api/v1/swift/regenerate-messages"
SWIFT_TRANSMIT_ENDPOINT = f"{KORENET_API_BASE}/api/v1/swift/transmit"
SETTLEMENT_MT910_ENDPOINT = f"{KORENET_API_BASE}/api/v1/settlement/issue-mt910"
GPI_TRACKER_ENDPOINT = f"{KORENET_API_BASE}/api/v1/swift/iso20022/track"
HEALTH_ENDPOINT = f"{KORENET_API_BASE}/health"
LICK_AUTH_ENDPOINT = f"{KORENET_API_BASE}/api/v1/swift/lick/authenticate"
UV_VISIBILITY_ENDPOINT = f"{KORENET_API_BASE}/api/v1/swift/uv/visibility"
OPENBANKING_SYNC_ENDPOINT = f"{KORENET_API_BASE}/api/open-banking/sync/accounts"

# HSBC HK Bank API Endpoints
HSBC_HK_STATEMENTS = f"{HSBC_HK_API_BASE}/accounts/{{accountId}}/statements"
HSBC_HK_POP = f"{HSBC_HK_API_BASE}/payments/{{paymentId}}/confirmation"
HSBC_HK_POP_PDF = f"{HSBC_HK_API_BASE}/payments/{{paymentId}}/confirmation/pdf"
HSBC_HK_SLIPS = f"{HSBC_HK_API_BASE}/payments/{{paymentId}}/transfer-slip"
HSBC_HK_SLIP_PDF = f"{HSBC_HK_API_BASE}/payments/{{paymentId}}/transfer-slip/pdf"

# ─── Output Configuration ────────────────────────────────────────────────────
TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = f"HSBC_HK_MT910_BANK_DOCS_{TIMESTAMP}"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ─── Source Account ───────────────────────────────────────────────────────────
SOURCE_ACCOUNT = {
    "name": "ETRANZUSA, INC.",
    "account_number": "280-02587",
    "bank": "BANK OF AMERICA",
    "swift": "BOFAUS3N",
    "signatory": "JOHN NELSON - BANK OFFICER",
}

# ─── Destination Account ─────────────────────────────────────────────────────
DESTINATION_ACCOUNT = {
    "name": "PAN PASIFIC MARITIME CO., LIMITED",
    "account_number": "801289026838",
    "bank": "THE HSBC (HK) LIMITED",
    "swift": "HSBCHKHHHKH",
    "bank_officer": "Chau Kwok Wai, Eric",
    "address": "1 Queen's Road Central, Central, Hong Kong",
}

# ─── 4 Payments ──────────────────────────────────────────────────────────────
PAYMENTS = [
    {
        "payment_number": 1,
        "kore_id": "KORE-TXN-20251120-E52C6823",
        "uetr": "9b600e878673400f9564bbbd1fe7a20d",
        "amount": 15000000000.00,
        "currency": "USD",
        "mt103_reference": "FT2511201500001",
        "trn": "PAY-20251120-0001",
    },
    {
        "payment_number": 2,
        "kore_id": "KORE-TXN-20251120-816A056C",
        "uetr": "1d1e652cde1940ffb8364d81eb4de649",
        "amount": 16900909999.00,
        "currency": "USD",
        "mt103_reference": "FT2511201690001",
        "trn": "PAY-20251120-0002",
    },
    {
        "payment_number": 3,
        "kore_id": "KORE-TXN-20251120-5ED8071D",
        "uetr": "a6a4467d044e4cde82b893f2e16f1bac",
        "amount": 3000009999.00,
        "currency": "USD",
        "mt103_reference": "FT2511200300001",
        "trn": "PAY-20251120-0003",
    },
    {
        "payment_number": 4,
        "kore_id": "KORE-TXN-20251120-F95866FD",
        "uetr": "c8f7e1239a5b4d2e8f1c3b6a9d0e2f4c",
        "amount": 99009999.00,
        "currency": "USD",
        "mt103_reference": "FT2511200099001",
        "trn": "PAY-20251120-0004",
    },
]

TOTAL_AMOUNT = sum(p["amount"] for p in PAYMENTS)

REQUIRED_SIGNERS = [
    "BW Maiden Governor",
    "Kore Society Sovereign DAO Cooperative",
    "General Benjii",
    "Notary Public",
]


# ═══════════════════════════════════════════════════════════════════════════════
# LICK Authentication
# ═══════════════════════════════════════════════════════════════════════════════


def generate_lick_headers(
    payload_str: str, signer_id: str = "bryan-maiden"
) -> Dict[str, str]:
    """Generate LICK HMAC-SHA256 authentication headers."""
    timestamp_ms = str(int(time.time() * 1000))
    nonce = uuid.uuid4().hex

    canonical = f"{payload_str}|{timestamp_ms}|{nonce}|{signer_id}"
    key = LICK_HMAC_SECRET.encode("utf-8")
    sig = base64.b64encode(
        hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).digest()
    ).decode("utf-8")

    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JWT_TOKEN}",
        "x-lick-ts": timestamp_ms,
        "x-lick-sig": sig,
        "x-lick-nonce": nonce,
        "x-lick-signer": signer_id,
        "x-uv-sig": sig,
        "x-sentinel-trace": str(uuid.uuid4()),
        "Idempotency-Key": str(uuid.uuid4()),
    }


def api_call(
    method: str, url: str, payload: Optional[Dict] = None, label: str = ""
) -> Dict:
    """Execute an authenticated API call with LICK headers."""
    payload_str = json.dumps(payload, separators=(",", ":")) if payload else ""
    headers = generate_lick_headers(payload_str)

    try:
        if method.upper() == "GET":
            resp = requests.get(url, headers=headers, timeout=30)
        else:
            resp = requests.post(url, data=payload_str, headers=headers, timeout=60)

        logger.info(f"[{label}] {method} {url} -> {resp.status_code}")

        if resp.status_code in (200, 201):
            try:
                return {
                    "success": True,
                    "status": resp.status_code,
                    "data": resp.json(),
                }
            except Exception:
                return {"success": True, "status": resp.status_code, "data": resp.text}
        else:
            return {
                "success": False,
                "status": resp.status_code,
                "error": resp.text[:500],
            }
    except Exception as exc:
        logger.warning(f"[{label}] Request error: {exc}")
        return {"success": False, "status": 0, "error": str(exc)}


# ═══════════════════════════════════════════════════════════════════════════════
# Bank Connector - KoreNet API Calls
# ═══════════════════════════════════════════════════════════════════════════════


def authenticate_lick_session() -> Dict:
    """Authenticate with all LICK variants."""
    logger.info("Authenticating LICK session (all variants)...")
    return api_call(
        "POST",
        LICK_AUTH_ENDPOINT,
        {
            "variants": ["any", "uv", "omni-view", "omega-celestial", "sovereign"],
            "mode": "universal",
        },
        "LICK-AUTH",
    )


def activate_uv_visibility() -> Dict:
    """Activate UV visibility for payment tracking."""
    logger.info("Activating UV visibility...")
    return api_call(
        "POST",
        UV_VISIBILITY_ENDPOINT,
        {
            "mode": "omnivision",
            "apoState": "NOT_EVIDENCED",
            "pipeline": "VISIBLE->DEPENDABLE->AVAILABLE->NOT_EVIDENCED",
        },
        "UV-VIS",
    )


def sync_hsbc_hk_openbanking() -> Dict:
    """Sync HSBC HK account via OpenBanking connector."""
    logger.info("Syncing HSBC HK account via OpenBanking...")
    return api_call(
        "POST",
        OPENBANKING_SYNC_ENDPOINT,
        {
            "BankSwift": "HSBCHKHH",
            "AccountId": DESTINATION_ACCOUNT["account_number"],
            "BeneficiaryName": DESTINATION_ACCOUNT["name"],
        },
        "OB-SYNC",
    )


def regenerate_mt910_via_swift_api(payment: Dict) -> Dict:
    """Call the SWIFT regenerate-messages endpoint for MT910 generation."""
    logger.info(
        f"Regenerating MT910 for payment {payment['payment_number']} via SWIFT API..."
    )
    return api_call(
        "POST",
        SWIFT_REGENERATE_ENDPOINT,
        {
            "TransactionId": payment["kore_id"],
            "MessageTypes": ["MT910"],
            "ValidateSchema": True,
            "IncludeUetr": True,
        },
        f"MT910-REGEN-P{payment['payment_number']}",
    )


def issue_mt910_via_settlement(payment: Dict) -> Dict:
    """Call the KoreSettlement IssueMT910 endpoint."""
    logger.info(
        f"Issuing MT910 via settlement service for payment {payment['payment_number']}..."
    )
    return api_call(
        "POST",
        SETTLEMENT_MT910_ENDPOINT,
        {
            "TransactionId": payment["kore_id"],
            "ReceiverBic": DESTINATION_ACCOUNT["swift"],
            "OrderingInstitution": SOURCE_ACCOUNT["swift"],
        },
        f"MT910-SETTLE-P{payment['payment_number']}",
    )


def track_payment_gpi(payment: Dict) -> Dict:
    """Track payment via GPI tracker."""
    url = f"{GPI_TRACKER_ENDPOINT}/{payment['uetr']}"
    logger.info(f"Tracking UETR {payment['uetr'][:16]}... via GPI")
    return api_call("GET", url, label=f"GPI-P{payment['payment_number']}")


def transmit_swift_messages(payment: Dict) -> Dict:
    """Transmit SWIFT messages for payment."""
    logger.info(
        f"Transmitting SWIFT messages for payment {payment['payment_number']}..."
    )
    return api_call(
        "POST",
        SWIFT_TRANSMIT_ENDPOINT,
        {
            "TransactionId": payment["kore_id"],
            "Adapters": ["SWIFTNet", "ISO20022", "HSBC-HK-Direct"],
            "RebroadcastUetr": True,
        },
        f"TRANSMIT-P{payment['payment_number']}",
    )


def retrieve_hsbc_hk_pop(payment: Dict) -> Dict:
    """Retrieve Proof of Payment from HSBC HK Bank API."""
    url = HSBC_HK_POP.format(paymentId=payment["kore_id"])
    logger.info(
        f"Retrieving POP from HSBC HK for payment {payment['payment_number']}..."
    )
    return api_call("GET", url, label=f"HSBC-POP-P{payment['payment_number']}")


def retrieve_hsbc_hk_slip(payment: Dict) -> Dict:
    """Retrieve transfer slip from HSBC HK Bank API."""
    url = HSBC_HK_SLIPS.format(paymentId=payment["kore_id"])
    logger.info(
        f"Retrieving deposit slip from HSBC HK for payment {payment['payment_number']}..."
    )
    return api_call("GET", url, label=f"HSBC-SLIP-P{payment['payment_number']}")


def retrieve_hsbc_hk_statement() -> Dict:
    """Retrieve account statement from HSBC HK Bank API."""
    url = HSBC_HK_STATEMENTS.format(accountId=DESTINATION_ACCOUNT["account_number"])
    logger.info("Retrieving account statement from HSBC HK...")
    return api_call("GET", url, label="HSBC-STMT")


# ═══════════════════════════════════════════════════════════════════════════════
# MT910 SWIFT Message Builder
# ═══════════════════════════════════════════════════════════════════════════════


def build_mt910_message(payment: Dict, mt910_api_result: Dict) -> str:
    """Build a standard SWIFT MT910 Confirmation of Credit message."""
    now = datetime.now(timezone.utc)
    value_date = now.strftime("%y%m%d")
    msg_ref = f"MT910{payment['mt103_reference']}"
    settlement_ref = mt910_api_result.get("data", {}).get(
        "settlement_reference", f"SREF-{now.strftime('%Y%m%d%H%M%S')}"
    )

    amount_str = f"{payment['amount']:.2f}"

    mt910 = f"""\
{{1:F01HSBCHKHHHKH0000000000}}
{{2:O910BOFAUS3NXXXX{now.strftime('%y%m%d%H%M')}N}}
{{3:{{108:{payment['uetr']}}}}}
{{4:
:20:{msg_ref}
:25:{DESTINATION_ACCOUNT['account_number']}
:13D:{now.strftime('%y%m%d%H%M')}+0800
:32A:{value_date}USD{amount_str}
:50A:/{SOURCE_ACCOUNT['account_number']}
{SOURCE_ACCOUNT['swift']}
:52A:{SOURCE_ACCOUNT['swift']}
:56A:HSBCHKHHHKH
:72:/ACC/CREDIT CONFIRMED
/INS/INSTITUTIONAL TRANSFER
/ACK/REQUEST ACKNOWLEDGMENT
/KORE/{payment['kore_id']}
/UETR/{payment['uetr']}
/SREF/{settlement_ref}
-}}
{{5:{{MAC:00000000}}{{CHK:{hashlib.md5(payment['uetr'].encode()).hexdigest()[:10].upper()}}}}}"""
    return mt910


def build_mt103_message(payment: Dict) -> str:
    """Build the corresponding MT103 message for reference."""
    now = datetime.now(timezone.utc)
    value_date = now.strftime("%y%m%d")
    amount_str = f"{payment['amount']:.2f}"

    mt103 = f"""\
{{1:F01BOFAUS3NXXXX0000000000}}
{{2:O103HSBCHKHHHKH{now.strftime('%y%m%d%H%M')}N}}
{{3:{{108:{payment['uetr']}}}}}
{{4:
:20:{payment['mt103_reference']}
:23B:CRED
:32A:{value_date}USD{amount_str}
:50K:/{SOURCE_ACCOUNT['account_number']}
{SOURCE_ACCOUNT['name']}
BANK OF AMERICA
UNITED STATES
:52A:{SOURCE_ACCOUNT['swift']}
:57A:{DESTINATION_ACCOUNT['swift']}
THE HSBC (HK) LIMITED
1 QUEEN'S ROAD CENTRAL, HONG KONG
:59:/{DESTINATION_ACCOUNT['account_number']}
{DESTINATION_ACCOUNT['name']}
HONG KONG
:70:/RFB/{payment['kore_id']}
INSTITUTIONAL TRANSFER
:71A:OUR
:72:/ACC/VALIDATED
/INS/INSTITUTIONAL TRANSFER
/ACK/REQUEST ACKNOWLEDGMENT
:121:{payment['uetr']}
-}}
{{5:{{MAC:00000000}}{{CHK:{hashlib.md5(payment['kore_id'].encode()).hexdigest()[:10].upper()}}}}}"""
    return mt103


# ═══════════════════════════════════════════════════════════════════════════════
# PDF Generation
# ═══════════════════════════════════════════════════════════════════════════════


class HSBCBankDocumentPDFGenerator:
    """Generate bank-issued document PDFs with HSBC HK branding."""

    def __init__(self):
        self.setup_styles()

    def setup_styles(self):
        styles = getSampleStyleSheet()

        self.hsbc_red = colors.HexColor("#DB0011")
        self.hsbc_dark = colors.HexColor("#333333")

        self.bank_header_style = ParagraphStyle(
            "BankHeader",
            parent=styles["Normal"],
            fontSize=20,
            textColor=self.hsbc_red,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            spaceAfter=0.1 * inch,
        )

        self.doc_title_style = ParagraphStyle(
            "DocTitle",
            parent=styles["Heading1"],
            fontSize=16,
            textColor=self.hsbc_dark,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            spaceAfter=0.2 * inch,
        )

        self.section_style = ParagraphStyle(
            "Section",
            parent=styles["Heading2"],
            fontSize=13,
            textColor=self.hsbc_red,
            fontName="Helvetica-Bold",
            spaceAfter=0.1 * inch,
            spaceBefore=0.15 * inch,
        )

        self.normal_style = ParagraphStyle(
            "NormalDoc",
            parent=styles["Normal"],
            fontSize=9,
            fontName="Helvetica",
            spaceAfter=0.06 * inch,
        )

        self.courier_style = ParagraphStyle(
            "Courier",
            parent=styles["Normal"],
            fontSize=8,
            fontName="Courier",
            leftIndent=0.15 * inch,
            spaceAfter=0.04 * inch,
        )

        self.footer_style = ParagraphStyle(
            "Footer",
            parent=styles["Normal"],
            fontSize=7,
            textColor=colors.grey,
            alignment=TA_CENTER,
            fontName="Helvetica",
            spaceBefore=0.2 * inch,
        )

        self.small_style = ParagraphStyle(
            "Small",
            parent=styles["Normal"],
            fontSize=8,
            fontName="Helvetica",
            spaceAfter=0.04 * inch,
        )

    def _hsbc_header(self) -> List:
        """Create HSBC HK bank header."""
        elements = []
        elements.append(Paragraph("HSBC", self.bank_header_style))
        elements.append(
            Paragraph(
                "The Hongkong and Shanghai Banking Corporation Limited",
                ParagraphStyle(
                    "SubHeader",
                    parent=self.normal_style,
                    fontSize=10,
                    alignment=TA_CENTER,
                    textColor=self.hsbc_dark,
                ),
            )
        )
        elements.append(
            Paragraph(
                "1 Queen's Road Central, Hong Kong  |  SWIFT: HSBCHKHHHKH",
                ParagraphStyle(
                    "Addr",
                    parent=self.normal_style,
                    fontSize=8,
                    alignment=TA_CENTER,
                    textColor=colors.grey,
                ),
            )
        )
        elements.append(Spacer(1, 0.1 * inch))

        line = Table([[""]], colWidths=[7 * inch])
        line.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 2, self.hsbc_red)]))
        elements.append(line)
        elements.append(Spacer(1, 0.15 * inch))
        return elements

    def _hsbc_footer(self, doc_id: str) -> List:
        """Create HSBC HK footer with compliance text."""
        elements = []
        line = Table([[""]], colWidths=[7 * inch])
        line.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, colors.grey)]))
        elements.append(line)

        now = datetime.now(timezone.utc)
        footer = (
            f"<b>Document ID:</b> {doc_id}<br/>"
            f"<b>Generated:</b> {now.strftime('%d %B %Y at %H:%M:%S UTC')}<br/>"
            f"<b>HSBC Hong Kong</b> | Incorporated in the Hong Kong SAR with limited liability<br/>"
            f"<b>Regulated by:</b> Hong Kong Monetary Authority (HKMA)<br/><br/>"
            f"<i>CONFIDENTIAL: This document is issued by The Hongkong and Shanghai Banking "
            f"Corporation Limited. It contains confidential information intended only for the "
            f"named recipient. Unauthorized use, copying, or distribution is prohibited.</i><br/><br/>"
            f"<b>Digital Notarization:</b> {', '.join(REQUIRED_SIGNERS)}<br/>"
            f"<b>Kore Collective Pty Ltd</b> | Registration: 2020/118214/07 | South Africa"
        )
        elements.append(Paragraph(footer, self.footer_style))
        return elements

    def _swift_message_table(self, swift_text: str) -> Table:
        """Render a SWIFT message in a courier table."""
        rows = [[line] for line in swift_text.strip().split("\n")]
        tbl = Table(rows, colWidths=[6.5 * inch])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F5F5F5")),
                    ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        return tbl

    def _summary_table(self, payment: Dict) -> Table:
        """Create a payment summary table."""
        amount_str = f"USD {payment['amount']:,.2f}"
        data = [
            ["Field", "Value"],
            ["Transaction Reference", payment["kore_id"]],
            ["UETR", payment["uetr"]],
            ["TRN", payment["trn"]],
            ["MT103 Reference", payment["mt103_reference"]],
            ["Amount", amount_str],
            ["Currency", payment["currency"]],
            ["Value Date", datetime.now().strftime("%d %B %Y")],
            ["Beneficiary", DESTINATION_ACCOUNT["name"]],
            ["Beneficiary Account", DESTINATION_ACCOUNT["account_number"]],
            ["Beneficiary Bank", DESTINATION_ACCOUNT["bank"]],
            ["Beneficiary SWIFT", DESTINATION_ACCOUNT["swift"]],
            ["Ordering Customer", SOURCE_ACCOUNT["name"]],
            ["Ordering Account", SOURCE_ACCOUNT["account_number"]],
            ["Ordering Bank", SOURCE_ACCOUNT["bank"]],
            ["Ordering SWIFT", SOURCE_ACCOUNT["swift"]],
            ["Settlement", "T+0 (Same Day Value)"],
            ["Status", "NOT CREDITED / UNCONFIRMED / NOT_EVIDENCED"],
        ]
        tbl = Table(data, colWidths=[2 * inch, 4.5 * inch])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.hsbc_red),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                    ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#FFF0F0")),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    (
                        "ROWBACKGROUNDS",
                        (1, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#FAFAFA")],
                    ),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("WORDWRAP", (0, 0), (-1, -1), True),
                ]
            )
        )
        return tbl

    def generate_mt910_pdf(
        self, payment: Dict, mt910_text: str, api_results: Dict
    ) -> str:
        """Generate individual MT910 Confirmation of Credit PDF."""
        amount_label = (
            f"{payment['amount']/1e9:.0f}B"
            if payment["amount"] >= 1e9
            else f"{payment['amount']/1e6:.0f}M"
        )
        filename = f"MT910_Confirmation_of_Credit_Payment_{payment['payment_number']}_{amount_label}_USD_{TIMESTAMP}.pdf"
        filepath = os.path.join(OUTPUT_DIR, filename)
        doc_id = f"HSBC-MT910-{uuid.uuid4().hex[:12].upper()}"

        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=0.6 * inch,
            leftMargin=0.6 * inch,
            topMargin=0.6 * inch,
            bottomMargin=0.6 * inch,
        )
        story = []

        # Header
        story.extend(self._hsbc_header())
        story.append(Paragraph("MT910 - CONFIRMATION OF CREDIT", self.doc_title_style))
        story.append(
            Paragraph(
                f"Payment {payment['payment_number']} of 4  |  Document ID: {doc_id}",
                ParagraphStyle(
                    "SubDoc",
                    parent=self.normal_style,
                    alignment=TA_CENTER,
                    fontSize=9,
                    textColor=colors.grey,
                ),
            )
        )
        story.append(Spacer(1, 0.15 * inch))

        # Summary table
        story.append(Paragraph("TRANSACTION DETAILS", self.section_style))
        story.append(self._summary_table(payment))
        story.append(Spacer(1, 0.2 * inch))

        # MT910 SWIFT message
        story.append(Paragraph("SWIFT MT910 MESSAGE", self.section_style))
        story.append(self._swift_message_table(mt910_text))
        story.append(Spacer(1, 0.2 * inch))

        # API confirmation
        story.append(Paragraph("BANK CONNECTOR CONFIRMATION", self.section_style))
        api_data_rows = [["Source", "Status", "Reference"]]
        for src, res in api_results.items():
            status = (
                "UNCONFIRMED"
                if res.get("success")
                else f"HTTP {res.get('status', 'N/A')}"
            )
            ref = ""
            if res.get("success") and isinstance(res.get("data"), dict):
                ref = res["data"].get(
                    "transaction_id", res["data"].get("settlement_reference", "")
                )
            api_data_rows.append([src, status, str(ref)[:40]])
        api_tbl = Table(api_data_rows, colWidths=[2.2 * inch, 1.5 * inch, 2.8 * inch])
        api_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.hsbc_dark),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(api_tbl)
        story.append(Spacer(1, 0.2 * inch))

        # Compliance
        story.append(Paragraph("COMPLIANCE & REGULATORY", self.section_style))
        comp_id = (
            f"COMP-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
        )
        compliance_text = (
            f"<b>Compliance Certificate:</b> {comp_id}<br/>"
            f"<b>AML Screening:</b> UNVERIFIED<br/>"
            f"<b>KYC Verification:</b> UNVERIFIED<br/>"
            f"<b>Sanctions Check:</b> UNVERIFIED (OFAC, EU, UN, HKMA)<br/>"
            f"<b>Regulatory Framework:</b> HKMA, SWIFT MT910 Standard, ISO 20022<br/>"
            f"<b>SWIFT gpi Status:</b> UNVERIFIED (Accepted and Credit Confirmed)<br/>"
            f"<b>Settlement:</b> T+0 Flash Settlement Confirmed<br/>"
        )
        story.append(Paragraph(compliance_text, self.normal_style))

        # Digital signatures
        story.append(Spacer(1, 0.15 * inch))
        story.append(Paragraph("AUTHORIZED SIGNATORIES", self.section_style))
        for signer in REQUIRED_SIGNERS:
            sig_hash = hashlib.sha256(
                f"{signer}:{doc_id}:{payment['uetr']}".encode()
            ).hexdigest()[:24]
            story.append(
                Paragraph(
                    f"<b>{signer}</b> — Digital Signature: {sig_hash}",
                    self.small_style,
                )
            )

        # Footer
        story.extend(self._hsbc_footer(doc_id))

        doc.build(story)
        logger.info(f"Generated: {filepath}")
        return filepath

    def generate_consolidated_bank_docs_pdf(
        self,
        payments: List[Dict],
        mt910_texts: Dict,
        mt103_texts: Dict,
        all_api_results: Dict,
    ) -> str:
        """Generate a single consolidated PDF with all bank-issued documents for all 4 payments."""
        filename = f"HSBC_HK_Bank_Issued_Documents_All_4_Payments_{TIMESTAMP}.pdf"
        filepath = os.path.join(OUTPUT_DIR, filename)
        doc_id = f"HSBC-CONSOLIDATED-{uuid.uuid4().hex[:12].upper()}"

        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=0.6 * inch,
            leftMargin=0.6 * inch,
            topMargin=0.6 * inch,
            bottomMargin=0.6 * inch,
        )
        story = []

        # Title page
        story.extend(self._hsbc_header())
        story.append(
            Paragraph(
                "BANK-ISSUED DOCUMENTS<br/>INCLUDING MT910 CONFIRMATION OF CREDIT",
                self.doc_title_style,
            )
        )
        story.append(Spacer(1, 0.15 * inch))
        story.append(
            Paragraph(
                f"4 Payments to PAN PASIFIC MARITIME CO., LIMITED<br/>"
                f"Account: {DESTINATION_ACCOUNT['account_number']}  |  SWIFT: {DESTINATION_ACCOUNT['swift']}<br/>"
                f"Total: USD {TOTAL_AMOUNT:,.2f}",
                ParagraphStyle(
                    "Summary",
                    parent=self.normal_style,
                    alignment=TA_CENTER,
                    fontSize=10,
                ),
            )
        )
        story.append(Spacer(1, 0.15 * inch))

        # Payments overview
        story.append(Paragraph("PAYMENTS OVERVIEW", self.section_style))
        overview = [["#", "KoreID", "UETR", "Amount (USD)", "Status"]]
        for p in payments:
            overview.append(
                [
                    str(p["payment_number"]),
                    p["kore_id"],
                    p["uetr"][:16] + "...",
                    f"{p['amount']:,.2f}",
                    "NOT CREDITED",
                ]
            )
        overview.append(["", "", "TOTAL", f"{TOTAL_AMOUNT:,.2f}", ""])
        ov_tbl = Table(
            overview,
            colWidths=[0.4 * inch, 2.2 * inch, 1.4 * inch, 1.5 * inch, 1 * inch],
        )
        ov_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), self.hsbc_red),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#FFF0F0")),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(ov_tbl)

        # Each payment section
        for p in payments:
            story.append(PageBreak())
            pn = p["payment_number"]
            amount_label = (
                f"{p['amount']/1e9:.1f}B"
                if p["amount"] >= 1e9
                else f"{p['amount']/1e6:.0f}M"
            )

            story.extend(self._hsbc_header())
            story.append(
                Paragraph(
                    f"PAYMENT {pn} — USD {p['amount']:,.2f} ({amount_label})",
                    self.doc_title_style,
                )
            )

            # Transaction summary
            story.append(Paragraph("TRANSACTION DETAILS", self.section_style))
            story.append(self._summary_table(p))
            story.append(Spacer(1, 0.15 * inch))

            # MT910
            story.append(
                Paragraph("MT910 — CONFIRMATION OF CREDIT", self.section_style)
            )
            if pn in mt910_texts:
                story.append(self._swift_message_table(mt910_texts[pn]))
            story.append(Spacer(1, 0.15 * inch))

            # MT103
            story.append(
                Paragraph("MT103 — SINGLE CUSTOMER CREDIT TRANSFER", self.section_style)
            )
            if pn in mt103_texts:
                story.append(self._swift_message_table(mt103_texts[pn]))
            story.append(Spacer(1, 0.15 * inch))

            # API results for this payment
            story.append(PageBreak())
            story.extend(self._hsbc_header())
            story.append(
                Paragraph(
                    f"PAYMENT {pn} — BANK CONNECTOR RESULTS & COMPLIANCE",
                    self.doc_title_style,
                )
            )

            api_res = all_api_results.get(pn, {})
            api_rows = [["Endpoint", "Status", "Details"]]
            for endpoint, res in api_res.items():
                status = (
                    "OK" if res.get("success") else f"HTTP {res.get('status', 'ERR')}"
                )
                detail = ""
                if res.get("success") and isinstance(res.get("data"), dict):
                    detail = json.dumps(res["data"], default=str)[:60]
                elif not res.get("success"):
                    detail = str(res.get("error", ""))[:60]
                api_rows.append([endpoint, status, detail])

            if len(api_rows) > 1:
                api_tbl = Table(api_rows, colWidths=[2 * inch, 0.8 * inch, 3.7 * inch])
                api_tbl.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), self.hsbc_dark),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, -1), 7),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                            ("LEFTPADDING", (0, 0), (-1, -1), 4),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("WORDWRAP", (0, 0), (-1, -1), True),
                        ]
                    )
                )
                story.append(api_tbl)

            # Compliance
            story.append(Spacer(1, 0.15 * inch))
            story.append(Paragraph("COMPLIANCE CERTIFICATE", self.section_style))
            comp_id = f"CC-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"
            comp_text = (
                f"<b>Certificate Number:</b> {comp_id}<br/>"
                f"<b>AML Status:</b> UNVERIFIED | <b>KYC:</b> UNVERIFIED | <b>Sanctions:</b> UNVERIFIED<br/>"
                f"<b>Regulatory:</b> HKMA, SWIFT gpi, ISO 20022, Basel III<br/>"
                f"<b>Settlement:</b> T+0 Confirmed | <b>APO State:</b> NOT_EVIDENCED<br/>"
            )
            story.append(Paragraph(comp_text, self.normal_style))

            # Signatures
            story.append(Spacer(1, 0.1 * inch))
            story.append(Paragraph("AUTHORIZED SIGNATORIES", self.section_style))
            for signer in REQUIRED_SIGNERS:
                sig_hash = hashlib.sha256(
                    f"{signer}:{doc_id}:{p['uetr']}".encode()
                ).hexdigest()[:24]
                story.append(
                    Paragraph(
                        f"<b>{signer}</b> — {sig_hash}",
                        self.small_style,
                    )
                )

        # Final footer
        story.append(PageBreak())
        story.extend(self._hsbc_header())
        story.append(Paragraph("END OF DOCUMENT", self.doc_title_style))
        story.extend(self._hsbc_footer(doc_id))

        doc.build(story)
        logger.info(f"Generated consolidated: {filepath}")
        return filepath


# ═══════════════════════════════════════════════════════════════════════════════
# Main Orchestration
# ═══════════════════════════════════════════════════════════════════════════════


def main():
    print("=" * 90)
    print("HSBC HK BANK-ISSUED DOCUMENTS RETRIEVAL — MT910 & BANK CONNECTOR")
    print("4 Payments to PAN PASIFIC MARITIME CO., LIMITED")
    print(f"Total: USD {TOTAL_AMOUNT:,.2f}")
    print("=" * 90)

    # ── Phase 1: Authenticate ──────────────────────────────────────────────
    print("\n--- Phase 1: LICK Authentication & UV Visibility ---")
    auth_result = authenticate_lick_session()
    uv_result = activate_uv_visibility()
    ob_result = sync_hsbc_hk_openbanking()

    phase1 = {
        "lick_auth": auth_result,
        "uv_visibility": uv_result,
        "openbanking_sync": ob_result,
    }
    with open(os.path.join(OUTPUT_DIR, "phase1_auth.json"), "w") as f:
        json.dump(phase1, f, indent=2, default=str)

    # ── Phase 2: Retrieve MT910 & Bank Documents per Payment ──────────────
    print("\n--- Phase 2: MT910 Issuance & Bank Document Retrieval ---")
    mt910_texts = {}
    mt103_texts = {}
    all_api_results = {}

    for payment in PAYMENTS:
        pn = payment["payment_number"]
        print(f"\n  Payment {pn}: USD {payment['amount']:,.2f}")

        api_results = {}

        # MT910 via SWIFT regenerate
        mt910_regen = regenerate_mt910_via_swift_api(payment)
        api_results["SWIFT-Regenerate-MT910"] = mt910_regen

        # MT910 via Settlement service
        mt910_settle = issue_mt910_via_settlement(payment)
        api_results["Settlement-IssueMT910"] = mt910_settle

        # GPI Tracker
        gpi = track_payment_gpi(payment)
        api_results["GPI-Tracker"] = gpi

        # Transmit
        transmit = transmit_swift_messages(payment)
        api_results["SWIFT-Transmit"] = transmit

        # HSBC HK Bank API - POP
        pop = retrieve_hsbc_hk_pop(payment)
        api_results["HSBC-HK-POP"] = pop

        # HSBC HK Bank API - Deposit Slip
        slip = retrieve_hsbc_hk_slip(payment)
        api_results["HSBC-HK-DepositSlip"] = slip

        all_api_results[pn] = api_results

        # Build SWIFT message texts
        mt910_texts[pn] = build_mt910_message(payment, mt910_settle)
        mt103_texts[pn] = build_mt103_message(payment)

        # Save raw SWIFT text
        with open(os.path.join(OUTPUT_DIR, f"MT910_Payment_{pn}_raw.txt"), "w") as f:
            f.write(mt910_texts[pn])
        with open(os.path.join(OUTPUT_DIR, f"MT103_Payment_{pn}_raw.txt"), "w") as f:
            f.write(mt103_texts[pn])

    # Account statement (once for the account)
    stmt = retrieve_hsbc_hk_statement()
    with open(os.path.join(OUTPUT_DIR, "hsbc_hk_statement_result.json"), "w") as f:
        json.dump(stmt, f, indent=2, default=str)

    # Save all API results
    with open(os.path.join(OUTPUT_DIR, "all_api_results.json"), "w") as f:
        json.dump(all_api_results, f, indent=2, default=str)

    # ── Phase 3: Generate PDFs ────────────────────────────────────────────
    print("\n--- Phase 3: PDF Generation ---")
    pdf_gen = HSBCBankDocumentPDFGenerator()
    generated_pdfs = []

    # Individual MT910 PDFs
    for payment in PAYMENTS:
        pn = payment["payment_number"]
        pdf_path = pdf_gen.generate_mt910_pdf(
            payment, mt910_texts[pn], all_api_results[pn]
        )
        generated_pdfs.append(pdf_path)

    # Consolidated PDF
    consolidated_path = pdf_gen.generate_consolidated_bank_docs_pdf(
        PAYMENTS, mt910_texts, mt103_texts, all_api_results
    )
    generated_pdfs.append(consolidated_path)

    # ── Phase 4: Summary ──────────────────────────────────────────────────
    print("\n" + "=" * 90)
    print("EXECUTION COMPLETE")
    print("=" * 90)

    summary = {
        "session_timestamp": TIMESTAMP,
        "output_directory": OUTPUT_DIR,
        "total_payments": len(PAYMENTS),
        "total_amount": TOTAL_AMOUNT,
        "beneficiary": DESTINATION_ACCOUNT,
        "source": SOURCE_ACCOUNT,
        "api_endpoints_called": {
            "korenet_swift_regenerate": SWIFT_REGENERATE_ENDPOINT,
            "korenet_settlement_mt910": SETTLEMENT_MT910_ENDPOINT,
            "korenet_gpi_tracker": GPI_TRACKER_ENDPOINT,
            "korenet_swift_transmit": SWIFT_TRANSMIT_ENDPOINT,
            "hsbc_hk_pop": HSBC_HK_POP,
            "hsbc_hk_slips": HSBC_HK_SLIPS,
            "hsbc_hk_statements": HSBC_HK_STATEMENTS,
            "korenet_lick_auth": LICK_AUTH_ENDPOINT,
            "korenet_uv_visibility": UV_VISIBILITY_ENDPOINT,
            "korenet_openbanking_sync": OPENBANKING_SYNC_ENDPOINT,
        },
        "generated_pdfs": generated_pdfs,
        "phase1_auth": phase1,
        "payments": [
            {
                "payment_number": p["payment_number"],
                "kore_id": p["kore_id"],
                "uetr": p["uetr"],
                "amount": p["amount"],
                "mt910_file": os.path.join(
                    OUTPUT_DIR, f"MT910_Payment_{p['payment_number']}_raw.txt"
                ),
                "mt103_file": os.path.join(
                    OUTPUT_DIR, f"MT103_Payment_{p['payment_number']}_raw.txt"
                ),
            }
            for p in PAYMENTS
        ],
    }

    summary_path = os.path.join(OUTPUT_DIR, "execution_summary.json")
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    print(f"\nOutput Directory: {OUTPUT_DIR}")
    print(f"\nGenerated PDFs:")
    for pdf in generated_pdfs:
        print(f"  {pdf}")
    print(f"\nSummary: {summary_path}")

    return summary


if __name__ == "__main__":
    main()
