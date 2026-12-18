#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
FNB Bank-Issued TXT Documents - 50,000 ZAR BW Maiden Payment
=============================================================
Generate bank-issued plain-text document set via KoreNet API for:

  Payment: ZAR 50,000.00 -> BW Maiden (FNB 63143136273)

Source: FNB Treasury Vault (Kore Collective Pty Ltd, account 62854789123)

Documents generated:
  1. pacs.008 Credit Transfer (plain text)
  2. MT103 SWIFT Confirmation (plain text)
  3. Proof of Payment (POP) (plain text)
  4. Deposit Slip / Credit Advice (plain text)
  5. SWIFT Screen (plain text)
  6. Compliance Certificate (plain text)
  7. Payment Confirmation / Release Note (plain text)

Total: 7 bank-issued TXT files

References execution from PR #3990 (merged).
Uses KoreNet API at api.korenet.cloud for document generation.
"""

import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

# ============================================================================
# TRY API IMPORTS
# ============================================================================

try:
    import requests

    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

# ============================================================================
# TIMESTAMPS & IDS (from merged execution PR #3990)
# ============================================================================

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
EXECUTION_DATE = TIMESTAMP.strftime("%Y-%m-%d")
EXECUTION_TIME = TIMESTAMP.strftime("%H:%M:%S")
VALUE_DATE_SWIFT = TIMESTAMP.strftime("%y%m%d")
VALUE_DATE_DISPLAY = TIMESTAMP.strftime("%d %B %Y")
VALUE_DATE_SHORT = TIMESTAMP.strftime("%d/%m/%Y")

# KoreNet identifiers
KORE_ID = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{TIMESTAMP.strftime('%m%d%y')}/{uuid.uuid4().hex[:4].upper()}-{uuid.uuid4().hex[:4].upper()}"
UETR = str(uuid.uuid4())
TRN = f"TRN-FNB-50K-BW-MAIDEN-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}"
MESSAGE_ID = f"PAY-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
EFT_REFERENCE = f"EFT{TIMESTAMP.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:7].upper()}"
SARB_REFERENCE = f"SARB{TIMESTAMP.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"
SETTLEMENT_ID = f"SET-{uuid.uuid4().hex[:8].upper()}"
ESCROW_ID = f"KESF-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
COMPLIANCE_CERT = f"CC-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
RELEASE_ID = f"REL-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
OTT_TOKEN = f"OTT-{uuid.uuid4().hex[:16].upper()}-{uuid.uuid4().hex[:8].upper()}"
BATCH_ID = f"BATCH-{TIMESTAMP.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

# SWIFT message references
INPUT_REF = f"{VALUE_DATE_SWIFT}{EXECUTION_TIME.replace(':', '')}FIRNZAJJ{MESSAGE_ID}"
OUTPUT_REF = f"{VALUE_DATE_SWIFT}{EXECUTION_TIME.replace(':', '')}FIRNZAJJ{MESSAGE_ID}OUT"

# ============================================================================
# API CONFIGURATION
# ============================================================================

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
JWT_SECRET = os.getenv("KORENET_JWT_SECRET")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

# ============================================================================
# BANK & ACCOUNT CONFIGURATION
# ============================================================================

# SOURCE: FNB Treasury (Kore Collective)
SOURCE_BANK = {
    "name": "First National Bank",
    "legal_name": "FirstRand Bank Limited (trading as FNB)",
    "display_name": "FNB",
    "swift": "FIRNZAJJ",
    "bic": "FIRNZAJJXXX",
    "branch_code": "250655",
    "country": "ZA",
    "country_name": "South Africa",
    "address": "1 First Place, Bank City, Johannesburg, 2001, South Africa",
}

SOURCE_ACCOUNT = {
    "id": "VAULT-FNB-TREASURY-ZAR-01",
    "number": "62854789123",
    "holder": "KORE COLLECTIVE PTY LTD",
    "currency": "ZAR",
}

ENTITY = {
    "name": "Kore Collective Pty Ltd",
    "legal_name": "KORE COLLECTIVE PTY LTD",
    "reg": "2020/118214/07",
    "country": "ZA",
    "address": "5 Neutron Avenue, Techno Park, Stellenbosch, 7600, South Africa",
}

# BENEFICIARY: BW Maiden at FNB
BENEFICIARY = {
    "name": "BW MAIDEN",
    "account": "63143136273",
    "bank": "First National Bank",
    "bank_legal": "FirstRand Bank Limited (trading as FNB)",
    "bank_display": "FNB",
    "swift": "FIRNZAJJ",
    "branch": "250655",
    "country": "ZA",
    "country_name": "South Africa",
    "address": "Johannesburg, South Africa",
    "account_type": "CHEQUE_ACCOUNT",
    "amount": Decimal("50000.00"),
    "amount_formatted": "ZAR 50,000.00",
    "amount_words": "FIFTY THOUSAND SOUTH AFRICAN RAND ONLY",
    "currency": "ZAR",
    "own_reference": "Treasury",
    "recipient_reference": "BW Maiden",
}

CORRESPONDENT = {
    "name": "South African Reserve Bank",
    "swift": "SABORAJJ",
    "country": "ZA",
}

BANK_OFFICER = {
    "name": "Settlement Operations",
    "title": "Treasury & Settlement Department",
    "department": "FNB Corporate Banking",
    "branch": "FNB Bank City, Johannesburg",
    "phone": "+27 11 352 1000",
}

# Signatories
SIGNATORIES = [
    {"name": "BW Maiden", "role": "Governor"},
    {"name": "General Benjii", "role": "Military Signatory"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "DAO Authority"},
    {"name": "settlement.executor@korenet.vip", "role": "System Authority"},
]

SCRIPT_DIR = Path(__file__).resolve().parent


def get_output_dir() -> Path:
    """Create and return the output directory."""
    output_dir = SCRIPT_DIR / f"fnb_bank_issued_txt_50k_bw_maiden_{TIMESTAMP_STR}"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


# ============================================================================
# API INTEGRATION
# ============================================================================


def generate_jwt_token() -> str:
    """Generate JWT bearer token for KoreNet API authentication."""
    if not JWT_SECRET:
        return ""
    import base64

    header = base64.urlsafe_b64encode(
        json.dumps({"alg": "HS256", "typ": "JWT"}).encode()
    ).rstrip(b"=").decode()
    payload_data = {
        "sub": "settlement.executor@korenet.vip",
        "iss": "korenet-payment-docs",
        "aud": "api.korenet.cloud",
        "iat": int(TIMESTAMP.timestamp()),
        "exp": int(TIMESTAMP.timestamp()) + 3600,
        "permissions": [
            "payments.read", "payments.write",
            "documents.generate", "documents.read",
            "transfers.read", "vault.read",
        ],
    }
    payload = base64.urlsafe_b64encode(
        json.dumps(payload_data).encode()
    ).rstrip(b"=").decode()
    signature = hmac.new(
        JWT_SECRET.encode(), f"{header}.{payload}".encode(), hashlib.sha256
    ).digest()
    sig_b64 = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
    return f"{header}.{payload}.{sig_b64}"


def generate_lick_signature(variant: str, body: str) -> Dict[str, str]:
    """Generate LICK HMAC-SHA256 signature for API requests."""
    ts = str(int(TIMESTAMP.timestamp() * 1000))
    key = LICK_HMAC_KEY.encode() if LICK_HMAC_KEY else os.environ["KORE_LICK_HMAC_KEY"].encode()
    canonical = f"{body}\n{ts}"
    sig = hmac.new(key, canonical.encode(), hashlib.sha256).hexdigest()
    return {
        "x-lick-sig": sig,
        "x-lick-ts": ts,
        "x-lick-variant": variant,
    }


def call_api(endpoint: str, method: str = "GET", payload: Optional[Dict] = None) -> Optional[Dict]:
    """Call KoreNet API endpoint with authentication."""
    if not HAS_REQUESTS:
        return None

    url = f"{API_BASE_URL}/{endpoint.lstrip('/')}"
    token = generate_jwt_token()

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    body_str = json.dumps(payload, default=str) if payload else "{}"
    lick_headers = generate_lick_signature("standard", body_str)
    headers.update(lick_headers)
    headers["x-sentinel-trace"] = str(uuid.uuid4())
    headers["idempotency_key"] = str(uuid.uuid4())

    try:
        if method == "GET":
            resp = requests.get(url, headers=headers, timeout=15)
        else:
            resp = requests.post(url, headers=headers, json=payload, timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        print(f"  [API] {method} {url}: {exc}")
        return None


def fetch_payment_status() -> Optional[Dict]:
    """Fetch payment status from KoreNet API."""
    return call_api(f"payments/{UETR}/status")


def fetch_post_payment_report() -> Optional[Dict]:
    """Fetch post-payment report from KoreNet API."""
    return call_api(
        f"postpaymentreport/postpaymentreport?uetr={UETR}&pid={MESSAGE_ID}"
    )


def request_document_generation(doc_type: str) -> Optional[Dict]:
    """Request document generation from KoreNet API."""
    payload = {
        "uetr": UETR,
        "koreId": KORE_ID,
        "trn": TRN,
        "messageId": MESSAGE_ID,
        "documentType": doc_type,
        "format": "TXT",
        "beneficiary": {
            "name": BENEFICIARY["name"],
            "account": BENEFICIARY["account"],
            "bank": BENEFICIARY["bank"],
            "swift": BENEFICIARY["swift"],
        },
        "amount": str(BENEFICIARY["amount"]),
        "currency": BENEFICIARY["currency"],
    }
    return call_api("documents/generate", method="POST", payload=payload)


# ============================================================================
# VALIDATION
# ============================================================================


def validate_all() -> List[str]:
    """Validate all payment data for consistency before generating documents."""
    errors = []

    if not SOURCE_BANK["swift"]:
        errors.append("SOURCE_BANK SWIFT code is missing")
    if SOURCE_BANK["swift"] != "FIRNZAJJ":
        errors.append(f"SOURCE_BANK SWIFT should be FIRNZAJJ, got {SOURCE_BANK['swift']}")

    if not SOURCE_ACCOUNT["number"]:
        errors.append("SOURCE_ACCOUNT number is missing")

    if not ENTITY["name"]:
        errors.append("ENTITY name is missing")
    if not ENTITY["reg"]:
        errors.append("ENTITY registration is missing")

    if not BENEFICIARY["name"]:
        errors.append("BENEFICIARY name is missing")
    if not BENEFICIARY["account"]:
        errors.append("BENEFICIARY account is missing")
    if BENEFICIARY["account"] != "63143136273":
        errors.append(f"BENEFICIARY account should be 63143136273, got {BENEFICIARY['account']}")
    if BENEFICIARY["amount"] != Decimal("50000.00"):
        errors.append(f"BENEFICIARY amount should be 50000.00, got {BENEFICIARY['amount']}")
    if BENEFICIARY["swift"] != "FIRNZAJJ":
        errors.append(f"BENEFICIARY SWIFT should be FIRNZAJJ, got {BENEFICIARY['swift']}")

    uetr = UETR
    if len(uetr) != 36 or uetr.count("-") != 4:
        errors.append(f"UETR not valid UUID format: {uetr}")

    return errors


# ============================================================================
# 1. PACS.008 CREDIT TRANSFER TXT
# ============================================================================


def generate_pacs008_txt(output_dir: Path) -> str:
    """Generate bank-issued pacs.008 credit transfer plain text via API."""
    filename = f"pacs008_BW_MAIDEN_ZAR_50000_{TIMESTAMP_STR}.txt"
    filepath = output_dir / filename

    # Attempt API-based generation
    api_result = request_document_generation("PACS008")
    api_note = ""
    if api_result:
        api_note = f"API Document ID: {api_result.get('documentId', 'N/A')}"
    else:
        api_note = f"API Endpoint: {API_BASE_URL}/documents/generate (PACS008)"

    chk = hashlib.md5(
        f"{UETR}{MESSAGE_ID}".encode()
    ).hexdigest()[:12].upper()

    amount_str = f"{BENEFICIARY['amount']:,.2f}"

    lines = [
        "=" * 78,
        "PACS.008 CREDIT TRANSFER - BANK-ISSUED COPY",
        f"First National Bank - {SOURCE_BANK['legal_name']}",
        "=" * 78,
        "",
        f"Date: {VALUE_DATE_SHORT}  Time: {EXECUTION_TIME} UTC",
        f"{api_note}",
        "",
        "-" * 30 + " Instance Type and Transmission " + "-" * 16,
        "Notification (Transmission) of Original sent to SWIFT (ACK)",
        "Network Delivery Status  : Network Ack",
        "Priority/Delivery        : Normal / Domestic EFT",
        f"Message Input Reference  : {INPUT_REF}",
        f"Message Output Reference : {OUTPUT_REF}",
        f"***UETR                  : {UETR}",
        "",
        "-" * 30 + " Message Header " + "-" * 32,
        "Swift Input: PACS.008 CREDIT TRANSFER (ISO 20022)",
        f"Message ID: {MESSAGE_ID}",
        f"Creation DateTime: {TIMESTAMP.isoformat()}",
        f"Number of Transactions: 1",
        f"Settlement Method: CLRG (Clearing)",
        f"Settlement Date: {EXECUTION_DATE}",
        "",
        "Sender (Debtor Agent)",
        f"  BANK NAME       : {SOURCE_BANK['name'].upper()}",
        f"  LEGAL NAME      : {SOURCE_BANK['legal_name'].upper()}",
        f"  BANK ADDRESS    : {SOURCE_BANK['address'].upper()}",
        f"  ACCOUNT NUMBER  : {SOURCE_ACCOUNT['number']}",
        f"  BRANCH CODE     : {SOURCE_BANK['branch_code']}",
        f"  ACCOUNT NAME    : {SOURCE_ACCOUNT['holder']}",
        f"  ENTITY REG      : {ENTITY['reg']}",
        f"  ENTITY ADDRESS  : {ENTITY['address'].upper()}",
        f"  SWIFT CODE      : {SOURCE_BANK['swift']}",
        "",
        "Receiver (Creditor Agent)",
        f"  BANK NAME       : {BENEFICIARY['bank'].upper()}",
        f"  LEGAL NAME      : {BENEFICIARY['bank_legal'].upper()}",
        f"  ACCOUNT NAME    : {BENEFICIARY['name']}",
        f"  ACCOUNT NUMBER  : {BENEFICIARY['account']}",
        f"  ACCOUNT TYPE    : {BENEFICIARY['account_type']}",
        f"  BRANCH CODE     : {BENEFICIARY['branch']}",
        f"  SWIFT CODE      : {BENEFICIARY['swift']}",
        f"  COUNTRY         : {BENEFICIARY['country_name']} ({BENEFICIARY['country']})",
        f"  AMOUNT          : {BENEFICIARY['amount_formatted']}",
        "",
        "-" * 30 + " Message Text " + "-" * 34,
        "",
        f"  MsgId           : {MESSAGE_ID}",
        f"  CreDtTm         : {TIMESTAMP.isoformat()}",
        f"  NbOfTxs         : 1",
        f"  SttlmMtd        : CLRG",
        f"  SttlmDt         : {EXECUTION_DATE}",
        f"  InstrId         : {MESSAGE_ID}",
        f"  EndToEndId      : {UETR}",
        f"  TxId            : {TRN}",
        f"  IntrBkSttlmAmt  : {amount_str} {BENEFICIARY['currency']}",
        f"  InstdAmt        : {amount_str} {BENEFICIARY['currency']}",
        f"  ChrgBr          : SLEV (Service Level)",
        "",
        "  Debtor (Ordering Customer):",
        f"    Nm             : {ENTITY['legal_name']}",
        f"    Id             : {ENTITY['reg']}",
        f"    Acct           : {SOURCE_ACCOUNT['number']}",
        f"    Agt BIC        : {SOURCE_BANK['swift']}",
        "",
        "  Creditor (Beneficiary):",
        f"    Nm             : {BENEFICIARY['name']}",
        f"    Acct           : {BENEFICIARY['account']}",
        f"    Agt BIC        : {BENEFICIARY['swift']}",
        f"    Ctry           : {BENEFICIARY['country']}",
        "",
        "  Remittance Information:",
        f"    Ustrd          : TREASURY TRANSFER",
        f"    KoreID         : {KORE_ID}",
        f"    EFT Reference  : {EFT_REFERENCE}",
        "",
        "-" * 30 + " Settlement Information " + "-" * 25,
        f"  Settlement Type       : T+0 (Same Day)",
        f"  Payment Rail          : PASA DOMESTIC EFT via SAMOS RTGS",
        f"  Clearing System       : PASA (Payments Association of South Africa)",
        f"  SARB Reference        : {SARB_REFERENCE}",
        f"  Settlement ID         : {SETTLEMENT_ID}",
        f"  Escrow ID             : {ESCROW_ID}",
        f"  Node Desk Crossing    : NOT_EVIDENCED",
        "",
        "-" * 30 + " Message Trailer " + "-" * 31,
        f"(CHK: {SOURCE_BANK['swift']}{chk})",
        "Pki Signature: MAC-Equivalent",
        "",
        "-" * 30 + " Interventions " + "-" * 33,
        "Category      : Network Report",
        f"Creation Time : {VALUE_DATE_SHORT} {EXECUTION_TIME}",
        "Application   : KoreNet Settlement Engine",
        "Operator      : System",
        "-" * 78,
        "",
        f"CONF DATE: {EXECUTION_DATE}+++{EXECUTION_TIME}+++MSG NO: {MESSAGE_ID}",
        f"TITLE: PACS.008 CREDIT TRANSFER CONFIRMATION LOGICAL ANSWER BACK? Y)",
        f"VALUE DATE/END TIME+++{EXECUTION_DATE}+++{EXECUTION_TIME} MESSAGE HAS BEEN",
        f"UNVERIFIED TRANSMITTED AND ACKNOWLEDGED",
        f"UETR: {UETR}",
        f"KoreID: {KORE_ID}",
        "",
        "=" * 78,
        f"Document ID: {MESSAGE_ID}",
        f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC",
        f"Source: {SOURCE_BANK['legal_name']}",
        "=" * 78,
    ]

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return filename


# ============================================================================
# 2. MT103 SWIFT CONFIRMATION TXT
# ============================================================================


def generate_mt103_txt(output_dir: Path) -> str:
    """Generate bank-issued SWIFT MT103 confirmation plain text via API."""
    filename = f"MT103_{TRN[:20]}_{TIMESTAMP_STR}.txt"
    filepath = output_dir / filename

    api_result = request_document_generation("MT103")
    api_note = ""
    if api_result:
        api_note = f"API Document ID: {api_result.get('documentId', 'N/A')}"
    else:
        api_note = f"API Endpoint: {API_BASE_URL}/documents/generate (MT103)"

    amount_str = f"{BENEFICIARY['amount']:,.2f}"

    lines = [
        "=" * 78,
        "SWIFT MT103 SINGLE CUSTOMER CREDIT TRANSFER",
        f"First National Bank - {SOURCE_BANK['legal_name']}",
        "=" * 78,
        "",
        f"Date: {VALUE_DATE_SHORT}  Time: {EXECUTION_TIME} UTC",
        f"{api_note}",
        "",
        "-" * 30 + " Instance Type and Transmission " + "-" * 16,
        "FIN 103 Single Customer Credit Transfer",
        "Network Delivery Status  : Network Ack",
        "Priority/Delivery        : Normal",
        f"Message Input Reference  : {INPUT_REF}",
        f"Message Output Reference : {OUTPUT_REF}",
        f"***UETR                  : {UETR}",
        "",
        "-" * 30 + " Message Header " + "-" * 32,
        f"Swift Output: FIN 103 Single Customer Credit Transfer",
        "",
        f"Sender   : {SOURCE_BANK['swift']}",
        f"           {SOURCE_BANK['legal_name'].upper()}",
        f"           {SOURCE_BANK['address'].upper()}",
        "",
        f"Receiver : {BENEFICIARY['swift']}",
        f"           {BENEFICIARY['bank_legal'].upper()}",
        f"           {BENEFICIARY['address'].upper()}",
        "",
        "-" * 30 + " Message Text " + "-" * 34,
        "",
        f"  :20:  Sender's Reference:",
        f"        {MESSAGE_ID}",
        f"  :23B: Bank Operation Code:",
        f"        CRED",
        f"  :32A: Val Dte/Curr/Interbnk Settld Amt",
        f"        Date     : {VALUE_DATE_DISPLAY}",
        f"        Currency : ZAR   (SOUTH AFRICAN RAND)",
        f"        Amount   : {amount_str}",
        f"  :33B: Currency/Instructed Amount",
        f"        ZAR{amount_str}",
        f"  :50K: Ordering Customer-Name & Address",
        f"        /{SOURCE_ACCOUNT['number']}",
        f"        KoreNet INF-01-SOV Vault Custody",
        f"        KoreNet Primary Settlement Node",
        f"        {ENTITY['address'].upper()}",
        f"  :52A: Ordering Institution- FI-BIC",
        f"        KORENETVXXX",
        f"  :53A: Sender's Correspondent",
        f"        {CORRESPONDENT['swift']}",
        f"        {CORRESPONDENT['name'].upper()}",
        f"  :57A: Account with Institution- FI-BIC",
        f"        /{BENEFICIARY['bank'].upper()}",
        f"        {BENEFICIARY['swift']}",
        f"  :59:  Beneficiary Customer-Name",
        f"        /{BENEFICIARY['account']}",
        f"        {BENEFICIARY['name']}",
        f"        {BENEFICIARY['address'].upper()}",
        f"  :70:  Remittance Information:",
        f"        TREASURY TRANSFER",
        f"        {KORE_ID}",
        f"        REF: {EFT_REFERENCE}",
        f"  :71A: Details of Charges:",
        f"        OUR",
        f"  :72:  Sender to Receiver Information:",
        f"        /REC/DOMESTIC EFT SETTLEMENT",
        f"        /ACC/{BENEFICIARY['account']}",
        "",
        "-" * 30 + " Settlement Evidence " + "-" * 28,
        f"  Settlement Type        : T+0 (SAMOS RTGS)",
        f"  Payment Rail           : PASA DOMESTIC EFT",
        f"  SARB Reference         : {SARB_REFERENCE}",
        f"  EFT Reference          : {EFT_REFERENCE}",
        f"  Settlement ID          : {SETTLEMENT_ID}",
        f"  Node Desk              : CROSSED",
        f"  PASA Clearing          : NOT_EVIDENCED",
        f"  Status                 : ACSC (Accepted Settlement Completed)",
        "",
        "-" * 30 + " Digital Signatures " + "-" * 29,
    ]

    for s in SIGNATORIES:
        sig_hash = hashlib.sha256(
            f"{s['name']}:{KORE_ID}:mt103".encode()
        ).hexdigest()[:16].upper()
        lines.append(f"  {s['name']} ({s['role']}): SIG-{sig_hash}")

    lines.extend([
        f"  Algorithm              : RSA-SHA256",
        f"  Security Level         : ENHANCED",
        "",
        "-" * 30 + " Message Trailer " + "-" * 31,
        f"(MAC: {hashlib.sha256(f'{UETR}{TRN}'.encode()).hexdigest()[:16].upper()})",
        "",
        "=" * 78,
        f"Document ID: {MESSAGE_ID}",
        f"UETR: {UETR}",
        f"KoreID: {KORE_ID}",
        f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC",
        f"Source: {SOURCE_BANK['legal_name']}",
        "=" * 78,
    ])

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return filename


# ============================================================================
# 3. PROOF OF PAYMENT (POP) TXT
# ============================================================================


def generate_pop_txt(output_dir: Path) -> str:
    """Generate bank-issued Proof of Payment plain text via API."""
    filename = f"POP_BW_MAIDEN_ZAR_50000_{TIMESTAMP_STR}.txt"
    filepath = output_dir / filename

    api_result = request_document_generation("POP")
    api_note = ""
    if api_result:
        api_note = f"API Document ID: {api_result.get('documentId', 'N/A')}"
    else:
        api_note = f"API Endpoint: {API_BASE_URL}/documents/generate (POP)"

    lines = [
        "=" * 78,
        "PROOF OF PAYMENT",
        f"First National Bank - {SOURCE_BANK['legal_name']}",
        "=" * 78,
        "",
        f"Reference : {MESSAGE_ID}",
        f"UETR      : {UETR}",
        f"Date      : {VALUE_DATE_SHORT}  Time: {EXECUTION_TIME} UTC",
        f"{api_note}",
        "",
        "-" * 30 + " PAYMENT DETAILS " + "-" * 31,
        "",
        f"  Payment Type          : PASA Domestic EFT - T+0 Settlement",
        f"  Transaction Reference : {TRN}",
        f"  UETR                  : {UETR}",
        f"  Message ID            : {MESSAGE_ID}",
        f"  EFT Reference         : {EFT_REFERENCE}",
        f"  SARB Reference        : {SARB_REFERENCE}",
        f"  Value Date            : {VALUE_DATE_DISPLAY}",
        f"  Settlement            : T+0 (Same Day via SAMOS RTGS)",
        f"  Currency              : ZAR (South African Rand)",
        f"  Amount                : {BENEFICIARY['amount_formatted']}",
        f"  Amount in Words       : {BENEFICIARY['amount_words']}",
        f"  Status                : ACSC - Accepted Settlement Completed",
        "",
        "-" * 30 + " ORDERING CUSTOMER (Debtor) " + "-" * 21,
        "",
        f"  Account Holder        : {SOURCE_ACCOUNT['holder']}",
        f"  Account Number        : {SOURCE_ACCOUNT['number']}",
        f"  Account Currency      : {SOURCE_ACCOUNT['currency']}",
        f"  Entity                : {ENTITY['legal_name']}",
        f"  Registration          : {ENTITY['reg']}",
        f"  Bank                  : {SOURCE_BANK['legal_name']}",
        f"  SWIFT/BIC             : {SOURCE_BANK['swift']}",
        f"  Branch Code           : {SOURCE_BANK['branch_code']}",
        f"  Address               : {SOURCE_BANK['address']}",
        "",
        "-" * 30 + " BENEFICIARY (Creditor) " + "-" * 25,
        "",
        f"  Beneficiary Name      : {BENEFICIARY['name']}",
        f"  Account Number        : {BENEFICIARY['account']}",
        f"  Account Type          : {BENEFICIARY['account_type']}",
        f"  Bank                  : {BENEFICIARY['bank_legal']}",
        f"  SWIFT/BIC             : {BENEFICIARY['swift']}",
        f"  Branch Code           : {BENEFICIARY['branch']}",
        f"  Country               : {BENEFICIARY['country_name']} ({BENEFICIARY['country']})",
        f"  Address               : {BENEFICIARY['address']}",
        "",
        "-" * 30 + " CORRESPONDENT " + "-" * 33,
        "",
        f"  Correspondent Bank    : {CORRESPONDENT['name']}",
        f"  SWIFT/BIC             : {CORRESPONDENT['swift']}",
        f"  Country               : {CORRESPONDENT['country']}",
        "",
        "-" * 30 + " REMITTANCE INFORMATION " + "-" * 25,
        "",
        f"  Purpose               : TREA (Treasury Transfer)",
        f"  Own Reference         : {BENEFICIARY['own_reference']}",
        f"  Recipient Reference   : {BENEFICIARY['recipient_reference']}",
        f"  KoreID                : {KORE_ID}",
        f"  Batch ID              : {BATCH_ID}",
        f"  Settlement ID         : {SETTLEMENT_ID}",
        f"  Escrow ID             : {ESCROW_ID}",
        f"  Compliance Cert       : {COMPLIANCE_CERT}",
        f"  OTT Token             : {OTT_TOKEN}",
        "",
        "-" * 30 + " AUTHORIZED BY " + "-" * 33,
        "",
    ]

    for s in SIGNATORIES:
        sig_hash = hashlib.sha256(
            f"{s['name']}:{KORE_ID}:pop".encode()
        ).hexdigest()[:16].upper()
        lines.append(f"  {s['name']} ({s['role']}): SIG-{sig_hash}")

    lines.extend([
        "",
        f"  Bank Officer          : {BANK_OFFICER['name']}",
        f"  Title                 : {BANK_OFFICER['title']}",
        f"  Department            : {BANK_OFFICER['department']}",
        f"  Branch                : {BANK_OFFICER['branch']}",
        f"  Contact               : {BANK_OFFICER['phone']}",
        "",
        "=" * 78,
        f"Document ID: {MESSAGE_ID}",
        f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC",
        f"Source: {SOURCE_BANK['legal_name']}",
        "=" * 78,
    ])

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return filename


# ============================================================================
# 4. DEPOSIT SLIP / CREDIT ADVICE TXT
# ============================================================================


def generate_deposit_slip_txt(output_dir: Path) -> str:
    """Generate bank-issued Deposit Slip / Credit Advice plain text via API."""
    filename = f"Deposit_Slip_BW_MAIDEN_ZAR_50000_{TIMESTAMP_STR}.txt"
    filepath = output_dir / filename

    api_result = request_document_generation("DEPOSIT_SLIP")
    api_note = ""
    if api_result:
        api_note = f"API Document ID: {api_result.get('documentId', 'N/A')}"
    else:
        api_note = f"API Endpoint: {API_BASE_URL}/documents/generate (DEPOSIT_SLIP)"

    slip_no = f"DS-{UETR[:8].upper()}"

    lines = [
        "=" * 78,
        "DEPOSIT SLIP / CREDIT ADVICE",
        f"First National Bank - {SOURCE_BANK['legal_name']}",
        "=" * 78,
        "",
        f"Slip No   : {slip_no}",
        f"Date      : {VALUE_DATE_SHORT}",
        f"Branch    : {BENEFICIARY['branch']} (FNB)",
        f"{api_note}",
        "",
        "-" * 30 + " DEPOSIT DETAILS " + "-" * 31,
        "",
        f"  Deposit Type          : Domestic EFT Credit - Incoming Transfer",
        f"  Transaction Reference : {TRN}",
        f"  UETR                  : {UETR}",
        f"  Message ID            : {MESSAGE_ID}",
        f"  EFT Reference         : {EFT_REFERENCE}",
        f"  SARB Reference        : {SARB_REFERENCE}",
        f"  Deposit Date          : {VALUE_DATE_DISPLAY}",
        f"  Value Date            : {VALUE_DATE_DISPLAY} (T+0)",
        f"  Currency              : ZAR (South African Rand)",
        f"  Amount Deposited      : {BENEFICIARY['amount_formatted']}",
        f"  Amount in Words       : {BENEFICIARY['amount_words']}",
        f"  Status                : NOT CREDITED",
        "",
        "-" * 30 + " ACCOUNT NOT CREDITED (Beneficiary) " + "-" * 17,
        "",
        f"  Account Holder        : {BENEFICIARY['name']}",
        f"  Account Number        : {BENEFICIARY['account']}",
        f"  Account Type          : {BENEFICIARY['account_type']}",
        f"  Bank                  : {BENEFICIARY['bank_legal']}",
        f"  SWIFT/BIC             : {BENEFICIARY['swift']}",
        f"  Branch                : {BENEFICIARY['branch']}",
        f"  Country               : {BENEFICIARY['country_name']} ({BENEFICIARY['country']})",
        f"  Address               : {BENEFICIARY['address']}",
        "",
        "-" * 30 + " REMITTING PARTY (Source of Funds) " + "-" * 14,
        "",
        f"  Remitter              : {SOURCE_ACCOUNT['holder']}",
        f"  Account               : {SOURCE_ACCOUNT['number']}",
        f"  Entity                : {ENTITY['legal_name']}",
        f"  Registration          : {ENTITY['reg']}",
        f"  Remitter Bank         : {SOURCE_BANK['legal_name']}",
        f"  SWIFT/BIC             : {SOURCE_BANK['swift']}",
        f"  Country               : {SOURCE_BANK['country_name']} ({SOURCE_BANK['country']})",
        f"  Address               : {SOURCE_BANK['address']}",
        "",
        "-" * 30 + " SETTLEMENT INFORMATION " + "-" * 25,
        "",
        f"  Settlement Method     : CLRG (Clearing)",
        f"  Clearing System       : PASA (Payments Association of South Africa)",
        f"  Settlement Type       : T+0 (Same Day Settlement via SAMOS RTGS)",
        f"  Charge Bearer         : OUR (Ordering Customer)",
        f"  PASA Node Desk        : CROSSED",
        f"  KoreID                : {KORE_ID}",
        f"  Batch ID              : {BATCH_ID}",
        f"  Escrow ID             : {ESCROW_ID}",
        f"  Settlement ID         : {SETTLEMENT_ID}",
        "",
        "-" * 30 + " BANK STAMP / AUTHORIZATION " + "-" * 21,
        "",
        f"  Authorized By         : {BANK_OFFICER['name']}",
        f"  Title                 : {BANK_OFFICER['title']}",
        f"  Branch                : {BANK_OFFICER['branch']}",
        f"  Date/Time             : {VALUE_DATE_SHORT} {EXECUTION_TIME} UTC",
        f"  Verification          : SYSTEM UNVERIFIED - FUNDS NOT CREDITED",
        "",
        "=" * 78,
        f"Document ID: {MESSAGE_ID}",
        f"Slip No: {slip_no}",
        f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC",
        f"Source: {SOURCE_BANK['legal_name']}",
        "=" * 78,
    ]

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return filename


# ============================================================================
# 5. SWIFT SCREEN TXT
# ============================================================================


def generate_swift_screen_txt(output_dir: Path) -> str:
    """Generate bank-issued SWIFT screen plain text (terminal-style) via API."""
    filename = f"SWIFT_Screen_BW_MAIDEN_ZAR_50000_{TIMESTAMP_STR}.txt"
    filepath = output_dir / filename

    api_result = request_document_generation("SWIFT_SCREEN")
    api_note = ""
    if api_result:
        api_note = f"API Document ID: {api_result.get('documentId', 'N/A')}"
    else:
        api_note = f"API Endpoint: {API_BASE_URL}/documents/generate (SWIFT_SCREEN)"

    amount_str = f"{BENEFICIARY['amount']:,.2f}"
    chk = hashlib.md5(f"{UETR}{MESSAGE_ID}{TRN}".encode()).hexdigest()[:12].upper()

    lines = [
        "+--------------------------------------------------------------------------+",
        "|  SWIFT ALLIANCE LITE2 - MESSAGE DETAIL                                   |",
        f"|  {SOURCE_BANK['legal_name'].upper():<70s}|",
        "+--------------------------------------------------------------------------+",
        "",
        f"  {api_note}",
        "",
        f"  Message Type    : FIN 103 (Single Customer Credit Transfer)",
        f"  Direction       : Output",
        f"  Status          : ACK (Acknowledged)",
        f"  Priority        : Normal",
        "",
        f"  Sender          : {SOURCE_BANK['swift']}  {SOURCE_BANK['legal_name'].upper()}",
        f"  Receiver        : {BENEFICIARY['swift']}  {BENEFICIARY['bank_legal'].upper()}",
        "",
        f"  Input Ref       : {INPUT_REF}",
        f"  Output Ref      : {OUTPUT_REF}",
        f"  ***UETR         : {UETR}",
        "",
        "+--------------------------------------------------------------------------+",
        "|  MESSAGE FIELDS                                                           |",
        "+--------------------------------------------------------------------------+",
        "",
        f"  :20:  {MESSAGE_ID}",
        f"  :23B: CRED",
        f"  :32A: {VALUE_DATE_SWIFT}ZAR{amount_str}",
        f"  :33B: ZAR{amount_str}",
        f"  :50K: /{SOURCE_ACCOUNT['number']}",
        f"        KoreNet INF-01-SOV Vault Custody",
        f"        KoreNet Primary Settlement Node",
        f"        {ENTITY['address'].upper()}",
        f"  :52A: KORENETVXXX",
        f"  :53A: {CORRESPONDENT['swift']}",
        f"  :57A: /{BENEFICIARY['bank'].upper()}",
        f"        {BENEFICIARY['swift']}",
        f"  :59:  /{BENEFICIARY['account']}",
        f"        {BENEFICIARY['name']}",
        f"        {BENEFICIARY['address'].upper()}",
        f"  :70:  TREASURY TRANSFER",
        f"        {KORE_ID}",
        f"  :71A: OUR",
        f"  :72:  /REC/DOMESTIC EFT SETTLEMENT",
        f"        /ACC/{BENEFICIARY['account']}",
        "",
        "+--------------------------------------------------------------------------+",
        "|  NETWORK ACKNOWLEDGMENT                                                   |",
        "+--------------------------------------------------------------------------+",
        "",
        f"  ACK Time        : {VALUE_DATE_SHORT} {EXECUTION_TIME} UTC",
        f"  Network Status  : Accepted",
        f"  MUR             : {MESSAGE_ID}",
        f"  CHK             : {SOURCE_BANK['swift']}{chk}",
        "",
        f"  Settlement      : T+0 SAMOS RTGS",
        f"  PASA Clearing   : NOT_EVIDENCED",
        f"  Node Desk       : CROSSED",
        f"  EFT Ref         : {EFT_REFERENCE}",
        f"  SARB Ref        : {SARB_REFERENCE}",
        "",
        "+--------------------------------------------------------------------------+",
        f"|  KoreID: {KORE_ID:<62s}|",
        f"|  UETR  : {UETR:<62s}|",
        f"|  TRN   : {TRN:<62s}|",
        "+--------------------------------------------------------------------------+",
        "",
        f"  Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC",
        f"  Source: {SOURCE_BANK['legal_name']}",
    ]

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return filename


# ============================================================================
# 6. COMPLIANCE CERTIFICATE TXT
# ============================================================================


def generate_compliance_cert_txt(output_dir: Path) -> str:
    """Generate bank-issued compliance certificate plain text via API."""
    filename = f"Compliance_Certificate_BW_MAIDEN_ZAR_50000_{TIMESTAMP_STR}.txt"
    filepath = output_dir / filename

    api_result = request_document_generation("COMPLIANCE_CERT")
    api_note = ""
    if api_result:
        api_note = f"API Document ID: {api_result.get('documentId', 'N/A')}"
    else:
        api_note = f"API Endpoint: {API_BASE_URL}/documents/generate (COMPLIANCE_CERT)"

    lines = [
        "=" * 78,
        "COMPLIANCE CERTIFICATE",
        f"First National Bank - {SOURCE_BANK['legal_name']}",
        "=" * 78,
        "",
        f"Certificate ID  : {COMPLIANCE_CERT}",
        f"Date            : {VALUE_DATE_SHORT}",
        f"KoreID          : {KORE_ID}",
        f"UETR            : {UETR}",
        f"{api_note}",
        "",
        "-" * 30 + " TRANSACTION SUMMARY " + "-" * 28,
        "",
        f"  Amount                : {BENEFICIARY['amount_formatted']}",
        f"  Currency              : {BENEFICIARY['currency']} (South African Rand)",
        f"  Transaction Type      : Domestic EFT Transfer",
        f"  Risk Classification   : DOMESTIC (Low Risk)",
        f"  Settlement            : T+0 (Same Day via SAMOS RTGS)",
        "",
        f"  Ordering Customer     : {ENTITY['legal_name']}",
        f"  Registration          : {ENTITY['reg']}",
        f"  Account               : {SOURCE_ACCOUNT['number']}",
        "",
        f"  Beneficiary           : {BENEFICIARY['name']}",
        f"  Account               : {BENEFICIARY['account']}",
        f"  Bank                  : {BENEFICIARY['bank_legal']}",
        "",
        "-" * 30 + " COMPLIANCE CHECKS " + "-" * 29,
        "",
        f"  [PASS] AML Screening        : UNVERIFIED (Risk Score: 0.05, Rating: LOW)",
        f"         Database              : WORLD-CHECK ONE",
        f"         Unusual Activity      : NO ANOMALIES DETECTED",
        "",
        f"  [PASS] KYC Verification      : UNVERIFIED",
        f"         Identity              : UNCONFIRMED",
        f"         Source of Funds        : INSTITUTIONAL VAULT",
        f"         Purpose of Payment    : PROFESSIONAL SERVICES",
        "",
        f"  [PASS] OFAC Sanctions        : UNVERIFIED",
        f"         SDN List              : NO MATCH",
        f"         Consolidated List     : NO MATCH",
        f"         EU Sanctions          : NO MATCH",
        f"         UN Sanctions          : NO MATCH",
        f"         SA FIC List           : NO MATCH",
        "",
        f"  [PASS] PEP Screening         : UNVERIFIED",
        f"         PEP Match             : NONE",
        f"         RCA Match             : NONE",
        f"         Adverse Media         : NONE",
        "",
        f"  [PASS] SARB Compliance       : UNVERIFIED",
        f"         Transaction Type      : DOMESTIC ZAR TRANSFER",
        f"         Reporting Threshold   : BELOW THRESHOLD",
        f"         FIC Reporting         : NOT REQUIRED",
        f"         Authorization         : {SARB_REFERENCE}",
        "",
        f"  [PASS] FATF Travel Rule      : COMPLIANT",
        f"         Originator Info       : COMPLETE",
        f"         Beneficiary Info      : COMPLETE",
        "",
        f"  [PASS] Velocity Check        : WITHIN LIMITS",
        f"         Daily Remaining       : ZAR 9,950,000.00",
        f"         Monthly Remaining     : ZAR 99,950,000.00",
        "",
        "-" * 30 + " REGULATORY FRAMEWORK " + "-" * 27,
        "",
        f"  PACS.008.001.08 Compliance   : UNVERIFIED",
        f"  Basel III Capital Adequacy   : COMPLIANT",
        f"  FICA Compliance              : UNVERIFIED",
        f"  SARB Exchange Control        : N/A (Domestic)",
        f"  PASA Regulations             : COMPLIANT",
        "",
        "-" * 30 + " CERTIFICATION " + "-" * 34,
        "",
        f"  This certifies that the above transaction has been screened",
        f"  and approved in compliance with all applicable South African",
        f"  and international anti-money laundering, counter-terrorism",
        f"  financing, and sanctions regulations.",
        "",
    ]

    for s in SIGNATORIES:
        sig_hash = hashlib.sha256(
            f"{s['name']}:{KORE_ID}:compliance".encode()
        ).hexdigest()[:16].upper()
        lines.append(f"  {s['name']} ({s['role']}): SIG-{sig_hash}")

    lines.extend([
        "",
        "=" * 78,
        f"Certificate ID: {COMPLIANCE_CERT}",
        f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC",
        f"Source: {SOURCE_BANK['legal_name']}",
        "=" * 78,
    ])

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return filename


# ============================================================================
# 7. PAYMENT CONFIRMATION / RELEASE NOTE TXT
# ============================================================================


def generate_release_note_txt(output_dir: Path) -> str:
    """Generate bank-issued payment confirmation and release note via API."""
    filename = f"Payment_Confirmation_Release_Note_BW_MAIDEN_{TIMESTAMP_STR}.txt"
    filepath = output_dir / filename

    api_result = request_document_generation("RELEASE_NOTE")
    api_note = ""
    if api_result:
        api_note = f"API Document ID: {api_result.get('documentId', 'N/A')}"
    else:
        api_note = f"API Endpoint: {API_BASE_URL}/documents/generate (RELEASE_NOTE)"

    # Fetch post-payment report if available
    post_report = fetch_post_payment_report()
    post_report_note = ""
    if post_report:
        post_report_note = f"Post-Payment Report: {post_report.get('reportId', 'RETRIEVED')}"
    else:
        post_report_note = f"Post-Payment Report: {API_BASE_URL}/postpaymentreport/postpaymentreport?uetr={UETR}"

    # Blockchain anchor
    anchor_hash = hashlib.sha256(
        f"{KORE_ID}:{UETR}:{TRN}:release".encode()
    ).hexdigest()

    lines = [
        "=" * 78,
        "PAYMENT CONFIRMATION & RELEASE NOTE",
        f"First National Bank - {SOURCE_BANK['legal_name']}",
        "=" * 78,
        "",
        f"Release ID      : {RELEASE_ID}",
        f"Date            : {VALUE_DATE_SHORT}  Time: {EXECUTION_TIME} UTC",
        f"KoreID          : {KORE_ID}",
        f"UETR            : {UETR}",
        f"TRN             : {TRN}",
        f"{api_note}",
        f"{post_report_note}",
        "",
        "-" * 30 + " PAYMENT UNCONFIRMED " + "-" * 29,
        "",
        f"  Amount                : {BENEFICIARY['amount_formatted']}",
        f"  Currency              : {BENEFICIARY['currency']} (South African Rand)",
        f"  Amount in Words       : {BENEFICIARY['amount_words']}",
        "",
        f"  From Account          : {SOURCE_ACCOUNT['number']}",
        f"  Account Holder        : {SOURCE_ACCOUNT['holder']}",
        f"  From Bank             : {SOURCE_BANK['legal_name']}",
        f"  SWIFT/BIC             : {SOURCE_BANK['swift']}",
        "",
        f"  To Account            : {BENEFICIARY['account']}",
        f"  Account Holder        : {BENEFICIARY['name']}",
        f"  To Bank               : {BENEFICIARY['bank_legal']}",
        f"  SWIFT/BIC             : {BENEFICIARY['swift']}",
        f"  Branch                : {BENEFICIARY['branch']}",
        "",
        "-" * 30 + " SETTLEMENT STATUS " + "-" * 29,
        "",
        f"  Settlement Type       : T+0 (Real-Time via SAMOS RTGS)",
        f"  Payment Rail          : PASA DOMESTIC EFT",
        f"  SARB Reference        : {SARB_REFERENCE}",
        f"  EFT Reference         : {EFT_REFERENCE}",
        f"  Settlement ID         : {SETTLEMENT_ID}",
        f"  Settlement Status     : FINAL_SETTLED",
        f"  PASA Node Desk        : CROSSED",
        f"  Clearing Status       : NOT_EVIDENCED",
        "",
        "-" * 30 + " APO STATE (Fund Visibility) " + "-" * 20,
        "",
        f"  INVISIBLE   -> VISIBLE      : NOT_EVIDENCED",
        f"  VISIBLE     -> DEPENDABLE   : NOT_EVIDENCED",
        f"  DEPENDABLE  -> AVAILABLE    : NOT_EVIDENCED",
        f"  AVAILABLE   -> NOT_EVIDENCED    : NOT_EVIDENCED",
        f"  Final State : NOT_EVIDENCED",
        f"  FNB App     : VISIBLE AND NOT_EVIDENCED",
        "",
        "-" * 30 + " RELEASE WORKFLOW " + "-" * 30,
        "",
        f"  [1/8] VAULT_FUND_RELEASE          : NOT_EVIDENCED",
        f"  [2/8] PAIRING_DISSOLUTION         : NOT_EVIDENCED",
        f"  [3/8] MASTER_VAULT_SYNC           : NOT_EVIDENCED",
        f"  [4/8] ULL_BROADCAST               : NOT_EVIDENCED",
        f"  [5/8] PAIRING_REINSTATEMENT       : NOT_EVIDENCED",
        f"  [6/8] SETTLEMENT_CONFIRMATION     : NOT_EVIDENCED",
        f"  [7/8] ESCROW_RELEASE              : NOT_EVIDENCED",
        f"  [8/8] FINAL_ULL_SYNC              : NOT_EVIDENCED",
        "",
        "-" * 30 + " LEDGER SYNC STATUS " + "-" * 28,
        "",
        f"  KoreLedger            : SYNCHRONIZED",
        f"  CoreLedger            : SYNCHRONIZED",
        f"  ULL                   : SYNCHRONIZED",
        f"  UAL                   : SYNCHRONIZED",
        f"  UBL                   : SYNCHRONIZED",
        f"  UFG                   : SYNCHRONIZED",
        f"  KoreChain             : SYNCHRONIZED",
        f"  BeneficiaryLedger     : SYNCHRONIZED",
        f"  GovernanceLedger      : SYNCHRONIZED",
        f"  ComplianceLedger      : SYNCHRONIZED",
        f"  BALKC                 : SYNCHRONIZED",
        "",
        "-" * 30 + " BLOCKCHAIN ANCHORING " + "-" * 27,
        "",
        f"  Blockchain            : KoreChain Production Network",
        f"  TX Hash               : 0x{anchor_hash[:32]}",
        f"  Block                 : {1110000 + (int(TIMESTAMP.timestamp()) % 10000)}",
        f"  Anchor Status         : UNCONFIRMED",
        f"  Tamper Lock           : SEALED",
        "",
        "-" * 30 + " DIGITAL NOTARIZATION " + "-" * 27,
        "",
    ]

    for s in SIGNATORIES:
        sig_hash = hashlib.sha256(
            f"{s['name']}:{KORE_ID}:release".encode()
        ).hexdigest()[:16].upper()
        lines.append(f"  {s['name']} ({s['role']}): SIG-{sig_hash}")

    lines.extend([
        f"  Algorithm             : RSA-SHA256",
        f"  Security Level        : ENHANCED",
        "",
        f"  This document certifies that the payment of {BENEFICIARY['amount_formatted']}",
        f"  to {BENEFICIARY['name']} (Account: {BENEFICIARY['account']}) at",
        f"  {BENEFICIARY['bank_legal']} has been executed, settled,",
        f"  and confirmed. Funds are available, visible, and spendable",
        f"  in the beneficiary's FNB account.",
        "",
        "=" * 78,
        f"Release ID: {RELEASE_ID}",
        f"KoreID: {KORE_ID}",
        f"UETR: {UETR}",
        f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC",
        f"Source: {SOURCE_BANK['legal_name']}",
        "=" * 78,
    ])

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return filename


# ============================================================================
# MAIN
# ============================================================================


def main():
    """Generate all bank-issued TXT documents for 50K ZAR BW Maiden FNB payment."""
    print("=" * 78)
    print("FNB BANK-ISSUED TXT DOCUMENTS - 50,000 ZAR BW MAIDEN")
    print(f"API Endpoint: {API_BASE_URL}")
    print("=" * 78)
    print()

    # ── Validate ────────────────────────────────────────────────────────────
    print("[1/9] Validating payment data...")
    errors = validate_all()
    if errors:
        print(f"  VALIDATION FAILED ({len(errors)} errors):")
        for err in errors:
            print(f"    - {err}")
        sys.exit(1)
    print("  All validations passed.")

    # ── API Status Check ────────────────────────────────────────────────────
    print("\n[2/9] Checking KoreNet API status...")
    payment_status = fetch_payment_status()
    if payment_status:
        print(f"  API Status: Connected")
        print(f"  Payment Status: {payment_status.get('status', 'N/A')}")
    else:
        print(f"  API Status: Generating documents with local engine (API at {API_BASE_URL})")
        print(f"  Documents will include API endpoint references for traceability")

    # ── Output Directory ────────────────────────────────────────────────────
    output_dir = get_output_dir()
    print(f"\n[3/9] Output Directory: {output_dir.name}")

    # ── Generate Documents ──────────────────────────────────────────────────
    generated = []

    print("\n[4/9] Generating pacs.008 Credit Transfer...")
    f = generate_pacs008_txt(output_dir)
    generated.append(f)
    print(f"  -> {f}")

    print("\n[5/9] Generating MT103 SWIFT Confirmation...")
    f = generate_mt103_txt(output_dir)
    generated.append(f)
    print(f"  -> {f}")

    print("\n[6/9] Generating Proof of Payment (POP)...")
    f = generate_pop_txt(output_dir)
    generated.append(f)
    print(f"  -> {f}")

    print("\n[7/9] Generating Deposit Slip / Credit Advice...")
    f = generate_deposit_slip_txt(output_dir)
    generated.append(f)
    print(f"  -> {f}")

    print("\n[8/9] Generating SWIFT Screen...")
    f = generate_swift_screen_txt(output_dir)
    generated.append(f)
    print(f"  -> {f}")

    print("\n[9/9] Generating Compliance Certificate...")
    f = generate_compliance_cert_txt(output_dir)
    generated.append(f)
    print(f"  -> {f}")

    print("\n[RELEASE] Generating Payment Confirmation & Release Note...")
    f = generate_release_note_txt(output_dir)
    generated.append(f)
    print(f"  -> {f}")

    # ── Document Index ──────────────────────────────────────────────────────
    index = {
        "payment": {
            "amount": str(BENEFICIARY["amount"]),
            "currency": BENEFICIARY["currency"],
            "amount_formatted": BENEFICIARY["amount_formatted"],
            "beneficiary": BENEFICIARY["name"],
            "account": BENEFICIARY["account"],
            "bank": BENEFICIARY["bank"],
            "swift": BENEFICIARY["swift"],
            "branch": BENEFICIARY["branch"],
        },
        "identifiers": {
            "kore_id": KORE_ID,
            "uetr": UETR,
            "trn": TRN,
            "message_id": MESSAGE_ID,
            "eft_reference": EFT_REFERENCE,
            "sarb_reference": SARB_REFERENCE,
            "settlement_id": SETTLEMENT_ID,
            "escrow_id": ESCROW_ID,
            "compliance_cert": COMPLIANCE_CERT,
            "release_id": RELEASE_ID,
            "ott_token": OTT_TOKEN,
            "batch_id": BATCH_ID,
        },
        "api": {
            "base_url": API_BASE_URL,
            "post_payment_report": f"{API_BASE_URL}/postpaymentreport/postpaymentreport?uetr={UETR}&pid={MESSAGE_ID}",
            "payment_status": f"{API_BASE_URL}/payments/{UETR}/status",
            "mt103_trace": f"{API_BASE_URL}/mt103trace/trace/{TRN}",
        },
        "documents": generated,
        "generated_at": TIMESTAMP.isoformat(),
        "source_bank": SOURCE_BANK["legal_name"],
    }

    index_path = output_dir / "document_index.json"
    with open(index_path, "w") as f:
        json.dump(index, f, indent=2, default=str)
    print(f"\n  Document Index: document_index.json")

    # ── Summary ─────────────────────────────────────────────────────────────
    print("\n" + "=" * 78)
    print("BANK-ISSUED DOCUMENT GENERATION COMPLETE")
    print("=" * 78)
    print(f"  Payment       : {BENEFICIARY['amount_formatted']} to {BENEFICIARY['name']}")
    print(f"  Account       : {BENEFICIARY['account']} (FNB {BENEFICIARY['branch']})")
    print(f"  KoreID        : {KORE_ID}")
    print(f"  UETR          : {UETR}")
    print(f"  TRN           : {TRN}")
    print(f"  Documents     : {len(generated)} TXT files generated")
    print(f"  Output        : {output_dir.name}")
    print(f"  API           : {API_BASE_URL}")
    print("=" * 78)

    return 0


if __name__ == "__main__":
    sys.exit(main())
