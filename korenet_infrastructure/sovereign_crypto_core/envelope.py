"""Enhancement #46 — API / protobuf / event normalization.

A single canonical envelope every money-moving or state-changing call carries,
so DTOs, idempotency keys, status enums, proof references and signature
envelopes are uniform across all blockchain/monetary modules.

Design:
  * Deterministic canonical serialization (sorted keys, no whitespace) so a
    signature computed here matches one computed by any other language SDK.
  * UETR is validated through the single treasury-clearing choke-point.
  * Fail-closed: missing/invalid required fields raise, never default silently.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from korenet_infrastructure.treasury_clearing.errors import UetrFormatError
from korenet_infrastructure.treasury_clearing.uetr import UetrService

from .errors import EnvelopeValidationError

_uetr = UetrService()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class OperationStatus(str, Enum):
    """Canonical status enum shared across all modules (no ad-hoc strings)."""

    PENDING = "PENDING"
    VALIDATED = "VALIDATED"
    AUTHORIZED = "AUTHORIZED"
    SUBMITTED = "SUBMITTED"
    PROVISIONAL = "PROVISIONAL"
    FINAL = "FINAL"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    COMPENSATED = "COMPENSATED"


class ProofType(str, Enum):
    """Kinds of verifiable proof references an envelope may carry."""

    LEDGER_ANCHOR = "LEDGER_ANCHOR"
    CHAIN_TX = "CHAIN_TX"
    ZK_PROOF = "ZK_PROOF"
    RESERVE_ATTESTATION = "RESERVE_ATTESTATION"
    COMPLIANCE = "COMPLIANCE"
    BRIDGE_MESSAGE = "BRIDGE_MESSAGE"


@dataclass(frozen=True)
class ProofReference:
    """A pointer to externally-verifiable evidence (never opaque booleans)."""

    proof_type: ProofType
    reference: str
    verifier: str = ""
    verified: bool = False
    proof_id: str = ""  # canonical 36-alnum proof id (no hyphens) when present

    def __post_init__(self) -> None:
        # Doctrine: proof_id, when carried, is exactly 36 alphanumeric chars,
        # no hyphens (same canonical form as UETR). Fail-closed; never pad.
        if self.proof_id and not UetrService.is_valid(self.proof_id):
            raise EnvelopeValidationError(
                f"proofId '{self.proof_id}' must be exactly 36 alphanumeric "
                f"characters (no hyphens)"
            )

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "proofType": self.proof_type.value,
            "reference": self.reference,
            "verifier": self.verifier,
            "verified": self.verified,
        }
        if self.proof_id:
            out["proofId"] = self.proof_id
        return out


@dataclass(frozen=True)
class SignatureEnvelope:
    """Mandatory auth/signing envelope on production enforcement calls."""

    algorithm: str
    signer_id: str
    signature_b64: str
    key_id: str = ""
    signed_at: str = field(default_factory=_utcnow)
    hybrid_component: Optional["SignatureEnvelope"] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "algorithm": self.algorithm,
            "signerId": self.signer_id,
            "signature": self.signature_b64,
            "keyId": self.key_id,
            "signedAt": self.signed_at,
        }
        if self.hybrid_component is not None:
            out["hybridComponent"] = self.hybrid_component.to_dict()
        return out


@dataclass
class OperationEnvelope:
    """Canonical envelope for a single money-moving / state-changing operation."""

    operation: str
    uetr: str
    idempotency_key: str
    correlation_id: str
    payload: Dict[str, Any] = field(default_factory=dict)
    status: OperationStatus = OperationStatus.PENDING
    proofs: List[ProofReference] = field(default_factory=list)
    signatures: List[SignatureEnvelope] = field(default_factory=list)
    created_at: str = field(default_factory=_utcnow)
    # Causal parent for replayable, provable event chains. Empty for a root
    # operation. Appended last to preserve positional back-compat.
    causation_id: str = ""

    def __post_init__(self) -> None:
        if not self.operation or not isinstance(self.operation, str):
            raise EnvelopeValidationError("operation is required")
        if not self.idempotency_key:
            raise EnvelopeValidationError("idempotencyKey is required (fail-closed)")
        if not self.correlation_id:
            raise EnvelopeValidationError("correlationId is required (fail-closed)")
        if self.causation_id and not isinstance(self.causation_id, str):
            raise EnvelopeValidationError("causationId must be a string when provided")
        try:
            self.uetr = _uetr.normalize(self.uetr)
        except UetrFormatError as exc:
            raise EnvelopeValidationError(str(exc)) from exc

    def signing_bytes(self) -> bytes:
        """Deterministic bytes to sign — excludes signatures/proofs so the
        digest is stable regardless of how many parties have signed."""
        canonical = {
            "operation": self.operation,
            "uetr": self.uetr,
            "idempotencyKey": self.idempotency_key,
            "correlationId": self.correlation_id,
            "payload": self.payload,
            "status": self.status.value,
            "createdAt": self.created_at,
        }
        # Only fold causationId into the signing digest when the operation is
        # part of a causal chain. Root operations sign exactly as before, so
        # existing signatures and cross-SDK digests stay byte-for-byte stable.
        if self.causation_id:
            canonical["causationId"] = self.causation_id
        return json.dumps(
            canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("utf-8")

    def add_proof(self, proof: ProofReference) -> None:
        self.proofs.append(proof)

    def add_signature(self, sig: SignatureEnvelope) -> None:
        self.signatures.append(sig)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "operation": self.operation,
            "uetr": self.uetr,
            "idempotencyKey": self.idempotency_key,
            "correlationId": self.correlation_id,
            "causationId": self.causation_id,
            "payload": self.payload,
            "status": self.status.value,
            "proofs": [p.to_dict() for p in self.proofs],
            "signatures": [s.to_dict() for s in self.signatures],
            "createdAt": self.created_at,
        }

    def derive_child(
        self,
        operation: str,
        *,
        idempotency_key: str,
        payload: Optional[Dict[str, Any]] = None,
        uetr: Optional[str] = None,
        status: OperationStatus = OperationStatus.PENDING,
    ) -> "OperationEnvelope":
        """Spawn a downstream operation in the SAME correlation chain.

        The child inherits ``correlation_id`` and sets ``causation_id`` to this
        envelope's ``idempotency_key`` so the causal parent is provable and the
        whole chain is replayable end to end (repo doctrine: every failure must
        be traceable and replayable). A fresh canonical UETR is minted unless an
        explicit one is supplied.
        """
        return OperationEnvelope(
            operation=operation,
            uetr=uetr if uetr is not None else _uetr.generate(),
            idempotency_key=idempotency_key,
            correlation_id=self.correlation_id,
            causation_id=self.idempotency_key,
            payload=dict(payload or {}),
            status=status,
        )

    @staticmethod
    def new_uetr(prefix: str = "") -> str:
        return _uetr.generate(prefix=prefix)

    @staticmethod
    def new_proof_id(prefix: str = "") -> str:
        """Mint a canonical 36-alnum proof id (same fail-closed form as UETR)."""
        return _uetr.generate(prefix=prefix)
