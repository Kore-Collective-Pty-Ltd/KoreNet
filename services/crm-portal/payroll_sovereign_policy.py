"""
Locked sovereign salary payroll policy for KoreNet CRM Portal.

Enforced on every payroll run, payment record, and payslip generation.

CRM ``crm_payroll_employees.salary_usd`` stores **net pay** (the amount
disbursed via emergency payroll / roster ``amount``), not taxable gross.
Benefits are informational on payslips unless withhold-at-source mode is on.
"""

from __future__ import annotations

import json
import os
from decimal import ROUND_HALF_EVEN, Decimal, Inexact, InvalidOperation, localcontext
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Exact-decimal money (KoreNet doctrine: never IEEE float for money; never
# silently round). Money values are parsed exactly and kept as Decimal.
# Scalar money results are Decimal; summary/meta dicts carry exact decimal
# strings so they stay JSON-serialisable for evidence/index writers.
# ---------------------------------------------------------------------------
_CENT = Decimal("0.01")


def payroll_money(value: Any) -> Decimal:
    """Exact Decimal for a CRM / roster / payment-record money value.

    Decimal inputs are used as-is; int/str convert exactly; a float converts via
    its shortest round-trip repr (no binary arithmetic). Booleans, non-numeric
    and non-finite values raise ValueError (fail closed - ``float()`` used to
    accept ``nan``/``inf``)."""
    if isinstance(value, bool):
        raise ValueError(f"money value {value!r} is a boolean")
    if isinstance(value, Decimal):
        d = value
    else:
        try:
            d = Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"money value {value!r} is not a decimal number") from exc
    if not d.is_finite():
        raise ValueError(f"money value {value!r} is not finite")
    return d


def money_str(value: Any) -> str:
    """Exact fixed-point string (no exponent, no rounding) for summary dicts."""
    return format(payroll_money(value), "f")


def pct_salary_benefit_amount(salary: Any, pct_salary: Any) -> Decimal:
    """PCT_SALARY benefit value: ``salary * pct / 100`` rounded to cents.

    Same rule as the legacy ``round(salary * pct / 100, 2)`` (owner decision -
    behaviour unchanged): percentage of the CRM ``salary_usd`` figure, rounded
    per benefit to 0.01 with Python's round-half-even. The product is computed
    exactly; only the explicit cent quantize rounds (the legacy binary-float
    form mis-rounded exact half-cent ties such as 2.675 -> 2.67)."""
    with localcontext() as ctx:
        ctx.prec = 60
        ctx.traps[Inexact] = True
        exact = payroll_money(salary) * payroll_money(pct_salary) / Decimal(100)
    return exact.quantize(_CENT, rounding=ROUND_HALF_EVEN)


def to_payroll_currency(fx: Any, amount: Decimal, ccy: str) -> Decimal:
    """Run the display FX normaliser without letting its float round-trip alter money.

    ``amount_to_payroll_currency`` returns ``(amount, None)`` when no conversion
    applies (amounts already in payroll currency); the exact Decimal is kept
    then. When a quote is returned the converted value is display-only FX
    output and is parsed exactly from the helper's result."""
    local, quote = fx(amount, ccy)
    if quote is None:
        return amount
    return payroll_money(local)


# Immutable locked policy (env may only tighten, not override locks)

CRM_PAYROLL_EMPLOYEE_HARD_CAP = 500


def _kore_repo_root() -> Path:
    """Return a directory from which ``korenet_infrastructure`` is importable.

    The source tree nests this module 3 levels below the repo root, but the
    container image flattens it to /app, so a fixed ``parents[2]`` index raises
    IndexError. Walk the ancestry instead and fall back safely.
    """
    here = Path(__file__).resolve()
    for base in here.parents:
        if (base / "korenet_infrastructure").is_dir():
            return base
    parents = here.parents
    return parents[2] if len(parents) > 2 else parents[-1]


def payroll_employee_cap() -> int:
    """Hard cap at 500 employees; env may only lower the limit."""
    requested = int(
        os.environ.get("PAYROLL_MAX_EMPLOYEES", str(CRM_PAYROLL_EMPLOYEE_HARD_CAP))
    )
    return min(CRM_PAYROLL_EMPLOYEE_HARD_CAP, max(1, requested))


SOVEREIGN_SALARY_PURPOSE_CODE = (
    os.environ.get("KORENET_SOVEREIGN_SALARY_PURPOSE_CODE", "SOV-SALARY")
    .strip()
    .upper()
)

PAYSLIP_TEMPLATE_FILENAME = "Payslip_Template.docx"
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
    max_employees = payroll_employee_cap()
    return {
        "payroll_config_locked": PAYROLL_CONFIG_LOCKED,
        "payroll_max_employees": max_employees,
        "payroll_max_page_size": max_employees,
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
    amount: Decimal | float | str | None = None,
    period_label: str | None = None,
) -> dict[str, Any]:
    """Canonical per-payment context for DB rows, SWIFT narrative, and payslips."""
    ccy = str(emp.get("currency") or "USD").strip().upper()
    to_account = select_payroll_currency_account(emp, emp.get("linked_accounts"))
    if not to_account:
        to_account = resolve_payroll_destination_account(emp)
    from_account, from_label = resolve_payroll_from_account(funding)
    # salary_usd is net pay (disbursement amount), not pre-tax gross.
    salary = payroll_money(amount if amount is not None else emp.get("salary_usd") or 0)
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
        legacy = "Kore_Collective_Template.docx"
        allowed = {
            PAYSLIP_TEMPLATE_FILENAME,
            PAYSLIP_TEMPLATE_FILENAME.lower(),
            legacy,
            legacy.lower(),
        }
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
            raise ValueError(f"Payroll policy is locked; cannot change {key} via API")


def _parse_employee_tax_overrides(emp: dict[str, Any]) -> dict[str, Decimal]:
    """Per-employee statutory overrides from tax_overrides field or JSON in notes."""
    raw = emp.get("tax_overrides") or emp.get("statutory_overrides")
    if isinstance(raw, dict):
        return {str(k).upper(): payroll_money(v) for k, v in raw.items()}
    notes = str(emp.get("notes") or "").strip()
    if notes.startswith("{"):
        try:
            import json

            parsed = json.loads(notes)
            if isinstance(parsed, dict):
                nested = parsed.get("tax_overrides") or parsed.get(
                    "statutory_overrides"
                )
                if isinstance(nested, dict):
                    return {str(k).upper(): payroll_money(v) for k, v in nested.items()}
        except (json.JSONDecodeError, TypeError, ValueError):
            pass
    return {}


def payslip_withhold_at_source() -> bool:
    """
    When false (default), payslip net pay matches emergency payroll disbursement
    (CRM salary in payroll currency). Statutory lines are not deducted on the slip
    because execution pays that amount without at-source withholding.
    """
    return os.environ.get(
        "KORENET_PAYROLL_PAYSLIP_WITHHOLD_AT_SOURCE", ""
    ).strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def payslip_disbursement_local(
    emp: dict[str, Any],
    *,
    amount_to_payroll_currency: Any | None = None,
) -> Decimal:
    """Net cash paid (CRM ``salary_usd`` in payroll currency; matches roster ``amount``)."""
    return resolve_payslip_disbursement_local(
        emp, amount_to_payroll_currency=amount_to_payroll_currency
    )


def load_emergency_payment_disbursed_amount(
    employee_id: str,
    *,
    repo_root: Path | None = None,
    runbook_id: str | None = None,
    currency: str | None = None,
) -> Decimal | None:
    """
      Read the latest emergency-payroll ``payment_record.json`` amount for an employee.

      Used when CRM ``salary_usd`` differs from the amount actually paid (e.g. Sturgeon 600k paid
    vs an inflated CRM salary+benefits figure on an old slip).
    """
    eid = str(employee_id or "").strip()
    if not eid:
        return None
    root = repo_root or _kore_repo_root()
    evidence = root / "deployments" / "sovereign_evidence" / "emergency_payroll"
    if not evidence.is_dir():
        return None
    want_ccy = (currency or "").strip().upper()
    runbook = (
        runbook_id or os.environ.get("KORENET_PAYROLL_EVIDENCE_RUNBOOK") or ""
    ).strip()
    run_dirs: list[Path] = []
    if runbook:
        candidate = evidence / runbook
        if candidate.is_dir():
            run_dirs = [candidate]
    else:
        run_dirs = sorted(
            (p for p in evidence.iterdir() if p.is_dir()),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    best: tuple[float, Decimal] | None = None
    for run_dir in run_dirs:
        payments = run_dir / "payments"
        if not payments.is_dir():
            continue
        for folder in payments.iterdir():
            if not folder.is_dir() or eid not in folder.name:
                continue
            rec_path = folder / "payment_record.json"
            if not rec_path.is_file():
                continue
            try:
                rec = json.loads(rec_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError, TypeError):
                continue
            if str(rec.get("beneficiaryId") or "") != eid:
                continue
            amt = rec.get("amount")
            if amt is None:
                snap = rec.get("crmSnapshot") or {}
                amt = snap.get("amount")
            if amt is None:
                continue
            rec_ccy = str(
                rec.get("currency")
                or (rec.get("crmSnapshot") or {}).get("currency")
                or ""
            ).upper()
            if want_ccy and rec_ccy and rec_ccy != want_ccy:
                continue
            value = payroll_money(amt)
            mtime = rec_path.stat().st_mtime
            if best is None or mtime > best[0]:
                best = (mtime, value)
    return best[1] if best else None


def resolve_payslip_disbursement_local(
    emp: dict[str, Any],
    *,
    pay_run: dict[str, Any] | None = None,
    amount_to_payroll_currency: Any | None = None,
    repo_root: Path | None = None,
    runbook_id: str | None = None,
) -> Decimal:
    """
    Cash paid to the employee for payslip net (and gross when not withholding at source).

    Priority: ``pay_run.disbursed_amount`` → employee override fields → emergency
    ``payment_record.json`` → CRM ``salary_usd`` in payroll currency.
    """
    if pay_run and pay_run.get("disbursed_amount") is not None:
        return payroll_money(pay_run["disbursed_amount"])
    for key in (
        "disbursed_amount",
        "paid_amount",
        "net_disbursement",
        "disbursement_amount",
    ):
        if emp.get(key) is not None:
            return payroll_money(emp[key])
    eid = str(emp.get("employee_id") or "")
    ccy = str(emp.get("currency") or "USD").strip().upper()
    paid = load_emergency_payment_disbursed_amount(
        eid, repo_root=repo_root, runbook_id=runbook_id, currency=ccy
    )
    if paid is not None:
        return paid
    from korenet_infrastructure.sovereign.payroll_letter_fx import (
        amount_to_payroll_currency as _fx,
    )

    fx = amount_to_payroll_currency or _fx
    salary_raw = payroll_money(emp.get("salary_usd") or 0)
    return to_payroll_currency(fx, salary_raw, ccy)


def compute_payslip_gross_from_net(
    net_local: Decimal | float | str,
    tax_jurisdiction: str,
    *,
    employee_overrides: dict[str, Any] | None = None,
) -> tuple[Decimal, list[dict[str, str]], dict[str, Any]]:
    """
    Disbursement-mode payslip gross from net cash paid.

    CRM ``salary_usd`` / roster ``amount`` is net (disbursed). Statutory tax lines
    are **added on top** of net for display: ``tax = net * rate`` (or override),
    ``gross = net + sum(tax)``. This is not traditional gross-minus-PAYE=net.
    """
    import sys
    from pathlib import Path

    repo = _kore_repo_root()
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from korenet_infrastructure.sovereign.payroll_compliance_settlement import (
        JURISDICTION_TAX_REGISTRY,
        _deduction_label,
        get_effective_tax_rate,
    )

    net_d = payroll_money(net_local).quantize(_CENT)
    if net_d <= 0:
        return (
            Decimal("0.00"),
            [],
            {
                "applied_withholding_rates": {},
                "total_tax_added_local": money_str(Decimal("0.00")),
            },
        )

    jur = (tax_jurisdiction or "").strip().upper()
    registry = JURISDICTION_TAX_REGISTRY.get(jur) or {}
    overrides = {
        str(k).upper(): payroll_money(v) for k, v in (employee_overrides or {}).items()
    }
    rows: list[dict[str, str]] = []
    applied_rates: dict[str, float] = {}
    total_tax = Decimal("0")

    for tax_type in registry.get("employee_withholdings", ()):
        tax_key = str(tax_type).upper()
        if tax_key in overrides:
            amt = overrides[tax_key].quantize(_CENT)
            rate_used = None
        else:
            rate = get_effective_tax_rate(jur, tax_key)
            if rate <= 0:
                continue
            amt = (net_d * Decimal(str(rate))).quantize(_CENT)
            rate_used = float(rate)
        if amt <= 0:
            continue
        total_tax += amt
        label = _deduction_label(tax_key)
        if rate_used is not None and rate_used > 0:
            pct = rate_used * 100
            pct_str = f"{pct:.1f}".rstrip("0").rstrip(".")
            label = f"{label} ({pct_str}%)"
        rows.append(
            {
                "tax_type": tax_key,
                "label": label,
                "amount": str(amt),
                "additive": "true",
            }
        )
        if rate_used is not None:
            applied_rates[tax_key] = rate_used

    gross_d = net_d + total_tax
    meta = {
        "applied_withholding_rates": applied_rates,
        "total_tax_added_local": money_str(total_tax),
        "gross_additive": True,
    }
    return gross_d, rows, meta


def _payslip_taxable_gross_payroll(
    emp: dict[str, Any], benefits: list[dict[str, Any]] | None
) -> Decimal:
    """Taxable gross for withhold-at-source mode only (salary + cash benefits)."""
    salary = payroll_money(emp.get("salary_usd") or 0)
    cash_benefits = Decimal("0")
    for b in benefits or []:
        if b.get("value_type") in ("SERVICE", "TOKEN_GRANT"):
            continue
        if b.get("value_type") == "PCT_SALARY":
            cash_benefits += pct_salary_benefit_amount(salary, b.get("pct_salary") or 0)
        else:
            cash_benefits += payroll_money(
                b.get("effective_value_usd") or b.get("value_usd") or 0
            )
    return salary + cash_benefits


def _payslip_non_card_benefits_local(
    emp: dict[str, Any],
    benefits: list[dict[str, Any]] | None,
    *,
    amount_to_payroll_currency: Any,
) -> Decimal:
    """
    Sum cash benefit value in payroll currency, excluding card-related benefits.

    Card exclusion is based on benefit ``name`` / ``category`` / ``description``
    containing the token ``card`` (case-insensitive).
    """
    salary = payroll_money(emp.get("salary_usd") or 0)
    ccy = str(emp.get("currency") or "USD").strip().upper()
    total_usd = Decimal("0")
    for b in benefits or []:
        value_type = str(b.get("value_type") or "").upper()
        if value_type in ("SERVICE", "TOKEN_GRANT"):
            continue
        text_blob = " ".join(
            [
                str(b.get("name") or ""),
                str(b.get("category") or ""),
                str(b.get("description") or ""),
            ]
        ).lower()
        if "card" in text_blob:
            continue
        if value_type == "PCT_SALARY":
            total_usd += pct_salary_benefit_amount(salary, b.get("pct_salary") or 0)
        else:
            total_usd += payroll_money(
                b.get("effective_value_usd") or b.get("value_usd") or 0
            )
    return to_payroll_currency(amount_to_payroll_currency, total_usd, ccy)


def compute_payslip_statutory_deductions(
    profile: dict[str, Any],
    *,
    funding_vault: dict[str, Any] | None = None,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """
    Statutory withholding lines for payslip (jurisdiction from paying account only).

    Returns (deduction_rows for display, summary with gross/net in local currency).
    """
    import sys
    from pathlib import Path

    repo = _kore_repo_root()
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from korenet_infrastructure.sovereign.payroll_compliance_settlement import (
        EmployeePayrollLine,
        PayingAccount,
        apply_jurisdiction_withholding_overrides,
        calculate_employee_statutory,
        resolve_paying_account,
        resolve_payslip_tax_jurisdiction,
    )
    from korenet_infrastructure.sovereign.payroll_letter_fx import (
        amount_to_payroll_currency,
    )

    emp = profile.get("employee") or {}
    benefits = profile.get("benefits") or []
    ccy = str(emp.get("currency") or "USD").strip().upper()
    disbursement_local = resolve_payslip_disbursement_local(
        emp, amount_to_payroll_currency=amount_to_payroll_currency
    )
    if payslip_withhold_at_source():
        gross_payroll = _payslip_taxable_gross_payroll(emp, benefits)
        gross_local = to_payroll_currency(
            amount_to_payroll_currency, gross_payroll, ccy
        )
    else:
        gross_local = disbursement_local

    funding = dict(funding_vault or {})
    if not funding.get("jurisdiction"):
        funding["jurisdiction"] = os.environ.get("KORENET_PAYROLL_JURISDICTION", "ZA")
    if not funding.get("employer_of_record"):
        funding["employer_of_record"] = os.environ.get(
            "KORENET_PAYROLL_EMPLOYER_OF_RECORD", "KORE COLLECTIVE (PTY) LTD"
        )
    paying = resolve_paying_account(funding)
    tax_jurisdiction = resolve_payslip_tax_jurisdiction(ccy, paying)
    tax_paying = PayingAccount(
        account_id=paying.account_id,
        employer_of_record=paying.employer_of_record,
        jurisdiction=tax_jurisdiction,
        currency=ccy,
        account_number=paying.account_number,
    )

    rows: list[dict[str, str]] = []
    withheld = Decimal("0")
    tax_added = Decimal("0")
    benefits_ex_card_local = Decimal("0")
    applied_rates: dict[str, float] = {}
    gross_additive = False
    if payslip_withhold_at_source():
        overrides, applied_rates = apply_jurisdiction_withholding_overrides(
            tax_jurisdiction,
            gross_local,
            _parse_employee_tax_overrides(emp),
        )

        line = EmployeePayrollLine(
            employee_id=str(emp.get("employee_id") or ""),
            full_name=str(emp.get("full_name") or ""),
            gross_earnings=gross_local,
            currency=ccy,
            tax_overrides=overrides,
        )
        deductions = calculate_employee_statutory(line, tax_paying)
        for d in deductions:
            if d.reduces_net_pay and d.amount > 0:
                withheld += d.amount
                rows.append(
                    {
                        "tax_type": d.tax_type,
                        "label": d.tax_type.replace("_", " "),
                        "amount": str(d.amount),
                    }
                )
        # Enrich labels
        try:
            from korenet_infrastructure.sovereign.payroll_compliance_settlement import (
                _deduction_label,
            )

            for row in rows:
                row["label"] = _deduction_label(row["tax_type"])
                rate = applied_rates.get(row["tax_type"])
                if rate is not None and rate > 0:
                    pct = float(rate) * 100
                    pct_str = f"{pct:.1f}".rstrip("0").rstrip(".")
                    row["label"] = f"{row['label']} ({pct_str}%)"
        except Exception:
            pass
        net_local = gross_local - withheld
    else:
        # Disbursement mode payroll rule:
        # gross = captured/disbursed amount + (eligible non-card benefits * 2)
        # net   = captured/disbursed amount
        benefits_ex_card_local = _payslip_non_card_benefits_local(
            emp,
            benefits,
            amount_to_payroll_currency=amount_to_payroll_currency,
        )
        net_local = disbursement_local
        gross_local = (net_local + (benefits_ex_card_local * 2)).quantize(_CENT)
        rows = []
        tax_added = Decimal("0")
        applied_rates = {}
        gross_additive = False
    summary = {
        # exact decimal strings (were floats) - JSON-safe for evidence indexes
        "gross_local": money_str(gross_local),
        "disbursement_local": money_str(disbursement_local),
        "net_local": money_str(max(Decimal("0"), net_local)),
        "total_withheld_local": money_str(withheld),
        "total_tax_added_local": money_str(tax_added),
        "benefits_ex_card_local": money_str(benefits_ex_card_local),
        "gross_additive": gross_additive,
        "tax_jurisdiction": tax_jurisdiction,
        "applied_withholding_rates": {k: float(v) for k, v in applied_rates.items()},
        "jurisdiction": paying.jurisdiction,
        "employer_of_record": paying.employer_of_record,
    }
    return rows, summary


def build_compliance_settlement_for_run(
    employees: list[dict[str, Any]],
    *,
    funding_vault: dict[str, Any] | None,
    period_label: str,
    run_ref: str,
    correlation_id: str,
    emp201_prn: str | None = None,
    authority_reference: str | None = None,
) -> dict[str, Any]:
    """
    Compliance-grade settlement from paying-account jurisdiction (fail-closed).

    Returns settlement dict with employee net payment instructions and authority remittances.
    """
    import sys
    from pathlib import Path

    repo = _kore_repo_root()
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from korenet_infrastructure.sovereign.payroll_compliance_settlement import (
        Emp201Reference,
        build_payroll_settlement,
        resolve_paying_account,
    )

    funding = dict(funding_vault or {})
    if not funding.get("jurisdiction"):
        funding["jurisdiction"] = os.environ.get("KORENET_PAYROLL_JURISDICTION", "ZA")
    if not funding.get("employer_of_record"):
        funding["employer_of_record"] = os.environ.get(
            "KORENET_PAYROLL_EMPLOYER_OF_RECORD", "KORE COLLECTIVE (PTY) LTD"
        )
    paying = resolve_paying_account(funding)
    emp201 = None
    if emp201_prn:
        emp201 = Emp201Reference(prn=emp201_prn.strip(), period=period_label)
    lines = []
    for emp in employees:
        gross = payroll_money(emp.get("salary_usd") or emp.get("gross_earnings") or 0)
        overrides = emp.get("tax_overrides") or emp.get("statutory_overrides") or {}
        lines.append(
            {
                "employee_id": emp.get("employee_id"),
                "full_name": emp.get("full_name"),
                "gross_earnings": gross,
                "currency": emp.get("currency") or paying.currency,
                "destination_account": emp.get("account_number") or emp.get("iban"),
                "tax_overrides": overrides,
            }
        )
    result = build_payroll_settlement(
        lines,
        paying,
        period=period_label,
        run_id=run_ref,
        correlation_id=correlation_id,
        emp201=emp201,
        authority_reference=authority_reference,
    )
    return result.to_dict()


def enforce_payroll_currency_account(emp: dict[str, Any]) -> None:
    """Fail fast when payroll currency account cannot be resolved."""
    ccy = str(emp.get("currency") or "USD").strip().upper()
    acct = resolve_payroll_destination_account(emp)
    if not acct:
        raise ValueError(
            f"No {ccy} payroll destination account for {emp.get('employee_id')} "
            f"({emp.get('full_name')}) - set account_number/IBAN for payroll currency"
        )
