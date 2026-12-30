"""USETTL universal-settlement rail adapters — real execution, honest truth classes.

Owner instruction 2026-12-25: implement the adapters — SOVEREIGN, MASTERQUANTUM,
OMEGASUPREME, OMEGA111. These replace the dead external-rail shells (swift/wise
adapters dispatched nothing — they relabelled an event). Every adapter in this
package executes a REAL settlement through the durable SettlementEngine: idempotent,
fencing-aware, truth-classified. There is no shadow mode — execution is always real,
and the emitted status is the engine's honest outcome (POSTED_INTERNAL at most —
never SETTLED, never beneficiary credit, which requires counterparty-authenticated
evidence the internal ledger cannot produce).

Tier differentiation is functional, not cosmetic:
  SOVEREIGN      — baseline universal settlement execution
  MASTERQUANTUM  — + quantum-sovereign identity posture: LICK HMAC signature over the
                   canonical instruction required and verified, fail-closed
  OMEGASUPREME   — + hash-chained evidence bundle attached to the instruction
  OMEGA111       — + omega111-grade static contract verification lanes must all pass
                   before dispatch, with verification evidence refs emitted
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Optional

from core.eventbus.bus import EventBus
from core.settlement.engine import SettlementEngine, SettlementRequest

RAIL_TIERS = ("SOVEREIGN", "MASTERQUANTUM", "OMEGASUPREME", "OMEGA111")

RUNBOOK_ID = "RB-MASTER-SOVEREIGN-FULL-STACK-V1"


def canonical_json(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def canonical_sha256(payload: Dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


# Economic identity fields — the dedupe-relevant identity of an instruction.
# Evidence bundles, signatures and verification attestations are per-attempt
# artifacts: they must NEVER enter the dedupe identity, or a byte-identical
# payment resubmission would hash differently and double-execute.
ECONOMIC_FIELDS = (
    "reference", "currency", "amount", "debtorAccount", "creditorAccount",
    "remittanceInfo", "valueDate", "settlementMode",
)


def economic_instruction_hash(instruction: Dict[str, Any]) -> str:
    return canonical_sha256({k: instruction.get(k) for k in ECONOMIC_FIELDS})


def resolve_lick_key() -> bytes:
    """LICK key resolution aligned with the production node-desk connector:
    base64-shaped values are base64-decoded, everything else is raw UTF-8.
    Both surfaces must derive the SAME effective key from the same env value,
    or signatures minted in one lane never verify in the other."""
    raw = os.environ.get("LICK_HMAC_KEY") or os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK__HmacKey") or ""
    if not raw:
        return b""
    import base64
    import re
    if re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", raw) and len(raw) % 4 == 0:
        try:
            return base64.b64decode(raw)
        except Exception:
            pass
    return raw.encode("utf-8")


def lick_sign(payload: Dict[str, Any], key: bytes) -> str:
    return hmac.new(key, canonical_json(payload).encode("utf-8"), hashlib.sha256).hexdigest()


class UsettlRailAdapter:
    """Base universal-settlement rail adapter — real execution, no shadow mode."""

    rail_name = "SOVEREIGN"
    tier = "SOVEREIGN"

    def __init__(self, event_bus: EventBus, settlement_engine: SettlementEngine) -> None:
        self._event_bus = event_bus
        self._engine = settlement_engine

    # ── instruction construction ────────────────────────────────────────────
    def build_instruction(self, payment: Dict[str, Any]) -> Dict[str, Any]:
        amount = self._parse_amount(payment.get("amount"))
        instruction = {
            "rail": self.rail_name,
            "tier": self.tier,
            "messageType": "USETTL_UNIVERSAL_SETTLEMENT",
            "reference": str(payment.get("reference") or f"{self.rail_name}-{uuid.uuid4().hex[:16].upper()}"),
            "currency": str(payment.get("currency", "")).upper(),
            "amount": str(amount),
            "debtorAccount": str(payment.get("debtorAccount", "")),
            "creditorAccount": str(payment.get("creditorAccount", "")),
            "debtorName": str(payment.get("debtorName", "")),
            "creditorName": str(payment.get("creditorName", "")),
            "remittanceInfo": str(payment.get("remittanceInfo", ""))[:280],
            "valueDate": str(payment.get("valueDate", "")),
            "settlementMode": str(payment.get("settlementMode", "unified")),
        }
        self._validate_instruction(instruction)
        return self._tier_enrich(instruction, payment)

    # ── execution ───────────────────────────────────────────────────────────
    def send(self, payload: Dict[str, Any], correlation_id: str, shadow_mode: bool = False) -> Dict[str, Any]:
        """Execute the instruction through the real settlement engine.

        The `shadow_mode` parameter exists only for RailAdapter protocol compatibility
        with the legacy failover path — these rails have no shadow mode. Execution is
        always real; passing shadow_mode=True is a caller error and fails closed rather
        than pretending to simulate.
        """
        if shadow_mode:
            raise TerminalRailError(
                f"{self.rail_name} has no shadow mode — universal settlement rails execute "
                "for real or not at all (owner instruction 2026-12-25)"
            )
        self._pre_dispatch_verify(payload, correlation_id)

        result = self._engine.process(
            SettlementRequest(
                correlation_id=correlation_id,
                runbook_id=RUNBOOK_ID,
                source_account=str(payload["debtorAccount"]),
                destination_account=str(payload["creditorAccount"]),
                amount=Decimal(str(payload["amount"])),
                reference=str(payload["reference"]),
                shadow_mode=False,
                metadata={
                    "rail": self.rail_name,
                    "tier": self.tier,
                    "instructionHash": economic_instruction_hash(payload),
                },
            )
        )

        response = {
            "rail": self.rail_name,
            "tier": self.tier,
            "reference": payload["reference"],
            "status": result.status,  # honest engine outcome — POSTED_INTERNAL at most
            "accepted": result.accepted,
            "ledgerEntryId": result.ledger_entry_id,
            "evidenceClass": result.evidence_class,
            "truthClass": result.truth_class,
            "duplicate": result.duplicate,
            "messageType": "USETTL_UNIVERSAL_SETTLEMENT",
        }
        self._event_bus.publish(
            "korenet-ops-events",
            {
                "correlationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "stage": f"adapter.usettl.{self.rail_name.lower()}.send",
                "status": result.status,
                "timestampUtc": _utc(),
                "payload": {
                    "rail": self.rail_name,
                    "reference": payload["reference"],
                    "accepted": result.accepted,
                    "truthClass": result.truth_class,
                },
            },
        )
        return response

    # ── tier hooks ──────────────────────────────────────────────────────────
    def _tier_enrich(self, instruction: Dict[str, Any], payment: Dict[str, Any]) -> Dict[str, Any]:
        return instruction

    def _pre_dispatch_verify(self, payload: Dict[str, Any], correlation_id: str) -> None:
        return None

    # ── validation ──────────────────────────────────────────────────────────
    @staticmethod
    def _parse_amount(raw: Any) -> Decimal:
        try:
            amount = Decimal(str(raw))
        except (InvalidOperation, ValueError):
            raise TerminalRailError(f"invalid amount: {raw!r}") from None
        if amount <= 0:
            raise TerminalRailError("amount must be positive")
        return amount

    def _validate_instruction(self, instruction: Dict[str, Any]) -> None:
        if not instruction["debtorAccount"]:
            raise TerminalRailError("debtorAccount is required")
        if not instruction["creditorAccount"]:
            raise TerminalRailError("creditorAccount is required")
        if len(instruction["currency"]) != 3:
            raise TerminalRailError("currency must be ISO 4217 alpha-3")


class TerminalRailError(ValueError):
    """A fail-closed refusal — verification, validation, or posture failure.

    Terminal errors must NEVER cascade to a weaker rail tier: a strict-tier
    verification refusal falling through to a lenient tier would defeat the
    tier. Failover exists for availability, not for evading verification.
    """


def _utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
