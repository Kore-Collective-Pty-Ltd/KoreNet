"""Validate a shadow-only proving-transaction proposal without submitting it."""

from __future__ import annotations

import argparse
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


MAX_PROVING_AMOUNT = Decimal("1.00")
REQUIRED_EVENT_FIELDS = {"correlationId", "causationId", "timestampUtc", "eventType"}
FORBIDDEN_KEYS = {
    "accountNumber",
    "sourceAccountNumber",
    "executionIntentObject",
    "paymentInstruction",
    "bankSubmission",
}
REQUIRED_CONTROLS = {
    "beneficiaryAccountVerificationRequired",
    "sourceAccountAuthorizationRequired",
    "kycAndSanctionsReviewRequired",
    "dualApprovalRequired",
    "rs256ApprovalEnvelopeRequired",
    "pnrArmedRequired",
    "killSwitchClearRequired",
    "registeredRunbookRequired",
    "humanBankSubmissionRequired",
}
ALLOWED_SOURCES = {
    "Standard Bank": "STD-TREASURY-ZAR",
    "Rand Merchant Bank": "RMB_ZAR_CORRIDOR",
}


def _keys(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {key for child in value.values() for key in _keys(child)}
    if isinstance(value, list):
        return {key for child in value for key in _keys(child)}
    return set()


def validate_proposal(proposal: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if proposal.get("proposalType") != "SHADOW_PROVING_TRANSACTION":
        errors.append("proposalType must be SHADOW_PROVING_TRANSACTION")
    if proposal.get("executable") is not False:
        errors.append("executable must be false")
    if proposal.get("currency") != "ZAR":
        errors.append("currency must be ZAR")

    try:
        amount = Decimal(str(proposal.get("amount")))
        if amount <= 0 or amount > MAX_PROVING_AMOUNT:
            errors.append("amount must be greater than 0 and no more than ZAR 1.00")
    except (InvalidOperation, TypeError):
        errors.append("amount must be an exact decimal string")

    source = proposal.get("source")
    if source is not None:
        if not isinstance(source, dict):
            errors.append("source must be an object")
        else:
            bank = source.get("bank")
            expected_reference = ALLOWED_SOURCES.get(bank)
            if expected_reference is None:
                errors.append("source bank is not approved for this proving plan")
            elif source.get("controlledReference") != expected_reference:
                errors.append("source controlledReference does not match the approved bank reference")
            if source.get("verificationStatus") != "REQUIRES_CURRENT_BANK_EVIDENCE":
                errors.append("source verificationStatus must require current bank evidence")

    beneficiary = proposal.get("beneficiary")
    if not isinstance(beneficiary, dict):
        errors.append("beneficiary must be an object")
    else:
        if beneficiary.get("displayName") != "BW Maiden":
            errors.append("beneficiary displayName must be BW Maiden")
        if beneficiary.get("bank") != "FNB":
            errors.append("beneficiary bank must be FNB")
        if beneficiary.get("accountSuffix") != "6273":
            errors.append("beneficiary accountSuffix must be 6273")

    present_forbidden = FORBIDDEN_KEYS & _keys(proposal)
    if present_forbidden:
        errors.append(f"forbidden payment fields present: {', '.join(sorted(present_forbidden))}")

    controls = proposal.get("controls")
    if not isinstance(controls, dict):
        errors.append("controls must be an object")
    else:
        missing_controls = sorted(key for key in REQUIRED_CONTROLS if controls.get(key) is not True)
        if missing_controls:
            errors.append(f"required controls not asserted: {', '.join(missing_controls)}")

    if proposal.get("status") != "BLOCKED_PENDING_HUMAN_VERIFICATION":
        errors.append("status must remain BLOCKED_PENDING_HUMAN_VERIFICATION")

    event = proposal.get("event")
    if not isinstance(event, dict):
        errors.append("event must be an object")
    else:
        missing_event_fields = sorted(REQUIRED_EVENT_FIELDS - set(event))
        if missing_event_fields:
            errors.append(f"event fields missing: {', '.join(missing_event_fields)}")
        if event.get("eventType") != "payment.proving.proposal.blocked":
            errors.append("eventType must be payment.proving.proposal.blocked")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("proposal", type=Path)
    args = parser.parse_args()
    proposal = json.loads(args.proposal.read_text(encoding="utf-8"))
    errors = validate_proposal(proposal)
    result = {
        "status": "PASS_BLOCKED" if not errors else "FAIL_CLOSED",
        "proposalId": proposal.get("proposalId"),
        "executable": False,
        "errors": errors,
    }
    print(json.dumps(result, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())