# -*- coding: utf-8 -*-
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
        "status": row.get("status") or "SETTLED",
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
) -> Dict[str, Any]:
    """Build per-employee M1 reconciliation row for payroll corridor."""
    record = payment_record or _payment_record_from_row(
        {
            "beneficiaryId": employee_id,
            "amount": net_pay,
            "currency": currency,
            "status": "SETTLED",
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
    if not finality or not finality.get("isFinal"):
        issues.append("FINALITY_NOT_SETTLED")
    if len(disb) < 1 or len(stat) < 1:
        issues.append("CREDIT_LINE_TOKEN_MISMATCH")
    if not bank_ref:
        issues.append("BANK_REFERENCE_MISSING")
    if abs(m1_delta) > Decimal("0.01"):
        issues.append("M1_AMOUNT_MISMATCH")

    status = "MATCHED" if not issues else "EXCEPTION"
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
