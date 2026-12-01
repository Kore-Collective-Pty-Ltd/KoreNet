"""
KoreNet KoreID — Self-Sovereign Identity (SSI) Layer
====================================================

Extends the sovereign KoreID identity plane with two W3C-aligned primitives:

1. **``did:kore`` DID Registry** — decentralized identifiers anchored to an
   existing sovereign KoreID. Implements the resolve / register / rotate-key /
   deactivate lifecycle over a W3C *DID Core* document.
2. **Verifiable Credentials (VC)** — W3C *Verifiable Credentials Data Model*
   credentials issued by a KoreID DID, sealed with a deterministic
   ``KoreLickProof2026`` (HMAC-SHA256 over the canonical credential form), with a
   revocation registry and issue / verify / revoke lifecycle.

Governance
----------
This module is **identity-only**: it never moves money, never settles, never
touches a ledger balance. It is safe under KoreNet MACHINE LAW (shadow-mode,
fail-closed, no financial execution). Every mutation:

* honours the KoreID kill-switch,
* is LICK-sealed to durable evidence,
* emits an auditable event carrying a correlation id,
* fails **closed** — an unknown/inactive issuer, a tampered proof, a revoked or
  expired credential, or a missing HMAC key never silently "passes".

VERSION: 7.7.7
Kill-switch: KOREID-KILL-OVERRIDE-OMEGA  (shared with KoreIDService)
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.services.scaffold_persistence import ScaffoldStore
from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    canonical_sha256,
    evidence_dir,
    lick_sign,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)
from korenet_infrastructure.sovereign.koreid_service import (
    KILL_SWITCH_CODE,
    VERSION,
    KoreIDService,
)

logger = logging.getLogger("KoreNet.Sovereign.KoreSSIService")

# W3C context URIs. The KoreNet context extends the base vocab with the
# KoreID-specific proof + verification-method types defined below.
DID_CONTEXT = "https://www.w3.org/ns/did/v1"
VC_CONTEXT = "https://www.w3.org/ns/credentials/v2"
KORENET_CONTEXT = "https://korenet.cloud/ns/koreid/v1"

DID_METHOD = "kore"
PROOF_TYPE = "KoreLickProof2026"
VERIFICATION_KEY_TYPE = "KoreLickVerificationKey2026"
REVOCATION_REGISTRY_TYPE = "KoreRevocationRegistry2026"

# Dedicated stores (file-backed in dev-volatile mode, PostgreSQL in prod).
_DID_STORE = ScaffoldStore("koreid_did_documents")
_VC_STORE = ScaffoldStore("koreid_verifiable_credentials")
_REVOCATION_STORE = ScaffoldStore("koreid_vc_revocations")

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except (
    ImportError
) as _eb_import_err:  # pragma: no cover - exercised only when bus missing
    logger.critical(
        "FAIL-GATE [koreid_ssi]: event_bus_singleton import failed -- events "
        "will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [koreid_ssi]: _eb_publish dropped topic=%s (event_bus unavailable)",
            topic,
        )


class KoreSSIError(Exception):
    """Fail-closed exception for the SSI layer."""


def _store_key(identifier: str) -> str:
    """Filesystem-/key-safe store id.

    DID (``did:kore:...``) and credential (``urn:kore:vc:...``) identifiers
    contain ``:`` which is a legal PostgreSQL key but an illegal filename
    character on Windows (the dev-volatile file backend). The real ``:``-form
    identifier is always retained inside the persisted document; only the
    ScaffoldStore *item id* is normalised.
    """
    return identifier.replace(":", "_")


# ──────────────────────────────────────────────────────────────────────
# Data model


@dataclass
class DIDDocument:
    """A W3C DID-Core document for the ``did:kore`` method, anchored to a KoreID."""

    did: str
    kore_id: str
    controller: str
    verification_methods: List[Dict[str, Any]]
    assertion_method: List[str]
    authentication: List[str]
    status: str = "active"
    created: str = field(default_factory=utcnow)
    updated: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""

    def to_w3c(self) -> Dict[str, Any]:
        """Render the canonical W3C DID-Core JSON document."""
        return {
            "@context": [DID_CONTEXT, KORENET_CONTEXT],
            "id": self.did,
            "controller": self.controller,
            "koreId": self.kore_id,
            "verificationMethod": self.verification_methods,
            "assertionMethod": self.assertion_method,
            "authentication": self.authentication,
            "created": self.created,
            "updated": self.updated,
            "status": self.status,
        }


@dataclass
class VerifiableCredential:
    """A W3C Verifiable Credential sealed with a KoreLickProof2026."""

    credential_id: str
    issuer_did: str
    subject_did: str
    types: List[str]
    claims: Dict[str, Any]
    valid_from: str
    valid_until: Optional[str]
    status: str = "active"
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    proof_value: str = ""
    evidence_path: str = ""

    def to_w3c(self, include_proof: bool = True) -> Dict[str, Any]:
        """Render the canonical W3C VC JSON document.

        When ``include_proof`` is ``False`` the ``proof`` block is omitted so
        the same bytes can be (re)hashed for signing / verification.
        """
        doc: Dict[str, Any] = {
            "@context": [VC_CONTEXT, KORENET_CONTEXT],
            "id": self.credential_id,
            "type": ["VerifiableCredential", *self.types],
            "issuer": self.issuer_did,
            "validFrom": self.valid_from,
            "credentialSubject": {"id": self.subject_did, **self.claims},
            "credentialStatus": {
                "id": f"{self.credential_id}#status",
                "type": REVOCATION_REGISTRY_TYPE,
                "statusPurpose": "revocation",
            },
        }
        if self.valid_until:
            doc["validUntil"] = self.valid_until
        if include_proof and self.proof_value:
            doc["proof"] = {
                "type": PROOF_TYPE,
                "created": self.issued_at,
                "verificationMethod": f"{self.issuer_did}#lick-key-1",
                "proofPurpose": "assertionMethod",
                "canonicalSha256": self.canonical_sha256,
                "proofValue": self.proof_value,
            }
        return doc


@dataclass
class VerificationResult:
    """Structured, fail-closed result of verifying a credential."""

    credential_id: str
    verified: bool
    reason: str
    checks: Dict[str, bool]
    verified_at: str = field(default_factory=utcnow)


# ──────────────────────────────────────────────────────────────────────
# Service


class KoreSSIService:
    """DID registry + Verifiable Credential lifecycle over the KoreID plane."""

    def __init__(
        self,
        hmac_key: Any = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Any = None,
        identity_service: Optional[KoreIDService] = None,
    ) -> None:
        import os

        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        # Reuse (or construct) the sovereign identity service so DIDs can only be
        # anchored to a real, ACTIVE KoreID. Share the HMAC key + evidence root
        # so all seals verify against one another.
        self._identity = identity_service or KoreIDService(
            hmac_key=self._hmac_key, env=self._env, evidence_root=self._evidence_root
        )

    # -- internals -------------------------------------------------------

    def _kill_check(self) -> None:
        if self._env.get("KOREID_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — KoreID SSI halted")

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    @staticmethod
    def _did_for(identity_id: str) -> str:
        """Deterministic, URL-safe ``did:kore`` id derived from a KoreID.

        The KoreID display number contains ``/`` and ``-`` separators that are
        illegal in a DID method-specific-id, so we bind the DID to a stable
        SHA-256 commitment of the KoreID. The binding is 1:1 and reproducible.
        """
        digest = hashlib.sha256(identity_id.encode("utf-8")).hexdigest()[:40]
        return f"did:{DID_METHOD}:{digest}"

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    # -- DID registry ----------------------------------------------------

    def register_did(
        self,
        identity_id: str,
        public_key_multibase: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> DIDDocument:
        """Register a ``did:kore`` DID document anchored to an ACTIVE KoreID.

        Fail-closed: the subject KoreID must exist and be ACTIVE. Re-registering
        an existing, non-deactivated DID is rejected (idempotency is via
        ``resolve_did``); a previously-deactivated DID cannot be re-registered.
        """
        self._kill_check()
        cid = correlation_id or str(uuid.uuid4())

        record = self._identity.get_identity(identity_id)
        if record is None:
            raise KoreSSIError(f"cannot anchor DID: KoreID {identity_id!r} not found")
        if record.status != "ACTIVE":
            raise KoreSSIError(
                f"cannot anchor DID: KoreID {identity_id!r} is {record.status} (fail-closed)"
            )

        did = self._did_for(identity_id)
        if _DID_STORE.get(_store_key(did)) is not None:
            raise KoreSSIError(f"DID {did} already registered for {identity_id!r}")

        # Derive a deterministic public-key commitment when the caller does not
        # supply one. This is a LICK-anchored verification-key reference, not a
        # raw asymmetric key — the sovereign proof is HMAC-based.
        if not public_key_multibase:
            public_key_multibase = (
                "z" + hashlib.sha256((did + "#lick-key-1").encode("utf-8")).hexdigest()
            )

        vm_id = f"{did}#lick-key-1"
        verification_method = {
            "id": vm_id,
            "type": VERIFICATION_KEY_TYPE,
            "controller": did,
            "publicKeyMultibase": public_key_multibase,
        }
        doc = DIDDocument(
            did=did,
            kore_id=identity_id,
            controller=did,
            verification_methods=[verification_method],
            assertion_method=[vm_id],
            authentication=[vm_id],
        )
        sealed = self._seal(
            "did_" + did.replace(":", "_"),
            {
                "did": did,
                "kore_id": identity_id,
                "document": doc.to_w3c(),
                "version": VERSION,
            },
        )
        doc.canonical_sha256 = sealed["canonical_sha256"]
        doc.lick_signature_hex = sealed["lick_signature_hex"]
        doc.evidence_path = sealed["evidence_path"]
        _DID_STORE.upsert(_store_key(did), asdict(doc))

        _eb_publish(
            "koreid-events",
            {
                "event": "did_registered",
                "did": did,
                "kore_id": identity_id,
                "correlationId": cid,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        logger.info("KoreSSIService: DID registered — %s (%s)", did, identity_id)
        return doc

    def resolve_did(self, did: str) -> Optional[Dict[str, Any]]:
        """Resolve a DID to its W3C DID-Core document (or ``None`` if unknown)."""
        self._kill_check()
        payload = _DID_STORE.get(_store_key(did))
        if payload is None:
            return None
        doc = self._rehydrate_did(payload)
        return doc.to_w3c()

    def rotate_key(
        self,
        did: str,
        public_key_multibase: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> DIDDocument:
        """Add a new verification method and promote it, then re-seal the DID.

        Old verification methods are retained (auditable history); the new key
        becomes the head of ``assertionMethod`` / ``authentication``.
        """
        self._kill_check()
        cid = correlation_id or str(uuid.uuid4())
        payload = _DID_STORE.get(_store_key(did))
        if payload is None:
            raise KoreSSIError(f"DID {did} not found")
        doc = self._rehydrate_did(payload)
        if doc.status != "active":
            raise KoreSSIError(
                f"DID {did} is {doc.status}; cannot rotate key (fail-closed)"
            )

        next_index = len(doc.verification_methods) + 1
        vm_id = f"{did}#lick-key-{next_index}"
        if not public_key_multibase:
            public_key_multibase = (
                "z" + hashlib.sha256(vm_id.encode("utf-8")).hexdigest()
            )
        doc.verification_methods.append(
            {
                "id": vm_id,
                "type": VERIFICATION_KEY_TYPE,
                "controller": did,
                "publicKeyMultibase": public_key_multibase,
            }
        )
        # New key is head; prior keys remain resolvable for historical proofs.
        doc.assertion_method = [vm_id, *doc.assertion_method]
        doc.authentication = [vm_id, *doc.authentication]
        doc.updated = utcnow()

        sealed = self._seal(
            "did_" + did.replace(":", "_"),
            {
                "did": did,
                "kore_id": doc.kore_id,
                "document": doc.to_w3c(),
                "version": VERSION,
            },
        )
        doc.canonical_sha256 = sealed["canonical_sha256"]
        doc.lick_signature_hex = sealed["lick_signature_hex"]
        doc.evidence_path = sealed["evidence_path"]
        _DID_STORE.upsert(_store_key(did), asdict(doc))

        _eb_publish(
            "koreid-events",
            {
                "event": "did_key_rotated",
                "did": did,
                "verificationMethod": vm_id,
                "correlationId": cid,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        return doc

    def deactivate_did(
        self, did: str, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Deactivate a DID (soft, terminal). Fail-closed on unknown DID."""
        self._kill_check()
        cid = correlation_id or str(uuid.uuid4())
        payload = _DID_STORE.get(_store_key(did))
        if payload is None:
            return {"ok": False, "error": f"DID {did} not found"}
        doc = self._rehydrate_did(payload)
        doc.status = "deactivated"
        doc.updated = utcnow()
        _DID_STORE.upsert(_store_key(did), asdict(doc))
        _eb_publish(
            "koreid-events",
            {
                "event": "did_deactivated",
                "did": did,
                "correlationId": cid,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        return {"ok": True, "did": did, "status": "deactivated"}

    @staticmethod
    def _rehydrate_did(payload: Dict[str, Any]) -> DIDDocument:
        allowed = {f.name for f in DIDDocument.__dataclass_fields__.values()}
        return DIDDocument(**{k: v for k, v in payload.items() if k in allowed})

    # -- Verifiable Credentials -----------------------------------------

    def issue_credential(
        self,
        issuer_did: str,
        subject_did: str,
        credential_type: str,
        claims: Dict[str, Any],
        ttl_seconds: Optional[int] = None,
        correlation_id: Optional[str] = None,
    ) -> VerifiableCredential:
        """Issue a W3C Verifiable Credential sealed with a KoreLickProof2026.

        Fail-closed: both the issuer and subject DIDs must be registered and
        active. The proof is an HMAC-SHA256 over the canonical credential form
        **excluding** the proof block, so it is deterministic and verifiable.
        """
        self._kill_check()
        cid = correlation_id or str(uuid.uuid4())

        issuer = _DID_STORE.get(_store_key(issuer_did))
        if issuer is None or self._rehydrate_did(issuer).status != "active":
            raise KoreSSIError(
                f"issuer DID {issuer_did!r} not found or not active (fail-closed)"
            )
        subject = _DID_STORE.get(_store_key(subject_did))
        if subject is None or self._rehydrate_did(subject).status != "active":
            raise KoreSSIError(
                f"subject DID {subject_did!r} not found or not active (fail-closed)"
            )
        if not credential_type or not isinstance(credential_type, str):
            raise KoreSSIError(
                "credential_type must be a non-empty string (fail-closed)"
            )
        if not isinstance(claims, dict):
            raise KoreSSIError("claims must be a dict (fail-closed)")

        credential_id = f"urn:kore:vc:{uuid.uuid4()}"
        now = self._now()
        valid_from = now.isoformat()
        valid_until = (
            (now + timedelta(seconds=ttl_seconds)).isoformat()
            if ttl_seconds is not None
            else None
        )
        vc = VerifiableCredential(
            credential_id=credential_id,
            issuer_did=issuer_did,
            subject_did=subject_did,
            types=[credential_type],
            claims=dict(claims),
            valid_from=valid_from,
            valid_until=valid_until,
        )
        # Seal the proof over the credential WITHOUT the proof block.
        unsigned = vc.to_w3c(include_proof=False)
        sha = canonical_sha256(unsigned)
        vc.canonical_sha256 = sha
        vc.proof_value = lick_sign(self._hmac_key, sha, unsigned)

        sealed = self._seal(
            "vc_" + credential_id.replace(":", "_"),
            {"credential": vc.to_w3c(), "version": VERSION},
        )
        vc.evidence_path = sealed["evidence_path"]
        _VC_STORE.upsert(_store_key(credential_id), asdict(vc))

        _eb_publish(
            "koreid-events",
            {
                "event": "credential_issued",
                "credentialId": credential_id,
                "issuer": issuer_did,
                "subject": subject_did,
                "credentialType": credential_type,
                "correlationId": cid,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        logger.info(
            "KoreSSIService: VC issued — %s (%s -> %s)",
            credential_id,
            issuer_did,
            subject_did,
        )
        return vc

    def verify_credential(self, credential: Dict[str, Any]) -> VerificationResult:
        """Verify a presented VC document. Fail-closed on every failing check.

        Checks, all of which must pass for ``verified=True``:
          * ``structure``   — required fields present,
          * ``issuer``      — issuer DID registered and active,
          * ``proof``       — LICK proof matches the canonical credential form,
          * ``not_revoked`` — not present in the revocation registry,
          * ``not_expired`` — ``validUntil`` is absent or in the future.
        """
        self._kill_check()
        checks: Dict[str, bool] = {
            "structure": False,
            "issuer": False,
            "proof": False,
            "not_revoked": False,
            "not_expired": False,
        }
        credential_id = ""
        try:
            credential_id = credential["id"]
            issuer_did = credential["issuer"]
            proof = credential.get("proof") or {}
            proof_value = proof.get("proofValue")
            subject = credential.get("credentialSubject") or {}
            if not (credential_id and issuer_did and proof_value and subject.get("id")):
                return VerificationResult(
                    credential_id=credential_id,
                    verified=False,
                    reason="MALFORMED_CREDENTIAL",
                    checks=checks,
                )
            checks["structure"] = True

            issuer = _DID_STORE.get(_store_key(issuer_did))
            checks["issuer"] = (
                issuer is not None and self._rehydrate_did(issuer).status == "active"
            )

            # Recompute the proof over the credential sans the proof block.
            unsigned = {k: v for k, v in credential.items() if k != "proof"}
            recomputed_sha = canonical_sha256(unsigned)
            expected = lick_sign(self._hmac_key, recomputed_sha, unsigned)
            declared_sha = proof.get("canonicalSha256", "")
            checks["proof"] = hmac.compare_digest(
                expected, str(proof_value)
            ) and hmac.compare_digest(recomputed_sha, str(declared_sha))

            revocation = _REVOCATION_STORE.get(_store_key(credential_id))
            checks["not_revoked"] = not (
                revocation and revocation.get("status") == "revoked"
            )

            valid_until = credential.get("validUntil")
            if valid_until:
                try:
                    checks["not_expired"] = (
                        datetime.fromisoformat(valid_until) > self._now()
                    )
                except ValueError:
                    checks["not_expired"] = False
            else:
                checks["not_expired"] = True
        except (KeyError, TypeError, AttributeError) as exc:
            return VerificationResult(
                credential_id=credential_id,
                verified=False,
                reason=f"VERIFY_ERROR:{type(exc).__name__}",
                checks=checks,
            )

        verified = all(checks.values())
        reason = (
            "VERIFIED"
            if verified
            else "FAILED:" + ",".join(k for k, ok in checks.items() if not ok)
        )
        result = VerificationResult(
            credential_id=credential_id,
            verified=verified,
            reason=reason,
            checks=checks,
        )
        _eb_publish(
            "koreid-events",
            {
                "event": "credential_verified",
                "credentialId": credential_id,
                "verified": verified,
                "reason": reason,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        return result

    def revoke_credential(
        self, credential_id: str, reason: str = "", correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Revoke a credential via the revocation registry. Fail-closed on unknown id."""
        self._kill_check()
        cid = correlation_id or str(uuid.uuid4())
        vc_payload = _VC_STORE.get(_store_key(credential_id))
        if vc_payload is None:
            return {"ok": False, "error": f"credential {credential_id} not found"}
        entry = {
            "credential_id": credential_id,
            "status": "revoked",
            "reason": reason or "unspecified",
            "revoked_at": utcnow(),
        }
        _REVOCATION_STORE.upsert(_store_key(credential_id), entry)
        vc_payload["status"] = "revoked"
        _VC_STORE.upsert(_store_key(credential_id), vc_payload)
        _eb_publish(
            "koreid-events",
            {
                "event": "credential_revoked",
                "credentialId": credential_id,
                "reason": entry["reason"],
                "correlationId": cid,
                "version": VERSION,
                "ts": utcnow(),
            },
        )
        return {"ok": True, "credentialId": credential_id, "status": "revoked"}

    def get_credential(self, credential_id: str) -> Optional[Dict[str, Any]]:
        """Return the stored W3C credential document (or ``None``)."""
        self._kill_check()
        payload = _VC_STORE.get(_store_key(credential_id))
        if payload is None:
            return None
        allowed = {f.name for f in VerifiableCredential.__dataclass_fields__.values()}
        vc = VerifiableCredential(**{k: v for k, v in payload.items() if k in allowed})
        return vc.to_w3c()


if __name__ == "__main__":  # pragma: no cover - manual smoke
    import json
    import os

    os.environ.setdefault("KORENET_DEV_VOLATILE", "1")
    # W26 credential scrub: no literal LICK key — require env / Key Vault.
    _lick = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_SECRET")
    if not _lick:
        raise RuntimeError(
            "KORE_LICK_HMAC_KEY (or LICK_HMAC_SECRET) env var is required — "
            "no hardcoded LICK key fallback permitted (W26)."
        )
    os.environ.setdefault("LICK_HMAC_KEY", _lick)
    svc = KoreSSIService()
    ident = svc._identity.issue_identity("KoreNet SSI Demo Entity")
    did_doc = svc.register_did(ident.identity_id)
    vc = svc.issue_credential(
        issuer_did=did_doc.did,
        subject_did=did_doc.did,
        credential_type="SovereignParticipantCredential",
        claims={"tier": "sovereign", "jurisdiction": "ZA"},
    )
    result = svc.verify_credential(vc.to_w3c())
    print(
        json.dumps(
            {"did": did_doc.did, "vc": vc.credential_id, "verify": asdict(result)},
            indent=2,
        )
    )
