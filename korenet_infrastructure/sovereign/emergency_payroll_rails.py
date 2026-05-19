# -*- coding: utf-8 -*-
"""Emergency payroll rail routing: PASA_199 (ZA via FNB) and SWIFT_MX (international)."""

from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Tuple

RAIL_PASA_199 = "PASA_199"
RAIL_SWIFT_MX = "SWIFT_MX"
ZA_COUNTRY_CODES = frozenset({"ZA", "ZAF", "SOUTH AFRICA", "SOUTH AFRICA REPUBLIC"})


def is_south_african(emp: Dict[str, Any]) -> bool:
    country = str(emp.get("country", "")).strip().upper()
    if country in ZA_COUNTRY_CODES:
        return True
    currency = str(emp.get("currency", "")).strip().upper()
    return currency == "ZAR" and not str(emp.get("bic", "")).strip()


def resolve_payroll_rail(emp: Dict[str, Any]) -> str:
    """Resolve execution rail from roster hint or country."""
    hint = str(emp.get("rail", "")).strip().upper().replace(".", "").replace(" ", "")
    if hint in {"PACS008", "PACS008", "SWIFTMX", "SWIFT", "INTL", "INTERNATIONAL"}:
        return RAIL_SWIFT_MX
    if hint in {"PASA199", "PASA", "EFT", "DOMESTIC", "ZA"}:
        return RAIL_PASA_199
    return RAIL_PASA_199 if is_south_african(emp) else RAIL_SWIFT_MX


def split_roster_by_rail(roster: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    za: List[Dict[str, Any]] = []
    intl: List[Dict[str, Any]] = []
    for emp in roster.get("employees", []):
        if resolve_payroll_rail(emp) == RAIL_PASA_199:
            za.append(emp)
        else:
            intl.append(emp)
    return za, intl


def build_pasa_199_payload(
    emp: Dict[str, Any],
    batch_ref: str,
    runbook_id: str,
    *,
    source_account: str,
    source_holder: str,
    source_ssi: str,
    source_bic: str,
    source_branch: str = "250655",
) -> Dict[str, Any]:
    bid = str(emp.get("beneficiaryId", ""))
    return {
        "amount": float(emp.get("amount", 0)),
        "currency": "ZAR",
        "transferType": "PASA_199",
        "settlementCycle": "T+0",
        "settlementMethod": "PASA",
        "rail": RAIL_PASA_199,
        "sourceAccountNumber": source_account,
        "sourceAccountHolder": source_holder,
        "sourceBankName": "First National Bank",
        "sourceSwiftCode": source_bic,
        "sourceBranchCode": source_branch,
        "sourceSsiRef": source_ssi,
        "destinationAccountNumber": emp.get("destinationAccountNumber"),
        "destinationAccountHolder": emp.get("destinationAccountHolder") or bid,
        "destinationBankName": emp.get("destinationBankName") or "Beneficiary Bank",
        "destinationSwiftCode": emp.get("bic"),
        "destinationBranchCode": emp.get("destinationBranchCode") or emp.get("bankBranch"),
        "ownReference": runbook_id,
        "recipientReference": f"PAYROLL-PASA-{bid}",
        "batchReference": batch_ref,
        "orchestratorWorkflowId": runbook_id,
    }


def build_swift_mx_payload(
    emp: Dict[str, Any],
    batch_ref: str,
    runbook_id: str,
    *,
    source_holder: str,
    source_ssi: str,
    source_bic: str,
) -> Dict[str, Any]:
    bid = str(emp.get("beneficiaryId", ""))
    uetr = str(emp.get("uetr") or uuid.uuid4())
    kore_id = f"EPR-{runbook_id}-{bid}"
    return {
        "koreId": kore_id,
        "uetr": uetr,
        "amount": float(emp.get("amount", 0)),
        "currency": str(emp.get("currency", "USD")).upper(),
        "messageType": "pacs.008.001.08",
        "format": "SWIFT_MX",
        "rail": RAIL_SWIFT_MX,
        "senderBic": source_bic,
        "senderName": source_holder,
        "senderAccount": source_ssi,
        "beneficiaryBic": emp.get("bic"),
        "beneficiaryName": emp.get("destinationAccountHolder") or bid,
        "beneficiaryAccount": emp.get("destinationAccountNumber") or emp.get("ssiRef"),
        "batchReference": batch_ref,
        "ownReference": runbook_id,
        "recipientReference": f"PAYROLL-SWIFT-{bid}",
    }


def batch_manifest(
    batch_ref: str,
    rail: str,
    employees: List[Dict[str, Any]],
    runbook_id: str,
) -> Dict[str, Any]:
    return {
        "batchReference": batch_ref,
        "rail": rail,
        "runbookId": runbook_id,
        "paymentCount": len(employees),
        "totalByCurrency": _totals_by_currency(employees),
        "beneficiaryIds": [str(e.get("beneficiaryId", "")) for e in employees],
    }


def totals_by_currency(employees: List[Dict[str, Any]]) -> Dict[str, float]:
    return _totals_by_currency(employees)


def _totals_by_currency(employees: List[Dict[str, Any]]) -> Dict[str, float]:
    totals: Dict[str, float] = {}
    for emp in employees:
        ccy = str(emp.get("currency", "ZAR")).upper()
        totals[ccy] = totals.get(ccy, 0.0) + float(emp.get("amount", 0))
    return totals
