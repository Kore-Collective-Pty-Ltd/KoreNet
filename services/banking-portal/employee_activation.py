"""Pre-activation employee eligibility for KoreBank banking and wallet access.

Identity, employment, payroll enrolment, destination ownership, records and
provider onboarding are verified before banking and wallet features activate.
Evaluation is fail-closed: anything absent, malformed, failed or future-dated
leaves the employee unactivated.

Enforcement is deliberately opt-in via KOREBANK_REQUIRE_EMPLOYEE_ACTIVATION.
The authoritative eligibility source is not yet wired, and defaulting to enforce
would deny every employee the moment this shipped. When enforcement is enabled
and the source is unavailable, access is denied rather than assumed.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_ELIGIBILITY_CHECKS = (
    "identityVerification",
    "employmentRelationship",
    "payrollEnrollment",
    "destinationOwnership",
    "taxAndPayrollRecords",
    "providerOnboarding",
)

REQUIRED_RECEIPT_FIELDS = (
    "employeeIdentifier",
    "verificationSource",
    "approvedBy",
    "activationReceiptId",
)

# Money-bearing surfaces withheld until eligibility passes. Profile and support
# stay reachable so an unactivated employee can see status and get help.
ACTIVATION_GATED_MODULES = frozenset({"Accounts", "Payments", "Cards", "Payroll", "Vault"})

# Each module requires only the evidence its own function depends on. Demanding
# provider onboarding to read your own balance would withhold core banking for a
# capability that balance reads never use.
CORE_CHECKS = ("identityVerification", "employmentRelationship", "payrollEnrollment")
# A transfer's control is where the money goes, so destination ownership gates it.
# Tax and payroll records gate issued instruments and statements, not a review request.
TRANSFER_CHECKS = CORE_CHECKS + ("destinationOwnership",)
ISSUED_CHECKS = TRANSFER_CHECKS + ("taxAndPayrollRecords", "providerOnboarding")

MODULE_CHECKS = {
    "Accounts": CORE_CHECKS,
    "Vault": CORE_CHECKS,
    "Payroll": CORE_CHECKS,
    "Payments": TRANSFER_CHECKS,
    "Cards": ISSUED_CHECKS,
}


def checks_for_module(module: str | None) -> tuple[str, ...]:
    """Evidence a module needs. Unknown gated modules demand the full set."""
    if module in MODULE_CHECKS:
        return MODULE_CHECKS[module]
    return REQUIRED_ELIGIBILITY_CHECKS


def enforcement_enabled(environment: dict[str, str] | None = None) -> bool:
    env = environment if environment is not None else os.environ
    return env.get("KOREBANK_REQUIRE_EMPLOYEE_ACTIVATION", "").strip().lower() == "true"


def register_record(employee_email: str, environment: dict[str, str] | None = None) -> dict | None:
    """Read one employee's activation record from the operator-controlled register.

    The register is an operator-owned JSON file so an approved employee can be
    activated before a backend eligibility service exists. It is read-only to the
    service; an unreadable or malformed register yields no record, never a pass.
    """
    env = environment if environment is not None else os.environ
    location = env.get("KOREBANK_ACTIVATION_REGISTER", "").strip()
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


def evaluate_activation(
    record: object,
    *,
    employee_email: str,
    module: str | None = None,
) -> dict:
    """Decide whether this employee's banking access is activated.

    Without a module the full evidence set is required; with one, only the
    evidence that module depends on.
    """
    required = checks_for_module(module) if module is not None else REQUIRED_ELIGIBILITY_CHECKS
    blockers: list[str] = []
    if not isinstance(record, dict):
        return {
            "activated": False,
            "blockers": ["ELIGIBILITY_RECORD_UNAVAILABLE"],
            "checks": {name: "UNKNOWN" for name in REQUIRED_ELIGIBILITY_CHECKS},
            "requiredChecks": list(required),
            "koreId": None,
            "module": module,
            "gatedModules": sorted(ACTIVATION_GATED_MODULES),
        }

    subject = record.get("employeeEmail")
    expected = (employee_email or "").strip().lower()
    if not expected or not isinstance(subject, str) or subject.strip().lower() != expected:
        blockers.append("ELIGIBILITY_RECORD_IDENTITY_MISMATCH")

    raw_checks = record.get("checks")
    checks = raw_checks if isinstance(raw_checks, dict) else {}
    resolved = {
        name: checks.get(name) if isinstance(checks.get(name), str) else "UNKNOWN"
        for name in REQUIRED_ELIGIBILITY_CHECKS
    }
    blockers.extend(
        f"ELIGIBILITY_CHECK_NOT_PASSED:{name}"
        for name in sorted(required)
        if resolved.get(name) != "PASS"
    )

    for field in REQUIRED_RECEIPT_FIELDS:
        value = record.get(field)
        if not isinstance(value, str) or not value.strip():
            blockers.append(f"ACTIVATION_RECEIPT_INCOMPLETE:{field}")
    if not _verified_timestamp(record.get("verifiedAtUtc")):
        blockers.append("ACTIVATION_RECEIPT_INCOMPLETE:verifiedAtUtc")
    if record.get("status") != "ACTIVATED":
        blockers.append("ACTIVATION_STATUS_NOT_ACTIVATED")

    kore_id = record.get("koreId")
    if not isinstance(kore_id, str) or not kore_id.strip():
        blockers.append("ACTIVATION_RECEIPT_INCOMPLETE:koreId")
        kore_id = None

    return {
        "activated": not blockers,
        "blockers": sorted(set(blockers)),
        "checks": resolved,
        "requiredChecks": list(required),
        "koreId": kore_id,
        "module": module,
        "gatedModules": sorted(ACTIVATION_GATED_MODULES),
    }


def module_requires_activation(module: str | None) -> bool:
    return module in ACTIVATION_GATED_MODULES


def activation_posture(environment: dict[str, str] | None = None) -> dict:
    env = environment if environment is not None else os.environ
    return {
        "identityProvider": "Kore ID",
        "enforcementEnabled": enforcement_enabled(env),
        "requiredChecks": list(REQUIRED_ELIGIBILITY_CHECKS),
        "gatedModules": sorted(ACTIVATION_GATED_MODULES),
        "eligibilitySourceStatus": (
            "OPERATOR_REGISTER" if env.get("KOREBANK_ACTIVATION_REGISTER", "").strip()
            else "BACKEND" if env.get("KOREBANK_ACTIVATION_PATH", "").strip()
            else "NOT_WIRED"
        ),
        "activationRule": (
            "Activate banking and wallet features only after every mandatory "
            "eligibility check passes and an activation receipt is recorded."
        ),
    }
