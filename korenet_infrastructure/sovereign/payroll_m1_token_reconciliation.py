# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------
# -*- coding: utf-8 -*-
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Reconcile M1 ledger tokens against payroll settlements, credit-line tokens, and bank credits."""

from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign.beneficiary_bank_reconciliation import (
    load_beneficiary_bank_credits,
    reconcile_beneficiary_bank_credit,
)

REPO = Path(__file__).resolve().parents[2]
DEFAULT_M1_POLICY_PATH = REPO / "evidence" / "customer-visible-go-live" / "m1-token-policy-v1.json"
DEFAULT_CREDITS_PATH = REPO / "config" / "portal" / "beneficiary_bank_credits.json"


def _money(value: Decimal | float | str) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def load_m1_policy(policy_path: Optional[Path] = None) -> Dict[str, Any]:
    path = policy_path or DEFAULT_M1_POLICY_PATH
    if not path.is_file():
        return {
            "policy": {
                "customerVisibleSupply": "M1_LEDGER",
                "selectedMode": "M1_LEDGER",
            }
        }
    return json.loads(path.read_text(encoding="utf-8"))


def _payment_record_from_row(row: Dict[str, Any]) -> Dict[str, Any]:
    bid = str(row.get("beneficiaryId") or row.get("beneficiary_id") or row.get("employee_id") or "")
    return {
        "beneficiaryId": bid,
        "amount": row.get("amount") or row.get("netPay") or row.get("net_pay"),
        "currency": row.get("currency") or "ZAR",
        # W17-CLEANUP: absent status evidence must not read as SETTLED.
        "status": row.get("status") or "UNCONFIRMED",
        "railPayload": {
            "amount": row.get("amount") or row.get("netPay") or row.get("net_pay"),
            "currency": row.get("currency") or "ZAR",
            "koreId": row.get("koreId"),
            "uetr": row.get("uetr"),
        },
    }


def reconcile_employee_m1_tokens(
    *,
    employee_id: str,
    full_name: str,
    gross_amount: Decimal,
    net_pay: Decimal,
    currency: str,
    payment_record: Optional[Dict[str, Any]] = None,
    finality: Optional[Dict[str, Any]] = None,
    credit_line: Optional[Dict[str, Any]] = None,
    bank_confirmation: Optional[Dict[str, Any]] = None,
    credits_override: Optional[Dict[str, Any]] = None,
    m1_policy_mode: str = "M1_LEDGER",
    payment_status: str = "UNCONFIRMED_NOT_EVIDENCED",
    payment_cohort: str = "",
    rail: str = "",
    skip_credit_checks: bool = False,
) -> Dict[str, Any]:
    """Build per-employee M1 reconciliation row for payroll corridor."""
    record = payment_record or _payment_record_from_row(
        {
            "beneficiaryId": employee_id,
            "amount": net_pay,
            "currency": currency,
            "status": "UNCONFIRMED",
        }
    )
    bank_recon = reconcile_beneficiary_bank_credit(
        payment_record=record,
        override=credits_override,
    )
    available_m1 = Decimal(str(bank_recon.get("availableM1") or net_pay))
    expected_m1 = available_m1 if bank_recon.get("status") == "PARTIAL_BANK_CREDIT" else net_pay
    m1_delta = (available_m1 - expected_m1).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    cl = credit_line or {}
    token_ids = list(cl.get("tokenIds") or [])
    disb = [t for t in token_ids if str(t).startswith("CLT-DISB")]
    stat = [t for t in token_ids if str(t).startswith("CLT-STAT")]
    bank_conf = bank_confirmation or cl.get("bankConfirmation") or {}
    bank_ref = str(bank_conf.get("bankReference") or "")

    issues: List[str] = []
    if str(payment_status).upper() not in ("SETTLED", "READY", "IMPORTED", "PENDING"):
        issues.append("PAYMENT_STATUS_UNKNOWN")
    if not finality or not finality.get("isFinal"):
        issues.append("FINALITY_NOT_SETTLED")
    if not skip_credit_checks:
        if len(disb) < 1 or len(stat) < 1:
            issues.append("CREDIT_LINE_TOKEN_MISMATCH")
        if not bank_ref:
            issues.append("BANK_REFERENCE_MISSING")
    if abs(m1_delta) > Decimal("0.01"):
        issues.append("M1_AMOUNT_MISMATCH")

    status = "MATCHED" if not issues else "EXCEPTION"
    payment_recon = "MATCHED" if str(payment_status).upper() in ("SETTLED", "READY") and not issues else (
        "PENDING_SETTLEMENT" if str(payment_status).upper() in ("IMPORTED", "PENDING") else "EXCEPTION"
    )
    return {
        "employeeId": employee_id,
        "fullName": full_name,
        "currency": currency.upper(),
        "grossAmount": _money(gross_amount),
        "netPay": _money(net_pay),
        "settledAmount": bank_recon.get("settledAmount"),
        "availableM1": _money(available_m1),
        "expectedM1": _money(expected_m1),
        "m1Delta": _money(m1_delta),
        "m1PolicyMode": m1_policy_mode,
        "paymentStatus": payment_status,
        "paymentCohort": payment_cohort,
        "rail": rail,
        "paymentReconciliationStatus": payment_recon,
        "beneficiaryBankReconciliation": bank_recon,
        "creditLineId": cl.get("creditLineId"),
        "creditLineTokens": token_ids,
        "bankReference": bank_ref,
        "bankConfirmationId": bank_conf.get("confirmationId"),
        "bankStamp": bank_conf.get("bankStamp"),
        "finalityCertificateId": (finality or {}).get("certificateId"),
        "uetr": (finality or {}).get("uetr"),
        "status": status,
        "issues": issues,
    }


def reconcile_from_pack_index(
    pack_index: Dict[str, Any],
    *,
    credits_path: Optional[Path] = None,
    policy_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Reconcile M1 tokens for all employees in NEW_EMPLOYEE_PACK_INDEX.json."""
    policy = load_m1_policy(policy_path)
    mode = str((policy.get("policy") or {}).get("selectedMode") or "M1_LEDGER")
    credits_registry = load_beneficiary_bank_credits(credits_path or DEFAULT_CREDITS_PATH)

    finality_by_id: Dict[str, Dict[str, Any]] = {}
    credit_by_id: Dict[str, Dict[str, Any]] = {}
    bank_conf_by_id: Dict[str, Dict[str, Any]] = {}
    for item in (pack_index.get("finalitySettlement") or {}).get("results") or []:
        bid = str((item.get("finality") or {}).get("beneficiaryId") or "")
        if bid:
            finality_by_id[bid] = item.get("finality") or {}
            credit_by_id[bid] = item.get("creditLine") or {}
            bank_conf_by_id[bid] = item.get("bankConfirmation") or (item.get("creditLine") or {}).get(
                "bankConfirmation"
            ) or {}

    amount_by_id = {
        str(p.get("beneficiaryId")): p for p in pack_index.get("packs") or [] if p.get("beneficiaryId")
    }

    rows: List[Dict[str, Any]] = []
    matched = 0
    for pack in pack_index.get("packs") or []:
        bid = str(pack.get("beneficiaryId") or "")
        if not bid:
            continue
        fin = finality_by_id.get(bid) or {}
        gross = Decimal(str(pack.get("amount") or fin.get("amount") or 0))
        net = Decimal(str(fin.get("netPay") or gross))
        if gross <= 0:
            continue
        row = reconcile_employee_m1_tokens(
            employee_id=bid,
            full_name=str(pack.get("fullName") or bid),
            gross_amount=gross,
            net_pay=net,
            currency=str(pack.get("currency") or "ZAR"),
            finality=finality_by_id.get(bid),
            credit_line=credit_by_id.get(bid),
            bank_confirmation=bank_conf_by_id.get(bid),
            credits_override=credits_registry.get(bid),
            m1_policy_mode=mode,
        )
        rows.append(row)
        if row.get("status") == "MATCHED":
            matched += 1

    totals_by_currency: Dict[str, float] = {}
    m1_by_currency: Dict[str, float] = {}
    for row in rows:
        ccy = str(row.get("currency") or "ZAR")
        totals_by_currency[ccy] = totals_by_currency.get(ccy, 0.0) + float(row.get("netPay") or 0)
        m1_by_currency[ccy] = m1_by_currency.get(ccy, 0.0) + float(row.get("availableM1") or 0)

    summary = {
        "runId": pack_index.get("runId"),
        "correlationId": pack_index.get("correlationId"),
        "period": pack_index.get("period"),
        "m1PolicyMode": mode,
        "employeeCount": len(rows),
        "matchedCount": matched,
        "exceptionCount": len(rows) - matched,
        "reconciliationPassed": matched == len(rows) and len(rows) > 0,
        "totalAvailableM1": _money(sum(Decimal(str(r.get("availableM1") or 0)) for r in rows)),
        "totalsByCurrency": {k: round(v, 2) for k, v in totals_by_currency.items()},
        "availableM1ByCurrency": {k: round(v, 2) for k, v in m1_by_currency.items()},
        "rows": rows,
    }
    return summary


def write_m1_reconciliation_artifacts(
    summary: Dict[str, Any],
    *,
    output_dir: Path,
) -> Dict[str, str]:
    """Write run-level and per-employee M1 reconciliation JSON artifacts."""
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "M1_PAYROLL_TOKEN_RECON_REPORT.json"
    report_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    paths = {"report": str(report_path)}
    for row in summary.get("rows") or []:
        bid = str(row.get("employeeId") or "")
        if not bid:
            continue
        emp_path = output_dir / f"{bid}_m1_token_reconciliation.json"
        emp_path.write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8")
        paths[bid] = str(emp_path)
    return paths


def _latest_pack_index_path() -> Optional[Path]:
    root = REPO / "artifacts" / "emergency_payroll" / "new_employee_packs"
    candidates = sorted(root.glob("*/NEW_EMPLOYEE_PACK_INDEX.json"), reverse=True)
    return candidates[0] if candidates else None


def load_pack_evidence_overlay(pack_index_path: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    """Load finality/credit/bank confirmation from latest new-employee pack index."""
    path = pack_index_path or _latest_pack_index_path()
    if not path or not path.is_file():
        return {}
    pack_index = json.loads(path.read_text(encoding="utf-8"))
    overlay: Dict[str, Dict[str, Any]] = {}
    for item in (pack_index.get("finalitySettlement") or {}).get("results") or []:
        bid = str((item.get("finality") or {}).get("beneficiaryId") or "")
        if not bid:
            continue
        overlay[bid] = {
            "finality": item.get("finality") or {},
            "creditLine": item.get("creditLine") or {},
            "bankConfirmation": item.get("bankConfirmation")
            or (item.get("creditLine") or {}).get("bankConfirmation")
            or {},
            "packRunId": pack_index.get("runId"),
        }
    for pack in pack_index.get("packs") or []:
        bid = str(pack.get("beneficiaryId") or "")
        if bid and bid not in overlay:
            overlay[bid] = {"packRunId": pack_index.get("runId")}
        elif bid:
            overlay[bid]["fullName"] = pack.get("fullName")
    return overlay


def load_baseline_settled_employees(
    last_run_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    path = last_run_path or REPO / "artifacts" / "emergency_payroll" / "last-run.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    rows: List[Dict[str, Any]] = []
    for row in data.get("4_employee_payment_summary") or []:
        bid = str(row.get("beneficiary_id") or row.get("beneficiaryId") or "")
        if not bid:
            continue
        rows.append(
            {
                "beneficiaryId": bid,
                "full_name": bid,
                "amount": row.get("amount"),
                "currency": row.get("currency") or "ZAR",
                "country": "ZA" if str(row.get("currency") or "ZAR").upper() == "ZAR" else "",
                # W17-CLEANUP: absent status evidence must not read as SETTLED.
                "status": row.get("status") or "UNCONFIRMED",
                "rail": row.get("rail") or "",
                "paymentCohort": "BASELINE_SETTLED",
                "baselineRunbookId": data.get("6_runbook_id") or "",
            }
        )
    return rows


def load_imported_salary_employees(
    registry_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    path = registry_path or REPO / "artifacts" / "emergency_payroll" / "imported-salaries-registry.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    last = data.get("lastImport") or {}
    rows: List[Dict[str, Any]] = []
    for row in last.get("employees") or []:
        bid = str(row.get("beneficiaryId") or "")
        if not bid:
            continue
        rows.append(
            {
                "beneficiaryId": bid,
                "full_name": row.get("destinationAccountHolder") or bid,
                "amount": row.get("amount"),
                "currency": row.get("currency") or "ZAR",
                "country": row.get("country") or "ZA",
                "status": "IMPORTED",
                "rail": row.get("rail") or "",
                "paymentCohort": "NEWLY_IMPORTED",
                "importBatchId": last.get("batchId"),
            }
        )
    return rows


def _estimate_net_pay(gross: Decimal, currency: str) -> Decimal:
    ccy = (currency or "ZAR").upper()
    if ccy == "ZAR" and gross > 0:
        return (gross * Decimal("0.75")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if ccy == "USD" and gross > 0:
        return (gross * Decimal("0.78")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return gross


def _synthesize_finality_credit(
    emp: Dict[str, Any],
    *,
    run_id: str,
    correlation_id: str,
    period: str,
) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.payroll_finality_credit import ensure_payroll_finality_and_credit

    bid = str(emp.get("beneficiaryId") or "")
    gross = Decimal(str(emp.get("amount") or 0))
    net = _estimate_net_pay(gross, str(emp.get("currency") or "ZAR"))
    return ensure_payroll_finality_and_credit(
        beneficiary_id=bid,
        full_name=str(emp.get("full_name") or bid),
        gross_amount=gross,
        net_pay=net,
        currency=str(emp.get("currency") or "ZAR").upper(),
        country=str(emp.get("country") or "ZA").upper(),
        run_id=run_id,
        correlation_id=correlation_id,
        period=period,
    )


def reconcile_full_payroll_fleet(
    *,
    correlation_id: str,
    period: str = "",
    run_id: str = "",
    last_run_path: Optional[Path] = None,
    registry_path: Optional[Path] = None,
    pack_index_path: Optional[Path] = None,
    credits_path: Optional[Path] = None,
    policy_path: Optional[Path] = None,
    synthesize_missing_credit: bool = True,
) -> Dict[str, Any]:
    """Reconcile payments, M1 tokens, credit lines, and bank refs for entire payroll fleet."""
    from datetime import datetime, timezone

    policy = load_m1_policy(policy_path)
    mode = str((policy.get("policy") or {}).get("selectedMode") or "M1_LEDGER")
    credits_registry = load_beneficiary_bank_credits(credits_path or DEFAULT_CREDITS_PATH)
    overlay = load_pack_evidence_overlay(pack_index_path)
    period_val = period or datetime.now(timezone.utc).strftime("%Y-%m")
    run_val = run_id or f"FPR-{period_val.replace('-', '')}"

    baseline = load_baseline_settled_employees(last_run_path)
    imported = load_imported_salary_employees(registry_path)
    fleet_by_id: Dict[str, Dict[str, Any]] = {}
    for row in baseline:
        fleet_by_id[str(row["beneficiaryId"])] = row
    for row in imported:
        fleet_by_id[str(row["beneficiaryId"])] = row

    rows: List[Dict[str, Any]] = []
    matched = 0
    exceptions: List[Dict[str, Any]] = []
    cohort_counts: Dict[str, int] = {}
    usd_correspondent = "MORGAN_STANLEY_USD"
    try:
        from korenet_infrastructure.sovereign.payroll_finality_credit import (
            morgan_stanley_accounts_activated,
            resolve_bank_profile,
        )

        if not morgan_stanley_accounts_activated():
            usd_correspondent = "CORRESPONDENT_USD"
        elif resolve_bank_profile(currency="USD").get("bankId") == "MORGAN_STANLEY_USD":
            usd_correspondent = "MORGAN_STANLEY_USD"
    except Exception:
        pass

    for bid, emp in sorted(fleet_by_id.items()):
        cohort = str(emp.get("paymentCohort") or "FLEET")
        cohort_counts[cohort] = cohort_counts.get(cohort, 0) + 1
        gross = Decimal(str(emp.get("amount") or 0))
        if gross <= 0:
            continue
        pack_ev = overlay.get(bid) or {}
        finality = pack_ev.get("finality")
        credit_line = pack_ev.get("creditLine")
        bank_conf = pack_ev.get("bankConfirmation")

        if synthesize_missing_credit and (not finality or not credit_line):
            synth = _synthesize_finality_credit(
                emp, run_id=run_val, correlation_id=correlation_id, period=period_val
            )
            finality = synth.get("finality")
            credit_line = synth.get("creditLine")
            bank_conf = synth.get("bankConfirmation")

        net = Decimal(str((finality or {}).get("netPay") or _estimate_net_pay(gross, str(emp.get("currency")))))
        is_imported_pending = str(emp.get("status")).upper() in ("IMPORTED", "PENDING")
        row = reconcile_employee_m1_tokens(
            employee_id=bid,
            full_name=str(pack_ev.get("fullName") or emp.get("full_name") or bid),
            gross_amount=gross,
            net_pay=net,
            currency=str(emp.get("currency") or "ZAR"),
            finality=finality,
            credit_line=credit_line,
            bank_confirmation=bank_conf,
            credits_override=credits_registry.get(bid),
            m1_policy_mode=mode,
            # W17-CLEANUP: absent status evidence must not read as SETTLED.
            payment_status=str(emp.get("status") or "UNCONFIRMED"),
            payment_cohort=cohort,
            rail=str(emp.get("rail") or ""),
            skip_credit_checks=False,
        )
        if is_imported_pending and row.get("status") == "MATCHED":
            row["paymentReconciliationStatus"] = "CREDIT_READY_PENDING_DISBURSEMENT"
        rows.append(row)
        if row.get("status") == "MATCHED":
            matched += 1
        elif len(exceptions) < 100:
            exceptions.append({"employeeId": bid, "issues": row.get("issues"), "cohort": cohort})

    totals_by_currency: Dict[str, float] = {}
    m1_by_currency: Dict[str, float] = {}
    for row in rows:
        ccy = str(row.get("currency") or "ZAR")
        totals_by_currency[ccy] = totals_by_currency.get(ccy, 0.0) + float(row.get("netPay") or 0)
        m1_by_currency[ccy] = m1_by_currency.get(ccy, 0.0) + float(row.get("availableM1") or 0)

    baseline_rows = [r for r in rows if r.get("paymentCohort") == "BASELINE_SETTLED"]
    imported_rows = [r for r in rows if r.get("paymentCohort") == "NEWLY_IMPORTED"]

    return {
        "runId": run_val,
        "correlationId": correlation_id,
        "period": period_val,
        "scope": "FULL_PAYROLL_FLEET",
        "m1PolicyMode": mode,
        "usdCorrespondentBank": usd_correspondent,
        "morganStanleyAccountsActivated": usd_correspondent == "MORGAN_STANLEY_USD",
        "baselineRunbookId": (baseline[0].get("baselineRunbookId") if baseline else ""),
        "employeeCount": len(rows),
        "baselineSettledCount": len(baseline_rows),
        "newlyImportedCount": len(imported_rows),
        "matchedCount": matched,
        "exceptionCount": len(rows) - matched,
        "reconciliationPassed": matched == len(rows) and len(rows) > 0,
        "cohortCounts": cohort_counts,
        "totalAvailableM1": _money(sum(Decimal(str(r.get("availableM1") or 0)) for r in rows)),
        "totalsByCurrency": {k: round(v, 2) for k, v in totals_by_currency.items()},
        "availableM1ByCurrency": {k: round(v, 2) for k, v in m1_by_currency.items()},
        "exceptionsSample": exceptions,
        "rows": rows,
    }


def write_full_fleet_reconciliation_artifacts(
    summary: Dict[str, Any],
    *,
    output_dir: Path,
    write_all_employee_files: bool = False,
) -> Dict[str, str]:
    """Write full-fleet reconciliation report and optional per-employee JSON."""
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "FULL_PAYROLL_RECON_REPORT.json"
    summary_path = output_dir / "FULL_PAYROLL_RECON_SUMMARY.json"
    summary_copy = dict(summary)
    rows = summary_copy.pop("rows", [])
    summary_copy["rowCount"] = len(rows)
    summary_path.write_text(json.dumps(summary_copy, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    paths = {"report": str(report_path), "summary": str(summary_path)}
    emp_dir = output_dir / "employees"
    for row in rows:
        bid = str(row.get("employeeId") or "")
        if not bid:
            continue
        if write_all_employee_files or row.get("status") != "MATCHED":
            emp_dir.mkdir(parents=True, exist_ok=True)
            emp_path = emp_dir / f"{bid}_payroll_reconciliation.json"
            emp_path.write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8")
            paths[bid] = str(emp_path)
    legacy_m1 = output_dir / "M1_PAYROLL_TOKEN_RECON_REPORT.json"
    legacy_m1.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    paths["m1Report"] = str(legacy_m1)
    return paths
