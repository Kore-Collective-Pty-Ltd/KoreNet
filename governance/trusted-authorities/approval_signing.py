#!/usr/bin/env python3
"""RS256 approval-envelope signing that mirrors the KoreNet runbook-executor.

FAIL-CLOSED and NON-AUTHORITATIVE: this module only performs cryptographic
signing with a PRIVATE KEY THE OPERATOR ALREADY CONTROLS. It never fabricates
authority, never lifts a gate, and never executes a runbook. A signed approval
envelope produced here is still subject to EVERY executor gate (trusted-authority
registry membership, nonce single-use, PNR preflight, receipt signing, and the
exact ``CONFIRM RUNBOOK EXECUTION: <runbookId>`` confirmation phrase).

The canonicalization here is a byte-for-byte port of ``canonicalize`` in
``Tools/runbook-executor/src/approvalEnvelope.ts`` so that a signature produced
here verifies inside the executor with no ambiguity:
  - object keys sorted ascending, ``undefined`` (Python ``None`` sentinel) skipped
  - strings emitted as JSON (non-ASCII kept, matching JS ``JSON.stringify``)
  - only finite numbers allowed
  - signature = RSASSA-PKCS1-v1_5 over SHA-256 of the canonical payload, base64
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

# Mirrors approvalEnvelope.ts constants.
APPROVAL_ENVELOPE_VERSION = 1
MAX_APPROVAL_LIFETIME_MS = 5 * 60 * 1000
MAX_CLOCK_SKEW_MS = 30 * 1000
NONCE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
SHA256_HEX_PATTERN = re.compile(r"^[a-f0-9]{64}$")

# A sentinel distinguishing "explicitly null" (kept, like JS null) from
# "absent" (skipped, like JS undefined). Callers should simply omit absent keys.
_UNDEFINED = object()


class ApprovalSigningError(ValueError):
    """Raised when signing inputs violate the fail-closed contract."""


def _canonicalize(value: Any) -> str:
    """Port of the executor's canonicalize(): deterministic JSON string."""
    if value is _UNDEFINED:
        raise ApprovalSigningError("undefined is not valid canonical JSON")
    if value is None or isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        # bool handled above; reject non-finite to match JS Number.isFinite guard.
        if isinstance(value, float) and (
            value != value or value in (float("inf"), float("-inf"))
        ):
            raise ApprovalSigningError(
                "Non-finite numbers are not valid canonical JSON"
            )
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(_canonicalize(item) for item in value) + "]"
    if isinstance(value, Mapping):
        parts = []
        for key in sorted(value.keys()):
            if not isinstance(key, str):
                raise ApprovalSigningError("canonical JSON object keys must be strings")
            item = value[key]
            if item is _UNDEFINED:
                continue
            parts.append(f"{json.dumps(key, ensure_ascii=False)}:{_canonicalize(item)}")
        return "{" + ",".join(parts) + "}"
    raise ApprovalSigningError(
        f"Unsupported canonical JSON value: {type(value).__name__}"
    )


def canonical_json(value: Any) -> str:
    """Public canonicalizer used for both the envelope payload and parameters."""
    return _canonicalize(value)


def hash_parameters(parameters: Mapping[str, Any]) -> str:
    """SHA-256 hex of the canonical parameters (matches hashApprovalParameters)."""
    if not isinstance(parameters, Mapping):
        raise ApprovalSigningError("parameters must be a JSON object")
    return hashlib.sha256(canonical_json(parameters).encode("utf-8")).hexdigest()


def generate_rsa_keypair(bits: int = 4096) -> tuple[str, str]:
    """Generate an RSA keypair; returns (private_pem, public_pem) as PEM strings.

    The private key is returned to the caller ONLY — it is never persisted by
    this function. Callers that store it are responsible for protecting it.
    """
    if bits < 2048:
        raise ApprovalSigningError("RSA key size must be >= 2048 bits for RS256")
    key = rsa.generate_private_key(public_exponent=65537, key_size=bits)
    private_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    public_pem = (
        key.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("utf-8")
    )
    return private_pem, public_pem


def load_rsa_public_key(public_key_pem: str) -> rsa.RSAPublicKey:
    """Load + assert an RSA public key (the executor requires asymmetricKeyType===rsa)."""
    try:
        key = serialization.load_pem_public_key(public_key_pem.encode("utf-8"))
    except Exception as exc:  # noqa: BLE001 - surface a fail-closed message
        raise ApprovalSigningError(
            f"publicKeyPem is not a valid PEM public key: {exc}"
        ) from exc
    if not isinstance(key, rsa.RSAPublicKey):
        raise ApprovalSigningError("publicKeyPem must be an RSA public key")
    return key


def public_key_fingerprint(public_key_pem: str) -> str:
    """Stable SHA-256 fingerprint of the DER SubjectPublicKeyInfo (for cataloguing)."""
    key = load_rsa_public_key(public_key_pem)
    der = key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return "sha256:" + hashlib.sha256(der).hexdigest()


def derive_public_key_pem(private_key_pem: str, password: bytes | None = None) -> str:
    """Derive the public PEM from a private key PEM (for registry entry authoring)."""
    key = _load_rsa_private_key(private_key_pem, password)
    return (
        key.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("utf-8")
    )


def _load_rsa_private_key(
    private_key_pem: str, password: bytes | None
) -> rsa.RSAPrivateKey:
    try:
        key = serialization.load_pem_private_key(
            private_key_pem.encode("utf-8"), password=password
        )
    except Exception as exc:  # noqa: BLE001
        raise ApprovalSigningError(f"private key is not a valid PEM: {exc}") from exc
    if not isinstance(key, rsa.RSAPrivateKey):
        raise ApprovalSigningError("signing key must be an RSA private key (RS256)")
    return key


@dataclass(frozen=True)
class ApprovalEnvelope:
    """The exact envelope shape the executor verifies (version 1, RS256)."""

    version: int
    algorithm: str
    authorityId: str
    authorityRole: str
    sourceChannel: str
    runbookId: str
    correlationId: str
    parametersSha256: str
    nonce: str
    issuedAt: str
    expiresAt: str
    signature: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "algorithm": self.algorithm,
            "authorityId": self.authorityId,
            "authorityRole": self.authorityRole,
            "sourceChannel": self.sourceChannel,
            "runbookId": self.runbookId,
            "correlationId": self.correlationId,
            "parametersSha256": self.parametersSha256,
            "nonce": self.nonce,
            "issuedAt": self.issuedAt,
            "expiresAt": self.expiresAt,
            "signature": self.signature,
        }


def generate_nonce() -> str:
    """A URL-safe base64 nonce matching ^[A-Za-z0-9_-]{16,128}$."""
    return (
        base64.urlsafe_b64encode(uuid.uuid4().bytes + uuid.uuid4().bytes)
        .rstrip(b"=")
        .decode("ascii")
    )


def build_signed_envelope(
    *,
    private_key_pem: str,
    authority_id: str,
    authority_role: str,
    source_channel: str,
    runbook_id: str,
    parameters: Mapping[str, Any],
    correlation_id: str | None = None,
    nonce: str | None = None,
    issued_at: datetime | None = None,
    lifetime_seconds: int = 300,
    password: bytes | None = None,
) -> ApprovalEnvelope:
    """Produce a signed, self-verified RS256 approval envelope.

    Fail-closed: rejects non-RSA keys, the reserved ``pandora`` channel, blank
    identity fields, out-of-range lifetimes, and malformed nonces BEFORE signing,
    then self-verifies the signature so a bad envelope is never emitted.
    """
    if not authority_id.strip():
        raise ApprovalSigningError("authority_id is required")
    if not authority_role.strip():
        raise ApprovalSigningError("authority_role is required")
    if not source_channel.strip():
        raise ApprovalSigningError("source_channel is required")
    if source_channel.strip().lower() == "pandora":
        raise ApprovalSigningError(
            "source_channel 'pandora' is permanently rejected by the executor"
        )
    if not runbook_id.strip():
        raise ApprovalSigningError("runbook_id is required")
    if lifetime_seconds <= 0 or lifetime_seconds * 1000 > MAX_APPROVAL_LIFETIME_MS:
        raise ApprovalSigningError(
            "lifetime must be positive and <= 300 seconds (5 minutes)"
        )

    key = _load_rsa_private_key(private_key_pem, password)

    correlation_id = correlation_id or str(uuid.uuid4())
    _assert_uuid(correlation_id, "correlation_id")
    nonce = nonce or generate_nonce()
    if not NONCE_PATTERN.match(nonce):
        raise ApprovalSigningError("nonce must match ^[A-Za-z0-9_-]{16,128}$")

    issued = (issued_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    expires = issued + timedelta(seconds=lifetime_seconds)
    parameters_sha256 = hash_parameters(parameters)

    unsigned = {
        "version": APPROVAL_ENVELOPE_VERSION,
        "algorithm": "RS256",
        "authorityId": authority_id,
        "authorityRole": authority_role,
        "sourceChannel": source_channel,
        "runbookId": runbook_id,
        "correlationId": correlation_id,
        "parametersSha256": parameters_sha256,
        "nonce": nonce,
        "issuedAt": _iso(issued),
        "expiresAt": _iso(expires),
    }
    payload = canonical_json(unsigned).encode("utf-8")
    signature = key.sign(payload, padding.PKCS1v15(), hashes.SHA256())
    signature_b64 = base64.b64encode(signature).decode("ascii")

    envelope = ApprovalEnvelope(signature=signature_b64, **unsigned)
    # Self-verify: never emit an envelope that would not verify.
    if not verify_envelope(
        envelope.to_dict(), derive_public_key_pem(private_key_pem, password)
    ):
        raise ApprovalSigningError(
            "internal error: produced signature failed self-verification"
        )
    return envelope


def verify_envelope(envelope: Mapping[str, Any], public_key_pem: str) -> bool:
    """Verify an envelope's RS256 signature against a public key PEM."""
    try:
        key = load_rsa_public_key(public_key_pem)
        signature = base64.b64decode(str(envelope["signature"]))
        unsigned = {k: v for k, v in envelope.items() if k != "signature"}
        payload = canonical_json(unsigned).encode("utf-8")
        key.verify(signature, payload, padding.PKCS1v15(), hashes.SHA256())
        return True
    except (InvalidSignature, ApprovalSigningError, KeyError, ValueError):
        return False


def evaluate_envelope(
    envelope: Mapping[str, Any],
    public_key_pem: str,
    *,
    parameters: Mapping[str, Any] | None = None,
    runbook_id: str | None = None,
    correlation_id: str | None = None,
    now: datetime | None = None,
) -> tuple[bool, str]:
    """Mirror the executor's structural/temporal/signature checks (READ-ONLY).

    Returns ``(allowed, reason)``. This does NOT enforce the single-use nonce
    store or acceptance-receipt signing — those are stateful/runtime concerns the
    executor owns. ``allowed=True`` here means the envelope is well-formed, in
    date, bound to the given context (if supplied), and its RS256 signature
    verifies against ``public_key_pem``. It authorises nothing.
    """
    required = (
        "version",
        "algorithm",
        "authorityId",
        "authorityRole",
        "sourceChannel",
        "runbookId",
        "correlationId",
        "parametersSha256",
        "nonce",
        "issuedAt",
        "expiresAt",
        "signature",
    )
    missing = [k for k in required if k not in envelope]
    if missing:
        return False, f"APPROVAL_MALFORMED: missing {','.join(missing)}"
    if envelope["version"] != APPROVAL_ENVELOPE_VERSION:
        return False, "APPROVAL_VERSION_UNSUPPORTED"
    if envelope["algorithm"] != "RS256":
        return False, "APPROVAL_ALGORITHM_UNSUPPORTED"
    if str(envelope["sourceChannel"]).strip().lower() == "pandora":
        return False, "APPROVAL_AUTHORITY_UNTRUSTED: reserved 'pandora' channel"
    if runbook_id is not None and envelope["runbookId"] != runbook_id:
        return False, "APPROVAL_CONTEXT_MISMATCH: runbookId"
    if correlation_id is not None and envelope["correlationId"] != correlation_id:
        return False, "APPROVAL_CONTEXT_MISMATCH: correlationId"
    if not SHA256_HEX_PATTERN.match(str(envelope["parametersSha256"])):
        return False, "APPROVAL_PARAMETERS_MISMATCH: bad hash format"
    if parameters is not None and envelope["parametersSha256"] != hash_parameters(
        parameters
    ):
        return False, "APPROVAL_PARAMETERS_MISMATCH: hash does not match parameters"
    if not NONCE_PATTERN.match(str(envelope["nonce"])):
        return False, "APPROVAL_NONCE_INVALID"

    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    try:
        issued = _parse_iso(str(envelope["issuedAt"]))
        expires = _parse_iso(str(envelope["expiresAt"]))
    except ApprovalSigningError:
        return False, "APPROVAL_TIME_INVALID"
    now_ms = now.timestamp() * 1000
    issued_ms = issued.timestamp() * 1000
    expires_ms = expires.timestamp() * 1000
    if issued_ms > now_ms + MAX_CLOCK_SKEW_MS or expires_ms <= now_ms:
        return False, "APPROVAL_EXPIRED_OR_NOT_YET_VALID"
    if expires_ms <= issued_ms or expires_ms - issued_ms > MAX_APPROVAL_LIFETIME_MS:
        return False, "APPROVAL_LIFETIME_INVALID"

    if not verify_envelope(envelope, public_key_pem):
        return False, "APPROVAL_SIGNATURE_INVALID"
    return True, "OK"


def _parse_iso(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError) as exc:
        raise ApprovalSigningError(f"invalid ISO-8601 timestamp: {value}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _iso(value: datetime) -> str:
    """ISO-8601 with millisecond precision + trailing Z (JS Date.toISOString shape)."""
    return (
        value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.")
        + f"{value.microsecond // 1000:03d}Z"
    )


def _assert_uuid(value: str, field: str) -> None:
    try:
        uuid.UUID(value)
    except (ValueError, AttributeError, TypeError) as exc:
        raise ApprovalSigningError(f"{field} must be a UUID") from exc
