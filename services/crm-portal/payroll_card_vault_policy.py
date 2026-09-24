from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any


_CANONICAL_KORE_ID = re.compile(
    r"^(?P<s1>[0-9]{6}(?P<ct>[0-9a-f]{2}))/"
    r"(?P<s2>[0-9a-f]{8})-(?P<ccc>[0-9a-f]{3})(?P<checksum>[0-9a-f])-"
    r"(?P<s4>[0-9a-f]{4})-(?P<s5>[0-9a-f]{4})-(?P<s6>[0-9a-f]{12})$"
)
_EMPLOYEE_IDENTITY_CT = frozenset({"07", "08", "09"})


def normalize_employee_kore_id(value: object) -> str:
    """Return a checksum-valid canonical KoreID for an employee identity."""
    kore_id = str(value or "").strip()
    if not kore_id:
        raise ValueError("employee KoreID is required")
    match = _CANONICAL_KORE_ID.fullmatch(kore_id)
    if not match:
        raise ValueError("employee KoreID must use canonical display format")
    datetime.strptime(match.group("s1")[:6], "%d%m%y")
    if match.group("ct") not in _EMPLOYEE_IDENTITY_CT:
        raise ValueError("employee KoreID must use identity CT 07, 08, or 09")
    payload = "".join(
        match.group(part) for part in ("s1", "s2", "ccc", "s4", "s5", "s6")
    )
    expected_checksum = 0
    for nibble in payload:
        expected_checksum ^= int(nibble, 16)
    if expected_checksum != int(match.group("checksum"), 16):
        raise ValueError("employee KoreID checksum is invalid")
    return kore_id


def resolve_payroll_source_account(
    currency: str,
    vault: Mapping[str, Any] | None,
    *,
    usd_fallback: str,
    default_fallback: str,
    is_ssi_ref: Callable[[str], bool],
) -> str:
    """Resolve payroll debit source, preferring the selected card-backed vault."""
    if vault:
        account_ref = str(vault.get("account_ref") or "").strip()
        if account_ref and not is_ssi_ref(account_ref):
            return account_ref
        vault_id = str(vault.get("vault_id") or "").strip()
        if vault_id:
            return vault_id

    if (currency or "USD").strip().upper() == "USD":
        return usd_fallback
    return default_fallback
