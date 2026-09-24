"""Enhancement #45 — Developer SDK (Python client).

An ergonomic, fail-closed Python client that composes the sovereign_crypto_core
primitives into the small number of calls an application developer actually
needs:

  * #46 ``OperationEnvelope``      — build a canonical operation
  * #16 ``CustodyPolicyEngine``    — authorize it against machine-readable rules
  * #34 ``CryptoAgilityRegistry``  — resolve a signing provider (algorithm-agile)
  * #35 ``HybridSigner``           — sign / dual-verify (classical + PQC ready)
  * #39 ``FinalityRegistry``       — judge settlement finality per rail

The headline ergonomic entry point is :meth:`SovereignClient.prepare_submission`
— a single call that runs the whole fail-closed gate (custody authorize → build
→ sign → self-verify) and returns a signed, authorized, submission-ready
envelope, refusing at any step rather than emitting an unauthorized or unsigned
operation.

Pure-stdlib, offline-testable, no network. This is a *client library* over the
in-process primitives; the method names and canonical signing bytes are exactly
what a .NET / Go / TS port would mirror, so the SDKs stay wire-compatible.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from .crypto_agility import CryptoAgilityRegistry, HmacSha256Provider
from .custody_policy import (
    AssetClass,
    CustodyDecision,
    CustodyPolicyEngine,
    MovementKind,
)
from .envelope import OperationEnvelope, OperationStatus, SignatureEnvelope
from .errors import SovereignCoreError
from .finality import FinalityRegistry, RailFamily, default_registry
from .hybrid_signature import HybridPolicy, HybridSigner

DEFAULT_ALGORITHM = HmacSha256Provider.algorithm  # "HMAC-SHA256"


class SovereignClientError(SovereignCoreError):
    """Fail-closed SDK error (bad wiring, unauthorized, or missing signature)."""

    code = "SOVEREIGN_SDK_ERROR"
    category = "infrastructure"


@dataclass(frozen=True)
class SubmissionResult:
    """The outcome of a full :meth:`SovereignClient.prepare_submission` gate."""

    envelope: OperationEnvelope
    custody_decision: CustodyDecision
    signature: SignatureEnvelope
    verified: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "envelope": self.envelope.to_dict(),
            "custodyDecision": self.custody_decision.to_dict(),
            "signature": self.signature.to_dict(),
            "verified": self.verified,
        }


class SovereignClient:
    """Ergonomic, fail-closed façade over the sovereign_crypto_core primitives.

    Either supply a fully-wired ``registry`` or a ``key_resolver`` (from which a
    real ``HmacSha256Provider`` is registered). With neither, construction fails
    closed — the client never signs without a real backend.
    """

    def __init__(
        self,
        *,
        registry: Optional[CryptoAgilityRegistry] = None,
        key_resolver: Optional[Callable[[str], Any]] = None,
        hybrid_signer: Optional[HybridSigner] = None,
        finality: Optional[FinalityRegistry] = None,
        custody: Optional[CustodyPolicyEngine] = None,
        hybrid_policy: Optional[HybridPolicy] = None,
        default_signer_id: str = "korenet",
        default_algorithm: str = DEFAULT_ALGORITHM,
    ) -> None:
        if registry is None:
            if key_resolver is None:
                raise SovereignClientError(
                    "SovereignClient requires a registry or a key_resolver; "
                    "refusing to construct without a signing backend"
                )
            registry = CryptoAgilityRegistry()
            registry.register(HmacSha256Provider(key_resolver))
            registry.register_unwired_pqc_slots()
        if not default_signer_id:
            raise SovereignClientError("default_signer_id must be non-empty")
        if not default_algorithm:
            raise SovereignClientError("default_algorithm must be non-empty")

        self._registry = registry
        self._signer = hybrid_signer or HybridSigner(registry)
        self._finality = finality or default_registry()
        self._custody = custody if custody is not None else CustodyPolicyEngine()
        self._hybrid_policy = hybrid_policy or HybridPolicy()
        self._default_signer_id = default_signer_id
        self._default_algorithm = default_algorithm

    # ── accessors ───────────────────────────────────────────────────────
    @property
    def registry(self) -> CryptoAgilityRegistry:
        return self._registry

    @property
    def finality(self) -> FinalityRegistry:
        return self._finality

    @property
    def custody(self) -> CustodyPolicyEngine:
        return self._custody

    # ── build ───────────────────────────────────────────────────────────
    def build_operation(
        self,
        operation: str,
        *,
        idempotency_key: str,
        correlation_id: str,
        payload: Optional[Dict[str, Any]] = None,
        uetr: Optional[str] = None,
        status: OperationStatus = OperationStatus.PENDING,
    ) -> OperationEnvelope:
        """Construct a canonical :class:`OperationEnvelope` (mints a UETR)."""
        return OperationEnvelope(
            operation=operation,
            uetr=uetr if uetr is not None else OperationEnvelope.new_uetr(),
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
            payload=dict(payload or {}),
            status=status,
        )

    # ── sign / verify ───────────────────────────────────────────────────
    def sign(
        self,
        envelope: OperationEnvelope,
        *,
        key_id: str,
        signer_id: Optional[str] = None,
        classical_algorithm: Optional[str] = None,
        pqc_algorithm: Optional[str] = None,
        pqc_key_id: Optional[str] = None,
    ) -> OperationEnvelope:
        """Sign ``envelope`` over its deterministic signing bytes and attach the
        resulting :class:`SignatureEnvelope`. Returns the same envelope."""
        if not key_id:
            raise SovereignClientError("key_id is required to sign (fail-closed)")
        sig = self._signer.sign(
            envelope.signing_bytes(),
            signer_id=signer_id or self._default_signer_id,
            classical_algorithm=classical_algorithm or self._default_algorithm,
            classical_key_id=key_id,
            pqc_algorithm=pqc_algorithm,
            pqc_key_id=pqc_key_id,
        )
        envelope.add_signature(sig)
        return envelope

    def verify(self, envelope: OperationEnvelope) -> bool:
        """Verify **every** attached signature against the envelope's signing
        bytes under the client's hybrid policy. Fail-closed: an envelope with no
        signatures, or any invalid signature, is rejected (raises)."""
        if not envelope.signatures:
            raise SovereignClientError(
                "envelope carries no signatures — refusing to treat as verified"
            )
        data = envelope.signing_bytes()
        for sig in envelope.signatures:
            # HybridSigner.verify raises SignatureVerificationError on failure.
            self._signer.verify(data, sig, policy=self._hybrid_policy)
        return True

    def load_envelope(self, data: Dict[str, Any]) -> OperationEnvelope:
        """Rehydrate a received envelope dict (its ``to_dict`` form) into an
        :class:`OperationEnvelope`. Parse-only — no signature check. Fail-closed
        on malformed input."""
        return OperationEnvelope.from_dict(data)

    def load_and_verify(self, data: Dict[str, Any]) -> OperationEnvelope:
        """Rehydrate a received envelope dict and verify its signature(s)
        end-to-end. This is the receiving-party counterpart of
        :meth:`prepare_submission`. Fail-closed: malformed input, or an absent /
        invalid signature, raises. Returns the verified envelope on success."""
        envelope = self.load_envelope(data)
        self.verify(envelope)
        return envelope

    # ── custody ─────────────────────────────────────────────────────────
    def authorize_custody(
        self,
        *,
        asset_class: AssetClass,
        amount_minor: int,
        jurisdiction: str,
        kind: MovementKind,
    ) -> CustodyDecision:
        """Evaluate a proposed movement against the custody policy engine."""
        return self._custody.evaluate(
            asset_class=asset_class,
            amount_minor=amount_minor,
            jurisdiction=jurisdiction,
            kind=kind,
        )

    # ── finality ────────────────────────────────────────────────────────
    def finality_status(
        self,
        *,
        rail: RailFamily,
        asset: str,
        corridor: str,
        confirmations: int,
    ) -> OperationStatus:
        return self._finality.status(rail, asset, corridor, confirmations)

    def is_final(
        self,
        *,
        rail: RailFamily,
        asset: str,
        corridor: str,
        confirmations: int,
    ) -> bool:
        return self._finality.is_final(rail, asset, corridor, confirmations)

    # ── golden one-call gate ────────────────────────────────────────────
    def prepare_submission(
        self,
        operation: str,
        *,
        idempotency_key: str,
        correlation_id: str,
        key_id: str,
        asset_class: AssetClass,
        amount_minor: int,
        jurisdiction: str,
        kind: MovementKind,
        payload: Optional[Dict[str, Any]] = None,
        uetr: Optional[str] = None,
        signer_id: Optional[str] = None,
        classical_algorithm: Optional[str] = None,
        pqc_algorithm: Optional[str] = None,
        pqc_key_id: Optional[str] = None,
    ) -> SubmissionResult:
        """Run the full fail-closed submission gate and return a signed,
        authorized, submission-ready envelope.

        Order (each step fails closed before the next):
          1. custody authorize — DENY aborts *before* anything is built or signed
          2. build the canonical envelope, already stamped AUTHORIZED so the
             signature attests to its final (authorized) state
          3. sign it
          4. self-verify the signature
        """
        custody_decision = self.authorize_custody(
            asset_class=asset_class,
            amount_minor=amount_minor,
            jurisdiction=jurisdiction,
            kind=kind,
        )
        if not custody_decision.allowed:
            raise SovereignClientError(
                f"custody policy denied the operation: {custody_decision.reason}"
            )

        # Stamp AUTHORIZED *before* signing: signing_bytes() covers status, so
        # the signature must attest to the authorized status (a post-hoc status
        # change would invalidate it).
        envelope = self.build_operation(
            operation,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
            payload=payload,
            uetr=uetr,
            status=OperationStatus.AUTHORIZED,
        )
        self.sign(
            envelope,
            key_id=key_id,
            signer_id=signer_id,
            classical_algorithm=classical_algorithm,
            pqc_algorithm=pqc_algorithm,
            pqc_key_id=pqc_key_id,
        )
        verified = self.verify(envelope)
        return SubmissionResult(
            envelope=envelope,
            custody_decision=custody_decision,
            signature=envelope.signatures[-1],
            verified=verified,
        )


def new_hmac_client(
    key_resolver: Callable[[str], Any],
    *,
    finality: Optional[FinalityRegistry] = None,
    custody: Optional[CustodyPolicyEngine] = None,
    default_signer_id: str = "korenet",
) -> SovereignClient:
    """Convenience factory: an HMAC-backed :class:`SovereignClient`.

    ``key_resolver(key_id) -> bytes | str`` supplies key material (in prod:
    Key Vault via Workload Identity). Fails closed if no resolver is given.
    """
    if key_resolver is None:
        raise SovereignClientError("new_hmac_client requires a key_resolver")
    return SovereignClient(
        key_resolver=key_resolver,
        finality=finality,
        custody=custody,
        default_signer_id=default_signer_id,
    )


__all__: List[str] = [
    "DEFAULT_ALGORITHM",
    "SovereignClient",
    "SovereignClientError",
    "SubmissionResult",
    "new_hmac_client",
]
