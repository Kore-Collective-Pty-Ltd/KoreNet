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
    "canonical_bytes",
    "canonical_json",
    "canonical_digest",
    "attestation_digest",
    "build_canonical_block07",
    "compute_commitment",
    "verify_block07",
    "COMMITMENT_DOMAIN",
    "CANONICAL_PROTOCOL_VERSION",
    "SOVEREIGN_ANCHOR_BLOCK",
    "SOVEREIGN_ANCHOR_WINDOW_END",
]

# Domain separation: a Block 07 commitment must never collide with any other
# SHA-256 digest produced elsewhere in the platform.
COMMITMENT_DOMAIN = b"korenet.genesis.block07.commitment.v1\x00"

CANONICAL_PROTOCOL_VERSION = "7.7.7"

# The Block07 Genesis Bible fixes the sovereign anchor epoch at block 7 with a
# closing window at block 14. Both bounds are inclusive.
SOVEREIGN_ANCHOR_BLOCK = 7
SOVEREIGN_ANCHOR_WINDOW_END = 14

DEAD_ADDRESS_CANONICAL = "0x000000000000000000000000000000000000dead"

_HEX32 = re.compile(r"^0x[0-9a-f]{64}$")
_HEX_ADDR = re.compile(r"^0x[0-9a-f]{40}$")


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
        # Exponent-free, sign-normalised text form so that 1.50 and 1.5 differ
        # only if the source truly differs in scale.
        return format(value.normalize(), "f")
    if isinstance(value, str):
        return value
    if isinstance(value, (bytes, bytearray)):
        return "0x" + bytes(value).hex()
    if isinstance(value, Mapping):
        out: Dict[str, Any] = {}
        for key in value:
            if not isinstance(key, str):
                raise CanonicalizationError(
                    f"non-string mapping key {key!r} at {path}"
                )
            out[key] = _canonicalize(value[key], f"{path}.{key}")
        # Sort here so that insertion order can never influence the digest.
        return {k: out[k] for k in sorted(out)}
    if isinstance(value, Sequence):
        # Sequence order is semantic and is preserved verbatim.
        return [_canonicalize(v, f"{path}[{i}]") for i, v in enumerate(value)]
    raise CanonicalizationError(
        f"unsupported type {type(value).__name__} at {path}"
    )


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
    return canonical_digest(attestation)


def calldata_to_attestation_digest(calldata: str) -> str:
    """Digest the attestation recovered from raw on-chain calldata."""
    raw = calldata[2:] if calldata.startswith("0x") else calldata
    decoded = json.loads(bytes.fromhex(raw).decode("utf-8"))
    return attestation_digest(decoded)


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
                str(burn["burn_base_units"]) if burn.get("burn_base_units") is not None else None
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
    add(
        "B07-01",
        "Is Block 07 structurally valid?",
        CheckStatus.FAIL if missing else CheckStatus.PASS,
        f"missing legs: {', '.join(missing)}" if missing else "all three legs present",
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
        add("B07-03", "Is its canonical serialization valid?", CheckStatus.FAIL, str(exc))

    # 4. Commitment match
    if expected_commitment is None:
        add(
            "B07-04",
            "Does its commitment match the recorded one?",
            CheckStatus.UNRESOLVED,
            "no expected_commitment supplied",
        )
    else:
        match = commitment == expected_commitment.lower()
        add(
            "B07-04",
            "Does its commitment match the recorded one?",
            CheckStatus.PASS if match else CheckStatus.FAIL,
            f"computed={commitment} expected={expected_commitment}",
        )

    # 5. Attestation calldata binds to the anchored transaction
    for cid, name, leg in (
        ("B07-05", "SARB", sarb),
        ("B07-06", "Investec", investec),
    ):
        payload = leg.get("attestation")
        calldata = leg.get("calldata")
        if not isinstance(payload, Mapping):
            add(cid, f"Is the {name} attestation payload present?", CheckStatus.FAIL, "absent")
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
            except Exception as exc:  # malformed calldata is a failure, not unknown
                add(
                    cid,
                    f"Does the {name} attestation match its on-chain calldata?",
                    CheckStatus.FAIL,
                    f"calldata undecodable: {exc}",
                )
            else:
                same = recovered == attestation_digest(payload)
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
            add(cid, f"Did the {name} transaction succeed on chain?", CheckStatus.FAIL, "no receipt status")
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
    else:
        others = [c for c in known_commitments if c and c.lower() != commitment]
        add(
            "B07-13",
            "Is there another conflicting Block 07?",
            CheckStatus.FAIL if others else CheckStatus.PASS,
            f"conflicting commitments: {others}" if others else "no conflicting commitment",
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

    canonical = all(c.status is CheckStatus.PASS for c in checks)
    return Block07VerificationResult(
        canonical=canonical,
        commitment=commitment,
        protocol_version=version if isinstance(version, str) else None,
        checks=checks,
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
    try:
        decimals_i = int(decimals)
        base_i = int(base_units)
    except (TypeError, ValueError):
        return question, CheckStatus.FAIL, "non-integer decimals or base units"
    if decimals_i < 0 or decimals_i > 36:
        return question, CheckStatus.FAIL, f"implausible token decimals: {decimals_i}"
    if base_i <= 0:
        return question, CheckStatus.FAIL, f"non-positive burn: {base_i}"

    tokens = Decimal(base_i).scaleb(-decimals_i)
    return (
        question,
        CheckStatus.PASS,
        f"burn={base_i} base units at {decimals_i} dp = {format(tokens, 'f')} tokens",
    )
