"""KoreNation payment settlement terminology - locked policy.

All KoreNet sovereign-stack payments are CASH settlements, fully compensated.
They must never be characterized as credit transfers, credit postings, or lending.
"""

from __future__ import annotations

from datetime import datetime, timezone

# Locked policy identifiers
SETTLEMENT_NATURE = "CASH"
COMPENSATION_STATUS = "FULLY COMPENSATED"
SETTLEMENT_MODE = "CASH - FULLY COMPENSATED"
DEFAULT_SETTLEMENT_TYPE = "T+0 CASH LOCAL BOOK TRANSFER - FULLY COMPENSATED"

POLICY_STATEMENT = (
    "KoreNation policy: all payments are cash settlements, fully compensated at source. "
    "No credit facility, unsecured credit transfer, or lending characterization applies."
)

# Party / account labels
BENEFICIARY_PARTY_LABEL = "BENEFICIARY (FULLY COMPENSATED)"
BENEFICIARY_ACCOUNT_LABEL = "Cash Account Posted"
BENEFICIARY_FUNDS_STATUS = "CASH POSTED - FULLY COMPENSATED - SPENDABLE"

# Document type labels (customer-facing; ISO refs retained where required)
MT103_DOCUMENT_TYPE = "MT103 - Single Customer Cash Transfer (Fully Compensated)"
MT103_ISO_REF = "ISO 15022 MT103 (cash settlement - fully compensated)"
PACS008_DOCUMENT_TYPE = "pacs.008 - FI to FI Cash Settlement (Fully Compensated)"
PACS008_ISO_ELEMENT = "FIToFICstmrCdtTrf"  # ISO schema element - not customer-facing label
PACS009_COV_DOCUMENT_TYPE = "pacs.009 COV - FI to FI Cash Cover (Fully Compensated)"
MT202_COV_DOCUMENT_TYPE = "MT202 COV - Cash Cover Settlement (Fully Compensated)"

MT910_TITLE = "MT910 Cash Settlement Confirmation"
MT910_SWIFT_HEADER = "SWIFT MT910 - CASH SETTLEMENT CONFIRMATION"
MT910_CONFIRMATION_LINE = "CASH SETTLEMENT CONFIRMED - FUNDS FULLY COMPENSATED AND AVAILABLE"

CASH_LEDGER_TITLE = "CASH SETTLEMENT LEDGER"
CASH_LEDGER_BENEFICIARY = "CASH SETTLEMENT LEDGER (Beneficiary)"
CASH_LEDGER_SENDER = "CASH DEBIT LEDGER (Sender - Funds Released)"
CASH_AMOUNT_LABEL = "Cash Settlement Amount"
BENEFICIARY_POSTING_EVENT = "Beneficiary Cash Posting"
CASH_POSTING_EVENT = "Cash Settlement Posting"

FUNDS_POSTED_PHRASE = "posted as cash to account {account} at {bank} - fully compensated"
FUNDS_AVAILABLE_PHRASE = "Cash funds are fully compensated and available for immediate use"
REMITTANCE_NOTIFICATION = "official notification of the cash settlement - fully compensated"
BANK_INSTRUCTION_POST = (
    "POST cash to account {account} ({name}) immediately if not already done - fully compensated"
)
STATEMENT_REFLECT = "Update the account statement to reflect the cash settlement with value date as shown"

# Charges and dates (locked for all payments)
CHARGES_CODE = "OUR"  # MT103 field 71A - sender pays all charges
CHARGES_BEARER = "SENDER"
CHARGES_DESCRIPTION = "Sender pays all transaction charges (MT103 F71A: OUR)"

# Forbidden terms in customer-facing KoreNation payment documents
FORBIDDEN_CUSTOMER_TERMS = (
    "single customer credit transfer",
    "customer credit transfer",
    "confirmation of credit",
    "account credited",
    "credit posting",
    "credit amount",
    "credit ledger",
    "funds credited",
    "credited to your account",
    "credited to account",
    "credit/debit:         crdt",
    "CRDT",
)


def funds_posted_sentence(account: str, bank: str) -> str:
    return FUNDS_POSTED_PHRASE.format(account=account, bank=bank)


def bank_post_instruction(account: str, name: str) -> str:
    return BANK_INSTRUCTION_POST.format(account=account, name=name)


def assert_no_credit_wording(text: str, *, context: str = "") -> None:
    """Raise ValueError if customer-facing text contains forbidden credit wording."""
    lower = text.lower()
    for term in FORBIDDEN_CUSTOMER_TERMS:
        if term in lower:
            raise ValueError(
                f"Payment settlement policy violation{' in ' + context if context else ''}: "
                f"forbidden term '{term}'"
            )


def today_value_date() -> str:
    """UTC value date for payment execution (YYYY-MM-DD)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def today_execution_datetime_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def payment_execution_dates(
    *,
    value_date: str | None = None,
    execution_date: str | None = None,
) -> dict[str, str]:
    """Resolve value and execution dates; default both to today (UTC)."""
    vd = (value_date or today_value_date())[:10]
    ed = (execution_date or vd)[:10]
    return {
        "valueDate": vd,
        "executionDate": ed,
        "executionDateTimeUtc": today_execution_datetime_utc(),
    }


def normalize_charges_code(value: str | None) -> str:
    """Only OUR (sender pays) is permitted for KoreNation sovereign payments."""
    if not value:
        return CHARGES_CODE
    upper = value.upper().strip()
    if upper in {"OUR", "SENDER", "SENDER_PAYS", "DEBT"}:
        return CHARGES_CODE
    return CHARGES_CODE


def policy_footer_lines() -> list[str]:
    dates = payment_execution_dates()
    return [
        f"Settlement Nature:      {SETTLEMENT_NATURE}",
        f"Compensation:         {COMPENSATION_STATUS}",
        f"Value Date:             {dates['valueDate']}",
        f"Execution Date:         {dates['executionDate']}",
        f"Charges (F71A):         {CHARGES_CODE} - {CHARGES_BEARER} pays",
        POLICY_STATEMENT,
    ]


SETTLEMENT_POLICY_VERSION = "1.0.0"


def settlement_policy_payload() -> dict[str, str]:
    """Machine-readable policy block attached to every payment document response."""
    return {
        "version": SETTLEMENT_POLICY_VERSION,
        "settlementNature": SETTLEMENT_NATURE,
        "compensationStatus": COMPENSATION_STATUS,
        "settlementMode": SETTLEMENT_MODE,
        "defaultSettlementType": DEFAULT_SETTLEMENT_TYPE,
        "chargesCode": CHARGES_CODE,
        "chargesBearer": CHARGES_BEARER,
        "chargesDescription": CHARGES_DESCRIPTION,
        "valueDate": today_value_date(),
        "executionDate": today_value_date(),
        "statement": POLICY_STATEMENT,
        "enforced": "true",
    }


def normalize_settlement_type(value: str | None) -> str:
    """Coerce any caller-supplied settlement type to cash / fully compensated."""
    if not value:
        return DEFAULT_SETTLEMENT_TYPE
    upper = value.upper()
    if "CREDIT" in upper and "FULLY COMPENSATED" not in upper:
        return DEFAULT_SETTLEMENT_TYPE
    if "CASH" in upper and "FULLY COMPENSATED" in upper:
        return value
    if "CASH" not in upper:
        return f"T+0 CASH {value} - FULLY COMPENSATED"
    if "FULLY COMPENSATED" not in upper:
        return f"{value} - FULLY COMPENSATED"
    return value


def normalize_payment_params(params: dict) -> dict:
    """Normalize inbound API/orchestrator parameters for all future payments."""
    out = dict(params)
    st_key = None
    for key in ("settlementType", "settlement_type"):
        if key in out:
            st_key = key
            break
    if st_key:
        out[st_key] = normalize_settlement_type(str(out[st_key]))
    else:
        out["settlementType"] = DEFAULT_SETTLEMENT_TYPE

    dates = payment_execution_dates(
        value_date=str(out.get("valueDate") or out.get("value_date") or "") or None,
        execution_date=str(out.get("executionDate") or out.get("execution_date") or "") or None,
    )
    out["valueDate"] = dates["valueDate"]
    out["executionDate"] = dates["executionDate"]
    out["executionDateTimeUtc"] = dates["executionDateTimeUtc"]

    charges_key = None
    for key in ("chargesCode", "charges_code", "chargeCode", "f71a"):
        if key in out:
            charges_key = key
            break
    if charges_key:
        out[charges_key] = normalize_charges_code(str(out[charges_key]))
    else:
        out["chargesCode"] = CHARGES_CODE

    out["_settlementPolicy"] = settlement_policy_payload()
    return out


def validate_customer_facing_text(text: str, *, context: str = "") -> None:
    """Fail closed if generated customer-facing text violates cash-only policy."""
    assert_no_credit_wording(text, context=context)


def validate_zip_text_documents(documents: dict[str, str], *, context: str = "") -> None:
    """Validate all TXT members of a payment ZIP before release."""
    for name, content in documents.items():
        if not name.lower().endswith(".txt"):
            continue
        validate_customer_facing_text(content, context=f"{context}:{name}")
