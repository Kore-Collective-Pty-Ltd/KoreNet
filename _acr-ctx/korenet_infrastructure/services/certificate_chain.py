"""Real X.509 certificate-chain verification for the certificate registry.

This is the cryptographic backing for Rule 3 (INVALID_CHAIN_BLOCK). It performs
genuine verification — not a boolean passthrough — when a certificate record
carries PEM material:

* validity window of the leaf (not-before / not-after vs. the evaluation time),
* per-link signature verification (each cert is signed by the next up the chain,
  RSA-PKCS1v15 or ECDSA), terminating at a self-signed anchor,
* SHA-256 / SHA-1 thumbprint agreement with the value declared in the record.

A record supplies PEM either inline (``certificate_pem`` [+ ``chain_pem``]) or as
a single concatenated bundle (``pem_bundle``). When no PEM material is present
there is nothing to verify cryptographically, so the caller falls back to the
attested ``chain_valid`` boolean (fail-closed on an explicit ``False``).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional

logger = logging.getLogger("korenet.certificate_chain")

try:
    from cryptography import x509
    from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import (
        ec,
        ed448,
        ed25519,
        padding,
        rsa,
    )

    _CRYPTO_AVAILABLE = True
except ImportError:  # pragma: no cover - cryptography ships in the image
    _CRYPTO_AVAILABLE = False


@dataclass
class ChainVerification:
    """Outcome of cryptographic chain verification.

    ``verified`` is True/False when PEM material was present and checked, and
    None when there was nothing to verify (caller falls back to the attested
    boolean).
    """

    verified: Optional[bool]
    reason: Optional[str] = None
    thumbprint_sha256: Optional[str] = None
    thumbprint_sha1: Optional[str] = None


def _extract_pem(cert: dict) -> Optional[str]:
    """Return concatenated PEM material from a record, or None if absent."""
    if cert.get("pem_bundle"):
        return str(cert["pem_bundle"])
    parts: List[str] = []
    if cert.get("certificate_pem"):
        parts.append(str(cert["certificate_pem"]))
    chain = cert.get("chain_pem")
    if isinstance(chain, list):
        parts.extend(str(c) for c in chain)
    elif chain:
        parts.append(str(chain))
    return "\n".join(parts) if parts else None


def _load_chain(pem: str) -> List["x509.Certificate"]:
    return list(x509.load_pem_x509_certificates(pem.encode("utf-8")))


def _verify_link(cert: "x509.Certificate", issuer: "x509.Certificate") -> None:
    """Verify ``cert`` was signed by ``issuer``'s key. Raises on failure."""
    pub = issuer.public_key()
    if isinstance(pub, rsa.RSAPublicKey):
        pub.verify(
            cert.signature,
            cert.tbs_certificate_bytes,
            padding.PKCS1v15(),
            cert.signature_hash_algorithm,
        )
    elif isinstance(pub, ec.EllipticCurvePublicKey):
        pub.verify(
            cert.signature,
            cert.tbs_certificate_bytes,
            ec.ECDSA(cert.signature_hash_algorithm),
        )
    elif isinstance(pub, (ed25519.Ed25519PublicKey, ed448.Ed448PublicKey)):
        pub.verify(cert.signature, cert.tbs_certificate_bytes)
    else:  # pragma: no cover - exotic key type
        raise UnsupportedAlgorithm(
            f"unsupported issuer public key type: {type(pub).__name__}"
        )


def _not_before(cert: "x509.Certificate") -> datetime:
    try:
        return cert.not_valid_before_utc
    except AttributeError:  # pragma: no cover - older cryptography
        return cert.not_valid_before.replace(tzinfo=timezone.utc)


def _not_after(cert: "x509.Certificate") -> datetime:
    try:
        return cert.not_valid_after_utc
    except AttributeError:  # pragma: no cover - older cryptography
        return cert.not_valid_after.replace(tzinfo=timezone.utc)


def verify_chain(cert: dict, now: datetime) -> ChainVerification:
    """Cryptographically verify a certificate record's chain.

    Returns ``verified=None`` when the record carries no PEM material.
    Never raises — any parsing/verification error resolves to a definite
    ``verified=False`` (fail-closed) with a human-readable reason.
    """
    pem = _extract_pem(cert)
    if not pem:
        return ChainVerification(verified=None, reason="no PEM material to verify")
    if not _CRYPTO_AVAILABLE:  # pragma: no cover
        return ChainVerification(
            verified=False, reason="cryptography library unavailable"
        )

    try:
        chain = _load_chain(pem)
    except Exception as exc:  # noqa: BLE001 - fail-closed on any parse error
        return ChainVerification(verified=False, reason=f"unparseable PEM: {exc}")

    if not chain:
        return ChainVerification(verified=False, reason="empty certificate chain")

    leaf = chain[0]
    sha256 = leaf.fingerprint(hashes.SHA256()).hex()
    sha1 = leaf.fingerprint(hashes.SHA1()).hex()

    # Validity window of the leaf.
    if now < _not_before(leaf):
        return ChainVerification(
            False, "leaf not yet valid (notBefore in future)", sha256, sha1
        )
    if now > _not_after(leaf):
        return ChainVerification(False, "leaf expired (notAfter in past)", sha256, sha1)

    # Declared thumbprint agreement (accept SHA-1 or SHA-256, colons/case-insensitive).
    declared = str(cert.get("thumbprint", "") or "").replace(":", "").lower()
    if declared and declared not in (sha1, sha256):
        return ChainVerification(
            False, "declared thumbprint does not match leaf certificate", sha256, sha1
        )

    # Per-link signature verification up the provided chain.
    for i in range(len(chain) - 1):
        try:
            _verify_link(chain[i], chain[i + 1])
        except InvalidSignature:
            return ChainVerification(
                False,
                f"broken chain: cert[{i}] not signed by cert[{i + 1}]",
                sha256,
                sha1,
            )
        except Exception as exc:  # noqa: BLE001 - fail-closed
            return ChainVerification(
                False, f"chain verification error at link {i}: {exc}", sha256, sha1
            )

    # Terminal certificate must be self-signed (a trust anchor) for a complete chain.
    anchor = chain[-1]
    if anchor.subject != anchor.issuer:
        return ChainVerification(
            False,
            "incomplete chain: terminal certificate is not a self-signed anchor",
            sha256,
            sha1,
        )
    try:
        _verify_link(anchor, anchor)
    except Exception as exc:  # noqa: BLE001 - fail-closed
        return ChainVerification(
            False, f"trust anchor self-signature invalid: {exc}", sha256, sha1
        )

    return ChainVerification(
        verified=True, reason=None, thumbprint_sha256=sha256, thumbprint_sha1=sha1
    )
