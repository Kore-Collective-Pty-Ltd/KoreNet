"""
Canonical Genesis Block 07 — deterministic serialization, commitment and
independent verification.

This module is deliberately standalone and side-effect free: it performs no
network I/O, no database access, no signing and no state mutation. It exists so
that Block 07 can be reconstructed and checked by a party that does NOT trust
the orchestrator that produced it.

Scope boundary (important):

    ``Block07SovereignGenesisOrchestrator`` PRODUCES the on-chain anchor and the
    LICK-sealed evidence pack. This module CONSUMES that evidence pack and
    answers, independently, whether it constitutes a valid canonical Block 07.

    A value this module cannot derive from its inputs is reported as
    ``UNRESOLVED``. It is never inferred, defaulted or fabricated.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional, Sequence

__all__ = [
    "CanonicalizationError",
    "CheckStatus",
    "Block07Check",
    "Block07VerificationResult",
    "SignerAuthority",
    "canonical_bytes",
    "canonical_json",
    "canonical_digest",
    "attestation_digest",
    "build_canonical_block07",
    "compute_commitment",
    "verify_block07",
    "verify_sealed_block07",
    "seal_signing_bytes",
    "COMMITMENT_DOMAIN",
    "COMMITMENT_DOMAIN_V1",
    "CANONICAL_PROTOCOL_VERSION",
    "SOVEREIGN_ANCHOR_BLOCK",
    "SOVEREIGN_ANCHOR_WINDOW_END",
]

# Domain separation: a Block 07 commitment must never collide with any other
# SHA-256 digest produced elsewhere in the platform.
#
# v2 adds the `previousBlock` chain-linkage field to the canonical subset, which
# changes every commitment. That was only safe to do because no authoritative
# sealed pack has ever been produced, so no production commitment exists to
# invalidate; v1 is retained so a v1 artifact can still be identified as v1
# rather than silently mis-verified under v2.
COMMITMENT_DOMAIN_V1 = b"korenet.genesis.block07.commitment.v1\x00"
COMMITMENT_DOMAIN = b"korenet.genesis.block07.commitment.v2\x00"

CANONICAL_PROTOCOL_VERSION = "7.7.7"

# The Block07 Genesis Bible fixes the sovereign anchor epoch at block 7 with a
# closing window at block 14. Both bounds are inclusive.
SOVEREIGN_ANCHOR_BLOCK = 7
SOVEREIGN_ANCHOR_WINDOW_END = 14

DEAD_ADDRESS_CANONICAL = "0x000000000000000000000000000000000000dead"

_HEX32 = re.compile(r"^0x[0-9a-f]{64}$")
_HEX_ADDR = re.compile(r"^0x[0-9a-f]{40}$")
_COMMITMENT_HEX = re.compile(r"[0-9a-fA-F]{64}")


class CanonicalizationError(ValueError):
    """Raised when a value cannot be deterministically serialized."""


class CheckStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True)
class Block07Check:
    id: str
    question: str
    status: CheckStatus
    detail: str


@dataclass(frozen=True)
class SignerAuthority:
    """The declared identity permitted to seal Block 07.

    This is supplied by the caller from an authoritative source (Key Vault +
    the certificate that anchors it). This module never derives, defaults or
    infers a signer: absent a declared authority, signer trust stays
    ``UNRESOLVED`` and the pack cannot be treated as canonical.
    """

    key_id: str
    key_vault_ref: str
    certificate_thumbprint: Optional[str] = None
    certificate_pem: Optional[bytes] = None
    public_key_pem: Optional[bytes] = None
    algorithm: str = "RS256"

    def __post_init__(self) -> None:
        if self.algorithm not in ("RS256", "ES256"):
            raise ValueError("SignerAuthority.algorithm must be RS256 or ES256")
        if not isinstance(self.key_id, str) or not self.key_id.strip():
            raise ValueError("SignerAuthority.key_id must be a nonempty string")
        if not isinstance(self.key_vault_ref, str) or not self.key_vault_ref.strip():
            raise ValueError("SignerAuthority.key_vault_ref must be a nonempty string")
        if self.certificate_thumbprint is not None and (
            not isinstance(self.certificate_thumbprint, str)
            or re.fullmatch(
                r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", self.certificate_thumbprint
            )
            is None
        ):
            raise ValueError(
                "SignerAuthority.certificate_thumbprint must be a 40 or 64 char hex thumbprint"
            )
        if self.certificate_pem is not None and (
            not isinstance(self.certificate_pem, bytes) or not self.certificate_pem
        ):
            raise ValueError("SignerAuthority.certificate_pem must be nonempty bytes")
        if self.public_key_pem is not None and (
            not isinstance(self.public_key_pem, bytes) or not self.public_key_pem
        ):
            raise ValueError("SignerAuthority.public_key_pem must be nonempty bytes")


@dataclass
class Block07VerificationResult:
    canonical: bool
    commitment: Optional[str]
    protocol_version: Optional[str]
    checks: List[Block07Check] = field(default_factory=list)

    @property
    def failed(self) -> List[Block07Check]:
        return [c for c in self.checks if c.status is CheckStatus.FAIL]

    @property
    def unresolved(self) -> List[Block07Check]:
        return [c for c in self.checks if c.status is CheckStatus.UNRESOLVED]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "canonical": self.canonical,
            "commitment": self.commitment,
            "protocolVersion": self.protocol_version,
            "failedCount": len(self.failed),
            "unresolvedCount": len(self.unresolved),
            "checks": [
                {
                    "id": c.id,
                    "question": c.question,
                    "status": c.status.value,
                    "detail": c.detail,
                }
                for c in self.checks
            ],
        }


# ── Canonical serialization ──────────────────────────────────────────────────


def _canonicalize(value: Any, path: str = "$") -> Any:
    """Reduce ``value`` to a deterministically serializable form.

    Floats are rejected outright: IEEE 754 formatting is platform-sensitive and
    has no place in a monetary commitment. Use ``int``, ``Decimal`` or ``str``.
    """
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        raise CanonicalizationError(
            f"float is not canonicalizable at {path}; use int, Decimal or str"
        )
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise CanonicalizationError(f"non-finite Decimal at {path}")
        if value.is_zero():
            return "0"
        text = format(value, "f")
        return text.rstrip("0").rstrip(".") if "." in text else text
    if isinstance(value, str):
        return value
    if isinstance(value, (bytes, bytearray)):
        return "0x" + bytes(value).hex()
    if isinstance(value, Mapping):
        out: Dict[str, Any] = {}
        for key in value:
            if not isinstance(key, str):
                raise CanonicalizationError(f"non-string mapping key {key!r} at {path}")
            out[key] = _canonicalize(value[key], f"{path}.{key}")
        # Sort here so that insertion order can never influence the digest.
        return {k: out[k] for k in sorted(out)}
    if isinstance(value, Sequence):
        # Sequence order is semantic and is preserved verbatim.
        return [_canonicalize(v, f"{path}[{i}]") for i, v in enumerate(value)]
    raise CanonicalizationError(f"unsupported type {type(value).__name__} at {path}")


def canonical_json(value: Any) -> str:
    """Deterministic JSON text: sorted keys, no whitespace, no NaN, UTF-8 safe."""
    return json.dumps(
        _canonicalize(value),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def canonical_bytes(value: Any) -> bytes:
    return canonical_json(value).encode("utf-8")


def canonical_digest(value: Any) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def attestation_digest(attestation: Mapping[str, Any]) -> str:
    """Digest of an attestation exactly as it is written to chain as calldata.

    ``Block07SovereignGenesisOrchestrator._build_attestation_calldata`` encodes
    the attestation with ``sort_keys=True, separators=(",", ":")``. This
    reproduces those bytes, so the digest can be recomputed by any party holding
    only the on-chain transaction input.
    """
    body = json.dumps(
        _canonicalize(attestation),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(body).hexdigest()


def calldata_to_attestation_digest(calldata: str) -> str:
    """Digest the attestation recovered from raw on-chain calldata."""
    raw = calldata[2:] if calldata.startswith("0x") else calldata
    body = bytes.fromhex(raw)
    decoded = json.loads(body.decode("utf-8"))
    if not isinstance(decoded, dict):
        raise CanonicalizationError("attestation calldata must contain a JSON object")
    return hashlib.sha256(body).hexdigest()


# ── Canonical model ──────────────────────────────────────────────────────────


def _norm_hash(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    lowered = value.strip().lower()
    return lowered if _HEX32.match(lowered) else None


def _norm_addr(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    lowered = value.strip().lower()
    return lowered if _HEX_ADDR.match(lowered) else None


def _leg(evidence: Mapping[str, Any], key: str) -> Dict[str, Any]:
    leg = evidence.get(key)
    return leg if isinstance(leg, Mapping) else {}


def build_canonical_block07(evidence: Mapping[str, Any]) -> Dict[str, Any]:
    """Project a sealed Block 07 evidence pack onto its canonical subset.

    Everything that is presentation, timing or operator metadata is excluded so
    that the same anchored state always produces the same commitment. Only
    values that are either on-chain or cryptographically derived from on-chain
    data are retained.
    """
    sarb = _leg(evidence, "sarb_attestation")
    investec = _leg(evidence, "investec_attestation")
    burn = _leg(evidence, "m1_burn")

    sarb_payload = sarb.get("attestation")
    investec_payload = investec.get("attestation")

    canonical: Dict[str, Any] = {
        "protocolVersion": evidence.get("version"),
        "chainId": evidence.get("chain_id"),
        "deployerAddress": _norm_addr(evidence.get("deployer_address")),
        # Always emitted, None when undeclared, so that an unlinked block commits
        # to its own unlinkedness instead of being indistinguishable from a linked one.
        "previousBlock": _norm_hash(evidence.get("previous_block_hash")),
        "sarb": {
            "bic": sarb.get("bic"),
            "txHash": _norm_hash(sarb.get("tx_hash")),
            "blockNumber": sarb.get("block_number"),
            "blockHash": _norm_hash(sarb.get("block_hash")),
            "receiptStatus": sarb.get("status"),
            "attestationDigest": (
                attestation_digest(sarb_payload)
                if isinstance(sarb_payload, Mapping)
                else None
            ),
        },
        "investec": {
            "bic": investec.get("bic"),
            "nostroAccount": investec.get("nostro_account"),
            "txHash": _norm_hash(investec.get("tx_hash")),
            "blockNumber": investec.get("block_number"),
            "blockHash": _norm_hash(investec.get("block_hash")),
            "receiptStatus": investec.get("status"),
            "attestationDigest": (
                attestation_digest(investec_payload)
                if isinstance(investec_payload, Mapping)
                else None
            ),
        },
        "m1Burn": {
            "status": burn.get("status"),
            "contract": _norm_addr(burn.get("m1_contract")),
            "deadAddress": DEAD_ADDRESS_CANONICAL if burn else None,
            "tokenDecimals": burn.get("token_decimals"),
            "burnBaseUnits": (
                str(burn["burn_base_units"])
                if burn.get("burn_base_units") is not None
                else None
            ),
            "txHash": _norm_hash(burn.get("tx_hash")),
            "blockNumber": burn.get("block_number"),
            "blockHash": _norm_hash(burn.get("block_hash")),
            "receiptStatus": burn.get("receipt_status"),
        },
    }
    return canonical


def compute_commitment(evidence: Mapping[str, Any]) -> str:
    """Domain-separated SHA-256 commitment over the canonical Block 07 subset."""
    body = canonical_bytes(build_canonical_block07(evidence))
    return hashlib.sha256(COMMITMENT_DOMAIN + body).hexdigest()


# ── Independent verification ─────────────────────────────────────────────────


def _in_anchor_window(block_number: Any) -> bool:
    return (
        isinstance(block_number, int)
        and SOVEREIGN_ANCHOR_BLOCK <= block_number <= SOVEREIGN_ANCHOR_WINDOW_END
    )


def verify_block07(
    evidence: Mapping[str, Any],
    *,
    expected_commitment: Optional[str] = None,
    known_commitments: Optional[Sequence[str]] = None,
    expected_previous_block: Optional[str] = None,
) -> Block07VerificationResult:
    """Independently determine whether ``evidence`` is a canonical Block 07.

    ``canonical`` is True only when every check passes. An ``UNRESOLVED`` check
    — evidence the caller did not supply — is NOT treated as a pass.
    """
    checks: List[Block07Check] = []

    def add(cid: str, question: str, status: CheckStatus, detail: str) -> None:
        checks.append(Block07Check(cid, question, status, detail))

    sarb = _leg(evidence, "sarb_attestation")
    investec = _leg(evidence, "investec_attestation")
    burn = _leg(evidence, "m1_burn")

    # 1. Structural completeness
    missing = [
        name
        for name, leg in (
            ("sarb_attestation", sarb),
            ("investec_attestation", investec),
            ("m1_burn", burn),
        )
        if not leg
    ]
    invalid = []
    chain_id = evidence.get("chain_id")
    if type(chain_id) is not int or chain_id <= 0:
        invalid.append("chain_id")
    if _norm_addr(evidence.get("deployer_address")) is None:
        invalid.append("deployer_address")
    for name, leg in (
        ("sarb_attestation", sarb),
        ("investec_attestation", investec),
        ("m1_burn", burn),
    ):
        for field_name in ("tx_hash", "block_hash"):
            if _norm_hash(leg.get(field_name)) is None:
                invalid.append(f"{name}.{field_name}")
        block_number = leg.get("block_number")
        if type(block_number) is not int or block_number < 0:
            invalid.append(f"{name}.block_number")
    if _norm_addr(burn.get("m1_contract")) is None:
        invalid.append("m1_burn.m1_contract")
    add(
        "B07-01",
        "Is Block 07 structurally valid?",
        CheckStatus.FAIL if missing or invalid else CheckStatus.PASS,
        (
            f"missing legs: {', '.join(missing)}; invalid fields: {', '.join(invalid)}"
            if missing or invalid
            else "all three legs and chain identifiers structurally valid"
        ),
    )

    # 2. Protocol version
    version = evidence.get("version")
    add(
        "B07-02",
        "Is the protocol version the canonical one?",
        CheckStatus.PASS if version == CANONICAL_PROTOCOL_VERSION else CheckStatus.FAIL,
        f"version={version!r} expected={CANONICAL_PROTOCOL_VERSION!r}",
    )

    # 3. Deterministic canonicalization
    try:
        commitment: Optional[str] = compute_commitment(evidence)
        add(
            "B07-03",
            "Is its canonical serialization valid?",
            CheckStatus.PASS,
            "canonicalized without ambiguity",
        )
    except CanonicalizationError as exc:
        commitment = None
        add(
            "B07-03",
            "Is its canonical serialization valid?",
            CheckStatus.FAIL,
            str(exc),
        )

    # 4. Commitment match
    if expected_commitment is None:
        add(
            "B07-04",
            "Does its commitment match the recorded one?",
            CheckStatus.UNRESOLVED,
            "no expected_commitment supplied",
        )
    elif not isinstance(expected_commitment, str) or not _COMMITMENT_HEX.fullmatch(
        expected_commitment
    ):
        add(
            "B07-04",
            "Does its commitment match the recorded one?",
            CheckStatus.FAIL,
            "expected commitment must be a 64-character hexadecimal digest",
        )
    else:
        match = commitment == expected_commitment.lower()
        add(
            "B07-04",
            "Does its commitment match the recorded one?",
            CheckStatus.PASS if match else CheckStatus.FAIL,
            "commitment matches" if match else "commitment does not match",
        )

    # 5. Attestation calldata binds to the anchored transaction
    for cid, name, leg in (
        ("B07-05", "SARB", sarb),
        ("B07-06", "Investec", investec),
    ):
        payload = leg.get("attestation")
        calldata = leg.get("calldata")
        if not isinstance(payload, Mapping):
            add(
                cid,
                f"Is the {name} attestation payload present?",
                CheckStatus.FAIL,
                "absent",
            )
        elif not isinstance(calldata, str):
            add(
                cid,
                f"Does the {name} attestation match its on-chain calldata?",
                CheckStatus.UNRESOLVED,
                "evidence pack does not carry the submitted calldata",
            )
        else:
            try:
                recovered = calldata_to_attestation_digest(calldata)
                expected_digest = attestation_digest(payload)
            except (ValueError, TypeError, UnicodeError):
                add(
                    cid,
                    f"Does the {name} attestation match its on-chain calldata?",
                    CheckStatus.FAIL,
                    "calldata or attestation cannot be encoded or decoded without ambiguity",
                )
            else:
                same = recovered == expected_digest
                add(
                    cid,
                    f"Does the {name} attestation match its on-chain calldata?",
                    CheckStatus.PASS if same else CheckStatus.FAIL,
                    f"calldata digest {recovered}",
                )

    # 6. Every anchored transaction actually succeeded on chain
    for cid, name, status_value in (
        ("B07-07", "SARB", sarb.get("status")),
        ("B07-08", "Investec", investec.get("status")),
        ("B07-09", "M1 burn", burn.get("receipt_status")),
    ):
        if name == "M1 burn" and burn.get("status") == "SKIPPED":
            add(
                cid,
                "Did the M1 burn succeed on chain?",
                CheckStatus.UNRESOLVED,
                "burn was skipped; monetary anchor is absent",
            )
            continue
        if status_value is None:
            add(
                cid,
                f"Did the {name} transaction succeed on chain?",
                CheckStatus.FAIL,
                "no receipt status",
            )
        else:
            ok = str(status_value).lower() == "0x1"
            add(
                cid,
                f"Did the {name} transaction succeed on chain?",
                CheckStatus.PASS if ok else CheckStatus.FAIL,
                f"receipt status={status_value!r}",
            )

    # 7. Anchor window
    for cid, name, leg in (
        ("B07-10", "SARB", sarb),
        ("B07-11", "Investec", investec),
    ):
        block_number = leg.get("block_number")
        add(
            cid,
            f"Did the {name} attestation land inside the sovereign anchor window?",
            CheckStatus.PASS if _in_anchor_window(block_number) else CheckStatus.FAIL,
            f"block={block_number} window="
            f"[{SOVEREIGN_ANCHOR_BLOCK},{SOVEREIGN_ANCHOR_WINDOW_END}]",
        )

    # 8. Monetary state internal consistency
    add("B07-12", *_check_monetary_consistency(burn))

    # 9. Uniqueness — a second commitment for the same epoch is a conflict
    if known_commitments is None:
        add(
            "B07-13",
            "Is there another conflicting Block 07?",
            CheckStatus.UNRESOLVED,
            "no commitment registry supplied",
        )
    elif (
        not isinstance(known_commitments, Sequence)
        or isinstance(known_commitments, (str, bytes, bytearray))
        or any(
            not isinstance(entry, str) or not _COMMITMENT_HEX.fullmatch(entry)
            for entry in known_commitments
        )
    ):
        add(
            "B07-13",
            "Is there another conflicting Block 07?",
            CheckStatus.FAIL,
            "registry must be a sequence of 64-character hexadecimal commitments",
        )
    elif not known_commitments:
        add(
            "B07-13",
            "Is there another conflicting Block 07?",
            CheckStatus.UNRESOLVED,
            "empty registry supplies no evidence of canonical membership or uniqueness",
        )
    else:
        others = {
            entry.lower() for entry in known_commitments if entry.lower() != commitment
        }
        add(
            "B07-13",
            "Is there another conflicting Block 07?",
            CheckStatus.FAIL if others else CheckStatus.PASS,
            (
                "conflicting commitments supplied"
                if others
                else "supplied commitments match; registry authority and completeness not established"
            ),
        )

    # 10. Signature / signer trust are the sealing layer's responsibility. This
    # module reports them as unresolved rather than asserting a pass it cannot
    # substantiate from its own inputs.
    if "signature" in evidence or "lick_signature" in evidence:
        add(
            "B07-14",
            "Is the seal signature valid and the signer trusted?",
            CheckStatus.UNRESOLVED,
            "signature present; verification requires the LICK key (not held here)",
        )
    else:
        add(
            "B07-14",
            "Is the seal signature valid and the signer trusted?",
            CheckStatus.FAIL,
            "evidence pack carries no seal signature",
        )

    # 11. Chain linkage (§3). A predecessor this module was not told to expect
    # cannot be confirmed, so it is reported unresolved rather than accepted.
    add("B07-18", *_check_chain_linkage(evidence, expected_previous_block))

    canonical = all(c.status is CheckStatus.PASS for c in checks)
    return Block07VerificationResult(
        canonical=canonical,
        commitment=commitment,
        protocol_version=version if isinstance(version, str) else None,
        checks=checks,
    )


def verify_sealed_block07(
    envelope: Mapping[str, Any],
    *,
    verification_key: Optional[bytes] = None,
    expected_commitment: Optional[str] = None,
    known_commitments: Optional[Sequence[str]] = None,
    expected_previous_block: Optional[str] = None,
    signer_authority: Optional["SignerAuthority"] = None,
    cosigner_authority: Optional["SignerAuthority"] = None,
    multisig_authorities: Optional[Sequence["SignerAuthority"]] = None,
) -> Block07VerificationResult:
    """Verify a persisted seal_phase envelope without granting canonical authority."""
    from korenet_infrastructure.sovereign._evidence import canonical_json as seal_json

    payload = envelope.get("evidence") if isinstance(envelope, Mapping) else None
    if not isinstance(payload, dict):
        return Block07VerificationResult(
            canonical=False,
            commitment=None,
            protocol_version=None,
            checks=[
                Block07Check(
                    "B07-15",
                    "Is the persisted evidence envelope valid?",
                    CheckStatus.FAIL,
                    "evidence must be a JSON object",
                )
            ],
        )

    try:
        canonical_bytes(payload)
        payload_bytes = seal_json(payload).encode("utf-8")
    except (ValueError, TypeError, UnicodeError):
        return Block07VerificationResult(
            canonical=False,
            commitment=None,
            protocol_version=None,
            checks=[
                Block07Check(
                    "B07-15",
                    "Is the persisted evidence envelope valid?",
                    CheckStatus.FAIL,
                    "evidence cannot be canonically serialized",
                )
            ],
        )

    result = verify_block07(
        payload,
        expected_commitment=expected_commitment,
        known_commitments=known_commitments,
        expected_previous_block=expected_previous_block,
    )
    computed_hash = hashlib.sha256(payload_bytes).hexdigest()
    recorded_hash = envelope.get("canonical_sha256")
    hash_matches = (
        isinstance(recorded_hash, str)
        and re.fullmatch(r"[0-9a-f]{64}", recorded_hash) is not None
        and hmac.compare_digest(computed_hash, recorded_hash)
    )
    result.checks.append(
        Block07Check(
            "B07-15",
            "Does the full persisted payload match its sealed hash?",
            CheckStatus.PASS if hash_matches else CheckStatus.FAIL,
            (
                "full payload hash matches"
                if hash_matches
                else "full payload hash missing or mismatched"
            ),
        )
    )

    signature = envelope.get("lick_signature_hex")
    signature_status = CheckStatus.FAIL
    if (
        not isinstance(signature, str)
        or re.fullmatch(r"[0-9a-f]{64}", signature) is None
    ):
        detail = "LICK signature missing or malformed"
    elif not hash_matches:
        detail = "payload integrity failed; signature cannot establish integrity"
    elif verification_key is None:
        signature_status = CheckStatus.UNRESOLVED
        detail = "no verification key supplied"
    elif not isinstance(verification_key, bytes) or not verification_key:
        detail = "verification key must be nonempty bytes"
    else:
        signed_bytes = seal_json(
            {
                "canonical_sha256": recorded_hash,
                "payload": payload,
            }
        ).encode("utf-8")
        expected_signature = hmac.new(
            verification_key, signed_bytes, hashlib.sha256
        ).hexdigest()
        signature_status = (
            CheckStatus.PASS
            if hmac.compare_digest(expected_signature, signature)
            else CheckStatus.FAIL
        )
        detail = (
            "HMAC matches supplied key; signer authority not established"
            if signature_status is CheckStatus.PASS
            else "HMAC verification failed"
        )
    result.checks.append(
        Block07Check(
            "B07-16",
            "Does the persisted LICK HMAC verify?",
            signature_status,
            detail,
        )
    )
    result.checks = [check for check in result.checks if check.id != "B07-14"]
    signer_status, signer_detail = _check_signer_authority(
        envelope,
        signer_authority,
        signature_status,
    )
    result.checks.append(
        Block07Check(
            "B07-14",
            "Is the seal signature valid and the signer trusted?",
            signer_status,
            signer_detail,
        )
    )
    if cosigner_authority is not None:
        cosigner_status, cosigner_detail = _check_signer_authority(
            envelope,
            cosigner_authority,
            signature_status,
            key_field="cosigner_key_id",
            thumb_field="cosigner_certificate_thumbprint",
            sig_field="cosigner_signature_base64",
            algo_field="cosigner_signature_algorithm",
            label="co-signer",
        )
        result.checks.append(
            Block07Check(
                "B07-19",
                "Is the sovereign co-signer signature valid and trusted?",
                cosigner_status,
                cosigner_detail,
            )
        )
    if multisig_authorities is not None or "signatures" in envelope:
        multisig_status, multisig_detail = _check_multisig_quorum(
            envelope,
            multisig_authorities,
            signature_status,
        )
        result.checks.append(
            Block07Check(
                "B07-20",
                "Does the multi-signature quorum verify against trusted authorities?",
                multisig_status,
                multisig_detail,
            )
        )
    recorded_commitment = payload.get("canonical_commitment")
    result.checks.append(
        Block07Check(
            "B07-17",
            "Does the sealed candidate commitment match reconstruction?",
            (
                CheckStatus.PASS
                if recorded_commitment == result.commitment
                and result.commitment is not None
                else CheckStatus.FAIL
            ),
            "candidate comparison does not establish authoritative registry membership",
        )
    )
    result.canonical = False
    return result


def _check_multisig_quorum(
    envelope: Mapping[str, Any],
    multisig_authorities: Optional[Sequence["SignerAuthority"]],
    signature_status: CheckStatus,
):
    """N-of-N multi-signature quorum over the envelope's ``signatures`` entries.

    Every declared authority must carry exactly one envelope signature that
    verifies cryptographically. Envelope entries for undeclared keys are
    witnesses — reported, never counted toward the quorum. Verification uses
    the caller-pinned raw public key when present (the HSM trust model),
    falling back to the pinned certificate otherwise.
    """
    if signature_status is CheckStatus.FAIL:
        return CheckStatus.FAIL, "seal HMAC did not verify; multi-signature trust is moot"
    entries = envelope.get("signatures")
    if not isinstance(entries, list) or any(not isinstance(e, Mapping) for e in entries):
        return CheckStatus.FAIL, "signatures must be a list of objects"
    if not multisig_authorities:
        return (
            CheckStatus.UNRESOLVED,
            "envelope carries signatures but no trusted multisig authorities were declared",
        )
    if len({a.key_id for a in multisig_authorities}) != len(multisig_authorities):
        return CheckStatus.FAIL, "declared multisig authorities contain duplicate key_ids"

    by_key: Dict[str, list] = {}
    for entry in entries:
        claimed = entry.get("key_id")
        if isinstance(claimed, str) and claimed.strip():
            by_key.setdefault(claimed.strip(), []).append(entry)

    declared_keys = {a.key_id for a in multisig_authorities}
    witnesses = sorted(k for k in by_key if k not in declared_keys)
    problems: List[str] = []
    unresolved: List[str] = []
    verified: List[str] = []

    for authority in multisig_authorities:
        matches = by_key.get(authority.key_id, [])
        if not matches:
            problems.append(f"{authority.key_id}: no signature")
            continue
        if len(matches) > 1:
            problems.append(f"{authority.key_id}: duplicate signatures")
            continue
        entry = matches[0]
        if entry.get("algorithm") != authority.algorithm:
            problems.append(f"{authority.key_id}: algorithm mismatch")
            continue
        claimed_ref = entry.get("key_vault_ref")
        if isinstance(claimed_ref, str) and not hmac.compare_digest(
            claimed_ref.strip(), authority.key_vault_ref
        ):
            problems.append(f"{authority.key_id}: vault ref mismatch")
            continue
        signature = entry.get("signature_base64")
        if not isinstance(signature, str) or not signature:
            problems.append(f"{authority.key_id}: missing or malformed signature")
            continue
        if signature_status is not CheckStatus.PASS:
            unresolved.append(authority.key_id)
            continue
        try:
            if authority.public_key_pem is not None:
                from korenet_infrastructure.genesis.block07_signature import (
                    verify_seal_signature_public_key,
                )

                verify_seal_signature_public_key(
                    seal_signing_bytes(envelope, authority),
                    signature,
                    authority.public_key_pem,
                    authority.algorithm,
                )
                verified.append(authority.key_id)
            elif (
                authority.certificate_pem is not None
                and authority.certificate_thumbprint is not None
            ):
                from korenet_infrastructure.genesis.block07_signature import (
                    verify_seal_signature,
                )

                verify_seal_signature(
                    seal_signing_bytes(envelope, authority),
                    signature,
                    authority.certificate_pem,
                    authority.certificate_thumbprint,
                    authority.algorithm,
                )
                verified.append(authority.key_id)
            else:
                unresolved.append(authority.key_id)
        except ImportError:
            unresolved.append(authority.key_id)
        except (ValueError, TypeError):
            problems.append(f"{authority.key_id}: invalid signature")

    if problems:
        return CheckStatus.FAIL, "; ".join(problems)
    if unresolved:
        return (
            CheckStatus.UNRESOLVED,
            f"cannot cryptographically verify: {', '.join(sorted(unresolved))} "
            "(no trusted key material or unverified HMAC)",
        )
    detail = f"{len(verified)}/{len(multisig_authorities)} quorum signatures verify"
    if witnesses:
        detail += f"; witness signatures present for undeclared keys: {', '.join(witnesses)}"
    return CheckStatus.PASS, detail


def _check_chain_linkage(
    evidence: Mapping[str, Any],
    expected_previous_block: Optional[str],
):
    question = "Is the previous-block reference present, well-formed and as expected?"
    raw = evidence.get("previous_block_hash")
    if raw is None:
        return (
            question,
            CheckStatus.UNRESOLVED,
            "no previous_block_hash supplied; \u00a73 chain linkage is undefined and "
            "cannot be validated",
        )
    actual = _norm_hash(raw)
    if actual is None:
        return (
            question,
            CheckStatus.FAIL,
            "previous_block_hash is not a 32-byte 0x-prefixed hex hash",
        )
    if expected_previous_block is None:
        return (
            question,
            CheckStatus.UNRESOLVED,
            "reference is well-formed but no expected predecessor was declared to "
            "compare it against",
        )
    expected = _norm_hash(expected_previous_block)
    if expected is None:
        return (
            question,
            CheckStatus.FAIL,
            "expected_previous_block is not a 32-byte 0x-prefixed hex hash",
        )
    if not hmac.compare_digest(actual, expected):
        return (
            question,
            CheckStatus.FAIL,
            f"previous-block mismatch: pack links to {actual}, expected {expected}",
        )
    return question, CheckStatus.PASS, f"chain linkage confirmed to {expected}"


def seal_signing_bytes(
    envelope: Mapping[str, Any], authority: SignerAuthority
) -> bytes:
    """Domain-separated co-signature input; excludes the co-signature itself."""
    domain = (
        f"korenet.genesis.block07.seal.{authority.algorithm.lower()}.v1\x00".encode(
            "ascii"
        )
    )
    return domain + canonical_bytes(
        {
            "algorithm": authority.algorithm,
            "signerKeyId": authority.key_id,
            "signerKeyVaultRef": authority.key_vault_ref,
            "certificateThumbprint": (authority.certificate_thumbprint or "").lower(),
            "canonicalSha256": envelope.get("canonical_sha256"),
            "lickSignatureHex": envelope.get("lick_signature_hex"),
            "evidence": envelope.get("evidence"),
        }
    )


def _check_signer_authority(
    envelope: Mapping[str, Any],
    authority: Optional[SignerAuthority],
    signature_status: CheckStatus,
    *,
    key_field: str = "signer_key_id",
    thumb_field: str = "signer_certificate_thumbprint",
    sig_field: str = "sovereign_signature_base64",
    algo_field: str = "sovereign_signature_algorithm",
    label: str = "signer",
):
    if signature_status is CheckStatus.FAIL:
        return CheckStatus.FAIL, "seal signature did not verify; signer trust is moot"
    if authority is None:
        return (
            CheckStatus.UNRESOLVED,
            f"no {label} authority declared; key provenance and certificate trust "
            "require independent evidence",
        )
    claimed = envelope.get(key_field)
    if not isinstance(claimed, str) or not claimed.strip():
        return (
            CheckStatus.UNRESOLVED,
            f"envelope carries no {key_field}, so the sealing key cannot be "
            "attributed to the declared authority",
        )
    if not hmac.compare_digest(claimed.strip(), authority.key_id):
        return (
            CheckStatus.FAIL,
            f"seal attributes itself to {label} {claimed.strip()!r}, which is not "
            f"the declared authority {authority.key_id!r}",
        )
    if signature_status is not CheckStatus.PASS:
        return (
            CheckStatus.UNRESOLVED,
            f"{label} {authority.key_id} matches the declared authority, but the "
            "HMAC was not verified against a supplied key",
        )
    if authority.certificate_thumbprint is None:
        return (
            CheckStatus.UNRESOLVED,
            f"{label} {authority.key_id} verified, but no certificate thumbprint "
            "was declared, so the trust chain is not anchored",
        )
    claimed_thumb = envelope.get(thumb_field)
    if not isinstance(claimed_thumb, str) or not hmac.compare_digest(
        claimed_thumb.strip().lower(), authority.certificate_thumbprint.lower()
    ):
        return (
            CheckStatus.FAIL,
            f"seal {label} certificate thumbprint is missing or does not match "
            "the declared trust anchor",
        )
    if authority.certificate_pem is None:
        return CheckStatus.UNRESOLVED, "trusted signer certificate was not supplied"
    signature = envelope.get(sig_field)
    if signature is None:
        return CheckStatus.UNRESOLVED, f"sovereign {label} signature was not supplied"
    if envelope.get(algo_field) != authority.algorithm:
        return (
            CheckStatus.FAIL,
            f"{label} signature algorithm differs from the trusted authority",
        )
    if not isinstance(signature, str) or not signature:
        return CheckStatus.FAIL, f"sovereign {label} signature must be nonempty base64"
    try:
        from korenet_infrastructure.genesis.block07_signature import (
            verify_seal_signature,
        )

        verify_seal_signature(
            seal_signing_bytes(envelope, authority),
            signature,
            authority.certificate_pem,
            authority.certificate_thumbprint,
            authority.algorithm,
        )
    except ImportError:
        return (
            CheckStatus.UNRESOLVED,
            "cryptography dependency unavailable for signature verification",
        )
    except (ValueError, TypeError):
        return (
            CheckStatus.FAIL,
            "sovereign co-signature or trusted certificate is invalid",
        )
    return (
        CheckStatus.PASS,
        "Co-signature verifies against the externally pinned certificate; "
        "this is certificate pinning, not CA-chain or revocation validation",
    )


def _check_monetary_consistency(burn: Mapping[str, Any]):
    question = "Is the monetary state internally consistent?"
    if not burn:
        return question, CheckStatus.FAIL, "no m1_burn leg"
    if burn.get("status") == "SKIPPED":
        return (
            question,
            CheckStatus.UNRESOLVED,
            "M1 burn skipped — Block 07 carries no monetary anchor",
        )

    decimals = burn.get("token_decimals")
    base_units = burn.get("burn_base_units")
    if decimals is None or base_units is None:
        return (
            question,
            CheckStatus.FAIL,
            "burn recorded without token_decimals/burn_base_units; the burned "
            "quantity is not interpretable",
        )
    if type(decimals) is not int:
        return question, CheckStatus.FAIL, "non-integer decimals or base units"
    decimals_i = decimals
    if type(base_units) is int:
        base_i = base_units
    elif isinstance(base_units, str) and re.fullmatch(r"[0-9]+", base_units):
        base_i = int(base_units)
    else:
        return question, CheckStatus.FAIL, "non-integer decimals or base units"
    if decimals_i < 0 or decimals_i > 36:
        return question, CheckStatus.FAIL, f"implausible token decimals: {decimals_i}"
    if base_i <= 0:
        return question, CheckStatus.FAIL, f"non-positive burn: {base_i}"
    if base_i >= 2**256:
        return question, CheckStatus.FAIL, "burn exceeds uint256"

    digits = Decimal(base_i).as_tuple().digits
    tokens = Decimal((0, digits, -decimals_i))
    return (
        question,
        CheckStatus.PASS,
        f"burn={base_i} base units at {decimals_i} dp = {format(tokens, 'f')} tokens",
    )
