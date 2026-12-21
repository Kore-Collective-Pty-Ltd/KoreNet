# -*- coding: utf-8 -*-
"""
Compliance-grade payroll settlement: jurisdiction-by-paying-account tax and authority remittance.

Tax nexus is determined ONLY by payingAccount.jurisdiction (Employer of Record).
Employee residence, funding source, and beneficiary bank country do NOT change jurisdiction.
"""

from __future__ import annotations

import hashlib
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Mapping, Sequence

ROUNDING_TOLERANCE = Decimal("0.02")
MONEY_QUANT = Decimal("0.01")

ZA_UIF_MONTHLY_REMUNERATION_CAP = Decimal("17712")
ZA_UIF_RATE = Decimal("0.01")
ZA_SDL_RATE = Decimal("0.01")
ZA_PAYE_DEFAULT_RATE = Decimal("0.25")

SARS_REMITTANCE_TYPES = frozenset({"PAYE", "SDL"})
LABOUR_REMITTANCE_TYPES = frozenset({"UIF_EE", "UIF_ER"})

# Statutory deduction codes (employee withholdings reduce net pay)
EMPLOYEE_WITHHOLDING_TYPES = frozenset({"PAYE", "UIF_EE"})

# Employer levies remitted to authority but not deducted from employee net
EMPLOYER_REMITTANCE_TYPES = frozenset({"SDL", "UIF_ER"})


class PayrollComplianceError(Exception):
    """Fail-closed compliance violation (missing jurisdiction, PRN, references)."""

    def __init__(self, code: str, message: str, *, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


class PayrollReconciliationError(PayrollComplianceError):
    """Totals or withholding sums do not reconcile."""


@dataclass(frozen=True)
class PayingAccount:
    account_id: str
    employer_of_record: str
    jurisdiction: str
    currency: str
    account_number: str = ""

    def __post_init__(self) -> None:
        if not (self.jurisdiction or "").strip():
            raise PayrollComplianceError(
                "JURISDICTION_UNRESOLVED",
                "payingAccount.jurisdiction is required for payroll tax nexus",
            )


@dataclass(frozen=True)
class Emp201Reference:
    prn: str
    period: str  # YYYY-MM month-end period covered


@dataclass
class StatutoryDeductionLine:
    tax_type: str
    amount: Decimal
    reduces_net_pay: bool


@dataclass
class EmployeePayrollLine:
    employee_id: str
    full_name: str
    gross_earnings: Decimal
    currency: str
    destination_account: str = ""
    tax_overrides: dict[str, Decimal] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.gross_earnings = _quantize(self.gross_earnings)
        self.currency = (self.currency or "").strip().upper()


@dataclass
class EmployeePayrollResult:
    employee_id: str
    full_name: str
    gross_earnings: Decimal
    deductions: list[StatutoryDeductionLine]
    total_deductions: Decimal
    net_pay: Decimal
    currency: str
    destination_account: str = ""

    def payslip_deduction_rows(self) -> list[dict[str, str]]:
        return [
            {
                "tax_type": d.tax_type,
                "label": _deduction_label(d.tax_type),
                "amount": str(_quantize(d.amount)),
            }
            for d in self.deductions
            if d.reduces_net_pay and d.amount > 0
        ]


@dataclass
class Remittance:
    jurisdiction: str
    authority_name: str
    tax_types_included: list[str]
    amount: Decimal
    currency: str
    period: str
    reference_kind: str
    reference_value: str
    linked_run_id: str
    correlation_id: str
    settlement_instruction_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["amount"] = str(_quantize(self.amount))
        return d


@dataclass
class PaymentInstruction:
    instruction_kind: str  # EMPLOYEE_NET | AUTHORITY_REMITTANCE
    payee_name: str
    amount: Decimal
    currency: str
    reference: str
    employee_id: str = ""
    destination_account: str = ""
    remittance_id: str = ""
    jurisdiction: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["amount"] = str(_quantize(self.amount))
        return d


@dataclass
class PayrollRunTotals:
    employee_net_total: Decimal
    statutory_remittance_total: Decimal
    total_funding_required: Decimal
    remittances_by_type_and_jurisdiction: dict[str, Decimal] = field(default_factory=dict)
    gross_total: Decimal = Decimal("0")

    def to_dict(self) -> dict[str, Any]:
        return {
            "employee_net_total": str(_quantize(self.employee_net_total)),
            "statutory_remittance_total": str(_quantize(self.statutory_remittance_total)),
            "total_funding_required": str(_quantize(self.total_funding_required)),
            "gross_total": str(_quantize(self.gross_total)),
            "remittances_by_type_and_jurisdiction": {
                k: str(_quantize(v)) for k, v in self.remittances_by_type_and_jurisdiction.items()
            },
        }


@dataclass
class PayrollSettlementResult:
    run_id: str
    correlation_id: str
    period: str
    paying_account: PayingAccount
    employees: list[EmployeePayrollResult]
    remittances: list[Remittance]
    payment_instructions: list[PaymentInstruction]
    run_totals: PayrollRunTotals
    reconciliation_passed: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "correlation_id": self.correlation_id,
            "period": self.period,
            "paying_account": asdict(self.paying_account),
            "employees": [
                {
                    "employee_id": e.employee_id,
                    "full_name": e.full_name,
                    "gross_earnings": str(e.gross_earnings),
                    "total_deductions": str(e.total_deductions),
                    "net_pay": str(e.net_pay),
                    "currency": e.currency,
                    "deductions": [
                        {
                            "tax_type": d.tax_type,
                            "amount": str(d.amount),
                            "reduces_net_pay": d.reduces_net_pay,
                        }
                        for d in e.deductions
                    ],
                    "payslip_deduction_rows": e.payslip_deduction_rows(),
                }
                for e in self.employees
            ],
            "remittances": [r.to_dict() for r in self.remittances],
            "payment_instructions": [p.to_dict() for p in self.payment_instructions],
            "run_totals": self.run_totals.to_dict(),
            "reconciliation_passed": self.reconciliation_passed,
        }


# --- Registries (jurisdiction keyed by paying account only) ---

JURISDICTION_TAX_REGISTRY: dict[str, dict[str, Any]] = {
    "ZA": {
        "currency": "ZAR",
        "employee_withholdings": ("PAYE", "UIF_EE"),
        "employer_remittances": ("SDL", "UIF_ER"),
        "rates": {
            "PAYE": {"mode": "override_or_rate", "default_rate": Decimal("0.45")},
            "UIF_EE": {"mode": "override_or_rate", "default_rate": Decimal("0")},
            "UIF_ER": {"mode": "override_or_rate", "default_rate": Decimal("0")},
            "SDL": {"mode": "override_or_rate", "default_rate": Decimal("0")},
        },
    },
    "US": {
        "currency": "USD",
        "employee_withholdings": ("FED_WITHHOLDING", "STATE_WITHHOLDING"),
        "employer_remittances": ("FICA_ER",),
        "rates": {
            "FED_WITHHOLDING": {"mode": "override_or_rate", "default_rate": Decimal("0.22")},
            "STATE_WITHHOLDING": {"mode": "override_or_rate", "default_rate": Decimal("0")},
            "FICA_ER": {"mode": "override_or_rate", "default_rate": Decimal("0")},
        },
    },
    "GB": {
        "currency": "GBP",
        "employee_withholdings": ("PAYE",),
        "employer_remittances": (),
        "rates": {
            "PAYE": {"mode": "override_or_rate", "default_rate": Decimal("0.20")},
        },
    },
    "EU": {
        "currency": "EUR",
        "employee_withholdings": ("INCOME_TAX",),
        "employer_remittances": (),
        "rates": {
            "INCOME_TAX": {"mode": "override_or_rate", "default_rate": Decimal("0.25")},
        },
    },
    "CA": {
        "currency": "CAD",
        "employee_withholdings": ("INCOME_TAX",),
        "employer_remittances": (),
        "rates": {
            "INCOME_TAX": {"mode": "override_or_rate", "default_rate": Decimal("0.22")},
        },
    },
    "AU": {
        "currency": "AUD",
        "employee_withholdings": ("PAYE",),
        "employer_remittances": (),
        "rates": {
            "PAYE": {"mode": "override_or_rate", "default_rate": Decimal("0.32")},
        },
    },
}

# Payslip statutory jurisdiction when employee currency differs from paying account.
CURRENCY_TAX_JURISDICTION: dict[str, str] = {
    "ZAR": "ZA",
    "USD": "US",
    "GBP": "GB",
    "EUR": "EU",
    "CAD": "CA",
    "AUD": "AU",
}

AUTHORITY_REGISTRY: dict[str, dict[str, Any]] = {
    "ZA": {
        "default_authority_name": "SARS",
        "remittance_grouping_policy": "single_payment",
        "required_reference_kind": "EMP201_PRN",
        "tax_types": ("PAYE", "UIF_EE", "UIF_ER", "SDL"),
        "payment_method_hints": ("EFT", "SARS eFiling"),
    },
    "US": {
        "default_authority_name": "IRS",
        "remittance_grouping_policy": "single_payment",
        "required_reference_kind": "TAX_PERIOD_REF",
        "tax_types": ("FED_WITHHOLDING", "STATE_WITHHOLDING", "FICA_ER"),
        "payment_method_hints": ("EFT", "EFTPS"),
    },
}


def _quantize(value: Decimal | float | int | str) -> Decimal:
    return Decimal(str(value)).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def za_statutory_tax_overrides(
    gross: Decimal | float | int | str,
    *,
    paye_rate: Decimal | float | None = None,
) -> dict[str, Decimal]:
    """Default ZA PAYE, capped UIF (employee + employer), and SDL overrides."""
    gross_d = _quantize(gross)
    if gross_d <= 0:
        return {}
    rate = _quantize(paye_rate if paye_rate is not None else ZA_PAYE_DEFAULT_RATE)
    uif_base = min(gross_d, ZA_UIF_MONTHLY_REMUNERATION_CAP)
    uif_contribution = _quantize(uif_base * ZA_UIF_RATE)
    return {
        "PAYE": _quantize(gross_d * rate),
        "UIF_EE": uif_contribution,
        "UIF_ER": uif_contribution,
        "SDL": _quantize(gross_d * ZA_SDL_RATE),
    }


def split_za_statutory_totals(settlement: "PayrollSettlementResult") -> tuple[Decimal, Decimal]:
    """Split aggregated deductions into SARS (PAYE/SDL) and Labour (UIF) channels."""
    sars_total = Decimal("0")
    labour_total = Decimal("0")
    for emp in settlement.employees:
        for deduction in emp.deductions:
            if deduction.tax_type in SARS_REMITTANCE_TYPES:
                sars_total += deduction.amount
            elif deduction.tax_type in LABOUR_REMITTANCE_TYPES:
                labour_total += deduction.amount
    return _quantize(sars_total), _quantize(labour_total)


def _deduction_label(tax_type: str) -> str:
    labels = {
        "PAYE": "PAYE (employees tax withholding)",
        "UIF_EE": "UIF (employee contribution)",
        "SDL": "SDL (skills development levy)",
        "UIF_ER": "UIF (employer contribution)",
        "FED_WITHHOLDING": "Federal income tax withholding",
        "STATE_WITHHOLDING": "State income tax withholding",
        "FICA_ER": "FICA (employer)",
        "INCOME_TAX": "Income tax withholding",
    }
    return labels.get(tax_type, tax_type.replace("_", " "))


def resolve_payslip_tax_jurisdiction(
    employee_currency: str,
    paying_account: PayingAccount,
) -> str:
    """
    Statutory jurisdiction for payslip withholding labels and rates.

    Default ``currency``: map employee payroll currency to tax jurisdiction.
    Set ``KORENET_PAYROLL_STATUTORY_JURISDICTION_MODE=paying_account`` to use
    the employer-of-record paying account only.
    """
    mode = os.environ.get("KORENET_PAYROLL_STATUTORY_JURISDICTION_MODE", "currency").lower()
    if mode in ("paying_account", "paying", "eor"):
        return paying_account.jurisdiction
    ccy = (employee_currency or "").strip().upper()
    return CURRENCY_TAX_JURISDICTION.get(ccy, paying_account.jurisdiction)


def get_effective_tax_rate(jurisdiction: str, tax_type: str) -> Decimal:
    """Env override first, then jurisdiction registry default_rate."""
    jur = (jurisdiction or "").strip().upper()
    tax = (tax_type or "").strip().upper()
    env_key = f"KORENET_PAYROLL_{jur}_{tax}_RATE"
    raw = os.environ.get(env_key, "").strip()
    if not raw and jur == "ZA" and tax == "PAYE":
        raw = os.environ.get("KORENET_PAYROLL_ZA_PAYE_RATE", "").strip()
    if raw:
        try:
            return Decimal(str(raw))
        except Exception:
            pass
    registry = JURISDICTION_TAX_REGISTRY.get(jur) or {}
    spec = (registry.get("rates") or {}).get(tax) or {}
    return Decimal(str(spec.get("default_rate") or 0))


def apply_jurisdiction_withholding_overrides(
    jurisdiction: str,
    gross: Decimal | float,
    overrides: dict[str, Decimal | float | str],
) -> tuple[dict[str, Decimal], dict[str, Decimal]]:
    """
    Fill missing employee withholding overrides from jurisdiction rates.

    Returns (merged overrides, applied_rates for payslip labels).
    """
    registry = JURISDICTION_TAX_REGISTRY.get(jurisdiction)
    if not registry:
        return {k: _quantize(v) for k, v in overrides.items()}, {}
    gross_d = _quantize(gross)
    merged = {k: _quantize(v) for k, v in overrides.items()}
    applied: dict[str, Decimal] = {}
    for tax_type in registry.get("employee_withholdings", ()):
        if tax_type in merged:
            continue
        rate = get_effective_tax_rate(jurisdiction, tax_type)
        if rate <= 0 or gross_d <= 0:
            continue
        merged[tax_type] = _quantize(gross_d * rate)
        applied[tax_type] = rate
    return merged, applied


def resolve_paying_account(
    funding: Mapping[str, Any] | None,
    *,
    explicit: Mapping[str, Any] | None = None,
) -> PayingAccount:
    """
    Resolve Employer-of-Record paying account. Jurisdiction MUST come from this record.
    """
    src = dict(explicit or funding or {})
    jurisdiction = str(
        src.get("jurisdiction")
        or src.get("country_code")
        or src.get("country")
        or ""
    ).strip().upper()
    if not jurisdiction:
        raise PayrollComplianceError(
            "JURISDICTION_UNRESOLVED",
            "Cannot resolve payingAccount.jurisdiction for payroll run; "
            "set jurisdiction on payroll funding vault or payingAccount",
            details={"funding_keys": list(src.keys())},
        )
    currency = str(
        src.get("currency") or JURISDICTION_TAX_REGISTRY.get(jurisdiction, {}).get("currency") or "ZAR"
    ).strip().upper()
    return PayingAccount(
        account_id=str(src.get("account_id") or src.get("vault_id") or src.get("account_number") or "PAYROLL"),
        employer_of_record=str(
            src.get("employer_of_record")
            or src.get("employerOfRecord")
            or src.get("name")
            or "Employer of Record"
        ),
        jurisdiction=jurisdiction,
        currency=currency,
        account_number=str(src.get("account_number") or src.get("account_ref") or ""),
    )


def _compute_tax_amount(
    tax_type: str,
    gross: Decimal,
    rules: dict[str, Any],
    overrides: dict[str, Decimal],
) -> Decimal:
    if tax_type in overrides:
        return _quantize(overrides[tax_type])
    spec = rules.get(tax_type) or {}
    if spec.get("mode") == "override_or_rate":
        rate = Decimal(str(spec.get("default_rate") or 0))
        if rate <= 0:
            return Decimal("0")
        return _quantize(gross * rate)
    rate = Decimal(str(spec.get("rate") or 0))
    if rate <= 0:
        return Decimal("0")
    base = gross
    cap = spec.get("cap_monthly")
    if cap is not None:
        base = min(gross, _quantize(cap))
    return _quantize(base * rate)


def calculate_employee_statutory(
    line: EmployeePayrollLine,
    paying_account: PayingAccount,
) -> list[StatutoryDeductionLine]:
    """Apply jurisdiction tax rules from paying account only."""
    jurisdiction = paying_account.jurisdiction
    registry = JURISDICTION_TAX_REGISTRY.get(jurisdiction)
    if not registry:
        raise PayrollComplianceError(
            "JURISDICTION_TAX_REGISTRY_MISSING",
            f"No tax rules registered for jurisdiction {jurisdiction}",
            details={"jurisdiction": jurisdiction},
        )
    rates = registry.get("rates") or {}
    deductions: list[StatutoryDeductionLine] = []
    for tax_type in registry.get("employee_withholdings", ()):
        amt = _compute_tax_amount(tax_type, line.gross_earnings, rates, line.tax_overrides)
        if amt > 0:
            deductions.append(
                StatutoryDeductionLine(tax_type=tax_type, amount=amt, reduces_net_pay=True)
            )
    for tax_type in registry.get("employer_remittances", ()):
        amt = _compute_tax_amount(tax_type, line.gross_earnings, rates, line.tax_overrides)
        if amt > 0:
            deductions.append(
                StatutoryDeductionLine(tax_type=tax_type, amount=amt, reduces_net_pay=False)
            )
    return deductions


def _aggregate_remittances(
    paying_account: PayingAccount,
    employee_results: Sequence[EmployeePayrollResult],
    *,
    period: str,
    run_id: str,
    correlation_id: str,
    emp201: Emp201Reference | None,
    authority_reference: str | None,
) -> list[Remittance]:
    jurisdiction = paying_account.jurisdiction
    authority_cfg = AUTHORITY_REGISTRY.get(jurisdiction)
    if not authority_cfg:
        raise PayrollComplianceError(
            "AUTHORITY_REGISTRY_MISSING",
            f"No authority registry for jurisdiction {jurisdiction}",
        )
    authority_name = authority_cfg["default_authority_name"]
    required_ref_kind = authority_cfg["required_reference_kind"]
    grouping = authority_cfg.get("remittance_grouping_policy", "single_payment")

    totals_by_type: dict[str, Decimal] = {}
    for emp in employee_results:
        for d in emp.deductions:
            totals_by_type[d.tax_type] = totals_by_type.get(d.tax_type, Decimal("0")) + d.amount

    if grouping != "single_payment":
        raise PayrollComplianceError(
            "UNSUPPORTED_GROUPING",
            f"Remittance grouping {grouping!r} not implemented",
        )

    included = [t for t, a in totals_by_type.items() if a > 0]
    total_amount = sum((totals_by_type[t] for t in included), Decimal("0"))
    if total_amount <= 0:
        return []

    ref_value = ""
    if required_ref_kind == "EMP201_PRN":
        ref_value = (emp201.prn if emp201 else "").strip()
    elif required_ref_kind == "TAX_PERIOD_REF":
        ref_value = (authority_reference or period).strip()
    else:
        ref_value = (authority_reference or "").strip()

    return [
        Remittance(
            jurisdiction=jurisdiction,
            authority_name=authority_name,
            tax_types_included=included,
            amount=_quantize(total_amount),
            currency=paying_account.currency,
            period=period,
            reference_kind=required_ref_kind,
            reference_value=ref_value,
            linked_run_id=run_id,
            correlation_id=correlation_id,
        )
    ]


def validate_remittance_references(remittances: Sequence[Remittance]) -> None:
    for rem in remittances:
        if rem.amount <= 0:
            continue
        if not (rem.reference_value or "").strip():
            raise PayrollComplianceError(
                "COMPLIANCE_REFERENCE_MISSING",
                f"{rem.authority_name} remittance ({rem.jurisdiction}) requires "
                f"{rem.reference_kind}; payment cannot be built without it",
                details={
                    "jurisdiction": rem.jurisdiction,
                    "authority": rem.authority_name,
                    "reference_kind": rem.reference_kind,
                    "amount": str(rem.amount),
                },
            )


def reconcile_settlement(
    employee_results: Sequence[EmployeePayrollResult],
    remittances: Sequence[Remittance],
    run_totals: PayrollRunTotals,
) -> None:
    """Fail closed if withholding sums or funding totals do not match."""
    gross_total = sum((e.gross_earnings for e in employee_results), Decimal("0"))
    net_total = sum((e.net_pay for e in employee_results), Decimal("0"))
    statutory_by_type: dict[str, Decimal] = {}
    employee_withheld_total = Decimal("0")
    for emp in employee_results:
        for d in emp.deductions:
            statutory_by_type[d.tax_type] = (
                statutory_by_type.get(d.tax_type, Decimal("0")) + d.amount
            )
            if d.reduces_net_pay:
                employee_withheld_total += d.amount

    remittance_total = sum((r.amount for r in remittances), Decimal("0"))
    statutory_deduction_total = sum(statutory_by_type.values(), Decimal("0"))
    if abs(remittance_total - statutory_deduction_total) > ROUNDING_TOLERANCE:
        raise PayrollReconciliationError(
            "REMITTANCE_DEDUCTION_MISMATCH",
            f"Sum of remittances ({remittance_total}) does not match "
            f"sum of statutory deductions ({statutory_deduction_total})",
            details={
                "remittance_total": str(remittance_total),
                "deduction_total": str(statutory_deduction_total),
                "by_type": {k: str(v) for k, v in statutory_by_type.items()},
            },
        )

    for rem in remittances:
        for tax_type in rem.tax_types_included:
            if tax_type not in statutory_by_type:
                raise PayrollReconciliationError(
                    "REMITTANCE_TYPE_UNKNOWN",
                    f"Remittance includes unknown tax type {tax_type}",
                )

    expected_funding = net_total + remittance_total
    expected_funding = net_total + remittance_total
    if abs(run_totals.total_funding_required - expected_funding) > ROUNDING_TOLERANCE:
        raise PayrollReconciliationError(
            "FUNDING_TOTAL_MISMATCH",
            f"total_funding_required ({run_totals.total_funding_required}) != "
            f"employee_net ({net_total}) + statutory ({remittance_total})",
        )
    if abs(run_totals.employee_net_total - net_total) > ROUNDING_TOLERANCE:
        raise PayrollReconciliationError(
            "NET_TOTAL_MISMATCH",
            f"runTotals.employee_net_total ({run_totals.employee_net_total}) != sum(net_pay) ({net_total})",
        )
    if abs(gross_total - (net_total + employee_withheld_total)) > ROUNDING_TOLERANCE:
        raise PayrollReconciliationError(
            "GROSS_NET_MISMATCH",
            "gross != net + employee withholdings",
            details={"gross": str(gross_total), "net": str(net_total)},
        )


def build_payment_instructions(
    employee_results: Sequence[EmployeePayrollResult],
    remittances: Sequence[Remittance],
    *,
    assign_instruction_ids: bool = True,
) -> list[PaymentInstruction]:
    instructions: list[PaymentInstruction] = []
    for emp in employee_results:
        if emp.net_pay <= 0:
            continue
        instructions.append(
            PaymentInstruction(
                instruction_kind="EMPLOYEE_NET",
                payee_name=emp.full_name,
                amount=emp.net_pay,
                currency=emp.currency,
                reference=f"PAYROLL-NET-{emp.employee_id}",
                employee_id=emp.employee_id,
                destination_account=emp.destination_account,
            )
        )
    for rem in remittances:
        if rem.amount <= 0:
            continue
        rem_id = f"REM-{rem.jurisdiction}-{uuid.uuid4().hex[:8].upper()}" if assign_instruction_ids else ""
        if assign_instruction_ids and not rem.settlement_instruction_id:
            rem.settlement_instruction_id = rem_id
        instructions.append(
            PaymentInstruction(
                instruction_kind="AUTHORITY_REMITTANCE",
                payee_name=rem.authority_name,
                amount=rem.amount,
                currency=rem.currency,
                reference=rem.reference_value,
                remittance_id=rem.settlement_instruction_id or rem_id,
                jurisdiction=rem.jurisdiction,
            )
        )
    return instructions


def build_payroll_settlement(
    employees: Sequence[EmployeePayrollLine | Mapping[str, Any]],
    paying_account: PayingAccount | Mapping[str, Any],
    *,
    period: str,
    run_id: str | None = None,
    correlation_id: str | None = None,
    emp201: Emp201Reference | Mapping[str, Any] | None = None,
    authority_reference: str | None = None,
    validate_references: bool = True,
    build_instructions: bool = True,
) -> PayrollSettlementResult:
    """
    Full compliance settlement: per-employee net pay, authority remittances, reconciliation.
    """
    if isinstance(paying_account, Mapping):
        paying_account = resolve_paying_account(paying_account, explicit=paying_account)
    run_id = run_id or f"PR-{period}-{uuid.uuid4().hex[:8].upper()}"
    correlation_id = correlation_id or str(uuid.uuid4())
    emp201_obj: Emp201Reference | None = None
    if emp201 is not None:
        if isinstance(emp201, Emp201Reference):
            emp201_obj = emp201
        else:
            emp201_obj = Emp201Reference(
                prn=str(emp201.get("prn") or emp201.get("reference_value") or ""),
                period=str(emp201.get("period") or period),
            )

    employee_lines: list[EmployeePayrollLine] = []
    for raw in employees:
        if isinstance(raw, EmployeePayrollLine):
            employee_lines.append(raw)
        else:
            overrides = {}
            raw_overrides = raw.get("tax_overrides") or raw.get("statutory_overrides") or {}
            for k, v in raw_overrides.items():
                overrides[str(k).upper()] = _quantize(v)
            employee_lines.append(
                EmployeePayrollLine(
                    employee_id=str(raw.get("employee_id") or raw.get("beneficiaryId") or ""),
                    full_name=str(raw.get("full_name") or raw.get("destinationAccountHolder") or ""),
                    gross_earnings=_quantize(
                        raw.get("gross_earnings")
                        or raw.get("gross")
                        or raw.get("amount")
                        or raw.get("salary_usd")
                        or 0
                    ),
                    currency=str(raw.get("currency") or paying_account.currency),
                    destination_account=str(
                        raw.get("destination_account")
                        or raw.get("destinationAccountNumber")
                        or raw.get("account_number")
                        or ""
                    ),
                    tax_overrides=overrides,
                )
            )

    employee_results: list[EmployeePayrollResult] = []
    remittances_by_type: dict[str, Decimal] = {}

    for line in employee_lines:
        deductions = calculate_employee_statutory(line, paying_account)
        employee_withheld = sum(
            (d.amount for d in deductions if d.reduces_net_pay), Decimal("0")
        )
        net = _quantize(line.gross_earnings - employee_withheld)
        if net < 0:
            raise PayrollComplianceError(
                "NEGATIVE_NET_PAY",
                f"Employee {line.employee_id} net pay negative after withholdings",
            )
        employee_results.append(
            EmployeePayrollResult(
                employee_id=line.employee_id,
                full_name=line.full_name,
                gross_earnings=line.gross_earnings,
                deductions=deductions,
                total_deductions=employee_withheld,
                net_pay=net,
                currency=line.currency,
                destination_account=line.destination_account,
            )
        )
        for d in deductions:
            if d.amount > 0:
                key = f"{paying_account.jurisdiction}:{d.tax_type}"
                remittances_by_type[key] = remittances_by_type.get(key, Decimal("0")) + d.amount

    remittances = _aggregate_remittances(
        paying_account,
        employee_results,
        period=period,
        run_id=run_id,
        correlation_id=correlation_id,
        emp201=emp201_obj,
        authority_reference=authority_reference,
    )

    if validate_references:
        validate_remittance_references(remittances)

    employee_net_total = sum((e.net_pay for e in employee_results), Decimal("0"))
    statutory_remittance_total = sum((r.amount for r in remittances), Decimal("0"))
    gross_total = sum((e.gross_earnings for e in employee_results), Decimal("0"))
    total_funding_required = _quantize(employee_net_total + statutory_remittance_total)

    run_totals = PayrollRunTotals(
        employee_net_total=employee_net_total,
        statutory_remittance_total=statutory_remittance_total,
        total_funding_required=total_funding_required,
        remittances_by_type_and_jurisdiction=remittances_by_type,
        gross_total=gross_total,
    )

    reconcile_settlement(employee_results, remittances, run_totals)

    payment_instructions: list[PaymentInstruction] = []
    if build_instructions:
        payment_instructions = build_payment_instructions(employee_results, remittances)

    return PayrollSettlementResult(
        run_id=run_id,
        correlation_id=correlation_id,
        period=period,
        paying_account=paying_account,
        employees=employee_results,
        remittances=remittances,
        payment_instructions=payment_instructions,
        run_totals=run_totals,
    )


def settlement_correlation_hash(run_id: str, correlation_id: str) -> str:
    return hashlib.sha256(f"{run_id}:{correlation_id}".encode()).hexdigest()[:16]
