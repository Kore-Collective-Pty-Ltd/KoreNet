"""Pre-spend KYC gate for KoreBank employee online banking.

Handoff KOREBANK-EMPLOYEE-ONLINE-BANKING-20260919-001 (schema v1.2.0) requires a
fail-closed gate before any spending or outward movement of funds. The platform
minimum is one approved government-issued identity document and a verified home
or primary residential address. Licensed institutions, issuers, processors and
rail providers may require more; the minimum is a floor, never a ceiling, and
additional required checks block spending until they pass.

Evaluation is fail-closed: an absent, malformed, undecided, expired or
unverifiable record leaves spending blocked, and every denial carries the
structured reason code and correlation ID the handoff specifies. The portal
never stores identity documents — the record carries provider verification
results and receipt references only.

Enforcement is opt-in via KOREBANK_REQUIRE_PRESPEND_KYC for the same reason as
employee activation: the authoritative decision source is not yet wired, and
defaulting to enforce would deny every spending function to every employee the
moment this shipped. When enforcement is enabled and no decision source is
reachable, spending is denied rather than assumed.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

KYC_STATES = frozenset({
    "PENDING", "APPROVED", "REJECTED", "EXPIRED", "REVIEW_REQUIRED",
})

# Denial reason codes defined by the handoff, surfaced to callers unchanged.
STATE_REASON_CODES = {
    "PENDING": "KYC_PENDING",
    "REJECTED": "KYC_REJECTED",
    "EXPIRED": "KYC_EXPIRED",
    "REVIEW_REQUIRED": "KYC_REVIEW_REQUIRED",
}
EVIDENCE_REASON_CODES = (
    "IDENTITY_DOCUMENT_MISSING",
    "IDENTITY_DOCUMENT_VERIFICATION_FAILED",
    "RESIDENTIAL_ADDRESS_MISSING",
    "RESIDENTIAL_ADDRESS_VERIFICATION_FAILED",
)
REASON_CODES = frozenset({*STATE_REASON_CODES.values(), *EVIDENCE_REASON_CODES})

ACCEPTED_IDENTITY_DOCUMENTS = frozenset({
    "passport",
    "drivers_license",
    "provincial_or_state_identity_card",
    "national_identity_card",
    "other_provider_approved_government_identification",
})

RESIDENTIAL_ADDRESS_TYPES = frozenset({
    "home",
    "primary",
    "residential",
    "home_or_primary_residential_address",
})

# Spending and outward-movement functions blocked until APPROVED (handoff list,
# verbatim). Reads, status views and support surfaces are never on this list.
SPENDING_FUNCTIONS = (
    "card_usage",
    "merchant_payment",
    "cash_withdrawal",
    "wallet_funding",
    "wallet_transfer",
    "bank_transfer",
    "wire_transfer",
    "SWIFT",
    "Interac_e_Transfer",
    "Wise",
    "foreign_exchange",
    "beneficiary_payment",
    "scheduled_payment",
    "recurring_payment",
    "external_payment_rail_access",
)

NON_SPENDING_FUNCTIONS = (
    "secure_sign_in",
    "profile_completion",
    "KYC_document_submission",
    "KYC_status_view",
    "support_contact",
    "mandatory_disclosure_view",
)

# Portal endpoints that move money or arm a spending instrument, mapped to the
# handoff spending function they perform. Endpoints not listed here are never
# KYC-gated.
GATED_ENDPOINT_FUNCTIONS = {
    "transfer_submit": "bank_transfer",
    "api_fx_convert": "foreign_exchange",
    "api_cards_wallet_provision": "card_usage",
}

# Receipt fields a decision must carry before APPROVED is honoured (handoff
# requiredEvidence). Document and address results are evaluated separately so
# they can carry their own reason codes.
REQUIRED_EVIDENCE_FIELDS = (
    "kycVerificationId",
    "employeeIdentifier",
    "verificationProvider",
    "verificationReceipt",
    "correlationId",
)


def spending_function_for(endpoint: str | None) -> str | None:
    """The handoff spending function an endpoint performs, if it is gated."""
    return GATED_ENDPOINT_FUNCTIONS.get(endpoint or "")


def enforcement_enabled(environment: dict[str, str] | None = None) -> bool:
    env = environment if environment is not None else os.environ
    return env.get("KOREBANK_REQUIRE_PRESPEND_KYC", "").strip().lower() == "true"


def kyc_register_record(employee_email: str, environment: dict[str, str] | None = None) -> dict | None:
    """Read one employee's KYC decision record from the operator-controlled register.

    The register is an operator-owned JSON file so a decided KYC result can be
    honoured before a backend decision service exists. It is read-only to the
    service; an unreadable or malformed register yields no record, never a pass.
    The register holds verification outcomes and references — never identity
    document images.
    """
    env = environment if environment is not None else os.environ
    location = env.get("KOREBANK_KYC_REGISTER", "").strip()
    subject = (employee_email or "").strip().lower()
    if not location or not subject:
        return None
    try:
        document = json.loads(Path(location).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    entries = document.get("employees") if isinstance(document, dict) else None
    if not isinstance(entries, dict):
        return None
    for key, value in entries.items():
        if isinstance(key, str) and key.strip().lower() == subject:
            return value if isinstance(value, dict) else None
    return None


def _verified_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not value.endswith("Z"):
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed <= datetime.now(timezone.utc)


def _identity_documents(record: dict) -> list[dict]:
    documents = record.get("identityDocuments")
    if isinstance(documents, list):
        return [item for item in documents if isinstance(item, dict)]
    single = record.get("identityDocument")
    return [single] if isinstance(single, dict) else []


def _residential_addresses(record: dict) -> list[dict]:
    addresses = record.get("residentialAddresses")
    if isinstance(addresses, list):
        # A list entry must declare a home or primary residential type.
        return [
            item for item in addresses
            if isinstance(item, dict)
            and isinstance(item.get("type"), str)
            and item["type"].strip().lower() in RESIDENTIAL_ADDRESS_TYPES
        ]
    # A dedicated residentialAddress field is residential by definition.
    single = record.get("residentialAddress")
    return [single] if isinstance(single, dict) else []


def _required_additional_checks(record: dict) -> list[str]:
    """Names of required provider/legal checks that did not pass."""
    checks = record.get("additionalChecks")
    failed: list[str] = []
    if isinstance(checks, dict):
        items = [
            (name, True, result)
            for name, result in checks.items()
            if isinstance(name, str)
        ]
    elif isinstance(checks, list):
        items = [
            (item.get("name"), item.get("required", True), item.get("result"))
            for item in checks
            if isinstance(item, dict)
        ]
    else:
        return failed
    for name, required, result in items:
        if required and isinstance(name, str) and name.strip() and result != "PASS":
            failed.append(name.strip())
    return failed


def evaluate_kyc(record: object, *, employee_email: str) -> dict:
    """Decide whether this employee may spend or move funds outward.

    APPROVED is honoured only when the record binds to the signed-in employee,
    carries the minimum evidence (one accepted government-issued identity
    document verified PASS, one verified home or primary residential address),
    every required provider/legal check passed, and the decision receipt is
    complete. Anything else is denied with the handoff's structured reason code.
    """
    minimum = {
        "governmentIssuedIdentification": {
            "required": True,
            "minimumDocuments": 1,
            "acceptedDocumentTypes": sorted(ACCEPTED_IDENTITY_DOCUMENTS),
            "satisfied": False,
        },
        "residentialAddress": {
            "required": True,
            "verificationRequired": True,
            "satisfied": False,
        },
    }
    decision = {
        "state": "UNKNOWN",
        "spendingAllowed": False,
        "reasonCode": "KYC_REVIEW_REQUIRED",
        "blockers": ["KYC_RECORD_UNAVAILABLE"],
        "minimumRequirement": minimum,
        "evidence": {},
        "spendingFunctions": list(SPENDING_FUNCTIONS),
    }
    if not isinstance(record, dict):
        return decision

    blockers: list[str] = []
    subject = record.get("employeeEmail")
    expected = (employee_email or "").strip().lower()
    if not expected or not isinstance(subject, str) or subject.strip().lower() != expected:
        blockers.append("KYC_RECORD_IDENTITY_MISMATCH")

    raw_state = record.get("state")
    state = raw_state if isinstance(raw_state, str) and raw_state in KYC_STATES else "UNKNOWN"
    if state == "UNKNOWN":
        blockers.append("KYC_STATE_INVALID")
    elif state != "APPROVED":
        blockers.append(f"KYC_STATE_{state}")

    documents = [
        item for item in _identity_documents(record)
        if item.get("type") in ACCEPTED_IDENTITY_DOCUMENTS
    ]
    if not documents:
        blockers.append("IDENTITY_DOCUMENT_MISSING")
    elif not any(item.get("verificationResult") == "PASS" for item in documents):
        blockers.append("IDENTITY_DOCUMENT_VERIFICATION_FAILED")
    else:
        minimum["governmentIssuedIdentification"]["satisfied"] = True

    addresses = _residential_addresses(record)
    if not addresses:
        blockers.append("RESIDENTIAL_ADDRESS_MISSING")
    elif not any(item.get("verificationResult") == "PASS" for item in addresses):
        blockers.append("RESIDENTIAL_ADDRESS_VERIFICATION_FAILED")
    else:
        minimum["residentialAddress"]["satisfied"] = True

    blockers.extend(
        f"ADDITIONAL_CHECK_NOT_PASSED:{name}"
        for name in sorted(_required_additional_checks(record))
    )

    for field in REQUIRED_EVIDENCE_FIELDS:
        value = record.get(field)
        if not isinstance(value, str) or not value.strip():
            blockers.append(f"KYC_EVIDENCE_INCOMPLETE:{field}")
    if not _verified_timestamp(record.get("verifiedAtUtc")):
        blockers.append("KYC_EVIDENCE_INCOMPLETE:verifiedAtUtc")

    # Identity and state integrity outrank evidence detail: a pending or
    # mismatched record is never answered with a document-level reason.
    if "KYC_RECORD_IDENTITY_MISMATCH" in blockers or "KYC_STATE_INVALID" in blockers:
        reason_code = "KYC_REVIEW_REQUIRED"
    elif state != "APPROVED":
        reason_code = STATE_REASON_CODES[state]
    else:
        reason_code = next(
            (code for code in EVIDENCE_REASON_CODES if code in blockers),
            "KYC_REVIEW_REQUIRED" if blockers else None,
        )

    decision.update({
        "state": state,
        "spendingAllowed": state == "APPROVED" and not blockers,
        "reasonCode": reason_code,
        "blockers": sorted(set(blockers)),
        "evidence": {
            key: record.get(key)
            for key in (
                "kycVerificationId", "verificationProvider",
                "verificationReceipt", "verifiedAtUtc", "correlationId",
            )
            if isinstance(record.get(key), str) and record[key].strip()
        },
    })
    return decision


def kyc_posture(environment: dict[str, str] | None = None) -> dict:
    """Declared gate posture. Provider certification is a separate control."""
    env = environment if environment is not None else os.environ
    return {
        "requiredBeforeSpending": True,
        "enforcementEnabled": enforcement_enabled(env),
        "states": sorted(KYC_STATES),
        "minimumRequirement": {
            "governmentIssuedIdentification": {
                "required": True,
                "minimumDocuments": 1,
                "acceptedDocumentTypes": sorted(ACCEPTED_IDENTITY_DOCUMENTS),
            },
            "residentialAddress": {
                "required": True,
                "addressType": "home_or_primary_residential_address",
                "verificationRequired": True,
            },
        },
        "spendingFunctionsBlockedUntilApproved": list(SPENDING_FUNCTIONS),
        "nonSpendingFunctionsPermitted": list(NON_SPENDING_FUNCTIONS),
        "decisionSourceStatus": (
            "OPERATOR_REGISTER" if env.get("KOREBANK_KYC_REGISTER", "").strip()
            else "BACKEND" if env.get("KOREBANK_KYC_PATH", "").strip()
            else "NOT_WIRED"
        ),
        "providerCertification": "UNKNOWN",
        "privacyControls": [
            "identity documents are never stored by this portal",
            "decision records carry verification results and receipt references only",
            "privileged access to KYC records is logged",
        ],
    }
