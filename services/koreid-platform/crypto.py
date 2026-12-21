"""KoreID cryptographic primitives — real, no-stub crypto.

Provides the actual cryptographic operations the identity platform relies on:

  * Ed25519 keypair generation, detached-JWS signing/verification (issuer keys
    for Verifiable Credentials and DID verification methods).
  * ES256 (ECDSA P-256) and EdDSA signature verification over WebAuthn assertion
    data (passkey login).
  * AES-256-GCM authenticated encryption for the Credential Vault (envelope
    encryption; the data-encryption key is sourced from Azure Key Vault in
    production via ``KOREID_VAULT_KEY_B64`` — never inlined).
  * base64url helpers + did:key style multibase encoding.

All signing keys come from the environment (Key Vault-projected) — this module
never hardcodes a key. If no key is configured, the vault fails closed.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from typing import Any, Dict, Optional, Tuple

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, utils as asym_utils
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

__all__ = [
    "CryptoError",
    "b64u_encode",
    "b64u_decode",
    "generate_ed25519_keypair",
    "ed25519_public_multibase",
    "sign_detached_jws",
    "verify_detached_jws",
    "verify_webauthn_assertion",
    "CredentialVault",
]


class CryptoError(Exception):
    """Raised on any cryptographic failure (fail-closed)."""


# --------------------------------------------------------------------------- base64url

def b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64u_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


# --------------------------------------------------------------------------- Ed25519 / JWS

def generate_ed25519_keypair() -> Tuple[bytes, bytes]:
    """Return (private_key_raw_32, public_key_raw_32)."""
    sk = ed25519.Ed25519PrivateKey.generate()
    priv = sk.private_bytes(
        serialization.Encoding.Raw,
        serialization.PrivateFormat.Raw,
        serialization.NoEncryption(),
    )
    pub = sk.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    return priv, pub


def ed25519_public_multibase(public_raw: bytes) -> str:
    """did:key multibase (base58btc 'z' prefix, multicodec 0xed01) for an Ed25519 key."""
    prefixed = b"\xed\x01" + public_raw
    return "z" + _b58encode(prefixed)


def sign_detached_jws(private_raw: bytes, payload: Dict[str, Any]) -> str:
    """Produce a detached JWS (EdDSA) over the canonical JSON of ``payload``.

    Detached form: ``<protected_header_b64u>..<signature_b64u>`` (RFC 7797).
    """
    sk = ed25519.Ed25519PrivateKey.from_private_bytes(private_raw)
    header = {"alg": "EdDSA", "b64": False, "crit": ["b64"]}
    protected = b64u_encode(json.dumps(header, separators=(",", ":")).encode())
    signing_input = (protected + ".").encode("ascii") + _canonical(payload)
    sig = sk.sign(signing_input)
    return f"{protected}..{b64u_encode(sig)}"


def verify_detached_jws(public_raw: bytes, payload: Dict[str, Any], jws: str) -> bool:
    """Verify a detached EdDSA JWS produced by :func:`sign_detached_jws`."""
    try:
        protected, empty, sig_b64 = jws.split(".")
        if empty != "":
            return False
        signing_input = (protected + ".").encode("ascii") + _canonical(payload)
        pk = ed25519.Ed25519PublicKey.from_public_bytes(public_raw)
        pk.verify(b64u_decode(sig_b64), signing_input)
        return True
    except (InvalidSignature, ValueError, CryptoError):
        return False


# --------------------------------------------------------------------------- WebAuthn assertion

def verify_webauthn_assertion(
    *,
    algorithm: str,
    public_key_raw: bytes,
    authenticator_data: bytes,
    client_data_json: bytes,
    signature: bytes,
) -> bool:
    """Verify a WebAuthn assertion signature (the real FIDO2 verification core).

    The authenticator signs ``authenticatorData || SHA256(clientDataJSON)``.
    Supports ES256 (ECDSA P-256, DER signature) and EdDSA (Ed25519, raw 64-byte
    signature) — the two dominant passkey algorithms.

    ``public_key_raw`` for ES256 is the uncompressed point (0x04 || X || Y, 65 bytes);
    for EdDSA it is the 32-byte raw public key.
    """
    client_data_hash = hashlib.sha256(client_data_json).digest()
    signed = authenticator_data + client_data_hash
    try:
        if algorithm == "ES256":
            pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public_key_raw)
            pub.verify(signature, signed, ec.ECDSA(hashes.SHA256()))
            return True
        if algorithm == "EdDSA":
            pub = ed25519.Ed25519PublicKey.from_public_bytes(public_key_raw)
            pub.verify(signature, signed)
            return True
        raise CryptoError(f"unsupported WebAuthn algorithm: {algorithm}")
    except (InvalidSignature, ValueError):
        return False


# --------------------------------------------------------------------------- Credential Vault

class CredentialVault:
    """AES-256-GCM authenticated encryption for the Credential Vault.

    The data-encryption key is a 32-byte key provided base64 in
    ``KOREID_VAULT_KEY_B64`` (Key Vault-projected in production). Fail-closed:
    if no key is configured the vault refuses to seal/open.
    """

    def __init__(self, key: Optional[bytes] = None) -> None:
        if key is None:
            b64 = os.getenv("KOREID_VAULT_KEY_B64", "").strip()
            key = base64.b64decode(b64) if b64 else None
        if key is not None and len(key) != 32:
            raise CryptoError("vault key must be 32 bytes (AES-256)")
        self._key = key

    @property
    def configured(self) -> bool:
        return self._key is not None

    def seal(self, plaintext: bytes, *, aad: bytes = b"koreid-vault") -> str:
        if self._key is None:
            raise CryptoError("credential vault key not configured (fail-closed)")
        nonce = os.urandom(12)
        ct = AESGCM(self._key).encrypt(nonce, plaintext, aad)
        return b64u_encode(nonce) + "." + b64u_encode(ct)

    def open(self, sealed: str, *, aad: bytes = b"koreid-vault") -> bytes:
        if self._key is None:
            raise CryptoError("credential vault key not configured (fail-closed)")
        try:
            nonce_b64, ct_b64 = sealed.split(".")
            return AESGCM(self._key).decrypt(b64u_decode(nonce_b64), b64u_decode(ct_b64), aad)
        except (ValueError, InvalidSignature, InvalidTag) as exc:
            raise CryptoError("vault open failed (tamper or wrong key)") from exc


# --------------------------------------------------------------------------- internals

def _canonical(payload: Dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


_B58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _b58encode(data: bytes) -> str:
    n = int.from_bytes(data, "big")
    out = ""
    while n > 0:
        n, rem = divmod(n, 58)
        out = _B58_ALPHABET[rem] + out
    pad = len(data) - len(data.lstrip(b"\x00"))
    return _B58_ALPHABET[0] * pad + out
