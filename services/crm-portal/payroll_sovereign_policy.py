"""
Locked sovereign salary payroll policy for KoreNet CRM Portal.

Enforced on every payroll run, payment record, and payslip generation.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

# Immutable locked policy (env may only tighten, not override locks)

SOVEREIGN_SALARY_PURPOSE_CODE = os.environ.get(
    "KORENET_SOVEREIGN_SALARY_PURPOSE_CODE", "SOV-SALARY"
).strip().upper()

PAYSLIP_TEMPLATE_FILENAME = "Kore_Collective_Template.docx"
PAYSLIP_TEMPLATE_LOCKED = True
SOVEREIGN_SALARY_PURPOSE_CODE_LOCKED = True
PAYROLL_CONFIG_LOCKED = True

KORE_SOVEREIGN_REGISTRATION_NUMBER = os.environ.get(
    "KORE_SOVEREIGN_REGISTRATION_NUMBER",
    "SOV-REG-KC-2020/118214/07",
).strip()

KORE_COLLECTIVE_COMPANY_REG = os.environ.get(
    "KORE_COLLECTIVE_COMPANY_REG", "2020/118214/07"
).strip()

_TEMPLATE_DIR = Path(__file__).resolve().parent / "assets" / "templates"
PAYSLIP_TEMPLATE_PATH = _TEMPLATE_DIR / PAYSLIP_TEMPLATE_FILENAME

_SSI_REF_PREFIXES = ("KORE-", "SSI-", "NOSTRO-", "VAULT-")


def payroll_policy_snapshot() -> dict[str, Any]:
    """Read-only policy block for API/UI."""
    return {
        "payroll_config_locked": PAYROLL_CONFIG_LOCKED,
        "payroll_template_locked": PAYSLIP_TEMPLATE_LOCKED,
        "sovereign_salary_purpose_code_locked": SOVEREIGN_SALARY_PURPOSE_CODE_LOCKED,
        "sovereign_salary_purpose_code": SOVEREIGN_SALARY_PURPOSE_CODE,
        "payslip_template": PAYSLIP_TEMPLATE_FILENAME,
        "payslip_template_path": str(PAYSLIP_TEMPLATE_PATH),
        "payslip_template_exists": PAYSLIP_TEMPLATE_PATH.is_file(),
        "kore_sovereign_registration_number": KORE_SOVEREIGN_REGISTRATION_NUMBER,
        "kore_collective_company_registration": KORE_COLLECTIVE_COMPANY_REG,
        "currency_routing_policy": (
            "Route to employee payroll currency account; never default UGX when currency is USD"
        ),
    }


def _looks_like_ssi_ref(value: str) -> bool:
    raw = (value or "").strip().upper()
    return any(raw.startswith(p) for p in _SSI_REF_PREFIXES)


def select_payroll_currency_account(
    emp: dict[str, Any],
    linked_accounts: list[dict[str, Any]] | None = None,
) -> str:
    """
    Pick the employee payroll-currency account from linked beneficiary rows.

    Prefers is_primary in matching currency; never returns SSI/vault refs.
    """
    ccy = str(emp.get("currency") or "USD").strip().upper()
    candidates: list[tuple[bool, str]] = []

    for row in linked_accounts or []:
        if str(row.get("status") or "ACTIVE").upper() != "ACTIVE":
            continue
        row_ccy = str(row.get("currency") or "").strip().upper()
        if row_ccy and row_ccy != ccy:
            continue
        acct = str(row.get("account_number") or "").replace(" ", "").strip()
        if not acct or _looks_like_ssi_ref(acct):
            continue
        candidates.append((bool(row.get("is_primary")), acct))

    if candidates:
        candidates.sort(key=lambda item: (not item[0], item[1]))
        chosen = candidates[0][1]
        return chosen.upper() if ccy != "ZAR" else chosen

    return resolve_payroll_destination_account(emp)


def resolve_payroll_destination_account(emp: dict[str, Any]) -> str:
    """
    Resolve beneficiary account for payroll disbursement in employee payroll currency.

    Mirrors emergency_payroll_rails logic so USD employees (e.g. EMP-494692) use
    account_number 9030028229428, not a UGX nostro/SSI ref.
    """
    ccy = str(emp.get("currency") or "USD").strip().upper()
    for key in ("iban", "destinationIban", "beneficiaryIban"):
        raw = str(emp.get(key, "") or "").replace(" ", "").upper()
        if len(raw) >= 15 and raw[:2].isalpha() and raw[2:4].isdigit():
            if ccy not in ("ZAR", "UGX"):
                return raw

    for key in (
        "localAccountNumber",
        "local_account_number",
        "destinationAccountNumber",
        "account_number",
    ):
        raw = str(emp.get(key, "") or "").replace(" ", "").strip()
        if raw and not _looks_like_ssi_ref(raw):
            return raw.upper() if ccy != "ZAR" else raw
    return ""


def resolve_payroll_from_account(
    funding: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """Return (from_account, from_account_label) for payslips and payment rows."""
    if not funding:
        return (
            os.environ.get("KORENET_PAYROLL_SOURCE_ACCOUNT", "").strip(),
            "KoreNet Sovereign Payroll Treasury",
        )
    acct = str(
        funding.get("account_number")
        or funding.get("vault_id")
        or funding.get("name")
        or ""
    ).strip()
    label = str(funding.get("name") or "Payroll Funding Vault").strip()
    return acct, label


def build_payroll_payment_context(
    emp: dict[str, Any],
    *,
    funding: dict[str, Any] | None = None,
    amount: float | None = None,
    period_label: str | None = None,
) -> dict[str, Any]:
    """Canonical per-payment context for DB rows, SWIFT narrative, and payslips."""
    ccy = str(emp.get("currency") or "USD").strip().upper()
    to_account = select_payroll_currency_account(emp, emp.get("linked_accounts"))
    if not to_account:
        to_account = resolve_payroll_destination_account(emp)
    from_account, from_label = resolve_payroll_from_account(funding)
    salary = float(amount if amount is not None else emp.get("salary_usd") or 0)
    return {
        "purpose_code": SOVEREIGN_SALARY_PURPOSE_CODE,
        "payslip_template": PAYSLIP_TEMPLATE_FILENAME,
        "sovereign_registration_number": KORE_SOVEREIGN_REGISTRATION_NUMBER,
        "from_account": from_account,
        "from_account_label": from_label,
        "to_account": to_account,
        "currency": ccy,
        "amount": salary,
        "period_label": period_label or "",
        "employee_id": emp.get("employee_id", ""),
        "full_name": emp.get("full_name", ""),
        "bank_name": emp.get("bank_name", ""),
        "swift_bic": emp.get("swift_bic", ""),
    }


def validate_purpose_code(purpose_code: str | None) -> str:
    """Reject missing or non-sovereign purpose codes when policy is locked."""
    code = (purpose_code or "").strip().upper()
    if not code:
        if SOVEREIGN_SALARY_PURPOSE_CODE_LOCKED:
            return SOVEREIGN_SALARY_PURPOSE_CODE
        raise ValueError("purpose_code is required for sovereign salary payroll")
    if SOVEREIGN_SALARY_PURPOSE_CODE_LOCKED and code != SOVEREIGN_SALARY_PURPOSE_CODE:
        raise ValueError(
            f"purpose_code must be {SOVEREIGN_SALARY_PURPOSE_CODE} "
            f"(payroll policy locked; got {code})"
        )
    return code


def validate_payslip_template(template: str | None) -> str:
    """Reject template override when payslip template is locked."""
    name = (template or "").strip() or PAYSLIP_TEMPLATE_FILENAME
    if PAYSLIP_TEMPLATE_LOCKED:
        allowed = {PAYSLIP_TEMPLATE_FILENAME, PAYSLIP_TEMPLATE_FILENAME.lower()}
        if name not in allowed and not name.endswith(PAYSLIP_TEMPLATE_FILENAME):
            raise ValueError(
                f"payslip_template is locked to {PAYSLIP_TEMPLATE_FILENAME} (got {name})"
            )
        return PAYSLIP_TEMPLATE_FILENAME
    return name


def assert_payroll_config_locked(body: dict[str, Any]) -> None:
    """Reject API attempts to unlock or change locked payroll settings."""
    if not PAYROLL_CONFIG_LOCKED:
        return
    forbidden = (
        "payroll_config_locked",
        "payroll_template_locked",
        "sovereign_salary_purpose_code_locked",
        "sovereign_salary_purpose_code",
        "payslip_template",
        "kore_sovereign_registration_number",
    )
    for key in forbidden:
        if key in body and body[key] not in (
            None,
            "",
            True,
            SOVEREIGN_SALARY_PURPOSE_CODE,
            PAYSLIP_TEMPLATE_FILENAME,
            KORE_SOVEREIGN_REGISTRATION_NUMBER,
        ):
            raise ValueError(
                f"Payroll policy is locked; cannot change {key} via API"
            )


def enforce_payroll_currency_account(emp: dict[str, Any]) -> None:
    """Fail fast when payroll currency account cannot be resolved."""
    ccy = str(emp.get("currency") or "USD").strip().upper()
    acct = resolve_payroll_destination_account(emp)
    if not acct:
        raise ValueError(
            f"No {ccy} payroll destination account for {emp.get('employee_id')} "
            f"({emp.get('full_name')}) - set account_number/IBAN for payroll currency"
        )
