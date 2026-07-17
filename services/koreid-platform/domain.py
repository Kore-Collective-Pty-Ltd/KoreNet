"""KoreID Sovereign Identity Platform — domain layer (event-sourced).

This is the identity spine of the KoreNet Sovereign Financial Stack. Every other
system (KoreChain, KoreTradeX, Card Issuing, banking.korenet.cloud) binds to a
KoreID subject. The domain is modelled with **event sourcing**: an ``Identity``
aggregate is the fold of an ordered stream of immutable domain events, and never
mutates state except by applying an event.

Doctrine alignment:
  * ENFORCE_KOREID / NO_KOREID_NO_DATA — every aggregate carries a canonical
    KoreID (``services/shared/koreid.py``) as its lineage anchor.
  * NO_SILENT_FAILURES — invalid transitions RAISE ``IdentityError``.
  * Money is never handled here (identity domain); no float arithmetic exists.

Pure standard library + the shared ``koreid`` primitive. No I/O, no secrets.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

import koreid

__all__ = [
    "IdentityError",
    "IdentityStatus",
    "AssuranceLevel",
    "DomainEvent",
    "IdentityRegistered",
    "DidDocumentCreated",
    "DidDeactivated",
    "CredentialIssued",
    "CredentialRevoked",
    "PasskeyRegistered",
    "PasskeyRevoked",
    "KycVerified",
    "WatchlistHitRecorded",
    "AuthAttempted",
    "ReputationAdjusted",
    "IdentityAggregate",
    "utcnow",
    "new_event_id",
]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_event_id() -> str:
    return str(uuid.uuid4())


class IdentityError(Exception):
    """Raised on any invalid identity domain transition (fail-closed)."""


class IdentityStatus(str, enum.Enum):
    PROVISIONAL = "provisional"   # registered, not yet KYC-verified
    ACTIVE = "active"             # KYC-verified, in good standing
    SUSPENDED = "suspended"       # watchlist hit / risk hold
    DEACTIVATED = "deactivated"   # DID deactivated / offboarded


class AssuranceLevel(str, enum.Enum):
    """NIST 800-63-style identity assurance level."""
    IAL0 = "IAL0"   # unproofed
    IAL1 = "IAL1"   # self-asserted
    IAL2 = "IAL2"   # remote/ in-person proofed (document + biometric)
    IAL3 = "IAL3"   # in-person, superior evidence


# --------------------------------------------------------------------------- events

@dataclass(frozen=True)
class DomainEvent:
    """Base immutable domain event. Subclasses add typed payload fields."""

    aggregate_id: str
    correlation_id: str
    event_id: str = field(default_factory=new_event_id)
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def event_type(self) -> str:
        # korenet.identity.<snake_of_ClassName>.v1
        name = type(self).__name__
        snake = "".join(("_" + c.lower()) if c.isupper() else c for c in name).lstrip("_")
        return f"korenet.identity.{snake}.v1"

    def envelope(self) -> Dict[str, Any]:
        """Canonical KoreNet event envelope (schemas.korenet.cloud/envelope/v1)."""
        payload = {
            k: v for k, v in self.__dict__.items()
            if k not in {"aggregate_id", "correlation_id", "event_id", "occurred_at"}
        }
        return {
            "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
            "eventId": self.event_id,
            "eventType": self.event_type,
            "aggregateId": self.aggregate_id,
            "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at.isoformat(),
            "source": "koreid-platform",
            "payload": _jsonable(payload),
        }


@dataclass(frozen=True)
class IdentityRegistered(DomainEvent):
    subject_ref: str = ""            # external subject reference (opaque)
    kore_id: str = ""                # canonical KoreID lineage anchor
    subject_type: str = "person"     # person|corporate|merchant|child|agent
    display_name: str = ""


@dataclass(frozen=True)
class DidDocumentCreated(DomainEvent):
    did: str = ""
    verification_method_id: str = ""
    public_key_multibase: str = ""
    key_type: str = "Ed25519"


@dataclass(frozen=True)
class DidDeactivated(DomainEvent):
    did: str = ""
    reason: str = ""


@dataclass(frozen=True)
class CredentialIssued(DomainEvent):
    credential_id: str = ""
    credential_type: str = ""        # e.g. "ProofOfAddress", "AMLCleared"
    issuer_did: str = ""
    proof_jws: str = ""              # detached JWS over the VC (Ed25519)
    expires_at: Optional[str] = None


@dataclass(frozen=True)
class CredentialRevoked(DomainEvent):
    credential_id: str = ""
    reason: str = ""


@dataclass(frozen=True)
class PasskeyRegistered(DomainEvent):
    credential_id: str = ""          # WebAuthn credential id (base64url)
    public_key_cose: str = ""        # base64 raw public key
    algorithm: str = "ES256"         # ES256|EdDSA
    sign_count: int = 0
    device_label: str = ""


@dataclass(frozen=True)
class PasskeyRevoked(DomainEvent):
    credential_id: str = ""
    reason: str = ""


@dataclass(frozen=True)
class KycVerified(DomainEvent):
    assurance_level: str = AssuranceLevel.IAL2.value
    method: str = ""                 # document+selfie|bank|govid
    document_type: str = ""          # passport|drivers_license|national_id
    document_country: str = ""


@dataclass(frozen=True)
class WatchlistHitRecorded(DomainEvent):
    list_name: str = ""
    matched_name: str = ""
    score: float = 0.0
    disposition: str = "suspend"     # suspend|review|clear


@dataclass(frozen=True)
class AuthAttempted(DomainEvent):
    outcome: str = "allow"           # allow|step_up|deny
    risk_score: float = 0.0
    factors_used: List[str] = field(default_factory=list)
    device_id: str = ""


@dataclass(frozen=True)
class ReputationAdjusted(DomainEvent):
    delta: int = 0
    reason: str = ""
    new_score: int = 0


# --------------------------------------------------------------------------- aggregate

@dataclass
class IdentityAggregate:
    """The Identity aggregate — the fold of its event stream.

    Never construct with state directly in production; call :meth:`register`
    (which returns the aggregate + genesis event) or :meth:`rehydrate` from a
    persisted event stream.
    """

    aggregate_id: str
    kore_id: str = ""
    subject_type: str = "person"
    display_name: str = ""
    status: IdentityStatus = IdentityStatus.PROVISIONAL
    assurance_level: AssuranceLevel = AssuranceLevel.IAL0
    dids: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    credentials: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    passkeys: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    reputation: int = 500            # 0..1000, neutral start
    watchlist_hits: List[Dict[str, Any]] = field(default_factory=list)
    version: int = 0

    # -- construction ------------------------------------------------------------

    @classmethod
    def register(
        cls,
        *,
        subject_ref: str,
        subject_type: str,
        display_name: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "tuple[IdentityAggregate, IdentityRegistered]":
        if subject_type not in {"person", "corporate", "merchant", "child", "agent"}:
            raise IdentityError(f"unsupported subject_type: {subject_type!r}")
        if not subject_ref.strip():
            raise IdentityError("subject_ref is required")
        agg_id = aggregate_id or str(uuid.uuid4())
        # Mint canonical KoreID (ACC=account/identity record, KID domain).
        kore_id = koreid.mint(
            "ACC",
            "KOREID",
            {"subjectRef": subject_ref, "subjectType": subject_type},
        )
        evt = IdentityRegistered(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            subject_ref=subject_ref,
            kore_id=kore_id,
            subject_type=subject_type,
            display_name=display_name,
        )
        agg = cls(aggregate_id=agg_id)
        agg.apply(evt)
        return agg, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "IdentityAggregate":
        agg = cls(aggregate_id=aggregate_id)
        for evt in events:
            agg.apply(evt)
        return agg

    # -- command methods (produce + apply events; fail-closed) -------------------

    def create_did(self, *, verification_method_id: str, public_key_multibase: str,
                   key_type: str, correlation_id: str) -> DidDocumentCreated:
        self._require_not_deactivated()
        did = f"did:kore:{self.aggregate_id}#{len(self.dids) + 1}"
        evt = DidDocumentCreated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id,
            did=did, verification_method_id=verification_method_id,
            public_key_multibase=public_key_multibase, key_type=key_type,
        )
        self.apply(evt)
        return evt

    def deactivate_did(self, *, did: str, reason: str, correlation_id: str) -> DidDeactivated:
        if did not in self.dids:
            raise IdentityError(f"unknown DID: {did}")
        if self.dids[did].get("deactivated"):
            raise IdentityError(f"DID already deactivated: {did}")
        evt = DidDeactivated(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                             did=did, reason=reason)
        self.apply(evt)
        return evt

    def issue_credential(self, *, credential_id: str, credential_type: str,
                         issuer_did: str, proof_jws: str, expires_at: Optional[str],
                         correlation_id: str) -> CredentialIssued:
        self._require_not_deactivated()
        if credential_id in self.credentials:
            raise IdentityError(f"credential already exists: {credential_id}")
        evt = CredentialIssued(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id,
            credential_id=credential_id, credential_type=credential_type,
            issuer_did=issuer_did, proof_jws=proof_jws, expires_at=expires_at,
        )
        self.apply(evt)
        return evt

    def revoke_credential(self, *, credential_id: str, reason: str,
                          correlation_id: str) -> CredentialRevoked:
        cred = self.credentials.get(credential_id)
        if cred is None:
            raise IdentityError(f"unknown credential: {credential_id}")
        if cred.get("revoked"):
            raise IdentityError(f"credential already revoked: {credential_id}")
        evt = CredentialRevoked(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                credential_id=credential_id, reason=reason)
        self.apply(evt)
        return evt

    def register_passkey(self, *, credential_id: str, public_key_cose: str,
                         algorithm: str, sign_count: int, device_label: str,
                         correlation_id: str) -> PasskeyRegistered:
        self._require_not_deactivated()
        if credential_id in self.passkeys:
            raise IdentityError(f"passkey already registered: {credential_id}")
        evt = PasskeyRegistered(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id,
            credential_id=credential_id, public_key_cose=public_key_cose,
            algorithm=algorithm, sign_count=sign_count, device_label=device_label,
        )
        self.apply(evt)
        return evt

    def revoke_passkey(self, *, credential_id: str, reason: str,
                       correlation_id: str) -> PasskeyRevoked:
        pk = self.passkeys.get(credential_id)
        if pk is None:
            raise IdentityError(f"unknown passkey: {credential_id}")
        if pk.get("revoked"):
            raise IdentityError(f"passkey already revoked: {credential_id}")
        evt = PasskeyRevoked(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                             credential_id=credential_id, reason=reason)
        self.apply(evt)
        return evt

    def mark_kyc_verified(self, *, assurance_level: str, method: str,
                          document_type: str, document_country: str,
                          correlation_id: str) -> KycVerified:
        self._require_not_deactivated()
        if self.status == IdentityStatus.SUSPENDED:
            raise IdentityError("cannot verify KYC while suspended")
        evt = KycVerified(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id,
            assurance_level=assurance_level, method=method,
            document_type=document_type, document_country=document_country,
        )
        self.apply(evt)
        return evt

    def record_watchlist_hit(self, *, list_name: str, matched_name: str, score: float,
                             disposition: str, correlation_id: str) -> WatchlistHitRecorded:
        evt = WatchlistHitRecorded(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id,
            list_name=list_name, matched_name=matched_name, score=score,
            disposition=disposition,
        )
        self.apply(evt)
        return evt

    def record_auth(self, *, outcome: str, risk_score: float, factors_used: List[str],
                    device_id: str, correlation_id: str) -> AuthAttempted:
        evt = AuthAttempted(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id,
            outcome=outcome, risk_score=risk_score, factors_used=list(factors_used),
            device_id=device_id,
        )
        self.apply(evt)
        return evt

    def adjust_reputation(self, *, delta: int, reason: str,
                          correlation_id: str) -> ReputationAdjusted:
        new_score = max(0, min(1000, self.reputation + delta))
        evt = ReputationAdjusted(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                 delta=delta, reason=reason, new_score=new_score)
        self.apply(evt)
        return evt

    # -- event application (the ONLY state mutator) ------------------------------

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise IdentityError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_IdentityRegistered(self, e: IdentityRegistered) -> None:
        self.kore_id = e.kore_id
        self.subject_type = e.subject_type
        self.display_name = e.display_name
        self.status = IdentityStatus.PROVISIONAL

    def _apply_DidDocumentCreated(self, e: DidDocumentCreated) -> None:
        self.dids[e.did] = {
            "verificationMethodId": e.verification_method_id,
            "publicKeyMultibase": e.public_key_multibase,
            "keyType": e.key_type,
            "deactivated": False,
        }

    def _apply_DidDeactivated(self, e: DidDeactivated) -> None:
        self.dids[e.did]["deactivated"] = True

    def _apply_CredentialIssued(self, e: CredentialIssued) -> None:
        self.credentials[e.credential_id] = {
            "type": e.credential_type, "issuerDid": e.issuer_did,
            "proofJws": e.proof_jws, "expiresAt": e.expires_at, "revoked": False,
        }

    def _apply_CredentialRevoked(self, e: CredentialRevoked) -> None:
        self.credentials[e.credential_id]["revoked"] = True

    def _apply_PasskeyRegistered(self, e: PasskeyRegistered) -> None:
        self.passkeys[e.credential_id] = {
            "publicKeyCose": e.public_key_cose, "algorithm": e.algorithm,
            "signCount": e.sign_count, "deviceLabel": e.device_label, "revoked": False,
        }

    def _apply_PasskeyRevoked(self, e: PasskeyRevoked) -> None:
        self.passkeys[e.credential_id]["revoked"] = True

    def _apply_KycVerified(self, e: KycVerified) -> None:
        self.assurance_level = AssuranceLevel(e.assurance_level)
        if self.status == IdentityStatus.PROVISIONAL:
            self.status = IdentityStatus.ACTIVE

    def _apply_WatchlistHitRecorded(self, e: WatchlistHitRecorded) -> None:
        self.watchlist_hits.append({
            "listName": e.list_name, "matchedName": e.matched_name,
            "score": e.score, "disposition": e.disposition,
        })
        if e.disposition == "suspend":
            self.status = IdentityStatus.SUSPENDED

    def _apply_AuthAttempted(self, e: AuthAttempted) -> None:
        # auth attempts are recorded for audit; they do not mutate core state
        pass

    def _apply_ReputationAdjusted(self, e: ReputationAdjusted) -> None:
        self.reputation = e.new_score

    # -- helpers -----------------------------------------------------------------

    def _require_not_deactivated(self) -> None:
        if self.status == IdentityStatus.DEACTIVATED:
            raise IdentityError("identity is deactivated")

    def active_passkeys(self) -> Dict[str, Dict[str, Any]]:
        return {k: v for k, v in self.passkeys.items() if not v.get("revoked")}

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id,
            "koreId": self.kore_id,
            "subjectType": self.subject_type,
            "displayName": self.display_name,
            "status": self.status.value,
            "assuranceLevel": self.assurance_level.value,
            "dids": self.dids,
            "credentials": self.credentials,
            "passkeys": {k: {kk: vv for kk, vv in v.items() if kk != "publicKeyCose"}
                         for k, v in self.passkeys.items()},
            "reputation": self.reputation,
            "watchlistHits": self.watchlist_hits,
            "version": self.version,
        }


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, Mapping):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj
