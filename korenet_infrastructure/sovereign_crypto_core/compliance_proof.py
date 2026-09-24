"""Enhancement #30 — Compliance-proof attachments.

Attaches verifiable compliance proof references (KYC, sanctions screen, source
of funds, travel rule, ...) to an operation and validates, at decision time,
that every *required* proof kind is present, unexpired, and verifies against an
injected verifier. Proof references are envelope-ready (digest + reference id).

Fail-closed:
* a missing required proof kind → not complete → not valid;
* an expired proof → not valid;
* a proof whose verifier returns false (or raises) → not valid.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Set

from .errors import SovereignCoreError


class ComplianceProofError(SovereignCoreError):
    code = "COMPLIANCE_PROOF_ERROR"
    category = "compliance"


class ProofKind(str, Enum):
    KYC = "KYC"
    SANCTIONS_SCREEN = "SANCTIONS_SCREEN"
    SOURCE_OF_FUNDS = "SOURCE_OF_FUNDS"
    TRAVEL_RULE = "TRAVEL_RULE"


@dataclass(frozen=True)
class ComplianceProof:
    kind: ProofKind
    reference: str
    digest: str
    issued_at_epoch: int
    expires_epoch: int

    def __post_init__(self) -> None:
        if not self.reference or not self.digest:
            raise ComplianceProofError("reference and digest are required")
        if self.expires_epoch <= self.issued_at_epoch:
            raise ComplianceProofError("expires_epoch must be after issued_at_epoch")


@dataclass
class BundleVerdict:
    complete: bool
    valid: bool
    missing: List[ProofKind] = field(default_factory=list)
    expired: List[ProofKind] = field(default_factory=list)
    invalid: List[ProofKind] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "complete": self.complete,
            "valid": self.valid,
            "missing": [k.value for k in self.missing],
            "expired": [k.value for k in self.expired],
            "invalid": [k.value for k in self.invalid],
        }


# ProofVerifier: (proof) -> bool. Injected real verifier (signature/registry).
ProofVerifier = Callable[[ComplianceProof], bool]


class ComplianceProofBundle:
    def __init__(self) -> None:
        # One proof per kind; a later attach of the same kind replaces it.
        self._proofs: Dict[ProofKind, ComplianceProof] = {}

    def attach(self, proof: ComplianceProof) -> None:
        self._proofs[proof.kind] = proof

    def validate(
        self,
        required_kinds: Set[ProofKind],
        *,
        now_epoch: int,
        verifier: ProofVerifier,
    ) -> BundleVerdict:
        if verifier is None:
            raise ComplianceProofError("a verifier must be injected (fail-closed)")

        missing: List[ProofKind] = []
        expired: List[ProofKind] = []
        invalid: List[ProofKind] = []

        for kind in sorted(required_kinds, key=lambda k: k.value):
            proof = self._proofs.get(kind)
            if proof is None:
                missing.append(kind)
                continue
            if now_epoch >= proof.expires_epoch:
                expired.append(kind)
                continue
            try:
                ok = bool(verifier(proof))
            except Exception:  # fail-closed
                ok = False
            if not ok:
                invalid.append(kind)

        complete = not missing
        valid = complete and not expired and not invalid
        return BundleVerdict(
            complete=complete,
            valid=valid,
            missing=missing,
            expired=expired,
            invalid=invalid,
        )
