"""Offline verification of the Technical Custodian attestation on KORE-SSCD-2025-001.

Checks the full chain without Key Vault, MCP, or any network call:

    document text -> declarationBodySha256 -> canonical payload -> payloadSha256
                  -> ECDSA P-256 signature under the published public key

Exit code 0 on success, 1 on any mismatch.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import pathlib
import sys

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils

DECLARATION = pathlib.Path(
    "docs/governance/SUPERSEDING_SOVEREIGN_CONTROL_DECLARATION.md"
)

# The phrase also appears in Article 3 prose, so the anchor is the *heading line*,
# identified by prefix — not the first occurrence of the phrase anywhere in the text.
HEADING_PREFIX = "**Technical Custodian attestation"

# The Sovereign Authority block sits inside the attested body, so recording a signature
# in this file necessarily invalidates the attestation. Detected to tell that apart from
# tampering, which produces an identical digest mismatch.
SOVEREIGN_PLACEHOLDER = (
    "| **Sovereign Authority** | Bryan Wayne Maiden | __________________ |"
)

RECORDED = {
    "declarationBodySha256": "b60b4656c9158aa75faf9ed09580f6354c9bcb76cdd8caf4d71e6eb5d91742aa",
    "payloadSha256": "54c823157c7fc0ac9f076c3044dc966af5216a6e16ab2f721a808887280f9281",
    "signature": (
        "I53typvt1srip5b9xxrboemTtO24HpdMRMXIx1N8Ygz7XdsuHmnpGKaHQg3mBj5L"
        "D7Hqr+Mrz/iciuLUhyGAiA=="
    ),
    "publicKeyX": "vyH9QFk/ep4LEqmYzWYKC9M7nfg59JPP3uaJgaViR/c=",
    "publicKeyY": "vFWcM8GlO4TshX0lptpnljhPB1s/wBT0lOB3thH2Zy4=",
    "timestamp": "2026-09-14T03:05:00Z",
}


def canonical_payload(body_sha256: str) -> str:
    payload = {
        "attestation": "TECHNICAL_CUSTODIAN_ACKNOWLEDGEMENT",
        "confersAuthority": False,
        "countsTowardAuthorizationQuorum": False,
        "coverageRule": (
            "sha256 over all lines preceding the 'Technical Custodian attestation' "
            "heading, LF-joined, UTF-8"
        ),
        "declarationBodySha256": body_sha256,
        "documentReference": "KORE-SSCD-2025-001",
        "signatory": "Benjii Prime",
        "signatoryRole": "AI Operator / Technical Custodian",
        "sovereignSignaturePresent": False,
        "timestamp": RECORDED["timestamp"],
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def attested_body_sha256(declaration: pathlib.Path) -> str:
    lines = declaration.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    headings = [i for i, line in enumerate(lines) if line.startswith(HEADING_PREFIX)]
    if len(headings) != 1:
        raise SystemExit(
            f"expected exactly one attestation heading, found {len(headings)}"
        )
    return hashlib.sha256("\n".join(lines[: headings[0]]).encode("utf-8")).hexdigest()


def sovereign_block_unsigned(declaration: pathlib.Path) -> bool:
    return SOVEREIGN_PLACEHOLDER in declaration.read_text(encoding="utf-8")


def verify_signature(payload_sha256: bytes) -> bool:
    numbers = ec.EllipticCurvePublicNumbers(
        x=int.from_bytes(base64.b64decode(RECORDED["publicKeyX"]), "big"),
        y=int.from_bytes(base64.b64decode(RECORDED["publicKeyY"]), "big"),
        curve=ec.SECP256R1(),
    )
    raw = base64.b64decode(RECORDED["signature"])
    if len(raw) != 64:
        raise SystemExit(f"expected a 64-byte r||s signature, got {len(raw)} bytes")
    der = utils.encode_dss_signature(
        int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")
    )
    try:
        numbers.public_key().verify(
            der, payload_sha256, ec.ECDSA(utils.Prehashed(hashes.SHA256()))
        )
    except InvalidSignature:
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--declaration", type=pathlib.Path, default=DECLARATION)
    arguments = parser.parse_args()

    body_sha256 = attested_body_sha256(arguments.declaration)
    payload = canonical_payload(body_sha256)
    payload_digest = hashlib.sha256(payload.encode("utf-8")).digest()

    checks = [
        (
            "declarationBodySha256 matches the document text",
            body_sha256 == RECORDED["declarationBodySha256"],
            body_sha256,
        ),
        (
            "payloadSha256 matches the reconstructed canonical payload",
            payload_digest.hex() == RECORDED["payloadSha256"],
            payload_digest.hex(),
        ),
        (
            "ES256 signature verifies under the published public key",
            verify_signature(payload_digest),
            RECORDED["signature"][:24] + "...",
        ),
    ]

    for description, passed, observed in checks:
        print(f"[{'PASS' if passed else 'FAIL'}] {description}\n       {observed}")

    if all(passed for _, passed, _ in checks):
        print(
            "\nAttestation verified. This confirms the AI Operator acknowledged this text;"
        )
        print("it is not a sovereign signature and does not execute the declaration.")
        return 0

    if sovereign_block_unsigned(arguments.declaration):
        print(
            "\nThe attested text has changed and the Sovereign Authority block is still"
        )
        print(
            "blank, so this is not an expected invalidation. Treat it as tampering until"
        )
        print("the diff above the attestation heading is explained.")
    else:
        print(
            "\nThe Sovereign Authority block is no longer blank. The attestation covers"
        )
        print(
            "the UNSIGNED text, so a signature recorded in this file invalidates it by"
        )
        print(
            "design - this is expected, not tampering. The custodian attestation must be"
        )
        print("re-issued over the signed text, or removed as spent.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
