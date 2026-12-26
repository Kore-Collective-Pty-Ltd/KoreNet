"""The four USETTL rail tiers — SOVEREIGN, MASTERQUANTUM, OMEGASUPREME, OMEGA111."""

from __future__ import annotations

import hashlib
import hmac
import uuid
from typing import Any, Dict, List

from banking.usettl.base import (
    TerminalRailError,
    UsettlRailAdapter,
    canonical_sha256,
    lick_sign,
    resolve_lick_key,
)


class SovereignRailAdapter(UsettlRailAdapter):
    """SOVEREIGN — baseline universal settlement execution.

    Validates the instruction and executes it through the durable settlement
    engine. This is the reference USETTL rail.
    """

    rail_name = "SOVEREIGN"
    tier = "SOVEREIGN"


class MasterQuantumRailAdapter(UsettlRailAdapter):
    """MASTERQUANTUM — quantum-sovereign identity posture.

    Every instruction must carry a genuine LICK HMAC-SHA256 signature over its
    canonical form, per the uniform agent identity posture (mutual verification,
    never bypass). The signature is generated at instruction construction from
    the environment-resolved LICK key and verified again before dispatch —
    fail-closed: an instruction whose signature does not verify never executes.
    """

    rail_name = "MASTERQUANTUM"
    tier = "MASTERQUANTUM"

    def _tier_enrich(self, instruction: Dict[str, Any], payment: Dict[str, Any]) -> Dict[str, Any]:
        key = resolve_lick_key()
        if not key:
            raise TerminalRailError(
                "MASTERQUANTUM requires LICK_HMAC_KEY in the environment — "
                "unsigned instructions never execute on this rail"
            )
        instruction = dict(instruction)
        instruction["identityPosture"] = "quantum-sovereign"
        instruction["lickSignature"] = lick_sign(instruction, key)
        return instruction

    def _pre_dispatch_verify(self, payload: Dict[str, Any], correlation_id: str) -> None:
        key = resolve_lick_key()
        signature = str(payload.get("lickSignature") or "")
        if not key or not signature:
            raise TerminalRailError("MASTERQUANTUM instruction missing LICK signature — fail-closed")
        unsigned = {k: v for k, v in payload.items() if k not in {"lickSignature", "evidence"}}
        expected = lick_sign(unsigned, key)
        if not hmac.compare_digest(signature, expected):
            raise TerminalRailError("MASTERQUANTUM LICK signature verification failed — instruction refused")


class OmegaSupremeRailAdapter(MasterQuantumRailAdapter):
    """OMEGASUPREME — masterquantum posture plus a hash-chained evidence bundle.

    The instruction carries a self-contained evidence bundle: the instruction
    hash chained to the payment's correlation/causation context, so downstream
    verification can detect any tampering of either the instruction or its
    lineage. Builds on the masterquantum LICK posture.
    """

    rail_name = "OMEGASUPREME"
    tier = "OMEGASUPREME"

    def _tier_enrich(self, instruction: Dict[str, Any], payment: Dict[str, Any]) -> Dict[str, Any]:
        instruction = super()._tier_enrich(instruction, payment)
        unsigned = {k: v for k, v in instruction.items() if k != "lickSignature"}
        instruction_hash = canonical_sha256(unsigned)
        chain_input = {
            "instructionHash": instruction_hash,
            "correlationId": str(payment.get("correlationId", "")),
            "causationId": str(payment.get("causationId", "")),
            "bundleId": f"EVB-{uuid.uuid4().hex[:12].upper()}",
        }
        instruction["evidence"] = {
            **chain_input,
            "chainHash": canonical_sha256(chain_input),
            "bundleClass": "omegasupreme-instruction-evidence",
        }
        return instruction


class Omega111RailAdapter(OmegaSupremeRailAdapter):
    """OMEGA111 — omegasupreme posture plus omega111-grade verification lanes.

    Static contract verification runs before dispatch across the same lane
    disciplines as the omega111 sentinel-supreme profile: amount bounds,
    account integrity, currency admission, correlation integrity, and duplicate
    precheck on the reference. Every lane must pass — a single failure refuses
    the instruction fail-closed. The verification evidence refs are emitted
    with the instruction so the dispatch is auditable against what was checked.
    """

    rail_name = "OMEGA111"
    tier = "OMEGA111"

    # admission bounds for the verification lanes — conservative and explicit
    MAX_AMOUNT = 1_000_000_000_000  # 1 trillion in instruction currency units
    ADMITTED_CURRENCIES = {
        "ZAR", "USD", "EUR", "GBP", "AOA", "NGN", "KES", "GHS", "MZN", "BWP",
        "NAD", "ZMW", "MWK", "TZS", "UGX", "XOF", "XAF", "MUR", "SZL", "LSL",
        "CHF", "JPY", "CNY", "AED", "SAR", "INR", "BTC", "ETH", "USDT", "USDC",
    }

    def _pre_dispatch_verify(self, payload: Dict[str, Any], correlation_id: str) -> None:
        super()._pre_dispatch_verify(payload, correlation_id)
        failures = self._run_verification_lanes(payload, correlation_id)
        if failures:
            raise TerminalRailError(
                "OMEGA111 contract verification failed — instruction refused fail-closed: "
                + "; ".join(failures)
            )

    def _run_verification_lanes(self, payload: Dict[str, Any], correlation_id: str) -> List[str]:
        failures: List[str] = []
        evidence_refs: List[str] = []

        # lane 1 — amount bounds
        try:
            from decimal import Decimal

            amount = Decimal(str(payload.get("amount", "0")))
            if amount <= 0 or amount > Decimal(str(self.MAX_AMOUNT)):
                failures.append(f"lane:amount — {amount} outside (0, {self.MAX_AMOUNT}]")
        except Exception:
            failures.append("lane:amount — unparseable")
        evidence_refs.append("lane:amount")

        # lane 2 — account integrity
        for field in ("debtorAccount", "creditorAccount"):
            value = str(payload.get(field, ""))
            if not value or len(value) < 4 or not value.replace("-", "").replace(" ", "").isalnum():
                failures.append(f"lane:accounts — {field} fails integrity")
        if str(payload.get("debtorAccount")) == str(payload.get("creditorAccount")):
            failures.append("lane:accounts — debtor equals creditor")
        evidence_refs.append("lane:accounts")

        # lane 3 — currency admission
        if str(payload.get("currency", "")).upper() not in self.ADMITTED_CURRENCIES:
            failures.append(f"lane:currency — {payload.get('currency')} not admitted")
        evidence_refs.append("lane:currency")

        # lane 4 — correlation integrity
        if not correlation_id or len(correlation_id) < 8:
            failures.append("lane:correlation — correlation id missing or weak")
        evidence_refs.append("lane:correlation")

        # lane 5 — reference integrity (duplicate precheck is the engine's dedupe;
        # here we verify the reference is well-formed and bound to the instruction)
        reference = str(payload.get("reference", ""))
        if not reference or len(reference) < 6:
            failures.append("lane:reference — missing or too short to dedupe safely")
        evidence_refs.append("lane:reference")

        payload.setdefault("evidence", {})["omega111VerificationLanes"] = ",".join(evidence_refs)
        return failures
