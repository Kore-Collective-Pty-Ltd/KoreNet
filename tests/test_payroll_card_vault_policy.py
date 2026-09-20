from __future__ import annotations

import sys
from pathlib import Path


CRM_PORTAL = Path(__file__).resolve().parents[1] / "services" / "crm-portal"
sys.path.insert(0, str(CRM_PORTAL))

import pytest

from payroll_card_vault_policy import (
    normalize_employee_kore_id,
    resolve_payroll_source_account,
)


def _is_ssi_ref(value: str) -> bool:
    return value.startswith("SSI-")


def test_card_vault_id_overrides_legacy_usd_source() -> None:
    source = resolve_payroll_source_account(
        "USD",
        {"vault_id": "VLT-CARD-001"},
        usd_fallback="LEGACY-USD",
        default_fallback="LEGACY-OTHER",
        is_ssi_ref=_is_ssi_ref,
    )

    assert source == "VLT-CARD-001"


def test_card_vault_account_reference_is_preferred() -> None:
    source = resolve_payroll_source_account(
        "ZAR",
        {"account_ref": "CARD-VAULT-ACCOUNT", "vault_id": "VLT-CARD-001"},
        usd_fallback="LEGACY-USD",
        default_fallback="LEGACY-OTHER",
        is_ssi_ref=_is_ssi_ref,
    )

    assert source == "CARD-VAULT-ACCOUNT"


def test_legacy_source_is_used_only_without_a_selected_vault() -> None:
    source = resolve_payroll_source_account(
        "USD",
        None,
        usd_fallback="LEGACY-USD",
        default_fallback="LEGACY-OTHER",
        is_ssi_ref=_is_ssi_ref,
    )

    assert source == "LEGACY-USD"


def test_employee_kore_id_is_required_and_preserved() -> None:
    canonical = "30072608/01140001-3486-abcd-1234-0123456789ab"
    assert normalize_employee_kore_id(f" {canonical} ") == canonical

    with pytest.raises(ValueError, match="employee KoreID is required"):
        normalize_employee_kore_id("")


def test_employee_kore_id_rejects_legacy_alias_and_non_identity_type() -> None:
    with pytest.raises(ValueError, match="canonical display format"):
        normalize_employee_kore_id("KID-EMP-001")

    with pytest.raises(ValueError, match="identity CT"):
        normalize_employee_kore_id(
            "19122522/01140013-2c6b-0a1b-0402-789aa5d38183"
        )


def test_employee_kore_id_rejects_invalid_checksum() -> None:
    with pytest.raises(ValueError, match="checksum is invalid"):
        normalize_employee_kore_id(
            "30072608/01140001-3487-abcd-1234-0123456789ab"
        )


def _employee_kore_id_with_date(date: str) -> str:
    payload = date + "08" + "01140001" + "348" + "abcd" + "1234" + "0123456789ab"
    checksum = 0
    for nibble in payload:
        checksum ^= int(nibble, 16)
    return f"{date}08/01140001-348{checksum:x}-abcd-1234-0123456789ab"


@pytest.mark.parametrize("date", ["302706", "310426", "290225", "000126"])
def test_employee_kore_id_rejects_impossible_calendar_dates(date):
    with pytest.raises(ValueError):
        normalize_employee_kore_id(_employee_kore_id_with_date(date))


def test_employee_kore_id_preserves_valid_leap_date():
    identifier = _employee_kore_id_with_date("290224")
    assert normalize_employee_kore_id(identifier) == identifier
