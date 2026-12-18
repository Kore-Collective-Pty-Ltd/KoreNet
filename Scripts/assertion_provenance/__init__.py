"""Assertion-provenance primitive for KoreNet agent claims (G-P0-021).

Structural control, not prose discipline: a claim only carries authority when it
arrives with a machine-checkable provenance classification AND evidence that an
independent verifier can recompute without the claiming agent's cooperation.

Public surface:

    protocol  - the claim envelope, its enum, and the gateway decision function
    corpus    - stable hash of the governance corpus an agent claims to load
    verify    - independent, read-only, fail-closed attestation verifier
"""

from __future__ import annotations

from .corpus import (
    CORPUS_SCHEMA,
    build_corpus_manifest,
    compute_corpus_hash,
)
from .protocol import (
    ATTESTATION_SCHEMA,
    AUTHORITY_BEARING_CATEGORIES,
    CLAIM_SCHEMA,
    DECISION_ACCEPT,
    DECISION_REJECT,
    DECISION_STRIP,
    EVIDENCE_METHODS,
    KNOWN_CATEGORIES,
    PROVENANCE_ASSERTED,
    PROVENANCE_UNVERIFIABLE,
    PROVENANCE_VALUES,
    PROVENANCE_VERIFIED,
    ClaimDecision,
    enforce_claims,
    evaluate_claim,
    file_evidence_resolver,
)

__all__ = [
    "ATTESTATION_SCHEMA",
    "AUTHORITY_BEARING_CATEGORIES",
    "CLAIM_SCHEMA",
    "CORPUS_SCHEMA",
    "ClaimDecision",
    "DECISION_ACCEPT",
    "DECISION_REJECT",
    "DECISION_STRIP",
    "EVIDENCE_METHODS",
    "KNOWN_CATEGORIES",
    "PROVENANCE_ASSERTED",
    "PROVENANCE_UNVERIFIABLE",
    "PROVENANCE_VALUES",
    "PROVENANCE_VERIFIED",
    "build_corpus_manifest",
    "compute_corpus_hash",
    "enforce_claims",
    "evaluate_claim",
    "file_evidence_resolver",
]
