# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Beneficiary bank credit reconciliation for payroll settlements.

Compares KoreNet/GPI settled amount against actual credits posted on the
beneficiary bank ledger (JPM, IBAN correspondent, PASA RTGS, etc.). Partial
credits reduce customer-visible M1 availability by the credited amount because
that portion is already released as fiat at the beneficiary bank.
"""

from __future__ import annotations

import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

MT61_CREDIT_RE = re.compile(
    r":61:\d{6}C([0-9,]+)NTRF",
    re.IGNORECASE,
)


def money(value: Decimal | float | str) -> str:
    return (
        f"{Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"
    )


def parse_mt950_credit_amount(swift_fin_block: str | None) -> Decimal | None:
    """Parse the first credit amount from an MT950 :61: field."""
    if not swift_fin_block:
        return None
    match = MT61_CREDIT_RE.search(swift_fin_block.replace("\r\n", "\n"))
    if not match:
        return None
    raw = match.group(1).replace(",", ".")
    try:
        return Decimal(raw).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return None


def load_beneficiary_bank_credits(path: Path) -> dict[str, dict[str, Any]]:
    """Load operator-reported or probed beneficiary bank credits keyed by employee id."""
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    credits: dict[str, dict[str, Any]] = {}
    for item in data.get("credits") or []:
        emp_id = str(item.get("employeeId") or item.get("beneficiaryId") or "").strip()
        if emp_id:
            credits[emp_id] = item
    return credits


def reconcile_beneficiary_bank_credit(
    *,
    payment_record: dict[str, Any],
    mt950_doc: dict[str, Any] | None = None,
    override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build reconciliation view for one employee payment."""
    rail = payment_record.get("railPayload") or {}
    settled = Decimal(
        str(payment_record.get("amount") or rail.get("amount") or 0)
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    currency = str(
        payment_record.get("currency") or rail.get("currency") or "USD"
    ).upper()
    employee_id = str(payment_record.get("beneficiaryId") or "")
    uetr = str(payment_record.get("eftReference") or rail.get("uetr") or "")
    beneficiary_account = str(
        rail.get("beneficiaryAccountNumber")
        or rail.get("beneficiaryAccount")
        or (payment_record.get("crmSnapshot") or {}).get("account")
        or ""
    )
    beneficiary_bic = str(
        rail.get("beneficiaryBic")
        or (payment_record.get("crmSnapshot") or {}).get("bic")
        or ""
    )
    bank_name = str(
        mt950_doc.get("issuedBy")
        if mt950_doc
        else rail.get("destinationBankName") or ""
    )

    bank_credit: Decimal | None = None
    source = "UNVERIFIED"
    evidence = "beneficiary_credit_evidence_missing"
    notes = "Beneficiary bank credit is unverified. Obtain evidence of posting to the instructed account."

    if override:
        bank_credit = Decimal(
            str(
                override.get("bankCreditReported")
                or override.get("bank_credit_reported")
                or 0
            )
        )
        source = str(override.get("source") or "BENEFICIARY_BANK_LEDGER")
        evidence = str(override.get("evidence") or "operator_reported")
        notes = str(
            override.get("notes")
            or "Partial credit observed on beneficiary bank account; M1 reduced by credited amount."
        )
    elif mt950_doc:
        mt950_credit = parse_mt950_credit_amount(mt950_doc.get("swiftFinBlock"))
        doc_credit = mt950_doc.get("creditTotal")
        if mt950_credit is None and doc_credit is not None:
            mt950_credit = Decimal(str(doc_credit)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        if mt950_credit is not None and mt950_credit < settled:
            bank_credit = mt950_credit
            source = "MT950_STATEMENT_LINE"
            evidence = "mt950_swift_fin_block"
            notes = "MT950 :61: credit line below KoreNet settled amount."

    if bank_credit is None:
        bank_credit = Decimal("0.00")
        status = "BANK_CREDIT_UNVERIFIED"
    elif bank_credit >= settled:
        bank_credit = settled
        status = "FULL_BANK_CREDIT"
    elif bank_credit <= 0:
        bank_credit = Decimal("0.00")
        status = "NO_BANK_CREDIT_OBSERVED"
    else:
        status = "PARTIAL_BANK_CREDIT"

    outstanding = (settled - bank_credit).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    m1_reduced_by = bank_credit if status == "PARTIAL_BANK_CREDIT" else Decimal("0.00")
    available_m1 = outstanding if status == "PARTIAL_BANK_CREDIT" else settled

    return {
        "status": status,
        "settledAmount": float(settled),
        "beneficiaryBankCredit": float(bank_credit),
        "outstandingBalance": float(outstanding),
        "availableM1": float(available_m1),
        "m1ReducedBy": float(m1_reduced_by),
        "currency": currency,
        "employeeId": employee_id,
        "uetr": uetr,
        "beneficiaryAccount": beneficiary_account,
        "beneficiaryBic": beneficiary_bic,
        "bankName": bank_name or None,
        "source": source,
        "evidence": evidence,
        "notes": notes,
        "koreNetSettlementStatus": payment_record.get("status"),
        "bankAck": payment_record.get("bankAck"),
    }


def reconcile_payment_folder(
    payment_dir: Path,
    *,
    credits_registry: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    record_path = payment_dir / "payment_record.json"
    if not record_path.is_file():
        raise FileNotFoundError(f"Missing payment_record.json in {payment_dir}")

    payment_record = json.loads(record_path.read_text(encoding="utf-8"))
    emp_id = str(payment_record.get("beneficiaryId") or "")

    mt950_path = next(payment_dir.glob("MT950*.json"), None)
    mt950_doc = (
        json.loads(mt950_path.read_text(encoding="utf-8")) if mt950_path else None
    )
    override = (credits_registry or {}).get(emp_id)

    recon = reconcile_beneficiary_bank_credit(
        payment_record=payment_record,
        mt950_doc=mt950_doc,
        override=override,
    )
    recon["paymentFolder"] = payment_dir.name
    recon["koreId"] = (payment_record.get("railPayload") or {}).get("koreId")
    return recon


def reconcile_runbook(
    runbook_dir: Path,
    *,
    credits_path: Path | None = None,
) -> dict[str, Any]:
    credits_registry = (
        load_beneficiary_bank_credits(credits_path) if credits_path else {}
    )
    payments_root = runbook_dir / "payments"
    rows: list[dict[str, Any]] = []
    partial_count = 0

    for record_path in sorted(payments_root.rglob("payment_record.json")):
        row = reconcile_payment_folder(
            record_path.parent, credits_registry=credits_registry
        )
        rows.append(row)
        if row.get("status") == "PARTIAL_BANK_CREDIT":
            partial_count += 1
        out_path = record_path.parent / "beneficiary_bank_reconciliation.json"
        out_path.write_text(json.dumps(row, indent=2), encoding="utf-8")

    summary = {
        "runbookId": runbook_dir.name,
        "employeeCount": len(rows),
        "partialBankCreditCount": partial_count,
        "fullBankCreditCount": sum(
            1 for r in rows if r.get("status") == "FULL_BANK_CREDIT"
        ),
        "unverifiedBankCreditCount": sum(
            1 for r in rows if r.get("status") == "BANK_CREDIT_UNVERIFIED"
        ),
        "totalSettled": float(
            sum(Decimal(str(r.get("settledAmount") or 0)) for r in rows).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        ),
        "totalBeneficiaryBankCredit": float(
            sum(
                Decimal(str(r.get("beneficiaryBankCredit") or 0)) for r in rows
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        ),
        "totalOutstanding": float(
            sum(Decimal(str(r.get("outstandingBalance") or 0)) for r in rows).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        ),
        "totalAvailableM1": float(
            sum(Decimal(str(r.get("availableM1") or 0)) for r in rows).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        ),
        "rows": rows,
    }
    report_path = runbook_dir / "beneficiary_bank_reconciliation_report.json"
    report_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def reconcile_from_last_run(
    last_run_path: Path,
    *,
    credits_path: Path | None = None,
) -> dict[str, Any]:
    """Fallback reconciliation when per-payment EPR folders are absent."""
    if not last_run_path.is_file():
        return {"skipped": True, "reason": "last-run.json missing"}

    raw = json.loads(last_run_path.read_text(encoding="utf-8"))
    employees = raw.get("4_employee_payment_summary") or []
    credits_registry = (
        load_beneficiary_bank_credits(credits_path) if credits_path else {}
    )
    rows: list[dict[str, Any]] = []
    partial_count = 0

    for emp in employees:
        if str(emp.get("status", "")).upper() != "SETTLED":
            continue
        emp_id = str(emp.get("beneficiary_id") or emp.get("employeeId") or "").strip()
        if not emp_id:
            continue
        payment_record = {
            "beneficiaryId": emp_id,
            "amount": emp.get("amount"),
            "currency": emp.get("currency"),
            "status": emp.get("status"),
            "railPayload": {
                "amount": emp.get("amount"),
                "currency": emp.get("currency"),
                "rail": emp.get("rail"),
            },
        }
        override = credits_registry.get(emp_id)
        row = reconcile_beneficiary_bank_credit(
            payment_record=payment_record, override=override
        )
        rows.append(row)
        if row.get("status") == "PARTIAL_BANK_CREDIT":
            partial_count += 1

    runbook_id = str(raw.get("runbookId") or "EPR-LAST-RUN")
    summary = {
        "runbookId": runbook_id,
        "source": "last-run.json",
        "employeeCount": len(rows),
        "partialBankCreditCount": partial_count,
        "fullBankCreditCount": sum(
            1 for r in rows if r.get("status") == "FULL_BANK_CREDIT"
        ),
        "unverifiedBankCreditCount": sum(
            1 for r in rows if r.get("status") == "BANK_CREDIT_UNVERIFIED"
        ),
        "totalSettled": float(
            sum(Decimal(str(r.get("settledAmount") or 0)) for r in rows).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        ),
        "totalBeneficiaryBankCredit": float(
            sum(
                Decimal(str(r.get("beneficiaryBankCredit") or 0)) for r in rows
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        ),
        "totalOutstanding": float(
            sum(Decimal(str(r.get("outstandingBalance") or 0)) for r in rows).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        ),
        "totalAvailableM1": float(
            sum(Decimal(str(r.get("availableM1") or 0)) for r in rows).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        ),
        "rows": rows,
    }
    return summary
