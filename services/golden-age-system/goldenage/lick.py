"""LICK HMAC-SHA256 signing and verification for G.A.S.

Receipt signature convention: ``hmac-sha256:<64-hex>`` over the canonical
receipt bytes produced by ``blueprint.canonical_receipt`` (sort-keyed,
separator-compact JSON of the bound FIELDS). Verification is
``hmac.compare_digest`` — timing-safe, fail-closed when no key is
provisioned.

Certificate/artifact signing reuses the vendored sovereign evidence
envelope (``canonical_sha256`` + payload under HMAC-SHA256), identical to
the master-orchestrator LICK envelope so artifacts verify fleet-wide.
"""

from __future__ import annotations

import hashlib
import hmac

from .evidence import canonical_json, resolve_lick_hmac_key


def receipt_signature(canonical: bytes, key: bytes) -> str:
    """Sign canonical receipt bytes -> ``hmac-sha256:<hex>``."""
    return "hmac-sha256:" + hmac.new(key, canonical, hashlib.sha256).hexdigest()


def verify_receipt_signature(canonical: bytes, signature: str, key: bytes | None) -> bool:
    """Verify a receipt signature. Returns exactly True/False — never raises
    into the verifier (adapter contract), fails closed without a key."""
    if not key or not isinstance(signature, str):
        return False
    prefix, _, hexpart = signature.partition(":")
    if prefix != "hmac-sha256" or len(hexpart) != 64:
        return False
    try:
        provided = bytes.fromhex(hexpart)
    except ValueError:
        return False
    expected = hmac.new(key, canonical, hashlib.sha256).digest()
    return hmac.compare_digest(expected, provided)


def sign_artifact(payload: dict, key: bytes) -> dict:
    """LICK-signed artifact envelope: canonical SHA-256 + HMAC signature.

    Returns the full envelope — this IS the signing record; callers persist
    or publish it as the durable attestation."""
    canonical_sha = hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()
    envelope = {"canonical_sha256": canonical_sha, "payload": payload}
    blob = canonical_json(envelope).encode("utf-8")
    return {
        "canonical_sha256": canonical_sha,
        "lick_signature_hex": hmac.new(key, blob, hashlib.sha256).hexdigest(),
        "algorithm": "HMAC-SHA256",
        "payload": payload,
    }


def resolve_key(raw: str) -> bytes | None:
    """Resolve a configured LICK key; None when unconfigured (caller decides
    whether that is fail-closed or a degraded honest surface)."""
    if not (raw or "").strip():
        return None
    return resolve_lick_hmac_key(raw)
