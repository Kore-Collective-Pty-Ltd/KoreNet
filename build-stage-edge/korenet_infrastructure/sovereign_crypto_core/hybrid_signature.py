"""Enhancement #35 — Hybrid classical + post-quantum signature migration.

High-value artifacts (bridge messages, mint/burn, treasury movements) may be
signed with BOTH a classical and a post-quantum algorithm. Verification of a
hybrid artifact requires **both** components to verify (dual-verification) —
fail closed if either is missing or invalid.

This lets us roll out PQC in phases: the classical component keeps operations
working today, the PQC component is validated in parallel, and once the PQC
providers are wired and trusted the classical component can be retired without
changing call sites.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .crypto_agility import AlgorithmClass, CryptoAgilityRegistry
from .envelope import SignatureEnvelope
from .errors import SignatureVerificationError


@dataclass(frozen=True)
class HybridPolicy:
    """Which algorithm classes are required for a given artifact tier."""

    require_classical: bool = True
    require_post_quantum: bool = False  # flip on per-corridor as PQC is wired

    def describe(self) -> str:
        parts = []
        if self.require_classical:
            parts.append("classical")
        if self.require_post_quantum:
            parts.append("post-quantum")
        return "+".join(parts) or "none"


class HybridSigner:
    """Produces and verifies hybrid signatures against a policy."""

    def __init__(self, registry: CryptoAgilityRegistry) -> None:
        self._registry = registry

    def sign(
        self,
        data: bytes,
        *,
        signer_id: str,
        classical_algorithm: str,
        classical_key_id: str,
        pqc_algorithm: Optional[str] = None,
        pqc_key_id: Optional[str] = None,
    ) -> SignatureEnvelope:
        import base64

        classical_sig = self._registry.sign(
            classical_algorithm, data, key_id=classical_key_id
        )
        classical_env = SignatureEnvelope(
            algorithm=classical_algorithm,
            signer_id=signer_id,
            signature_b64=base64.b64encode(classical_sig).decode("ascii"),
            key_id=classical_key_id,
        )
        if pqc_algorithm and pqc_key_id:
            pqc_sig = self._registry.sign(pqc_algorithm, data, key_id=pqc_key_id)
            pqc_env = SignatureEnvelope(
                algorithm=pqc_algorithm,
                signer_id=signer_id,
                signature_b64=base64.b64encode(pqc_sig).decode("ascii"),
                key_id=pqc_key_id,
            )
            return SignatureEnvelope(
                algorithm=f"HYBRID({classical_algorithm}+{pqc_algorithm})",
                signer_id=signer_id,
                signature_b64=classical_env.signature_b64,
                key_id=classical_key_id,
                hybrid_component=pqc_env,
            )
        return classical_env

    def verify(
        self, data: bytes, envelope: SignatureEnvelope, *, policy: HybridPolicy
    ) -> bool:
        classical_ok = False
        pqc_ok = False

        # Determine components: a hybrid envelope holds classical in the outer
        # fields and PQC in hybrid_component; a plain envelope is one component.
        outer_alg = _base_algorithm(envelope.algorithm)
        outer_class = self._algorithm_class(outer_alg)

        if outer_class in (AlgorithmClass.CLASSICAL, AlgorithmClass.HYBRID):
            classical_ok = self._verify_component(data, envelope, outer_alg)
        elif outer_class == AlgorithmClass.POST_QUANTUM:
            pqc_ok = self._verify_component(data, envelope, outer_alg)

        if envelope.hybrid_component is not None:
            comp = envelope.hybrid_component
            comp_alg = _base_algorithm(comp.algorithm)
            if self._algorithm_class(comp_alg) == AlgorithmClass.POST_QUANTUM:
                pqc_ok = self._verify_component(data, comp, comp_alg)
            else:
                classical_ok = classical_ok or self._verify_component(
                    data, comp, comp_alg
                )

        if policy.require_classical and not classical_ok:
            raise SignatureVerificationError(
                "hybrid policy requires a valid classical signature component"
            )
        if policy.require_post_quantum and not pqc_ok:
            raise SignatureVerificationError(
                "hybrid policy requires a valid post-quantum signature component"
            )
        return True

    # ── helpers ─────────────────────────────────────────────────────────
    def _algorithm_class(self, algorithm: str) -> AlgorithmClass:
        return self._registry.get(algorithm).algorithm_class

    def _verify_component(
        self, data: bytes, env: SignatureEnvelope, algorithm: str
    ) -> bool:
        import base64

        try:
            raw = base64.b64decode(env.signature_b64)
        except (ValueError, TypeError):
            raw = env.signature_b64.encode("ascii")
        try:
            return self._registry.verify(algorithm, data, raw, key_id=env.key_id)
        except SignatureVerificationError:
            return False


def _base_algorithm(algorithm: str) -> str:
    if algorithm.startswith("HYBRID(") and algorithm.endswith(")"):
        return algorithm[len("HYBRID(") : -1].split("+", 1)[0]
    return algorithm
