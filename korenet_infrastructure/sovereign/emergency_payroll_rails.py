# -*- coding: utf-8 -*-
"""Emergency payroll rail routing: PASA (ZA node crossing) and SWIFT_MX (international)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple
from korenet_infrastructure.uetr import canonical_uetr


def payroll_execution_dates() -> Dict[str, str]:
    """Value and execution dates for payroll — always today (UTC calendar date)."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return {
        "valueDate": today,
        "executionDate": today,
        "intrBkSttlmDt": today,
        "settlementCycle": "T+0",
    }


def payroll_charge_instruction() -> Dict[str, Any]:
    """Sender pays all charges; beneficiary receives full instructed amount."""
    return {
        "chargeBearer": "DEBT",
        "feeBearer": "OUR",
        "chargesPaidBy": "SENDER",
        "senderPaysFullValue": True,
    }

# SA local ZAR payroll: PASA clearing for hub/corridor node crossing and domestic disbursement.
RAIL_PASA = "PASA"
# Legacy SAMOS RTGS path — explicit hint only; default ZA rail is PASA.
RAIL_SAMOS_RTGS = "SAMOS_RTGS"
# Backward-compatible alias used by batch refs and older evidence packs.
RAIL_PASA_199 = RAIL_PASA
RAIL_SWIFT_MX = "SWIFT_MX"
RAIL_IBAN_AMD = "IBAN_AMD"
ZA_COUNTRY_CODES = frozenset({"ZA", "ZAF", "SOUTH AFRICA", "SOUTH AFRICA REPUBLIC"})
_SSI_REF_PREFIXES = ("KORE-", "SSI-", "NOSTRO-", "VAULT-")


def is_za_domestic_rail(rail: str) -> bool:
    """True when rail is the South African local payroll execution path."""
    return str(rail or "").strip().upper() in {
        RAIL_PASA,
        RAIL_SAMOS_RTGS,
        "PASA_199",
        "PASA_EFT",
        "RTGS",
        "RTGS_SAMOS",
    }


def _looks_like_ssi_ref(value: str) -> bool:
    raw = (value or "").strip().upper()
    return any(raw.startswith(p) for p in _SSI_REF_PREFIXES)


def resolve_payroll_destination_account(emp: Dict[str, Any]) -> str:
    """
    Resolve beneficiary account for payroll disbursement.

    Never treat SSI/vault refs as destination accounts — Stanbic Uganda (and peers)
    otherwise credit the default local-currency (UGX) nostro for the customer.
    """
    ccy = str(emp.get("currency", "USD")).strip().upper()
    iban = resolve_employee_iban(emp)
    if iban and ccy not in ("ZAR", "UGX"):
        return iban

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


def resolve_payroll_source_account(
    emp: Dict[str, Any],
    *,
    source_account_number: str = "",
    source_ssi: str = "",
) -> tuple[str, str]:
    """Return (display_account, ssi_ref) for treasury debit side."""
    acct = str(source_account_number or "").strip()
    ssi = str(source_ssi or "").strip()
    if acct and not _looks_like_ssi_ref(acct):
        return acct, ssi or acct
    if ssi:
        return ssi, ssi
    return "", ""


def resolve_employee_iban(emp: Dict[str, Any]) -> str:
    """Resolve beneficiary IBAN from roster fields."""
    for key in ("iban", "destinationIban", "beneficiaryIban", "destinationAccountNumber"):
        raw = str(emp.get(key, "")).replace(" ", "").upper()
        if len(raw) >= 15 and raw[:2].isalpha() and raw[2:4].isdigit():
            return raw
    return ""


def employee_has_iban(emp: Dict[str, Any]) -> bool:
    return bool(resolve_employee_iban(emp))


def is_south_african(emp: Dict[str, Any]) -> bool:
    country = str(emp.get("country", "")).strip().upper()
    if country in ZA_COUNTRY_CODES:
        return True
    currency = str(emp.get("currency", "")).strip().upper()
    return currency == "ZAR" and not str(emp.get("bic", "")).strip()


def resolve_payroll_rail(emp: Dict[str, Any]) -> str:
    """Resolve execution rail from roster hint, currency, or country."""
    hint = str(emp.get("rail", "")).strip().upper().replace(".", "").replace(" ", "").replace("_", "")
    channel = str(emp.get("deliveryChannel", "")).strip().upper().replace("_", "")
    if hint in {"IBANAMD", "IBAN"} or channel == "IBANAMD":
        return RAIL_IBAN_AMD
    if str(emp.get("currency", "")).strip().upper() == "AMD":
        return RAIL_IBAN_AMD
    if hint in {"PACS008", "SWIFTMX", "SWIFT", "INTL", "INTERNATIONAL"}:
        return RAIL_SWIFT_MX
    if hint in {
        "SAMOSRTGS",
        "SAMOS",
        "RTGS",
        "RTGSSAMOS",
    }:
        return RAIL_SAMOS_RTGS
    if hint in {
        "PASA199",
        "PASA",
        "PASAEFT",
        "EFT",
        "DOMESTIC",
        "ZA",
    }:
        return RAIL_PASA
    return RAIL_PASA if is_south_african(emp) else RAIL_SWIFT_MX


def split_roster_by_rail(roster: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    za, intl, _iban = split_roster_by_channel(roster)
    return za, intl


def split_roster_by_channel(
    roster: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    za: List[Dict[str, Any]] = []
    intl: List[Dict[str, Any]] = []
    iban_amd: List[Dict[str, Any]] = []
    for emp in roster.get("employees", []):
        rail = resolve_payroll_rail(emp)
        if rail == RAIL_IBAN_AMD:
            iban_amd.append(emp)
        elif is_za_domestic_rail(rail):
            za.append(emp)
        else:
            intl.append(emp)
    return za, intl, iban_amd


def build_pasa_payload(
    emp: Dict[str, Any],
    batch_ref: str,
    runbook_id: str,
    *,
    source_account: str,
    source_holder: str,
    source_ssi: str,
    source_bic: str,
    source_branch: str = "250655",
    crossing_type: str = "INTER_BANK",
) -> Dict[str, Any]:
    """Build PASA node-desk payload for SA domestic / hub-corridor crossing."""
    bid = str(emp.get("beneficiaryId", ""))
    dest_bic = str(emp.get("bic") or "").strip()
    dates = payroll_execution_dates()
    return {
        **dates,
        **payroll_charge_instruction(),
        "amount": float(emp.get("amount", 0)),
        "currency": "ZAR",
        "transferType": "PASA_EFT",
        "paymentType": "PASA",
        "settlementMethod": "PASA",
        "clearingSystem": "PASA",
        "network": "PASA",
        "rail": RAIL_PASA,
        "crossingType": crossing_type,
        "sourceBankBic": source_bic,
        "sourceAccountNumber": source_account,
        "sourceAccountHolder": source_holder,
        "sourceBankName": "First National Bank",
        "sourceSwiftCode": source_bic,
        "sourceBranchCode": source_branch,
        "sourceSsiRef": source_ssi,
        "destinationAccountNumber": emp.get("destinationAccountNumber"),
        "destinationAccountHolder": emp.get("destinationAccountHolder") or "",
        # W9: no fabricated bank-name default — empty stays empty.
        "destinationBankName": emp.get("destinationBankName") or "",
        "destinationSwiftCode": dest_bic,
        "destinationBankBic": dest_bic,
        "destinationBranchCode": emp.get("destinationBranchCode") or emp.get("bankBranch"),
        "ownReference": runbook_id,
        "recipientReference": f"PAYROLL-PASA-{bid}",
        "batchReference": batch_ref,
        "orchestratorWorkflowId": runbook_id,
        "koreId": f"EPR-{runbook_id}-{bid}",
        "uetr": canonical_uetr(emp.get("uetr") or ""),
        "messageId": f"PASA-{batch_ref}-{bid}",
    }


def build_hub_to_corridor_pasa_payload(
    *,
    runbook_id: str,
    settlement_id: str,
    amount_zar: float,
    sender_bic: str,
    receiver_bic: str,
    source_account: str = "",
    destination_account: str = "",
) -> Dict[str, Any]:
    """PASA crossing payload for FNB hub -> Standard Bank corridor prefund."""
    dates = payroll_execution_dates()
    return {
        **dates,
        **payroll_charge_instruction(),
        "koreId": settlement_id or runbook_id,
        "uetr": runbook_id,
        "amount": float(amount_zar),
        "currency": "ZAR",
        "rail": RAIL_PASA,
        "transferType": "PASA_EFT",
        "crossingType": "HUB_TO_CORRIDOR",
        "sourceBankBic": sender_bic,
        "destinationBankBic": receiver_bic,
        "sourceAccountNumber": source_account,
        "destinationAccountNumber": destination_account,
        "ownReference": runbook_id,
        "batchReference": f"PASA-HUB-{runbook_id}",
        "messageId": f"PASA-HUB-{settlement_id or runbook_id}",
    }


def build_samos_rtgs_payload(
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
    """Build RTGS-over-SAMOS T+0 payload for local ZAR payroll disbursement."""
    bid = str(emp.get("beneficiaryId", ""))
    dest_bic = str(emp.get("bic") or "").strip()
    dates = payroll_execution_dates()
    return {
        **dates,
        **payroll_charge_instruction(),
        "amount": float(emp.get("amount", 0)),
        "currency": "ZAR",
        "transferType": "RTGS",
        "paymentType": "RTGS",
        "settlementMethod": "RTGS",
        "clearingSystem": "SAMOS",
        "network": "SAMOS",
        "rail": RAIL_SAMOS_RTGS,
        "sourceBankBic": source_bic,
        "sourceAccountNumber": source_account,
        "sourceAccountHolder": source_holder,
        "sourceBankName": "First National Bank",
        "sourceSwiftCode": source_bic,
        "sourceBranchCode": source_branch,
        "sourceSsiRef": source_ssi,
        "destinationAccountNumber": emp.get("destinationAccountNumber"),
        "destinationAccountHolder": emp.get("destinationAccountHolder") or "",
        "destinationBankName": emp.get("destinationBankName") or "",
        "destinationSwiftCode": dest_bic,
        "destinationBankBic": dest_bic,
        "destinationBranchCode": emp.get("destinationBranchCode") or emp.get("bankBranch"),
        "ownReference": runbook_id,
        "recipientReference": f"PAYROLL-RTGS-{bid}",
        "batchReference": batch_ref,
        "orchestratorWorkflowId": runbook_id,
    }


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
    """Backward-compatible alias for build_pasa_payload."""
    return build_pasa_payload(
        emp,
        batch_ref,
        runbook_id,
        source_account=source_account,
        source_holder=source_holder,
        source_ssi=source_ssi,
        source_bic=source_bic,
        source_branch=source_branch,
    )


def build_iban_amd_payload(
    emp: Dict[str, Any],
    batch_ref: str,
    runbook_id: str,
    *,
    source_account_number: str,
    source_holder: str,
    source_ssi: str,
    source_bic: str,
    source_iban: str = "",
) -> Dict[str, Any]:
    bid = str(emp.get("beneficiaryId", ""))
    iban = resolve_employee_iban(emp)
    uetr = canonical_uetr(emp.get("uetr") or "")
    return {
        "koreId": f"EPR-{runbook_id}-{bid}",
        "uetr": uetr,
        "amount": float(emp.get("amount", 0)),
        "currency": str(emp.get("currency", "AMD")).upper(),
        "deliveryChannel": "IBAN_AMD",
        "rail": RAIL_IBAN_AMD,
        "messageType": "pacs.008.001.08",
        "format": "IBAN_AMD",
        "senderBic": source_bic,
        "senderName": source_holder,
        "senderAccount": source_ssi,
        "senderAccountNumber": source_account_number,
        "senderIban": source_iban or None,
        "beneficiaryBic": emp.get("bic"),
        "beneficiaryName": emp.get("destinationAccountHolder") or "",
        "beneficiaryAccount": iban or resolve_payroll_destination_account(emp),
        "beneficiaryIban": iban,
        "batchReference": batch_ref,
        "ownReference": runbook_id,
        "recipientReference": f"PAYROLL-IBAN-AMD-{bid}",
        "generateMt103": True,
        "approvedExecution": True,
    }


def build_swift_mx_payload(
    emp: Dict[str, Any],
    batch_ref: str,
    runbook_id: str,
    *,
    source_holder: str,
    source_ssi: str,
    source_bic: str,
    source_account_number: str = "",
) -> Dict[str, Any]:
    bid = str(emp.get("beneficiaryId", ""))
    uetr = canonical_uetr(emp.get("uetr") or "")
    kore_id = f"EPR-{runbook_id}-{bid}"
    from_acct, from_ssi = resolve_payroll_source_account(
        emp, source_account_number=source_account_number, source_ssi=source_ssi
    )
    to_acct = resolve_payroll_destination_account(emp)
    dates = payroll_execution_dates()
    return {
        **dates,
        **payroll_charge_instruction(),
        "ChrgBr": "DEBT",
        "koreId": kore_id,
        "uetr": uetr,
        "amount": float(emp.get("amount", 0)),
        "currency": str(emp.get("currency", "USD")).upper(),
        "messageType": "pacs.008.001.08",
        "format": "SWIFT_MX",
        "rail": RAIL_SWIFT_MX,
        "senderBic": source_bic,
        "senderName": source_holder,
        "senderAccount": from_ssi or from_acct,
        "senderAccountNumber": from_acct,
        "beneficiaryBic": emp.get("bic"),
        "beneficiaryName": emp.get("destinationAccountHolder") or "",
        "beneficiaryAccount": to_acct,
        "beneficiaryAccountNumber": to_acct,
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
