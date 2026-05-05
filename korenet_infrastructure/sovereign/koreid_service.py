"""
KoreNet KoreID Service — Sovereign Identity Layer

Manages sovereign identity operations:
- Identity verification and registration
- KoreID issuance and revocation
- Identity status queries

Kill-switch: KOREID-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.KoreIDService")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "KOREID-KILL-OVERRIDE-OMEGA"

KOREID_API_URL = os.environ.get(
    "KOREID_API_URL",
    "https://api.korenet.cloud/api/v1/identity",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [koreid_service]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [koreid_service]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class KoreIDRecord:
    record_id: str
    kore_id: str
    entity_name: str
    identity_type: str
    status: str
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class KoreIDVerification:
    verification_id: str
    kore_id: str
    verified: bool
    verification_method: str
    verified_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class KoreIDService:
    """
    KoreNet sovereign identity service — KoreID issuance and verification.
    """

    def __init__(self, hmac_key=None, env=None, evidence_root=None) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._identities: Dict[str, KoreIDRecord] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("KOREID_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — KoreID service halted")

    def issue_identity(self, entity_name: str, identity_type: str = "SOVEREIGN_ENTITY") -> KoreIDRecord:
        """Issue a new sovereign KoreID."""
        self._kill_check()
        kore_id = f"KID-{uuid.uuid4().hex.upper()[:16]}"
        record_id = f"KIDR-{uuid.uuid4().hex.upper()[:12]}"

        record = KoreIDRecord(
            record_id=record_id,
            kore_id=kore_id,
            entity_name=entity_name,
            identity_type=identity_type,
            status="ACTIVE",
        )
        sealed = self._seal(
            f"koreid_{record_id}",
            {
                "record_id": record_id,
                "kore_id": kore_id,
                "entity_name": entity_name,
                "identity_type": identity_type,
                "version": VERSION,
            },
        )
        record.canonical_sha256 = sealed.get("canonical_sha256", "")
        record.lick_signature_hex = sealed.get("lick_signature_hex", "")
        record.evidence_path = sealed.get("evidence_path", "")
        self._identities[kore_id] = record

        _eb_publish("koreid-events", {
            "event": "identity_issued",
            "kore_id": kore_id,
            "entity_name": entity_name,
            "identity_type": identity_type,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("KoreIDService: identity issued — %s (%s)", kore_id, entity_name)
        return record

    def verify_identity(self, kore_id: str) -> KoreIDVerification:
        """Verify a sovereign KoreID."""
        self._kill_check()
        verification_id = f"KIDV-{uuid.uuid4().hex.upper()[:12]}"
        record = self._identities.get(kore_id)
        verified = record is not None and record.status == "ACTIVE"

        verification = KoreIDVerification(
            verification_id=verification_id,
            kore_id=kore_id,
            verified=verified,
            verification_method="SOVEREIGN_LICK",
        )
        sealed = self._seal(
            f"koreid_verify_{verification_id}",
            {
                "verification_id": verification_id,
                "kore_id": kore_id,
                "verified": verified,
                "version": VERSION,
            },
        )
        verification.canonical_sha256 = sealed.get("canonical_sha256", "")
        verification.lick_signature_hex = sealed.get("lick_signature_hex", "")
        verification.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("koreid-events", {
            "event": "identity_verified",
            "verification_id": verification_id,
            "kore_id": kore_id,
            "verified": verified,
            "version": VERSION,
            "ts": utcnow(),
        })
        return verification

    def revoke_identity(self, kore_id: str) -> Dict[str, Any]:
        """Revoke a sovereign KoreID."""
        self._kill_check()
        record = self._identities.get(kore_id)
        if not record:
            return {"ok": False, "error": f"KoreID {kore_id} not found"}
        record.status = "REVOKED"
        _eb_publish("koreid-events", {
            "event": "identity_revoked",
            "kore_id": kore_id,
            "version": VERSION,
            "ts": utcnow(),
        })
        return {"ok": True, "kore_id": kore_id, "status": "REVOKED"}

    def get_identity_status(self, kore_id: str) -> Dict[str, Any]:
        """Return status of a KoreID."""
        self._kill_check()
        record = self._identities.get(kore_id)
        if not record:
            return {"ok": False, "error": f"KoreID {kore_id} not found"}
        return {"ok": True, "record": asdict(record)}


if __name__ == "__main__":
    svc = KoreIDService()
    rec = svc.issue_identity("KoreNet Sovereign Entity")
    print(json.dumps(asdict(rec), indent=2))
"""
KoreNet KoreID Service — Sovereign Digital Identity Layer

The KoreID Service manages sovereign digital identity for all KoreNet
participants, operators, and counterparties:
- Resolve and verify sovereign identities
- Issue KoreID tokens
- Validate identity claims
- Bind identities to LICK-signed evidence

Kill-switch: KOREID-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.KoreIDService")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "KOREID-KILL-OVERRIDE-OMEGA"

KOREID_API_URL = os.environ.get(
    "KOREID_API_URL",
    "https://api.korenet.cloud/api/v1/identity",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [koreid_service]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [koreid_service]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class KoreIDRecord:
    identity_id: str
    subject: str
    identity_class: str
    claims: Dict[str, Any]
    status: str
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class KoreIDToken:
    token_id: str
    identity_id: str
    subject: str
    scope: List[str]
    expires_at: str
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class KoreIDVerificationResult:
    verification_id: str
    identity_id: str
    verified: bool
    reason: str
    verified_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class KoreIDService:
    """
    KoreNet KoreID Service — sovereign digital identity management.
    """

    def __init__(self, hmac_key=None, env=None, evidence_root=None) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._identities: Dict[str, KoreIDRecord] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("KOREID_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — KoreID service halted")

    def register_identity(
        self,
        subject: str,
        identity_class: str = "SOVEREIGN_PARTICIPANT",
        claims: Optional[Dict[str, Any]] = None,
    ) -> KoreIDRecord:
        """Register a new sovereign identity."""
        self._kill_check()
        identity_id = f"KID-{uuid.uuid4().hex.upper()[:14]}"
        record = KoreIDRecord(
            identity_id=identity_id,
            subject=subject,
            identity_class=identity_class,
            claims=claims or {},
            status="ACTIVE",
        )
        sealed = self._seal(
            f"koreid_{identity_id}",
            {
                "identity_id": identity_id,
                "subject": subject,
                "identity_class": identity_class,
                "version": VERSION,
            },
        )
        record.canonical_sha256 = sealed.get("canonical_sha256", "")
        record.lick_signature_hex = sealed.get("lick_signature_hex", "")
        record.evidence_path = sealed.get("evidence_path", "")
        self._identities[identity_id] = record

        _eb_publish("koreid-events", {
            "event": "identity_registered",
            "identity_id": identity_id,
            "subject": subject,
            "identity_class": identity_class,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("KoreIDService: identity %s registered for %s", identity_id, subject)
        return record

    def issue_token(
        self,
        identity_id: str,
        scope: Optional[List[str]] = None,
        ttl_seconds: int = 3600,
    ) -> KoreIDToken:
        """Issue a sovereign KoreID token for an identity."""
        self._kill_check()
        identity = self._identities.get(identity_id)
        if not identity:
            raise ValueError(f"Identity {identity_id} not found")

        from datetime import timedelta
        token_id = f"KTK-{uuid.uuid4().hex.upper()[:16]}"
        expires_at = (datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)).isoformat()

        token = KoreIDToken(
            token_id=token_id,
            identity_id=identity_id,
            subject=identity.subject,
            scope=scope or ["identity.read", "payments.initiate"],
            expires_at=expires_at,
        )
        sealed = self._seal(
            f"koreid_token_{token_id}",
            {
                "token_id": token_id,
                "identity_id": identity_id,
                "subject": identity.subject,
                "scope": token.scope,
                "expires_at": expires_at,
                "version": VERSION,
            },
        )
        token.canonical_sha256 = sealed.get("canonical_sha256", "")
        token.lick_signature_hex = sealed.get("lick_signature_hex", "")
        token.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("koreid-events", {
            "event": "token_issued",
            "token_id": token_id,
            "identity_id": identity_id,
            "version": VERSION,
            "ts": utcnow(),
        })
        return token

    def verify_identity(self, identity_id: str) -> KoreIDVerificationResult:
        """Verify a sovereign identity."""
        self._kill_check()
        verification_id = f"KVR-{uuid.uuid4().hex.upper()[:12]}"
        identity = self._identities.get(identity_id)
        verified = identity is not None and identity.status == "ACTIVE"
        reason = "VERIFIED" if verified else "NOT_FOUND_OR_INACTIVE"

        result = KoreIDVerificationResult(
            verification_id=verification_id,
            identity_id=identity_id,
            verified=verified,
            reason=reason,
        )
        sealed = self._seal(
            f"koreid_verify_{verification_id}",
            {
                "verification_id": verification_id,
                "identity_id": identity_id,
                "verified": verified,
                "version": VERSION,
            },
        )
        result.canonical_sha256 = sealed.get("canonical_sha256", "")
        result.lick_signature_hex = sealed.get("lick_signature_hex", "")
        result.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("koreid-events", {
            "event": "identity_verified",
            "verification_id": verification_id,
            "identity_id": identity_id,
            "verified": verified,
            "version": VERSION,
            "ts": utcnow(),
        })
        return result

    def get_identity(self, identity_id: str) -> Optional[KoreIDRecord]:
        """Retrieve a registered identity."""
        self._kill_check()
        return self._identities.get(identity_id)

    def list_identities(self) -> Dict[str, Any]:
        """List all registered identities."""
        self._kill_check()
        return {
            "version": VERSION,
            "total": len(self._identities),
            "identities": [asdict(r) for r in self._identities.values()],
            "api_url": KOREID_API_URL,
            "ts": utcnow(),
        }


if __name__ == "__main__":
    svc = KoreIDService()
    rec = svc.register_identity(subject="korenet.sovereign.prime", identity_class="SOVEREIGN_OPERATOR")
    token = svc.issue_token(rec.identity_id)
    print(json.dumps(asdict(token), indent=2))
