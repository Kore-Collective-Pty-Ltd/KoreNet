"""KoreNet instrument-to-funds backing linkage layer.

This is the canonical "connecting layer" that ties a financial instrument
(e.g. a Treasury Bill certificate) to the funds/vault that back it, with
explicit, auditable coverage validation.

Design principles (per KoreNet doctrine):
  * Never fabricate backing. The backing currency MUST match the instrument
    currency, and the allocated backing amount is recorded truthfully.
  * Coverage is computed, not asserted: a link is FULLY_BACKED only when the
    allocated backing amount >= the instrument principal in the same currency.
  * Every link is hashed and timestamped for audit.

The registry is persisted as JSON so other services can resolve, for any
instrument, exactly which vault/account/bank backs it and to what degree.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

COVERAGE_FULL = "FULLY_BACKED"
COVERAGE_PARTIAL = "PARTIALLY_BACKED"

DEFAULT_REGISTRY_PATH = Path("data/custody/instrument_backing_registry.json")


class BackingValidationError(ValueError):
    """Raised when a proposed backing link is not financially valid."""


@dataclass(frozen=True)
class BackingLink:
    """An audited link between an instrument and the funds backing it."""

    instrument_id: str
    instrument_name: str
    isin: str
    principal: float
    currency: str
    custodian: str
    backing_bank: str
    backing_bank_swift: str
    backing_vault_id: str
    backing_account_id: str
    backing_account_number: str
    backing_currency: str
    backing_amount: float
    backing_vault_total: Optional[float]
    coverage_ratio: float
    coverage_status: str
    linked_at: str
    link_hash: str

    def to_certificate_block(self) -> dict:
        """The 'backing' object to embed inside an instrument certificate."""
        return {
            "backing_bank": self.backing_bank,
            "backing_bank_swift": self.backing_bank_swift,
            "backing_vault_id": self.backing_vault_id,
            "backing_account_id": self.backing_account_id,
            "backing_account_number": self.backing_account_number,
            "backing_currency": self.backing_currency,
            "backing_amount": self.backing_amount,
            "backing_vault_total": self.backing_vault_total,
            "coverage_ratio": self.coverage_ratio,
            "coverage_status": self.coverage_status,
            "linked_at": self.linked_at,
            "link_hash": self.link_hash,
        }


def compute_coverage(principal: float, backing_amount: float) -> tuple[float, str]:
    if principal <= 0:
        raise BackingValidationError("instrument principal must be > 0")
    if backing_amount < 0:
        raise BackingValidationError("backing amount must be >= 0")
    ratio = round(backing_amount / principal, 6)
    status = COVERAGE_FULL if backing_amount + 1e-6 >= principal else COVERAGE_PARTIAL
    return ratio, status


def link_instrument_to_vault(
    *,
    instrument_id: str,
    instrument_name: str,
    isin: str,
    principal: float,
    currency: str,
    custodian: str,
    backing_bank: str,
    backing_bank_swift: str,
    backing_vault_id: str,
    backing_account_id: str,
    backing_account_number: str,
    backing_currency: str,
    backing_amount: float,
    backing_vault_total: Optional[float] = None,
) -> BackingLink:
    """Create a validated backing link.

    Fails closed on currency mismatch (never silently couples mismatched
    currencies). Coverage status is computed from the real amounts.
    """
    if backing_currency != currency:
        raise BackingValidationError(
            f"currency mismatch: instrument {currency} vs backing {backing_currency}"
        )
    if backing_vault_total is not None and backing_amount > backing_vault_total + 1e-6:
        raise BackingValidationError(
            f"allocated backing {backing_amount} exceeds vault total "
            f"{backing_vault_total}"
        )
    ratio, status = compute_coverage(principal, backing_amount)
    linked_at = datetime.now(timezone.utc).isoformat()
    payload = (
        f"{instrument_id}|{isin}|{principal}|{currency}|{backing_vault_id}|"
        f"{backing_account_id}|{backing_amount}|{backing_currency}|{linked_at}"
    )
    link_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return BackingLink(
        instrument_id=instrument_id,
        instrument_name=instrument_name,
        isin=isin,
        principal=principal,
        currency=currency,
        custodian=custodian,
        backing_bank=backing_bank,
        backing_bank_swift=backing_bank_swift,
        backing_vault_id=backing_vault_id,
        backing_account_id=backing_account_id,
        backing_account_number=backing_account_number,
        backing_currency=backing_currency,
        backing_amount=backing_amount,
        backing_vault_total=backing_vault_total,
        coverage_ratio=ratio,
        coverage_status=status,
        linked_at=linked_at,
        link_hash=link_hash,
    )


def load_registry(path: Path = DEFAULT_REGISTRY_PATH) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"version": "1.0.0", "links": {}}


def upsert_link(link: BackingLink, path: Path = DEFAULT_REGISTRY_PATH) -> dict:
    """Persist (insert or update) a backing link keyed by instrument_id."""
    registry = load_registry(path)
    registry.setdefault("links", {})[link.instrument_id] = asdict(link)
    registry["updated_at"] = datetime.now(timezone.utc).isoformat()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(registry, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return registry


def resolve_backing(
    instrument_id: str, path: Path = DEFAULT_REGISTRY_PATH
) -> Optional[dict]:
    """Return the persisted backing link for an instrument, or None."""
    return load_registry(path).get("links", {}).get(instrument_id)
