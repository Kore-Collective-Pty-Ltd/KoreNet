"""Enhancement #7 — Structured Beneficiary / Address Validation.

Enforces upstream data quality on payment instructions so ISO 20022 structured
(and hybrid) beneficiary + postal-address requirements are met before a flow is
ever created. Fail-closed at the boundary: a payment cannot be built from a
beneficiary that fails hard validation.

Checks (hard = error, soft = warning):
  * name present (hard)
  * account: IBAN mod-97 when it looks like an IBAN, else non-empty (hard)
  * agent BIC: ISO 9362 shape when supplied (hard if malformed)
  * address: structured readiness — country ISO-3166-1 alpha-2 + town (hard);
    street / building / postcode (soft, recommended for structured);
  * hybrid address (structured + free-text adrLine) allowed and flagged.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

_BIC_RE = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")
_IBAN_RE = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{10,30}$")
_ISO2_RE = re.compile(r"^[A-Z]{2}$")


@dataclass
class PostalAddress:
    country: str = ""
    town_name: str = ""
    street_name: str = ""
    building_number: str = ""
    post_code: str = ""
    address_lines: List[str] = field(default_factory=list)  # hybrid free-text

    @property
    def is_hybrid(self) -> bool:
        structured = any([self.town_name, self.street_name, self.building_number, self.post_code])
        return bool(self.address_lines) and structured

    def to_dict(self) -> dict:
        return {
            "country": self.country,
            "town_name": self.town_name,
            "street_name": self.street_name,
            "building_number": self.building_number,
            "post_code": self.post_code,
            "address_lines": list(self.address_lines),
            "is_hybrid": self.is_hybrid,
        }


@dataclass
class Beneficiary:
    name: str
    account: str
    agent_bic: str = ""
    address: PostalAddress = field(default_factory=PostalAddress)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "account": self.account,
            "agent_bic": self.agent_bic,
            "address": self.address.to_dict(),
        }


@dataclass
class ValidationReport:
    valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    normalized: Optional[dict] = None

    def to_dict(self) -> dict:
        return {
            "valid": self.valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "normalized": self.normalized,
        }


def iban_is_valid(candidate: str) -> bool:
    """ISO 13616 mod-97 check (candidate already stripped/upper-cased)."""
    s = candidate.replace(" ", "").upper()
    if not _IBAN_RE.match(s):
        return False
    rearranged = s[4:] + s[:4]
    digits = "".join(str(int(ch, 36)) if ch.isalpha() else ch for ch in rearranged)
    try:
        return int(digits) % 97 == 1
    except ValueError:
        return False


def _looks_like_iban(account: str) -> bool:
    s = account.replace(" ", "").upper()
    return bool(re.match(r"^[A-Z]{2}[0-9]{2}", s))


class BeneficiaryValidator:
    def __init__(self, *, require_structured_address: bool = True) -> None:
        self._require_structured = require_structured_address

    def validate(self, beneficiary: Beneficiary) -> ValidationReport:
        errors: List[str] = []
        warnings: List[str] = []

        name = (beneficiary.name or "").strip()
        if not name:
            errors.append("beneficiary name is required")

        account = (beneficiary.account or "").replace(" ", "").upper()
        if not account:
            errors.append("beneficiary account is required")
        elif _looks_like_iban(account) and not iban_is_valid(account):
            errors.append(f"account '{account}' fails IBAN mod-97 validation")

        bic = (beneficiary.agent_bic or "").strip().upper()
        if bic and not _BIC_RE.match(bic):
            errors.append(f"agent BIC '{bic}' is not a valid ISO 9362 BIC")

        addr = beneficiary.address
        country = (addr.country or "").strip().upper()
        if self._require_structured:
            if not _ISO2_RE.match(country):
                errors.append("address country must be an ISO-3166-1 alpha-2 code")
            if not (addr.town_name or "").strip() and not addr.address_lines:
                errors.append("structured address requires townName (or hybrid address lines)")
            if not addr.street_name and not addr.address_lines:
                warnings.append("streetName recommended for structured address")
            if not addr.building_number and not addr.address_lines:
                warnings.append("buildingNumber recommended for structured address")
            if not addr.post_code and not addr.address_lines:
                warnings.append("postCode recommended for structured address")
        elif country and not _ISO2_RE.match(country):
            errors.append("address country must be an ISO-3166-1 alpha-2 code")

        if addr.is_hybrid:
            warnings.append("hybrid address (structured + free-text) — verify downstream rail support")

        valid = not errors
        normalized = None
        if valid:
            normalized = Beneficiary(
                name=name, account=account, agent_bic=bic,
                address=PostalAddress(
                    country=country,
                    town_name=(addr.town_name or "").strip(),
                    street_name=(addr.street_name or "").strip(),
                    building_number=(addr.building_number or "").strip(),
                    post_code=(addr.post_code or "").strip(),
                    address_lines=[l.strip() for l in addr.address_lines if l.strip()],
                ),
            ).to_dict()
        return ValidationReport(valid=valid, errors=errors, warnings=warnings, normalized=normalized)
