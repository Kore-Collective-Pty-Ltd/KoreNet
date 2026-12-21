"""KoreID Verifiable Credentials issuer — W3C VC data model, real signatures.

Issues and verifies W3C Verifiable Credentials signed with the issuer's Ed25519
key (Self-Sovereign Identity). The issuer key is generated at process start and
its public multibase is exposed as a did:key verification method; in production
the private key is a Key Vault key referenced via Workload Identity (the
``load_issuer_key`` hook returns it) — never inlined.

A credential is signed by producing a detached EdDSA JWS over the canonical
credential document (minus the ``proof`` block); verification recomputes it.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import crypto

__all__ = ["VerifiableCredentialService"]


class VerifiableCredentialService:
    def __init__(self) -> None:
        priv, pub = self._load_issuer_key()
        self._priv = priv
        self._pub = pub
        self.issuer_did = "did:key:" + crypto.ed25519_public_multibase(pub)

    @staticmethod
    def _load_issuer_key() -> "tuple[bytes, bytes]":
        # Production: key from Key Vault (base64 raw Ed25519 private). Dev: generate.
        b64 = os.getenv("KOREID_ISSUER_KEY_B64", "").strip()
        if b64:
            import base64
            priv = base64.b64decode(b64)
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.primitives.asymmetric import ed25519
            sk = ed25519.Ed25519PrivateKey.from_private_bytes(priv)
            pub = sk.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw)
            return priv, pub
        return crypto.generate_ed25519_keypair()

    def issue(
        self, *, subject_did: str, credential_type: str, claims: Dict[str, Any],
        credential_id: str, valid_days: int = 365,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        expires = now + timedelta(days=valid_days)
        vc: Dict[str, Any] = {
            "@context": [
                "https://www.w3.org/2018/credentials/v1",
                "https://schemas.korenet.cloud/credentials/v1",
            ],
            "id": f"urn:koreid:vc:{credential_id}",
            "type": ["VerifiableCredential", credential_type],
            "issuer": self.issuer_did,
            "issuanceDate": now.isoformat(),
            "expirationDate": expires.isoformat(),
            "credentialSubject": {"id": subject_did, **claims},
        }
        jws = crypto.sign_detached_jws(self._priv, vc)
        vc["proof"] = {
            "type": "Ed25519Signature2020",
            "created": now.isoformat(),
            "verificationMethod": self.issuer_did + "#key-1",
            "proofPurpose": "assertionMethod",
            "jws": jws,
        }
        return vc

    def verify(self, vc: Dict[str, Any], *, now: Optional[datetime] = None) -> Dict[str, Any]:
        now = now or datetime.now(timezone.utc)
        reasons = []
        proof = vc.get("proof")
        if not proof or "jws" not in proof:
            return {"valid": False, "reasons": ["missing_proof"]}
        unsigned = {k: v for k, v in vc.items() if k != "proof"}
        sig_ok = crypto.verify_detached_jws(self._pub, unsigned, proof["jws"])
        if not sig_ok:
            reasons.append("bad_signature")
        try:
            exp = datetime.fromisoformat(vc.get("expirationDate", ""))
            if exp < now:
                reasons.append("expired")
        except (ValueError, TypeError):
            reasons.append("bad_expiration")
        return {"valid": not reasons, "reasons": reasons, "issuer": vc.get("issuer")}
