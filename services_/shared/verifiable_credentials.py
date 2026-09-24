"""Verifiable credentials & selective disclosure for KoreNet (E006).

A pure-stdlib, deterministic, fail-closed verifiable-credential primitive bound to
KoreID. An accredited issuer commits to a set of claims via a per-claim HMAC
commitment (a salted Merkle-style leaf), signs the commitment root, and issues a
credential. A holder can then present *any subset* of claims (selective
disclosure) and a verifier can confirm each disclosed claim against the signed
root without ever seeing the undisclosed claims (privacy / data sovereignty).

Cryptography: HMAC-SHA256 (stdlib ``hmac``/``hashlib``). The issuer's signing key
is supplied by the caller (in production sourced from Key Vault -- never inline).
Revocation is a signed registry checked fail-closed at verification time.

Doctrine: NO_KOREID_NO_DATA, NO_SIGNATURE_NO_TRUST, NO_SILENT_FAILURES.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "CredentialError",
    "Credential",
    "Presentation",
    "CredentialIssuer",
    "CredentialVerifier",
]

_TYPE = "VC"
_DOMAIN = "IDENTITY"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CredentialError(Exception):
    """Raised on any credential integrity/authority/revocation failure. Fail-closed."""


def _canon(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    ).encode("utf-8")


def _leaf(key: bytes, name: str, value: Any, salt: str) -> str:
    """Per-claim HMAC commitment: HMAC(key, name || value || salt)."""
    msg = b"\x1f".join([name.encode("utf-8"), _canon(value), salt.encode("utf-8")])
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def _root(commitments: Mapping[str, str]) -> str:
    """Deterministic commitment root over the sorted per-claim commitments."""
    payload = _canon({k: commitments[k] for k in sorted(commitments)})
    return hashlib.sha256(payload).hexdigest()


@dataclass
class Credential:
    """A verifiable credential. The holder keeps ``claims`` + ``salts`` privately."""

    id: str
    issuer: str
    subject: str
    schema: str
    commitments: Dict[str, str]
    root: str
    signature: str
    issued_at: str
    expires_at: Optional[str]
    claims: Dict[str, Any] = field(default_factory=dict)
    salts: Dict[str, str] = field(default_factory=dict)

    def public_view(self) -> Dict[str, Any]:
        """The issuer-signed, holder-shareable envelope (no plaintext claims)."""
        return {
            "id": self.id,
            "issuer": self.issuer,
            "subject": self.subject,
            "schema": self.schema,
            "commitments": dict(self.commitments),
            "root": self.root,
            "signature": self.signature,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
        }


@dataclass
class Presentation:
    """A selective-disclosure presentation of a subset of a credential's claims."""

    credential: Dict[str, Any]  # the public_view envelope
    disclosed: Dict[str, Any]  # claim name -> value
    salts: Dict[str, str]  # claim name -> salt (only for disclosed claims)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "credential": self.credential,
            "disclosed": dict(self.disclosed),
            "salts": dict(self.salts),
        }


class CredentialIssuer:
    """Issues KoreID-bound verifiable credentials with per-claim commitments."""

    def __init__(
        self,
        issuer_kore_id: str,
        signing_key: str,
        *,
        salt_source: Optional[Callable[[], str]] = None,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        koreid.validate(issuer_kore_id)
        if not signing_key:
            raise CredentialError("issuer signing key not provisioned")
        self._issuer = issuer_kore_id
        self._key = signing_key.encode("utf-8")
        self._salt = salt_source or (lambda: os.urandom(16).hex())
        self._clock = clock or _utcnow
        self._sink = event_sink

    def _sign(self, root: str) -> str:
        return hmac.new(self._key, root.encode("utf-8"), hashlib.sha256).hexdigest()

    def issue(
        self,
        subject: str,
        schema: str,
        claims: Mapping[str, Any],
        *,
        expires_at: Optional[datetime] = None,
    ) -> Credential:
        koreid.validate(subject)
        if not schema:
            raise CredentialError("credential schema required")
        if not claims:
            raise CredentialError("credential requires at least one claim")

        salts = {name: self._salt() for name in claims}
        commitments = {
            name: _leaf(self._key, name, claims[name], salts[name]) for name in claims
        }
        root = _root(commitments)
        signature = self._sign(root)
        now = self._clock().astimezone(timezone.utc)
        payload = {
            "issuer": self._issuer,
            "subject": subject,
            "schema": schema,
            "root": root,
        }
        kid = koreid.mint(_TYPE, _DOMAIN, payload, when=now)
        cred = Credential(
            id=kid,
            issuer=self._issuer,
            subject=subject,
            schema=schema,
            commitments=commitments,
            root=root,
            signature=signature,
            issued_at=now.isoformat(),
            expires_at=(
                expires_at.astimezone(timezone.utc).isoformat() if expires_at else None
            ),
            claims=dict(claims),
            salts=salts,
        )
        if self._sink is not None:
            self._sink("vc.issued", {"id": kid, "subject": subject, "schema": schema})
        return cred

    @staticmethod
    def present(credential: Credential, disclose: Sequence[str]) -> Presentation:
        """Holder-side: build a presentation disclosing only ``disclose`` claims."""
        for name in disclose:
            if name not in credential.claims:
                raise CredentialError(f"credential has no claim {name!r}")
        return Presentation(
            credential=credential.public_view(),
            disclosed={n: credential.claims[n] for n in disclose},
            salts={n: credential.salts[n] for n in disclose},
        )


class CredentialVerifier:
    """Verifies presentations against the trusted issuer key + revocation registry."""

    def __init__(
        self,
        trusted_issuers: Mapping[str, str],
        *,
        clock: Optional[Callable[[], datetime]] = None,
    ) -> None:
        # issuer KoreID -> verification key (same HMAC key in this symmetric scheme).
        self._issuers = {k: v.encode("utf-8") for k, v in trusted_issuers.items()}
        self._revoked: Dict[str, str] = {}
        self._clock = clock or _utcnow

    def revoke(self, credential_id: str, reason: str = "") -> None:
        self._revoked[credential_id] = reason or "revoked"

    def verify(self, presentation: Presentation) -> bool:
        """Fail-closed verification of a selective-disclosure presentation.

        Confirms: issuer trusted, signature over the root valid, not
        revoked, not expired, and every disclosed claim recomputes to the
        committed leaf. Raises ``CredentialError`` on any failure.
        """
        env = presentation.credential
        issuer = env.get("issuer")
        key = self._issuers.get(issuer)
        if key is None:
            raise CredentialError(f"issuer {issuer!r} is not trusted")

        cred_id = env.get("id", "")
        if cred_id in self._revoked:
            raise CredentialError(f"credential revoked: {self._revoked[cred_id]}")

        expires_at = env.get("expires_at")
        if expires_at:
            if self._clock().astimezone(timezone.utc) >= datetime.fromisoformat(
                expires_at
            ):
                raise CredentialError("credential expired")

        commitments = env.get("commitments") or {}
        expected_root = _root(commitments)
        if not hmac.compare_digest(expected_root, env.get("root", "")):
            raise CredentialError("commitment root mismatch")

        expected_sig = hmac.new(
            key, env["root"].encode("utf-8"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected_sig, env.get("signature", "")):
            raise CredentialError("issuer signature invalid")

        # Verify each disclosed claim against its committed leaf.
        for name, value in presentation.disclosed.items():
            salt = presentation.salts.get(name)
            if salt is None:
                raise CredentialError(f"missing salt for disclosed claim {name!r}")
            committed = commitments.get(name)
            if committed is None:
                raise CredentialError(f"no commitment for claim {name!r}")
            recomputed = _leaf(key, name, value, salt)
            if not hmac.compare_digest(recomputed, committed):
                raise CredentialError(f"claim {name!r} fails commitment check")
        return True
