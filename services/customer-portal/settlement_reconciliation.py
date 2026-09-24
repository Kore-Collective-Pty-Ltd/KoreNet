"""Customer portal helpers for beneficiary bank credit reconciliation."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any


def _dec(value: Any) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def normalize_reconciliation(settlement: dict[str, Any]) -> dict[str, Any]:
    """Return reconciliation block with available M1 for portal display."""
    raw = settlement.get("reconciliation") or {}
    settled = _dec(raw.get("settled_amount") or settlement.get("amount") or 0)
    bank_credit = _dec(raw.get("beneficiary_bank_credit") or settled)
    outstanding = _dec(raw.get("outstanding_balance") or (settled - bank_credit))
    available_m1 = _dec(
        raw.get("available_m1") or outstanding if bank_credit < settled else settled
    )
    m1_reduced_by = _dec(
        raw.get("m1_reduced_by") or (bank_credit if bank_credit < settled else 0)
    )
    status = raw.get("status") or (
        "PARTIAL_BANK_CREDIT" if bank_credit < settled else "FULL_BANK_CREDIT"
    )
    currency = raw.get("currency") or settlement.get("currency") or "USD"
    return {
        "status": status,
        "settled_amount": float(settled),
        "beneficiary_bank_credit": float(bank_credit),
        "outstanding_balance": float(outstanding),
        "available_m1": float(available_m1),
        "m1_reduced_by": float(m1_reduced_by),
        "currency": currency,
        "beneficiary_account": raw.get("beneficiary_account"),
        "beneficiary_bic": raw.get("beneficiary_bic"),
        "bank_name": raw.get("bank_name"),
        "source": raw.get("source"),
        "evidence": raw.get("evidence"),
        "notes": raw.get("notes"),
        "uetr": raw.get("uetr") or settlement.get("uetr"),
        "is_partial": status == "PARTIAL_BANK_CREDIT",
    }


def enrich_settlement(settlement: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(settlement)
    enriched["reconciliation"] = normalize_reconciliation(settlement)
    return enriched


def enrich_settlements(settlements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [enrich_settlement(item) for item in settlements]
