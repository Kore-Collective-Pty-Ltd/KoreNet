"""
Sovereign rail payout [byte 0x97] NON-EXECUTION plumbing (schema, validation, gating).

This module is scaffolding for routing an *approved* treasury payout over KoreNet
sovereign rails to an onboarded beneficiary. It deliberately does NOT move money:

  * ``SovereignPayoutInstruction`` [byte 0x97] typed, validated payout intent. The
    beneficiary is referenced by an onboarding/vault-mapping id, never by raw
    account number / PII.
  * ``validate_instruction`` [byte 0x97] fail-closed structural + policy validation.
  * ``build_payment_request`` [byte 0x97] maps an instruction onto the canonical
    ``PaymentRequest`` via a ``BeneficiaryResolver`` (no embedded account data).
  * ``assert_delivery_authorized`` [byte 0x97] FAIL-CLOSED gate. It refuses unless delivery
    is explicitly enabled AND the confirmation phrase + PNR preflight + beneficiary
    onboarding checks are all satisfied. Default posture is DISABLED.
  * ``SovereignRailPayoutAdapter.deliver`` [byte 0x97] never performs a network send; it
    enforces the gate and then defers to the governed runbook executor.

Actual settlement happens only through the gated runbook executor with a human
operator confirmation phrase + PNR preflight [byte 0x97] never from this module.
"""

from __future__ import annotations

import logging
import os
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable

from .base import BankingRailType, PaymentRequest, PaymentStatus

logger = logging.getLogger("KoreNet.BankingRails.SovereignPayout")

# Default posture is DISABLED. Delivery requires this env var to be the literal
# string "true" *and* a fully-satisfied gate. Anything else fails closed.
DELIVERY_ENABLED_ENV = "KORENET_SOVEREIGN_PAYOUT_DELIVERY_ENABLED"

_ISO4217_RE = re.compile(r"^[A-Z]{3}$")
# Beneficiary reference points at a vault/onboarding mapping (e.g. "MLG-IOLTA-001"),
# never a raw bank account number.
_BENEFICIARY_REF_RE = re.compile(r"^[A-Z0-9][A-Z0-9\-]{2,63}$")


class PayoutValidationError(ValueError):
    """Raised when a payout instruction fails fail-closed validation."""


class DeliveryNotAuthorized(RuntimeError):
    """Raised when delivery is attempted without a fully-satisfied gate."""


@dataclass
class SovereignPayoutInstruction:
    """A validated intent to pay out over a sovereign rail.

    No raw beneficiary account data lives here [byte 0x97] ``beneficiary_ref`` resolves to
    an onboarded, KYC-verified record via a ``BeneficiaryResolver``.
    """

    kore_id: str
    uetr: str
    beneficiary_ref: str
    amount: float
    currency: str
    rail_type: BankingRailType
    approval_ticket: str = ""
    payment_reference: str = ""
    remittance_info: str = ""
    purpose: str = ""
    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    idempotency_key: str = field(default_factory=lambda: str(uuid.uuid4()))
    # dry_run is True by default: instructions are non-executing unless an
    # operator explicitly clears it through the governed runbook.
    dry_run: bool = True
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def redacted(self) -> Dict[str, Any]:
        """Audit-safe projection (no PII; beneficiary stays a reference)."""
        return {
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "beneficiary_ref": self.beneficiary_ref,
            "amount": self.amount,
            "currency": self.currency,
            "rail_type": self.rail_type.value,
            "approval_ticket": self.approval_ticket,
            "payment_reference": self.payment_reference,
            "purpose": self.purpose,
            "correlation_id": self.correlation_id,
            "idempotency_key": self.idempotency_key,
            "dry_run": self.dry_run,
            "created_at": self.created_at,
        }


def validate_instruction(instruction: SovereignPayoutInstruction) -> List[str]:
    """Return a list of validation issues (empty == structurally valid)."""
    issues: List[str] = []
    if not instruction.kore_id:
        issues.append("kore_id is required")
    if not instruction.uetr:
        issues.append("uetr is required")
    if not instruction.beneficiary_ref or not _BENEFICIARY_REF_RE.match(
        instruction.beneficiary_ref
    ):
        issues.append(
            "beneficiary_ref must be an onboarding/vault-mapping id "
            "(uppercase alphanumeric/hyphen), not a raw account number"
        )
    if not isinstance(instruction.amount, (int, float)) or instruction.amount <= 0:
        issues.append("amount must be a positive number")
    if not instruction.currency or not _ISO4217_RE.match(instruction.currency):
        issues.append("currency must be an ISO-4217 alpha-3 code")
    if not isinstance(instruction.rail_type, BankingRailType):
        issues.append("rail_type must be a BankingRailType")
    if not instruction.idempotency_key:
        issues.append("idempotency_key is required")
    if not instruction.correlation_id:
        issues.append("correlation_id is required")
    return issues


def assert_valid(instruction: SovereignPayoutInstruction) -> None:
    """Fail-closed validation guard."""
    issues = validate_instruction(instruction)
    if issues:
        raise PayoutValidationError("; ".join(issues))


@runtime_checkable
class BeneficiaryResolver(Protocol):
    """Resolves an onboarding/vault-mapping reference to an onboarded record.

    Implementations MUST verify the beneficiary is onboarded + KYC-verified and
    MUST raise if the reference is unknown or not cleared for payout.
    """

    def resolve(self, beneficiary_ref: str) -> Dict[str, Any]: ...

    def is_onboarded(self, beneficiary_ref: str) -> bool: ...


class UnconfiguredBeneficiaryResolver:
    """Default resolver [byte 0x97] fails closed until a real resolver is wired in."""

    def resolve(self, beneficiary_ref: str) -> Dict[str, Any]:
        raise PayoutValidationError(
            "No BeneficiaryResolver configured: cannot resolve "
            f"'{beneficiary_ref}'. Wire a vault/onboarding-backed resolver."
        )

    def is_onboarded(self, beneficiary_ref: str) -> bool:
        return False


@dataclass
class GatePreconditions:
    """The set of conditions that MUST all hold before delivery is authorized."""

    delivery_enabled: bool = False
    confirmation_phrase_ok: bool = False
    pnr_armed: bool = False
    kill_switch_clear: bool = False
    beneficiary_onboarded: bool = False
    approval_ticket_present: bool = False

    def unmet(self) -> List[str]:
        checks = {
            "delivery_enabled": self.delivery_enabled,
            "confirmation_phrase_ok": self.confirmation_phrase_ok,
            "pnr_armed": self.pnr_armed,
            "kill_switch_clear": self.kill_switch_clear,
            "beneficiary_onboarded": self.beneficiary_onboarded,
            "approval_ticket_present": self.approval_ticket_present,
        }
        return [name for name, ok in checks.items() if not ok]


def delivery_enabled_by_config() -> bool:
    """Delivery is opt-in via an explicit env flag; default is disabled."""
    return os.environ.get(DELIVERY_ENABLED_ENV, "false").strip().lower() == "true"


def assert_delivery_authorized(
    instruction: SovereignPayoutInstruction,
    gate: GatePreconditions,
) -> None:
    """FAIL-CLOSED authorization gate.

    Raises ``DeliveryNotAuthorized`` unless *every* precondition holds. This does
    not itself move money [byte 0x97] it only decides whether the governed executor may.
    """
    assert_valid(instruction)
    unmet = gate.unmet()
    if unmet:
        logger.warning(
            "FAIL-GATE [SovereignRailPayout]: delivery refused for uetr=%s "
            "beneficiary_ref=%s [byte 0x97] unmet preconditions: %s",
            instruction.uetr,
            instruction.beneficiary_ref,
            ",".join(unmet),
        )
        raise DeliveryNotAuthorized(
            "Sovereign payout delivery refused; unmet preconditions: "
            + ", ".join(unmet)
        )


class SovereignRailPayoutAdapter:
    """Maps validated instructions to canonical payment requests and enforces the
    delivery gate. It never performs a settlement itself.
    """

    def __init__(
        self,
        rail_type: BankingRailType,
        resolver: Optional[BeneficiaryResolver] = None,
    ) -> None:
        self._rail_type = rail_type
        self._resolver: BeneficiaryResolver = (
            resolver or UnconfiguredBeneficiaryResolver()
        )

    @property
    def rail_type(self) -> BankingRailType:
        return self._rail_type

    def build_payment_request(
        self, instruction: SovereignPayoutInstruction
    ) -> PaymentRequest:
        """Resolve the onboarded beneficiary and build a canonical request.

        Returns a ``PaymentRequest`` in CREATED posture. Building a request does
        NOT submit it anywhere.
        """
        assert_valid(instruction)
        if not self._resolver.is_onboarded(instruction.beneficiary_ref):
            raise PayoutValidationError(
                f"Beneficiary '{instruction.beneficiary_ref}' is not onboarded/"
                "KYC-verified for payout"
            )
        record = self._resolver.resolve(instruction.beneficiary_ref)
        request = PaymentRequest(
            kore_id=instruction.kore_id,
            uetr=instruction.uetr,
            idempotency_key=instruction.idempotency_key,
            beneficiary_name=record.get("beneficiary_name", ""),
            beneficiary_account=record.get("beneficiary_account", ""),
            beneficiary_bic=record.get("beneficiary_bic", ""),
            beneficiary_branch=record.get("beneficiary_branch", ""),
            beneficiary_bank=record.get("beneficiary_bank", ""),
            beneficiary_account_type=record.get(
                "beneficiary_account_type", "Trust Account"
            ),
            amount=instruction.amount,
            currency=instruction.currency,
            payment_reference=instruction.payment_reference,
            remittance_info=instruction.remittance_info,
            rail_type=instruction.rail_type,
            metadata={
                "beneficiary_ref": instruction.beneficiary_ref,
                "approval_ticket": instruction.approval_ticket,
                "correlation_id": instruction.correlation_id,
                "purpose": instruction.purpose,
                "status": PaymentStatus.CREATED.value,
            },
        )
        return request

    def deliver(
        self,
        instruction: SovereignPayoutInstruction,
        gate: GatePreconditions,
    ) -> None:
        """Delivery is intentionally NOT implemented in this plumbing.

        Even with a fully-satisfied gate, real settlement is performed only by
        the governed runbook executor (confirmation phrase + PNR preflight +
        LICK-signed audit). This method enforces the gate and then refuses to
        send directly, so this module can never move money on its own.
        """
        assert_delivery_authorized(instruction, gate)
        raise NotImplementedError(
            "Direct delivery is disabled in sovereign_rail_payout plumbing. "
            "Route the approved instruction through the governed runbook "
            "executor (RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001) with operator "
            "confirmation phrase + PNR preflight."
        )
