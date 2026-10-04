"""Enhancement #8 — ZK-proof verification gateway.

Pluggable verifier registry for zero-knowledge / validity proofs. Each proof
system (Groth16, PLONK, STARK, Bulletproofs, ...) is backed by an injected
verifier callable. No proof system is trusted unless a real verifier has been
wired for it.

Fail-closed: an unregistered proof system, a verifier that raises, or a proof
with empty public inputs / proof bytes is always rejected. The default slot for
every system is an ``UnwiredZkVerifier`` that refuses — mirroring the
crypto-agility ``UnwiredProvider`` pattern so production never silently accepts
an unverified proof.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable, Dict, Tuple

from .errors import SovereignCoreError


class ZkGatewayError(SovereignCoreError):
    code = "ZK_GATEWAY_ERROR"
    category = "compliance"


class ProofSystem(str, Enum):
    GROTH16 = "GROTH16"
    PLONK = "PLONK"
    STARK = "STARK"
    BULLETPROOFS = "BULLETPROOFS"


@dataclass(frozen=True)
class ZkProof:
    system: ProofSystem
    verifying_key_id: str
    public_inputs: Tuple[str, ...]
    proof: bytes

    def __post_init__(self) -> None:
        if not self.verifying_key_id:
            raise ZkGatewayError("verifying_key_id is required")
        if not self.public_inputs:
            raise ZkGatewayError("public_inputs must be non-empty (fail-closed)")
        if not self.proof:
            raise ZkGatewayError("proof bytes must be non-empty (fail-closed)")


@dataclass(frozen=True)
class ZkVerdict:
    accepted: bool
    system: ProofSystem
    verifying_key_id: str
    reason: str


# ZkVerifierFn: (proof) -> bool. Real cryptographic backend injected here.
ZkVerifierFn = Callable[[ZkProof], bool]


class UnwiredZkVerifier:
    """Default fail-closed verifier — refuses every proof."""

    def __init__(self, system: ProofSystem) -> None:
        self._system = system

    def __call__(self, proof: ZkProof) -> bool:
        raise ZkGatewayError(
            f"no verifier wired for proof system '{self._system.value}'"
        )


class ZkVerificationGateway:
    def __init__(self) -> None:
        # Every known system starts unwired (fail-closed).
        self._verifiers: Dict[ProofSystem, ZkVerifierFn] = {
            system: UnwiredZkVerifier(system) for system in ProofSystem
        }

    def register(self, system: ProofSystem, verifier: ZkVerifierFn) -> None:
        if verifier is None:
            raise ZkGatewayError("verifier must not be None")
        self._verifiers[system] = verifier

    def is_wired(self, system: ProofSystem) -> bool:
        return not isinstance(self._verifiers.get(system), UnwiredZkVerifier)

    def verify(self, proof: ZkProof) -> ZkVerdict:
        verifier = self._verifiers.get(proof.system)
        if verifier is None:
            return ZkVerdict(
                accepted=False,
                system=proof.system,
                verifying_key_id=proof.verifying_key_id,
                reason="unregistered proof system",
            )
        try:
            ok = bool(verifier(proof))
        except Exception as exc:  # fail-closed: any verifier error == reject
            return ZkVerdict(
                accepted=False,
                system=proof.system,
                verifying_key_id=proof.verifying_key_id,
                reason=f"verifier error (rejected): {exc}",
            )
        return ZkVerdict(
            accepted=ok,
            system=proof.system,
            verifying_key_id=proof.verifying_key_id,
            reason="accepted" if ok else "verifier returned false",
        )
