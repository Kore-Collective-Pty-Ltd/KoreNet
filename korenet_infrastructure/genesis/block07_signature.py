"""Public-certificate verification, separate from deterministic commitments."""

from __future__ import annotations

import base64
from datetime import datetime, timezone

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa, utils


def load_trusted_signer_key(
    certificate_pem: bytes,
    thumbprint: str,
    algorithm: str = "RS256",
) -> rsa.RSAPublicKey | ec.EllipticCurvePublicKey:
    """Validate a caller-trusted public certificate and return its signing key."""
    certificate = x509.load_pem_x509_certificate(certificate_pem)
    fingerprint_algorithm = hashes.SHA256() if len(thumbprint) == 64 else hashes.SHA1()
    if certificate.fingerprint(fingerprint_algorithm).hex() != thumbprint.lower():
        raise ValueError("Certificate fingerprint does not match the trusted pin")
    now = datetime.now(timezone.utc)
    if not certificate.not_valid_before_utc <= now <= certificate.not_valid_after_utc:
        raise ValueError("Signer certificate is expired or not yet valid")
    try:
        usage = certificate.extensions.get_extension_for_class(x509.KeyUsage).value
    except x509.ExtensionNotFound as error:
        raise ValueError("Signer certificate requires a KeyUsage extension") from error
    if not usage.digital_signature:
        raise ValueError("Signer certificate does not permit digital signatures")
    public_key = certificate.public_key()
    if algorithm == "RS256":
        if not isinstance(public_key, rsa.RSAPublicKey) or public_key.key_size < 2048:
            raise ValueError("RS256 requires an RSA key of at least 2048 bits")
    elif algorithm == "ES256":
        if not isinstance(public_key, ec.EllipticCurvePublicKey) or not isinstance(
            public_key.curve, ec.SECP256R1
        ):
            raise ValueError("ES256 requires an EC P-256 key")
    else:
        raise ValueError("Unsupported signing algorithm")
    return public_key


def verify_seal_signature(
    payload: bytes,
    signature: str,
    certificate_pem: bytes,
    thumbprint: str,
    algorithm: str = "RS256",
) -> None:
    """Verify against a caller-trusted certificate pin, not a CA trust store."""
    public_key = load_trusted_signer_key(certificate_pem, thumbprint, algorithm)
    signature_bytes = base64.b64decode(signature, validate=True)
    try:
        if isinstance(public_key, rsa.RSAPublicKey):
            public_key.verify(
                signature_bytes, payload, padding.PKCS1v15(), hashes.SHA256()
            )
        else:
            if len(signature_bytes) != 64:
                raise ValueError(
                    "ES256 requires the 64-byte P1363 signature returned by Key Vault"
                )
            der_signature = utils.encode_dss_signature(
                int.from_bytes(signature_bytes[:32], "big"),
                int.from_bytes(signature_bytes[32:], "big"),
            )
            public_key.verify(der_signature, payload, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature as error:
        raise ValueError("Invalid sovereign seal signature") from error


def verify_rs256_seal(
    payload: bytes, signature: str, certificate_pem: bytes, thumbprint: str
) -> None:
    verify_seal_signature(payload, signature, certificate_pem, thumbprint, "RS256")


def public_key_pin(public_key_pem: bytes) -> str:
    """SHA-256 pin over the canonical DER (SubjectPublicKeyInfo) of a public key.

    This is the trust anchor for HSM-held keys that carry no certificate: the
    pin commits to the exact key material, which for an HSM key can never be
    exported or altered in place — rotation produces a different pin.
    """
    import hashlib

    from cryptography.hazmat.primitives import serialization

    key = serialization.load_pem_public_key(public_key_pem)
    der = key.public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return hashlib.sha256(der).hexdigest()


def load_trusted_public_key(
    public_key_pem: bytes, algorithm: str = "RS256"
) -> rsa.RSAPublicKey | ec.EllipticCurvePublicKey:
    """Validate caller-trusted raw public key material (no certificate)."""
    from cryptography.hazmat.primitives import serialization

    public_key = serialization.load_pem_public_key(public_key_pem)
    if algorithm == "RS256":
        if not isinstance(public_key, rsa.RSAPublicKey) or public_key.key_size < 2048:
            raise ValueError("RS256 requires an RSA key of at least 2048 bits")
    elif algorithm == "ES256":
        if not isinstance(public_key, ec.EllipticCurvePublicKey) or not isinstance(
            public_key.curve, ec.SECP256R1
        ):
            raise ValueError("ES256 requires an EC P-256 key")
    else:
        raise ValueError("Unsupported signing algorithm")
    return public_key


def verify_seal_signature_public_key(
    payload: bytes,
    signature: str,
    public_key_pem: bytes,
    algorithm: str = "RS256",
) -> None:
    """Verify against caller-trusted raw public key material.

    Same cryptographic verification as :func:`verify_seal_signature` but the
    trust anchor is the pinned public key itself rather than a certificate —
    the correct model for HSM-held keys that have no certificate chain.
    """
    public_key = load_trusted_public_key(public_key_pem, algorithm)
    signature_bytes = base64.b64decode(signature, validate=True)
    try:
        if isinstance(public_key, rsa.RSAPublicKey):
            public_key.verify(
                signature_bytes, payload, padding.PKCS1v15(), hashes.SHA256()
            )
        else:
            if len(signature_bytes) != 64:
                raise ValueError(
                    "ES256 requires the 64-byte P1363 signature returned by Key Vault"
                )
            der_signature = utils.encode_dss_signature(
                int.from_bytes(signature_bytes[:32], "big"),
                int.from_bytes(signature_bytes[32:], "big"),
            )
            public_key.verify(der_signature, payload, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature as error:
        raise ValueError("Invalid sovereign seal signature") from error
