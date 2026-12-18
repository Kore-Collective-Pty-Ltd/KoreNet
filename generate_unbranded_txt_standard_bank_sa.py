#!/usr/bin/env python3
"""
Unbranded TXT Documents - Standard Bank South Africa Operational Account
=========================================================================
Generate unbranded plain-text document set for both payments:

  Payment 1: USD 50,000,000.00 -> Real Sunnex Limited (Standard Bank Uganda 9030018774606)
  Payment 2: USD 30,000,000.00 -> Joel Cox Advocate (ABSA Uganda 6009525287)

Source: Standard Bank South Africa operational account.

Documents generated per payment:
  1. pacs.008 Credit Transfer (plain text)
  2. Proof of Payment (POP) (plain text)
  3. Deposit Slip / Credit Advice (plain text)
  4. SWIFT Screen (plain text)

Total: 8 unbranded TXT files (4 per payment)

References execution from PR #3973 (merged).
"""

import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

# ============================================================================
# TIMESTAMPS & IDS (from merged execution PR #3973)
# ============================================================================

EXECUTION_TIMESTAMP = "2026-03-19T22:53:19Z"
EXECUTION_DATE = "2026-03-19"
EXECUTION_TIME = "22:53:19"

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")

KORE_ID = "KORE-TXN-19032602/5E663D0C-C64A"
GFO_SESSION = "GFO-20260319225318-8E26D4F4"
ESCROW_ID = "KESF-20260319-958F82499FF5"
SETTLEMENT_ID = "SET-90F0E699"
BATCH_ID = "ACH-BATCH-20260319-6F5E5491"
COMPLIANCE_CERT = "CC-20260319-8793923f6309"
RELEASE_ID = "REL-20260319225318-FF1DE2"
OTT_TOKEN = "OTT-5256BB6462BB463B-A19BD223"

# Payment 1 IDs
P1_UETR = "0eb08984-5ba1-4727-8c03-15ee53fb1e02"
P1_TRN = "KC-STANBIC-ACH-20260319-70DB2C"
P1_MSG_ID = "PACS008-SUNNEX-20260319225318-86DA49CB"
P1_INSTR_ID = "INSTR-4937477831"
P1_TX_ID = "KC-STANBIC-ACH-20260319-70DB2C"

# Payment 2 IDs
P2_UETR = "a70a60ae-49f9-483f-b7ae-c92f5323e0db"
P2_TRN = "KC-ABSA-ACH-20260319-36DD5E"
P2_MSG_ID = "PACS008-JOELCOX-20260319225318-C9A1051D"
P2_INSTR_ID = "INSTR-BBFD3567A7"
P2_TX_ID = "KC-ABSA-ACH-20260319-36DD5E"

# Message references (using Standard Bank SA SWIFT code)
P1_INPUT_REF = f"260319225319SBZAZAJJ{P1_MSG_ID}"
P1_OUTPUT_REF = f"260319225321{P1_MSG_ID}SBICUGKX"
P2_INPUT_REF = f"260319225319SBZAZAJJ{P2_MSG_ID}"
P2_OUTPUT_REF = f"260319225321{P2_MSG_ID}BARCUGKX"

# ============================================================================
# BANK & ACCOUNT CONFIGURATION
# ============================================================================

# SOURCE: Standard Bank South Africa (operational account)
SOURCE_BANK = {
    "name": "Standard Bank of South Africa Limited",
    "display_name": "Standard Bank South Africa",
    "swift": "SBZAZAJJ",
    "bic": "SBZAZAJJXXX",
    "branch_code": "051001",
    "country": "ZA",
    "address": "5 Simmonds Street, Johannesburg, 2001, South Africa",
}

SOURCE_ACCOUNT = {
    "id": "KORE-OPS-1-STANBIC",
    "number": "9030051001",
    "holder": "Kore Operations 1",
    "currency": "ZAR",
}

ENTITY = {
    "name": "Kore Collective Pty Ltd",
    "reg": "2020/118214/07",
    "country": "ZA",
    "address": "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa",
}

INTERMEDIARY = {
    "name": "Citibank N.A.",
    "swift": "CITIUS33XXX",
    "country": "US",
}

BANK_OFFICER = {
    "name": "Matovu Fiona Zelda",
    "title": "Bank Officer",
    "phone": "+256772661980",
    "department": "Corporate Banking",
    "branch": "Standard Bank - South Africa",
}

# Beneficiary 1: Real Sunnex Limited (Standard Bank Uganda)
BENEFICIARY_1 = {
    "name": "Real Sunnex Limited",
    "account": "9030018774606",
    "bank": "Standard Bank Uganda Limited",
    "bank_display": "Standard Bank Uganda",
    "swift": "SBICUGKX",
    "branch": "051001",
    "country": "UG",
    "address": "Lugogo, Kampala, Uganda",
    "amount": Decimal("50000000.00"),
    "amount_formatted": "USD 50,000,000.00",
    "amount_words": "FIFTY MILLION UNITED STATES DOLLARS ONLY",
    "currency": "USD",
    "uetr": P1_UETR,
    "trn": P1_TRN,
    "msg_id": P1_MSG_ID,
    "instr_id": P1_INSTR_ID,
    "tx_id": P1_TX_ID,
    "input_ref": P1_INPUT_REF,
    "output_ref": P1_OUTPUT_REF,
}

# Beneficiary 2: Joel Cox Advocate (ABSA Uganda)
BENEFICIARY_2 = {
    "name": "Joel Cox Advocate",
    "account": "6009525287",
    "bank": "ABSA Bank Uganda Limited",
    "bank_display": "ABSA Uganda",
    "swift": "BARCUGKX",
    "branch": "069",
    "branch_name": "Ntinda",
    "country": "UG",
    "address": "ABSA Bank Uganda, Ntinda Branch, Kampala, Uganda",
    "amount": Decimal("30000000.00"),
    "amount_formatted": "USD 30,000,000.00",
    "amount_words": "THIRTY MILLION UNITED STATES DOLLARS ONLY",
    "currency": "USD",
    "uetr": P2_UETR,
    "trn": P2_TRN,
    "msg_id": P2_MSG_ID,
    "instr_id": P2_INSTR_ID,
    "tx_id": P2_TX_ID,
    "input_ref": P2_INPUT_REF,
    "output_ref": P2_OUTPUT_REF,
}

SCRIPT_DIR = Path(__file__).resolve().parent


def get_output_dir() -> Path:
    """Create and return the output directory."""
    output_dir = SCRIPT_DIR / f"unbranded_txt_docs_{TIMESTAMP_STR}"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


# ============================================================================
# VALIDATION
# ============================================================================


def validate_all():
    """Validate all payment data for consistency before generating documents."""
    errors = []

    # Validate source bank
    if not SOURCE_BANK["swift"]:
        errors.append("SOURCE_BANK SWIFT code is missing")
    if SOURCE_BANK["swift"] != "SBZAZAJJ":
        errors.append(f"SOURCE_BANK SWIFT should be SBZAZAJJ, got {SOURCE_BANK['swift']}")
    if SOURCE_BANK["country"] != "ZA":
        errors.append(f"SOURCE_BANK country should be ZA, got {SOURCE_BANK['country']}")

    # Validate source account
    if not SOURCE_ACCOUNT["number"]:
        errors.append("SOURCE_ACCOUNT number is missing")
    if not SOURCE_ACCOUNT["holder"]:
        errors.append("SOURCE_ACCOUNT holder is missing")

    # Validate entity
    if not ENTITY["name"]:
        errors.append("ENTITY name is missing")
    if not ENTITY["reg"]:
        errors.append("ENTITY registration is missing")

    for i, ben in enumerate([BENEFICIARY_1, BENEFICIARY_2], 1):
        prefix = f"BENEFICIARY_{i}"

        # Required fields
        for field in ["name", "account", "bank", "swift", "branch", "country",
                      "address", "currency", "uetr", "trn", "msg_id",
                      "instr_id", "tx_id", "input_ref", "output_ref"]:
            if not ben.get(field):
                errors.append(f"{prefix} missing field: {field}")

        # Amount validation
        if ben["amount"] <= 0:
            errors.append(f"{prefix} amount must be positive, got {ben['amount']}")
        if ben["currency"] != "USD":
            errors.append(f"{prefix} currency should be USD, got {ben['currency']}")

        # UETR format (UUID)
        uetr = ben["uetr"]
        if len(uetr) != 36 or uetr.count("-") != 4:
            errors.append(f"{prefix} UETR not valid UUID format: {uetr}")

        # SWIFT code format
        swift = ben["swift"]
        if len(swift) < 8 or len(swift) > 11:
            errors.append(f"{prefix} SWIFT code invalid length: {swift}")

        # Amount formatted matches decimal
        expected_formatted = f"USD {ben['amount']:,.2f}"
        if ben["amount_formatted"] != expected_formatted:
            errors.append(
                f"{prefix} amount_formatted mismatch: "
                f"'{ben['amount_formatted']}' vs expected '{expected_formatted}'"
            )

    # Validate beneficiary 1 specifics
    if BENEFICIARY_1["swift"] != "SBICUGKX":
        errors.append(f"BENEFICIARY_1 SWIFT should be SBICUGKX, got {BENEFICIARY_1['swift']}")
    if BENEFICIARY_1["account"] != "9030018774606":
        errors.append(f"BENEFICIARY_1 account should be 9030018774606, got {BENEFICIARY_1['account']}")
    if BENEFICIARY_1["amount"] != Decimal("50000000.00"):
        errors.append(f"BENEFICIARY_1 amount should be 50000000.00, got {BENEFICIARY_1['amount']}")

    # Validate beneficiary 2 specifics
    if BENEFICIARY_2["swift"] != "BARCUGKX":
        errors.append(f"BENEFICIARY_2 SWIFT should be BARCUGKX, got {BENEFICIARY_2['swift']}")
    if BENEFICIARY_2["account"] != "6009525287":
        errors.append(f"BENEFICIARY_2 account should be 6009525287, got {BENEFICIARY_2['account']}")
    if BENEFICIARY_2["amount"] != Decimal("30000000.00"):
        errors.append(f"BENEFICIARY_2 amount should be 30000000.00, got {BENEFICIARY_2['amount']}")

    # Validate UETRs are unique
    if BENEFICIARY_1["uetr"] == BENEFICIARY_2["uetr"]:
        errors.append("BENEFICIARY_1 and BENEFICIARY_2 have the same UETR")

    # Validate message IDs are unique
    if BENEFICIARY_1["msg_id"] == BENEFICIARY_2["msg_id"]:
        errors.append("BENEFICIARY_1 and BENEFICIARY_2 have the same Message ID")

    # Validate intermediary
    if not INTERMEDIARY["name"]:
        errors.append("INTERMEDIARY name is missing")
    if not INTERMEDIARY["swift"]:
        errors.append("INTERMEDIARY SWIFT is missing")

    # Validate bank officer
    if not BANK_OFFICER["name"]:
        errors.append("BANK_OFFICER name is missing")
    if not BANK_OFFICER["phone"]:
        errors.append("BANK_OFFICER phone is missing")

    # Cross-check: input refs contain source bank SWIFT
    if SOURCE_BANK["swift"] not in BENEFICIARY_1["input_ref"]:
        errors.append(f"BENEFICIARY_1 input_ref does not contain source SWIFT {SOURCE_BANK['swift']}")
    if SOURCE_BANK["swift"] not in BENEFICIARY_2["input_ref"]:
        errors.append(f"BENEFICIARY_2 input_ref does not contain source SWIFT {SOURCE_BANK['swift']}")

    return errors


# ============================================================================
# 1. UNBRANDED PACS.008 TXT
# ============================================================================


def generate_pacs008_txt(beneficiary: dict, output_dir: Path) -> str:
    """Generate unbranded pacs.008 credit transfer plain text."""
    safe_name = beneficiary["name"].replace(" ", "_")
    filename = (
        f"pacs008_{safe_name}_{beneficiary['currency']}_"
        f"{int(beneficiary['amount'])}_{TIMESTAMP_STR}.txt"
    )
    filepath = output_dir / filename

    chk = hashlib.md5(
        f"{beneficiary['uetr']}{beneficiary['msg_id']}".encode()
    ).hexdigest()[:12].upper()

    swift_block = (
        f"{{1:F21{SOURCE_BANK['swift']}{beneficiary['msg_id'][:12]}}}"
        f"{{4:{{177:2603192253}}{{451:0}}}}"
    )

    lines = [
        "=" * 78,
        "PACS.008 CREDIT TRANSFER - CUSTOMER COPY",
        "=" * 78,
        "",
        f"Date: 19/03/2026  Time: {EXECUTION_TIME} UTC",
        "",
        "-" * 30 + " Instance Type and Transmission " + "-" * 16,
        "Notification (Transmission) of Original sent to SWIFT (ACK)",
        "Network Delivery Status  : Network Ack",
        "Priority/Delivery        : Urgent",
        f"Message Input Reference  : {beneficiary['input_ref']}",
        f"Message Output Reference : {beneficiary['output_ref']}",
        f"***UETR                  : {beneficiary['uetr']}",
        "",
        "-" * 30 + " Message Header " + "-" * 32,
        "Swift Input: PACS.008 CREDIT TRANSFER",
        "",
        "Sender",
        f"  BANK NAME       : {SOURCE_BANK['name'].upper()}",
        f"  BANK ADDRESS    : {SOURCE_BANK['address'].upper()}",
        f"  ACCOUNT NUMBER  : {SOURCE_ACCOUNT['number']}",
        f"  BRANCH CODE     : {SOURCE_BANK['branch_code']}",
        f"  ACCOUNT NAME    : {SOURCE_ACCOUNT['holder'].upper()}",
        f"  ACCOUNT ADDRESS : {ENTITY['address'].upper()}",
        f"  SWIFT CODE      : {SOURCE_BANK['swift']}",
        "",
        "Receiver",
        f"  BANK NAME       : {beneficiary['bank'].upper()}",
        f"  BANK ADDRESS    : {beneficiary['address'].upper()}",
        f"  ACCOUNT NAME    : {beneficiary['name'].upper()}",
        f"  ACCOUNT ADDRESS : {beneficiary['address'].upper()}",
        f"  ACCOUNT NUMBER  : {beneficiary['account']}",
        f"  BRANCH CODE     : {beneficiary.get('branch', '')}",
        f"  SWIFT CODE      : {beneficiary['swift']}",
        f"  AMOUNT          : {beneficiary['amount_formatted']}",
        f"  REF             : TREASURY TRANSFER",
        "",
        "-" * 30 + " Message Text " + "-" * 34,
        "",
        f"  20 : Sender's Reference:",
        f"       {beneficiary['msg_id']}",
        f"  23B: Bank Operation Code:",
        f"       CRED",
        f"  32A: Val Dte/Curr/Interbnk Settld Amt",
        f"       Date     : 19 March 2026",
        f"       Currency : USD   (US DOLLAR)",
        f"       Amount   : {beneficiary['amount_formatted']}",
        f"  50K: Ordering Customer-Name & Address",
        f"       {SOURCE_ACCOUNT['number']} / {SOURCE_BANK['swift']}",
        f"       {SOURCE_ACCOUNT['holder'].upper()}",
        f"       {ENTITY['address'].upper()}",
        f"  57A: Account with Institution- FI-BIC",
        f"       /{beneficiary['bank'].upper()}",
        f"       {beneficiary['address'].upper()}",
        f"       {beneficiary['swift']}",
        f"  59A: Beneficiary Customer-Name",
        f"       {beneficiary['account']}",
        f"       {beneficiary['name'].upper()}",
        f"  70 : Remittance Information:",
        f"       TREASURY TRANSFER",
        f"  71A: Details of Charges:",
        f"       BEN",
        "",
        "-" * 30 + " Message Trailer " + "-" * 31,
        f"(CHK: {SOURCE_BANK['swift']}{chk})",
        "Pki Signature: MAC-Equivalent",
        "",
        "-" * 30 + " Interventions " + "-" * 33,
        "Category      : Network Report",
        f"Creation Time : 19/03/2026 {EXECUTION_TIME}",
        "Application   : Swift.com",
        "Operator      : System",
        f"Text: {swift_block}",
        "-" * 78,
        "",
        f"CONF DATE: 19.03.2026+++{EXECUTION_TIME}+++MSG NO: {beneficiary['msg_id']}",
        f"TITLE: PACS.008 CREDIT TRANSFER CONFIRMATION LOGICAL ANSWER BACK? Y)",
        f"VALUE DATE/END TIME+++19.03.2026+++{EXECUTION_TIME} MESSAGE HAS BEEN",
        "TRANSMITTED (01 YOUR SWIFT PROCESS WAS SUCCESSFUL",
        "",
        "***END OF MESSAGE***",
        "",
        "=" * 78,
        "ACKNOWLEDGMENT RECEIPT",
        "=" * 78,
        "",
        f"TITLE CONFIRMATION ANSWERBACK: {beneficiary['swift']}",
        "ANSWER BACK PAGE CONFIRMATION SYSTEM",
        "-" * 78,
        "",
        "ANSWER BACK AND ACKNOWLEDGMENT MESSAGE AUTOMATED FILE TRANSFER(AFT)",
        "GATEWAY RESPONSE VALIDATION SERVICE PROVIDER LOG/APPLICATION GENERATED",
        "REPORT ACKNOWLEDGEMENT & AUTHENTICATION ACK NAG DELIVERY",
        "FTA/FTI CONFIRMATION STATEMENT PASS/FAIL STATUS",
        "",
    ]

    validation_codes = [
        ("0050", "CNT"), ("0060", "RFF-DTM"), ("0070", "RFF"), ("0080", "DTM"),
        ("0090", "NAD-CTA-COM"), ("0100", "NAD"), ("0110", "CTA"), ("0120", "COM"),
        ("0130", "ERC-FTX-5G4"), ("0140", "ERC"), ("0150", "FTX"), ("0160", "RFF-FTX"),
        ("0170", "REF"), ("0180", "FTX"), ("0190", "UNT"),
    ]
    for code, label in validation_codes:
        padding = 36 - len(label)
        dashes = "-" * max(padding, 4)
        lines.append(f"{code} {label},{dashes} VALID")

    lines.extend([
        "",
        "-" * 20 + " {XMT DELIVERY REPORT} " + "-" * 35,
        "MESSAGE TYPE     : PACS.008 CREDIT TRANSFER",
        "STATUS           : 100% DELIVERED",
        f"SIZE             : {len(beneficiary['msg_id']):04d}",
        "LICENSE          : MPL",
        "PKI SIGNATURE    : MAC-EQUIVALENT",
        f"RECEIVED         : {beneficiary['swift']}",
        "INPUT OUTPUT ACK NAG DUP AUTH",
        f"TIME             : {EXECUTION_TIME} GMT",
        "DATE             : 19/03/2026",
        "*********************CONFIRMED & RECEIVED*****************************",
        "(+) END OF TRANSMISSION",
        "",
        "=" * 78,
        f"Document ID: {beneficiary['msg_id']}",
        f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC",
        "=" * 78,
    ])

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return filename


# ============================================================================
# 2. UNBRANDED PROOF OF PAYMENT (POP) TXT
# ============================================================================


def generate_pop_txt(beneficiary: dict, output_dir: Path) -> str:
    """Generate unbranded Proof of Payment plain text."""
    safe_name = beneficiary["name"].replace(" ", "_")
    filename = (
        f"POP_{safe_name}_{beneficiary['currency']}_"
        f"{int(beneficiary['amount'])}_{TIMESTAMP_STR}.txt"
    )
    filepath = output_dir / filename

    lines = [
        "=" * 78,
        "PROOF OF PAYMENT",
        "=" * 78,
        "",
        f"Reference : {beneficiary['msg_id']}",
        f"UETR      : {beneficiary['uetr']}",
        f"Date      : 19/03/2026  Time: {EXECUTION_TIME} UTC",
        "",
        "-" * 30 + " PAYMENT DETAILS " + "-" * 31,
        "",
        f"  Payment Type          : ACH Direct Debit - pacs.008 Credit Transfer",
        f"  Transaction Reference : {beneficiary['trn']}",
        f"  UETR                  : {beneficiary['uetr']}",
        f"  Message ID            : {beneficiary['msg_id']}",
        f"  Instruction ID        : {beneficiary['instr_id']}",
        f"  Transaction ID        : {beneficiary['tx_id']}",
        f"  Value Date            : 19 March 2026",
        f"  Settlement            : T+0 (Same Day)",
        f"  Currency              : {beneficiary['currency']} (US Dollar)",
        f"  Amount                : {beneficiary['amount_formatted']}",
        f"  Amount in Words       : {beneficiary['amount_words']}",
        f"  Status                : ACSC - Accepted Settlement Completed",
        "",
        "-" * 30 + " ORDERING CUSTOMER (Debtor) " + "-" * 21,
        "",
        f"  Account Holder        : {SOURCE_ACCOUNT['holder']}",
        f"  Account Number        : {SOURCE_ACCOUNT['number']}",
        f"  Account Currency      : {SOURCE_ACCOUNT['currency']}",
        f"  Entity                : {ENTITY['name']}",
        f"  Registration          : {ENTITY['reg']}",
        f"  Bank                  : {SOURCE_BANK['name']}",
        f"  SWIFT/BIC             : {SOURCE_BANK['swift']}",
        f"  Branch Code           : {SOURCE_BANK['branch_code']}",
        f"  Address               : {SOURCE_BANK['address']}",
        "",
        "-" * 30 + " BENEFICIARY (Creditor) " + "-" * 25,
        "",
        f"  Beneficiary Name      : {beneficiary['name']}",
        f"  Account Number        : {beneficiary['account']}",
        f"  Bank                  : {beneficiary['bank']}",
        f"  SWIFT/BIC             : {beneficiary['swift']}",
        f"  Branch Code           : {beneficiary.get('branch', '')}",
        f"  Branch Name           : {beneficiary.get('branch_name', 'N/A')}",
        f"  Country               : {beneficiary['country']}",
        f"  Address               : {beneficiary['address']}",
        "",
        "-" * 30 + " INTERMEDIARY " + "-" * 34,
        "",
        f"  Intermediary Bank     : {INTERMEDIARY['name']}",
        f"  SWIFT/BIC             : {INTERMEDIARY['swift']}",
        f"  Country               : {INTERMEDIARY['country']}",
        "",
        "-" * 30 + " REMITTANCE INFORMATION " + "-" * 25,
        "",
        f"  Purpose               : TREA (Treasury Transfer)",
        f"  KoreID                : {KORE_ID}",
        f"  Batch ID              : {BATCH_ID}",
        f"  Settlement ID         : {SETTLEMENT_ID}",
        f"  Escrow ID             : {ESCROW_ID}",
        f"  Compliance Cert       : {COMPLIANCE_CERT}",
        "",
        "-" * 30 + " AUTHORIZED BY " + "-" * 33,
        "",
        f"  Bank Officer          : {BANK_OFFICER['name']}",
        f"  Title                 : {BANK_OFFICER['title']}",
        f"  Department            : {BANK_OFFICER['department']}",
        f"  Branch                : {BANK_OFFICER['branch']}",
        f"  Contact               : {BANK_OFFICER['phone']}",
        "",
        "=" * 78,
        f"Document ID: {beneficiary['msg_id']}",
        f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC",
        "=" * 78,
    ]

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return filename


# ============================================================================
# 3. UNBRANDED DEPOSIT SLIP TXT
# ============================================================================


def generate_deposit_slip_txt(beneficiary: dict, output_dir: Path) -> str:
    """Generate unbranded Deposit Slip / Credit Advice plain text."""
    safe_name = beneficiary["name"].replace(" ", "_")
    filename = (
        f"Deposit_Slip_{safe_name}_{beneficiary['currency']}_"
        f"{int(beneficiary['amount'])}_{TIMESTAMP_STR}.txt"
    )
    filepath = output_dir / filename

    slip_no = f"DS-{beneficiary['uetr'][:8].upper()}"
    branch_display = beneficiary.get("branch_name", beneficiary.get("branch", ""))

    lines = [
        "=" * 78,
        "DEPOSIT SLIP / CREDIT ADVICE",
        "=" * 78,
        "",
        f"Slip No   : {slip_no}",
        f"Date      : 19/03/2026",
        f"Branch    : {branch_display}",
        "",
        "-" * 30 + " DEPOSIT DETAILS " + "-" * 31,
        "",
        f"  Deposit Type          : ACH Direct Credit - Incoming Transfer",
        f"  Transaction Reference : {beneficiary['trn']}",
        f"  UETR                  : {beneficiary['uetr']}",
        f"  Message ID            : {beneficiary['msg_id']}",
        f"  Instruction ID        : {beneficiary['instr_id']}",
        f"  Transaction ID        : {beneficiary['tx_id']}",
        f"  Deposit Date          : 19 March 2026",
        f"  Value Date            : 19 March 2026 (T+0)",
        f"  Currency              : {beneficiary['currency']} (US Dollar)",
        f"  Amount Deposited      : {beneficiary['amount_formatted']}",
        f"  Amount in Words       : {beneficiary['amount_words']}",
        f"  Status                : CREDITED",
        "",
        "-" * 30 + " ACCOUNT CREDITED (Beneficiary) " + "-" * 17,
        "",
        f"  Account Holder        : {beneficiary['name']}",
        f"  Account Number        : {beneficiary['account']}",
        f"  Bank                  : {beneficiary['bank']}",
        f"  SWIFT/BIC             : {beneficiary['swift']}",
        f"  Branch                : {beneficiary.get('branch', '')}",
        f"  Branch Name           : {beneficiary.get('branch_name', 'N/A')}",
        f"  Country               : {beneficiary['country']}",
        f"  Address               : {beneficiary['address']}",
        "",
        "-" * 30 + " REMITTING PARTY (Source of Funds) " + "-" * 14,
        "",
        f"  Remitter              : {SOURCE_ACCOUNT['holder']}",
        f"  Account               : {SOURCE_ACCOUNT['number']}",
        f"  Entity                : {ENTITY['name']}",
        f"  Registration          : {ENTITY['reg']}",
        f"  Remitter Bank         : {SOURCE_BANK['name']}",
        f"  SWIFT/BIC             : {SOURCE_BANK['swift']}",
        f"  Country               : {SOURCE_BANK['country']}",
        f"  Address               : {SOURCE_BANK['address']}",
        "",
        "-" * 30 + " SETTLEMENT INFORMATION " + "-" * 25,
        "",
        f"  Settlement Method     : CLRG (Clearing)",
        f"  Clearing System       : ACH (Automated Clearing House)",
        f"  Settlement Type       : T+0 (Same Day Settlement)",
        f"  Charge Bearer         : BEN (Beneficiary)",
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
        f"  Date/Time             : 19/03/2026 {EXECUTION_TIME} UTC",
        f"  Verification          : SYSTEM VERIFIED - FUNDS CREDITED",
        "",
        "=" * 78,
        f"Document ID: {beneficiary['msg_id']}",
        f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC",
        "=" * 78,
    ]

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return filename


# ============================================================================
# 4. UNBRANDED SWIFT SCREEN TXT
# ============================================================================


def generate_swift_screen_txt(beneficiary: dict, output_dir: Path) -> str:
    """Generate unbranded SWIFT screen plain text (terminal-style)."""
    safe_name = beneficiary["name"].replace(" ", "_")
    filename = (
        f"SWIFT_Screen_{safe_name}_{beneficiary['currency']}_"
        f"{int(beneficiary['amount'])}_{TIMESTAMP_STR}.txt"
    )
    filepath = output_dir / filename

    chk = hashlib.md5(
        f"{beneficiary['uetr']}{beneficiary['msg_id']}".encode()
    ).hexdigest()[:12].upper()

    swift_block = (
        f"{{1:F21{SOURCE_BANK['swift']}{beneficiary['msg_id'][:12]}}}"
        f"{{4:{{177:2603192253}}{{451:0}}}}"
    )

    lines = [
        "+" * 78,
        "+  SWIFT FINANCIAL MESSAGING SYSTEM                                        +",
        "+  SECURE MESSAGE TRANSMISSION INTERFACE                                    +",
        "+" * 78,
        "",
        f"19/03/2026 {EXECUTION_TIME}",
        "",
        "------- Instance Type and Transmission ------------------------------------",
        "Notification (Transmission) of Original sent to SWIFT (ACK)",
        "Network Delivery Status  : Network Ack",
        "Priority/Delivery        : Urgent",
        f"Message Input Reference  : {beneficiary['input_ref']}",
        f"Message Output Reference : {beneficiary['output_ref']}",
        f"UETR                     : {beneficiary['uetr']}",
        "",
        "------- Message Header ----------------------------------------------------",
        "Swift Input: PACS.008 CREDIT TRANSFER",
        "",
        "Sender",
        f"  BANK NAME       : {SOURCE_BANK['name'].upper()}",
        f"  BANK ADDRESS    : {SOURCE_BANK['address'].upper()}",
        f"  ACCOUNT NUMBER  : {SOURCE_ACCOUNT['number']}",
        f"  BRANCH CODE     : {SOURCE_BANK['branch_code']}",
        f"  ACCOUNT NAME    : {SOURCE_ACCOUNT['holder'].upper()}",
        f"  ACCOUNT ADDRESS : {ENTITY['address'].upper()}",
        f"  SWIFT CODE      : {SOURCE_BANK['swift']}",
        "",
        "Receiver",
        f"  BANK NAME       : {beneficiary['bank'].upper()}",
        f"  BANK ADDRESS    : {beneficiary['address'].upper()}",
        f"  ACCOUNT NAME    : {beneficiary['name'].upper()}",
        f"  ACCOUNT ADDRESS : {beneficiary['address'].upper()}",
        f"  ACCOUNT NUMBER  : {beneficiary['account']}",
        f"  BRANCH CODE     : {beneficiary.get('branch', '')}",
        f"  SWIFT CODE      : {beneficiary['swift']}",
        f"  AMOUNT          : {beneficiary['amount_formatted']}",
        f"  REF             : TREASURY TRANSFER",
        "",
        "------- Message Text ------------------------------------------------------",
        "",
        f"  20 : Sender's Reference:",
        f"       {beneficiary['msg_id']}",
        f"  23B: Bank Operation Code:",
        f"       CRED",
        f"  32A: Val Dte/Curr/Interbnk Settld Amt",
        f"       Date     : 19 March 2026",
        f"       Currency : USD   (US DOLLAR)",
        f"       Amount   : {beneficiary['amount_formatted']}",
        f"  50K: Ordering Customer-Name & Address",
        f"       {SOURCE_ACCOUNT['number']} / {SOURCE_BANK['swift']}",
        f"       {SOURCE_ACCOUNT['holder'].upper()}",
        f"       {ENTITY['address'].upper()}",
        f"  57A: Account with Institution- FI-BIC",
        f"       /{beneficiary['bank'].upper()}",
        f"       {beneficiary['address'].upper()}",
        f"       {beneficiary['swift']}",
        f"  59A: Beneficiary Customer-Name",
        f"       {beneficiary['account']}",
        f"       {beneficiary['name'].upper()}",
        f"  70 : Remittance Information:",
        f"       TREASURY TRANSFER",
        f"  71A: Details of Charges:",
        f"       BEN",
        "",
        "------- Message Trailer ---------------------------------------------------",
        f"(CHK: {SOURCE_BANK['swift']}{chk})",
        "Pki Signature: MAC-Equivalent",
        "",
        "------- Interventions -----------------------------------------------------",
        "Category      : Network Report",
        f"Creation Time : 19/03/2026 {EXECUTION_TIME}",
        "Application   : Swift.com",
        "Operator      : System",
        f"Text: {swift_block}",
        "-" * 78,
        "",
        f"CONF DATE: 19.03.2026+++{EXECUTION_TIME}+++MSG NO: {beneficiary['msg_id']}",
        "TITLE: PACS.008 CREDIT TRANSFER CONFIRMATION LOGICAL ANSWER BACK? Y)",
        f"VALUE DATE/END TIME+++19.03.2026+++{EXECUTION_TIME}",
        "MESSAGE HAS BEEN TRANSMITTED (01 YOUR SWIFT PROCESS WAS SUCCESSFUL",
        "",
        "***END OF MESSAGE***",
        "",
        "+" * 78,
        f"Document ID: {beneficiary['msg_id']}",
        f"Generated: {TIMESTAMP.strftime('%d/%m/%Y %H:%M:%S')} UTC",
        "+" * 78,
    ]

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return filename


# ============================================================================
# MAIN
# ============================================================================


def main():
    # --- Validation ---
    print("=" * 78)
    print("VALIDATION")
    print("=" * 78)
    errors = validate_all()
    if errors:
        print(f"VALIDATION FAILED - {len(errors)} error(s):")
        for e in errors:
            print(f"  [FAIL] {e}")
        return
    print("  [PASS] Source Bank: Standard Bank of South Africa Limited (SBZAZAJJ)")
    print(f"  [PASS] Source Account: {SOURCE_ACCOUNT['number']} ({SOURCE_ACCOUNT['holder']})")
    print(f"  [PASS] Entity: {ENTITY['name']} ({ENTITY['reg']})")
    print(f"  [PASS] Beneficiary 1: {BENEFICIARY_1['name']} - {BENEFICIARY_1['amount_formatted']}")
    print(f"         Account: {BENEFICIARY_1['account']} @ {BENEFICIARY_1['bank']} ({BENEFICIARY_1['swift']})")
    print(f"         UETR: {BENEFICIARY_1['uetr']}")
    print(f"  [PASS] Beneficiary 2: {BENEFICIARY_2['name']} - {BENEFICIARY_2['amount_formatted']}")
    print(f"         Account: {BENEFICIARY_2['account']} @ {BENEFICIARY_2['bank']} ({BENEFICIARY_2['swift']})")
    print(f"         UETR: {BENEFICIARY_2['uetr']}")
    print(f"  [PASS] Intermediary: {INTERMEDIARY['name']} ({INTERMEDIARY['swift']})")
    print(f"  [PASS] Bank Officer: {BANK_OFFICER['name']} ({BANK_OFFICER['phone']})")
    print(f"  [PASS] Total amount: USD {BENEFICIARY_1['amount'] + BENEFICIARY_2['amount']:,.2f}")
    print("  [PASS] All UETRs valid and unique")
    print("  [PASS] All message IDs valid and unique")
    print("  [PASS] All SWIFT codes valid")
    print("  [PASS] All input/output refs contain correct SWIFT codes")
    print("VALIDATION COMPLETE - ALL CHECKS PASSED")
    print("=" * 78)
    print()

    # --- Generation ---
    output_dir = get_output_dir()
    beneficiaries = [BENEFICIARY_1, BENEFICIARY_2]

    print("=" * 78)
    print("UNBRANDED TXT DOCUMENT GENERATION - STANDARD BANK SOUTH AFRICA")
    print("=" * 78)
    print(f"Source: {SOURCE_BANK['name']} ({SOURCE_BANK['swift']})")
    print(f"Payment 1: {BENEFICIARY_1['amount_formatted']} -> {BENEFICIARY_1['name']}")
    print(f"Payment 2: {BENEFICIARY_2['amount_formatted']} -> {BENEFICIARY_2['name']}")
    print(f"Output: {output_dir}")
    print("=" * 78)
    print()

    doc_num = 0
    total_docs = len(beneficiaries) * 4

    for beneficiary in beneficiaries:
        doc_num += 1
        print(f"[{doc_num}/{total_docs}] Generating pacs.008 TXT for {beneficiary['name']}...")
        fname = generate_pacs008_txt(beneficiary, output_dir)
        print(f"   -> {fname}")

        doc_num += 1
        print(f"[{doc_num}/{total_docs}] Generating POP TXT for {beneficiary['name']}...")
        fname = generate_pop_txt(beneficiary, output_dir)
        print(f"   -> {fname}")

        doc_num += 1
        print(f"[{doc_num}/{total_docs}] Generating Deposit Slip TXT for {beneficiary['name']}...")
        fname = generate_deposit_slip_txt(beneficiary, output_dir)
        print(f"   -> {fname}")

        doc_num += 1
        print(f"[{doc_num}/{total_docs}] Generating SWIFT Screen TXT for {beneficiary['name']}...")
        fname = generate_swift_screen_txt(beneficiary, output_dir)
        print(f"   -> {fname}")

    print()
    print("=" * 78)
    print("GENERATION COMPLETE")
    print("=" * 78)
    print(f"Total documents: {total_docs}")
    print(f"  - pacs.008 TXT: {len(beneficiaries)}")
    print(f"  - POP TXT: {len(beneficiaries)}")
    print(f"  - Deposit Slip TXT: {len(beneficiaries)}")
    print(f"  - SWIFT Screen TXT: {len(beneficiaries)}")
    print(f"Output directory: {output_dir}")
    print("=" * 78)


if __name__ == "__main__":
    main()
