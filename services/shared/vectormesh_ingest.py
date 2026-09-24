"""VectorMesh ingest envelope — the KoreID-attested blob contract for
Benjii Prime / VectorMesh training ingestion.

This module defines the *canonical wire contract* for a blob presented to the
VectorMesh ingest surface and the fail-closed gate that decides whether that
blob is eligible for training/trusted retrieval or must be quarantined.

Doctrine enforced here (2026-07-04):
    NO_KOREID_NO_DATA, TRAIN_ONLY_KOREID_VALID, BLOCK_UNVERIFIED_DATA,
    NO_SILENT_FAILURES, SOVEREIGN_ATTESTATION, EVICT_WITH_AUDIT (via VectorMesh).

Wire schema (camelCase JSON, ``schemaVersion == "1.0"``)::

    {
      "schemaVersion": "1.0",
      "blobId": "string",
      "correlationId": "uuid",
      "causationId": "uuid|null",
      "tenantId": "string",
      "source": {"system","agentId","workspace","uri","ingestedAt"},
      "koreId": {"id","valid","issuer","subject","attestationHash"},
      "classification": {"domain","dataClass","trainingAllowed","pii","sovereigntyTier"},
      "content": {"contentType","title","body","json","blobUri","sha256"},
      "audit": {"lickSignature","lickTimestamp","lickNonce","decisionEnvelopeId","koreChainAnchor"},
      "tags": ["string"],
      "retention": {"policy","expiresAt"}
    }

Training rule (the critical gate)::

    koreId.valid == True  AND  classification.trainingAllowed == True

If ``koreId.valid`` is missing/false (or the envelope is structurally invalid, or
an optional attestation ``verifier`` rejects it, or the declared ``content.sha256``
does not match the actual content) the blob is **quarantined** — stored for audit
(STORE_ALL) but blocked from training (BLOCK_UNVERIFIED_DATA) — and a
``koreid.policy.violation`` event is published to ``korenet-compliance-errors``.

Blob layout (verified vs quarantine)::

    /{tenantId}/{domain}/{yyyy}/{MM}/{dd}/{blobId}.json
    /quarantine/{tenantId}/{yyyy}/{MM}/{dd}/{blobId}.json

Pure standard library + the in-repo ``koreid`` / ``vectormesh`` / eventbus
primitives, offline-testable. Nothing hardcoded; no secrets.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

__all__ = [
    "SCHEMA_VERSION",
    "DOMAINS",
    "DATA_CLASSES",
    "SOVEREIGNTY_TIERS",
    "CONTENT_TYPES",
    "RETENTION_POLICIES",
    "IngestValidationError",
    "IngestSource",
    "IngestKoreId",
    "IngestClassification",
    "IngestContent",
    "IngestAudit",
    "IngestRetention",
    "IngestEnvelope",
    "IngestResult",
    "compute_content_sha256",
    "blob_path",
    "parse_envelope",
    "VectorMeshIngestor",
]

SCHEMA_VERSION = "1.0"

DOMAINS = frozenset(
    {
        "payments",
        "settlement",
        "liquidity",
        "compliance",
        "infra",
        "crm",
        "audit",
        "general",
    }
)
DATA_CLASSES = frozenset({"public", "internal", "confidential", "restricted"})
SOVEREIGNTY_TIERS = frozenset({"master-sovereign", "quantum-sovereign"})
CONTENT_TYPES = frozenset(
    {
        "text/plain",
        "application/json",
        "text/markdown",
        "application/pdf",
        "application/octet-stream",
    }
)
RETENTION_POLICIES = frozenset({"default", "legal-hold", "quarantine", "ephemeral"})

# Reason codes surfaced on quarantine (stable, machine-readable).
REASON_OK = "ok"
REASON_KOREID_INVALID = "koreid-invalid"
REASON_TRAINING_NOT_ALLOWED = "training-not-allowed"
REASON_SCHEMA_INVALID = "schema-invalid"
REASON_ATTESTATION_FAILED = "attestation-failed"
REASON_CONTENT_HASH_MISMATCH = "content-hash-mismatch"

_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


class IngestValidationError(ValueError):
    """Raised when an ingest envelope is structurally invalid (fail-closed).

    Carries the full list of field-level problems so callers/quarantine events
    can record exactly what failed (NO_SILENT_FAILURES).
    """

    def __init__(self, errors: List[str]) -> None:
        self.errors = list(errors)
        super().__init__(
            "; ".join(self.errors) if self.errors else "invalid ingest envelope"
        )


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------- utils


def compute_content_sha256(content: "IngestContent") -> str:
    """Deterministic sha256 over the *actual* content payload.

    Preference order mirrors what a producer would hash: an inline ``body`` (as
    UTF-8), else the canonical ``json`` object, else the ``blobUri`` string, else
    the empty string. Returned as lowercase hex.
    """
    if content.body is not None:
        raw = content.body.encode("utf-8")
    elif content.json is not None:
        raw = json.dumps(
            content.json, sort_keys=True, separators=(",", ":"), default=str
        ).encode("utf-8")
    elif content.blob_uri:
        raw = content.blob_uri.encode("utf-8")
    else:
        raw = b""
    return hashlib.sha256(raw).hexdigest()


def blob_path(envelope: "IngestEnvelope", *, quarantined: bool) -> str:
    """Canonical Azure Blob layout path for the envelope.

    Verified:   ``/{tenantId}/{domain}/{yyyy}/{MM}/{dd}/{blobId}.json``
    Quarantine: ``/quarantine/{tenantId}/{yyyy}/{MM}/{dd}/{blobId}.json``

    The date partition comes from ``source.ingestedAt`` (UTC), falling back to
    now if it could not be parsed.
    """
    dt = envelope.source.ingested_at or _utcnow()
    dt = dt.astimezone(timezone.utc)
    y, m, d = f"{dt.year:04d}", f"{dt.month:02d}", f"{dt.day:02d}"
    tenant = envelope.tenant_id or "unknown"
    blob_id = envelope.blob_id or "unknown"
    if quarantined:
        return f"/quarantine/{tenant}/{y}/{m}/{d}/{blob_id}.json"
    domain = envelope.classification.domain or "general"
    return f"/{tenant}/{domain}/{y}/{m}/{d}/{blob_id}.json"


def _parse_dt(value: Any) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        text = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- model


@dataclass(frozen=True)
class IngestSource:
    system: str
    agent_id: Optional[str] = None
    workspace: Optional[str] = None
    uri: Optional[str] = None
    ingested_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "system": self.system,
            "agentId": self.agent_id,
            "workspace": self.workspace,
            "uri": self.uri,
            "ingestedAt": (
                self.ingested_at.astimezone(timezone.utc).isoformat()
                if self.ingested_at
                else None
            ),
        }


@dataclass(frozen=True)
class IngestKoreId:
    id: str
    valid: bool
    issuer: str
    subject: str
    attestation_hash: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "valid": self.valid,
            "issuer": self.issuer,
            "subject": self.subject,
            "attestationHash": self.attestation_hash,
        }


@dataclass(frozen=True)
class IngestClassification:
    domain: str
    data_class: str
    training_allowed: bool
    pii: bool
    sovereignty_tier: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "domain": self.domain,
            "dataClass": self.data_class,
            "trainingAllowed": self.training_allowed,
            "pii": self.pii,
            "sovereigntyTier": self.sovereignty_tier,
        }


@dataclass(frozen=True)
class IngestContent:
    content_type: str
    sha256: str
    title: Optional[str] = None
    body: Optional[str] = None
    json: Optional[Dict[str, Any]] = None
    blob_uri: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "contentType": self.content_type,
            "title": self.title,
            "body": self.body,
            "json": self.json,
            "blobUri": self.blob_uri,
            "sha256": self.sha256,
        }


@dataclass(frozen=True)
class IngestAudit:
    lick_signature: str
    lick_timestamp: str
    lick_nonce: str
    decision_envelope_id: Optional[str] = None
    kore_chain_anchor: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "lickSignature": self.lick_signature,
            "lickTimestamp": self.lick_timestamp,
            "lickNonce": self.lick_nonce,
            "decisionEnvelopeId": self.decision_envelope_id,
            "koreChainAnchor": self.kore_chain_anchor,
        }


@dataclass(frozen=True)
class IngestRetention:
    policy: str = "default"
    expires_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "policy": self.policy,
            "expiresAt": (
                self.expires_at.astimezone(timezone.utc).isoformat()
                if self.expires_at
                else None
            ),
        }


@dataclass(frozen=True)
class IngestEnvelope:
    """A parsed, structurally-valid VectorMesh ingest envelope."""

    schema_version: str
    blob_id: str
    correlation_id: str
    tenant_id: str
    source: IngestSource
    kore_id: IngestKoreId
    classification: IngestClassification
    content: IngestContent
    audit: IngestAudit
    causation_id: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    retention: IngestRetention = field(default_factory=IngestRetention)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schemaVersion": self.schema_version,
            "blobId": self.blob_id,
            "correlationId": self.correlation_id,
            "causationId": self.causation_id,
            "tenantId": self.tenant_id,
            "source": self.source.to_dict(),
            "koreId": self.kore_id.to_dict(),
            "classification": self.classification.to_dict(),
            "content": self.content.to_dict(),
            "audit": self.audit.to_dict(),
            "tags": list(self.tags),
            "retention": self.retention.to_dict(),
        }


@dataclass(frozen=True)
class IngestResult:
    """Outcome of an ingest attempt."""

    accepted: bool  # eligible for training/trusted retrieval
    quarantined: bool  # stored but blocked
    reason: str
    blob_path: str
    record_id: Optional[str] = None
    envelope: Optional[IngestEnvelope] = None
    violation: Optional[Mapping[str, Any]] = (
        None  # koreid.policy.violation payload (if any)
    )
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "accepted": self.accepted,
            "quarantined": self.quarantined,
            "reason": self.reason,
            "blobPath": self.blob_path,
            "recordId": self.record_id,
            "violation": dict(self.violation) if self.violation else None,
            "errors": list(self.errors),
        }


# ----------------------------------------------------------------------- validation


def _require(obj: Mapping[str, Any], key: str, errors: List[str], where: str) -> Any:
    if key not in obj or obj[key] is None:
        errors.append(f"{where}.{key}: required")
        return None
    return obj[key]


def _require_str(
    obj: Mapping[str, Any], key: str, errors: List[str], where: str
) -> str:
    val = _require(obj, key, errors, where)
    if val is None:
        return ""
    if not isinstance(val, str) or not val.strip():
        errors.append(f"{where}.{key}: must be a non-empty string")
        return ""
    return val


def _require_bool(
    obj: Mapping[str, Any], key: str, errors: List[str], where: str
) -> bool:
    if key not in obj or obj[key] is None:
        errors.append(f"{where}.{key}: required boolean")
        return False
    val = obj[key]
    if not isinstance(val, bool):
        errors.append(f"{where}.{key}: must be a boolean")
        return False
    return val


def _require_enum(
    obj: Mapping[str, Any], key: str, allowed: frozenset, errors: List[str], where: str
) -> str:
    val = _require_str(obj, key, errors, where)
    if val and val not in allowed:
        errors.append(f"{where}.{key}: {val!r} not in {sorted(allowed)}")
        return ""
    return val


def _mapping(
    obj: Mapping[str, Any], key: str, errors: List[str], where: str
) -> Mapping[str, Any]:
    val = obj.get(key)
    if not isinstance(val, Mapping):
        errors.append(f"{where}.{key}: required object")
        return {}
    return val


def parse_envelope(data: Mapping[str, Any]) -> IngestEnvelope:
    """Validate and parse a raw dict into an :class:`IngestEnvelope`.

    Raises :class:`IngestValidationError` (with the full field-level error list)
    on any structural problem. Fail-closed: unknown enum values, wrong types, and
    missing required fields all fail.
    """
    if not isinstance(data, Mapping):
        raise IngestValidationError(["envelope: must be an object"])

    errors: List[str] = []

    schema_version = _require_str(data, "schemaVersion", errors, "envelope")
    if schema_version and schema_version != SCHEMA_VERSION:
        errors.append(
            f"envelope.schemaVersion: unsupported {schema_version!r} (want {SCHEMA_VERSION})"
        )

    blob_id = _require_str(data, "blobId", errors, "envelope")
    correlation_id = _require_str(data, "correlationId", errors, "envelope")
    if correlation_id and not _UUID_RE.match(correlation_id):
        errors.append("envelope.correlationId: must be a uuid")
    causation_id = data.get("causationId")
    if causation_id is not None and (
        not isinstance(causation_id, str) or not _UUID_RE.match(causation_id)
    ):
        errors.append("envelope.causationId: must be a uuid or null")
    tenant_id = _require_str(data, "tenantId", errors, "envelope")

    src = _mapping(data, "source", errors, "envelope")
    source = IngestSource(
        system=_require_str(src, "system", errors, "source"),
        agent_id=src.get("agentId"),
        workspace=src.get("workspace"),
        uri=src.get("uri"),
        ingested_at=_parse_dt(_require(src, "ingestedAt", errors, "source")),
    )

    kid = _mapping(data, "koreId", errors, "envelope")
    kore_id = IngestKoreId(
        id=_require_str(kid, "id", errors, "koreId"),
        valid=_require_bool(kid, "valid", errors, "koreId"),
        issuer=_require_str(kid, "issuer", errors, "koreId"),
        subject=_require_str(kid, "subject", errors, "koreId"),
        attestation_hash=kid.get("attestationHash"),
    )

    cls = _mapping(data, "classification", errors, "envelope")
    classification = IngestClassification(
        domain=_require_enum(cls, "domain", DOMAINS, errors, "classification"),
        data_class=_require_enum(
            cls, "dataClass", DATA_CLASSES, errors, "classification"
        ),
        training_allowed=_require_bool(
            cls, "trainingAllowed", errors, "classification"
        ),
        pii=_require_bool(cls, "pii", errors, "classification"),
        sovereignty_tier=_require_enum(
            cls, "sovereigntyTier", SOVEREIGNTY_TIERS, errors, "classification"
        ),
    )

    con = _mapping(data, "content", errors, "envelope")
    content = IngestContent(
        content_type=_require_enum(
            con, "contentType", CONTENT_TYPES, errors, "content"
        ),
        sha256=_require_str(con, "sha256", errors, "content"),
        title=con.get("title"),
        body=con.get("body"),
        json=(
            con.get("json") if isinstance(con.get("json"), Mapping) else con.get("json")
        ),
        blob_uri=con.get("blobUri"),
    )

    aud = _mapping(data, "audit", errors, "envelope")
    audit = IngestAudit(
        lick_signature=_require_str(aud, "lickSignature", errors, "audit"),
        lick_timestamp=_require_str(aud, "lickTimestamp", errors, "audit"),
        lick_nonce=_require_str(aud, "lickNonce", errors, "audit"),
        decision_envelope_id=aud.get("decisionEnvelopeId"),
        kore_chain_anchor=aud.get("koreChainAnchor"),
    )

    tags_raw = data.get("tags", [])
    if tags_raw is None:
        tags_raw = []
    if not isinstance(tags_raw, (list, tuple)) or any(
        not isinstance(t, str) for t in tags_raw
    ):
        errors.append("envelope.tags: must be an array of strings")
        tags: List[str] = []
    else:
        tags = list(tags_raw)

    ret = data.get("retention") or {}
    if not isinstance(ret, Mapping):
        errors.append("envelope.retention: must be an object")
        ret = {}
    policy = ret.get("policy", "default") or "default"
    if policy not in RETENTION_POLICIES:
        errors.append(
            f"retention.policy: {policy!r} not in {sorted(RETENTION_POLICIES)}"
        )
    retention = IngestRetention(
        policy=policy, expires_at=_parse_dt(ret.get("expiresAt"))
    )

    if errors:
        raise IngestValidationError(errors)

    return IngestEnvelope(
        schema_version=schema_version,
        blob_id=blob_id,
        correlation_id=correlation_id,
        tenant_id=tenant_id,
        source=source,
        kore_id=kore_id,
        classification=classification,
        content=content,
        audit=audit,
        causation_id=causation_id if isinstance(causation_id, str) else None,
        tags=tags,
        retention=retention,
    )


# ------------------------------------------------------------------------ ingestor

# (envelope) -> bool. Independent attestation check (e.g. KoreID/LICK verify).
AttestationVerifier = Callable[[IngestEnvelope], bool]


class VectorMeshIngestor:
    """Fail-closed ingest gate binding the envelope contract to VectorMesh + EventBus.

    * Verified path (``koreId.valid`` and ``trainingAllowed`` both true, attestation
      + content hash OK): stored as a *verified* mesh record eligible for training.
    * Quarantine path (any gate fails or the envelope is structurally invalid):
      stored as a *blocked* mesh record AND a ``koreid.policy.violation`` event is
      published to ``korenet-compliance-errors`` (NO_SILENT_FAILURES).

    ``mesh`` must expose ``store(kore_id, payload, vector=None, namespace=...)``
    returning an object with a ``record_id`` (the in-repo :class:`vectormesh.VectorMesh`).
    ``event_bus`` must expose ``publish(EventEnvelope)``. Both are injected so the
    gate is fully offline-testable.
    """

    #: logical topic the violation event is routed to (repo doctrine).
    COMPLIANCE_TOPIC = "korenet-compliance-errors"
    VIOLATION_EVENT_TYPE = "koreid.policy.violation"

    def __init__(
        self,
        mesh: Any,
        event_bus: Any,
        *,
        verifier: Optional[AttestationVerifier] = None,
        enforce_content_hash: bool = True,
    ) -> None:
        self._mesh = mesh
        self._bus = event_bus
        self._verifier = verifier
        self._enforce_hash = enforce_content_hash

    # -- gate --------------------------------------------------------------------

    def _evaluate(self, env: IngestEnvelope) -> Tuple[bool, str]:
        """Return (eligible, reason). Fail-closed on every uncertain path."""
        if not env.kore_id.valid:
            return False, REASON_KOREID_INVALID
        if not env.classification.training_allowed:
            return False, REASON_TRAINING_NOT_ALLOWED
        if self._enforce_hash and env.content.sha256:
            actual = compute_content_sha256(env.content)
            if actual.lower() != env.content.sha256.strip().lower():
                return False, REASON_CONTENT_HASH_MISMATCH
        if self._verifier is not None:
            try:
                ok = self._verifier(env)
            except Exception:  # noqa: BLE001 - fail-closed, never trust on error
                return False, REASON_ATTESTATION_FAILED
            if not ok:
                return False, REASON_ATTESTATION_FAILED
        return True, REASON_OK

    # -- violation emission ------------------------------------------------------

    def _emit_violation(
        self,
        *,
        reason: str,
        correlation_id: str,
        causation_id: Optional[str],
        blob_id: str,
        tenant_id: str,
        kore_id_valid: bool,
        training_allowed: bool,
        errors: List[str],
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "eventType": self.VIOLATION_EVENT_TYPE,
            "topic": self.COMPLIANCE_TOPIC,
            "severity": "HIGH",
            "correlationId": correlation_id,
            "causationId": causation_id,
            "blobId": blob_id,
            "tenantId": tenant_id,
            "reason": reason,
            "koreIdValid": kore_id_valid,
            "trainingAllowed": training_allowed,
            "errors": list(errors),
            "timestamp": _utcnow().isoformat(),
        }
        self._publish(
            event_type=self.VIOLATION_EVENT_TYPE,
            payload=payload,
            correlation_id=correlation_id,
            causation_id=causation_id,
            severity="HIGH",
        )
        return payload

    def _publish(
        self,
        *,
        event_type: str,
        payload: Mapping[str, Any],
        correlation_id: str,
        causation_id: Optional[str],
        severity: str,
    ) -> None:
        """Publish via EventEnvelope when available; fall back to a plain dict.

        A publish failure is re-raised (NO_SILENT_FAILURES) — the caller decides
        whether to tolerate it.
        """
        envelope: Any
        try:
            from benjii_runtime_domain import (  # local import: optional dep
                EventEnvelope,
            )

            envelope = EventEnvelope.create(
                self.COMPLIANCE_TOPIC,
                event_type,
                dict(payload),
                correlation_id=correlation_id,
                causation_id=causation_id,
                source="vectormesh-ingest",
                severity=severity,
            )
        except Exception:  # noqa: BLE001 - domain module unavailable; use raw payload
            envelope = dict(payload)
        self._bus.publish(envelope)

    # -- public API --------------------------------------------------------------

    def ingest(
        self, data: Mapping[str, Any], *, namespace: str = "vectormesh"
    ) -> IngestResult:
        """Validate, gate, store, and (on failure) quarantine + emit a violation.

        Never raises for a *policy* failure — those are quarantined. Only truly
        unexpected internal errors propagate.
        """
        # 1. Parse / structural validation (fail-closed -> quarantine).
        try:
            env = parse_envelope(data)
        except IngestValidationError as exc:
            corr = (
                str(data.get("correlationId") or uuid.uuid4())
                if isinstance(data, Mapping)
                else str(uuid.uuid4())
            )
            caus = data.get("causationId") if isinstance(data, Mapping) else None
            blob_id = (
                str(data.get("blobId") or "unknown")
                if isinstance(data, Mapping)
                else "unknown"
            )
            tenant = (
                str(data.get("tenantId") or "unknown")
                if isinstance(data, Mapping)
                else "unknown"
            )
            record_id = self._store(blob_id or "unknown", data, namespace)
            path = (
                f"/quarantine/{tenant}/{_utcnow():%Y/%m/%d}/{blob_id or 'unknown'}.json"
            )
            violation = self._emit_violation(
                reason=REASON_SCHEMA_INVALID,
                correlation_id=corr,
                causation_id=caus if isinstance(caus, str) else None,
                blob_id=blob_id,
                tenant_id=tenant,
                kore_id_valid=False,
                training_allowed=False,
                errors=exc.errors,
            )
            return IngestResult(
                accepted=False,
                quarantined=True,
                reason=REASON_SCHEMA_INVALID,
                blob_path=path,
                record_id=record_id,
                envelope=None,
                violation=violation,
                errors=exc.errors,
            )

        # 2. Policy gate.
        eligible, reason = self._evaluate(env)

        # 3. Store for audit either way (STORE_ALL). The mesh independently marks
        #    verified/quarantined via its own KoreID check; we pass the whole
        #    envelope as the payload so the record is self-describing.
        record_id = self._store(env.kore_id.id, env.to_dict(), namespace)

        if eligible:
            return IngestResult(
                accepted=True,
                quarantined=False,
                reason=REASON_OK,
                blob_path=blob_path(env, quarantined=False),
                record_id=record_id,
                envelope=env,
                violation=None,
            )

        violation = self._emit_violation(
            reason=reason,
            correlation_id=env.correlation_id,
            causation_id=env.causation_id,
            blob_id=env.blob_id,
            tenant_id=env.tenant_id,
            kore_id_valid=env.kore_id.valid,
            training_allowed=env.classification.training_allowed,
            errors=[],
        )
        return IngestResult(
            accepted=False,
            quarantined=True,
            reason=reason,
            blob_path=blob_path(env, quarantined=True),
            record_id=record_id,
            envelope=env,
            violation=violation,
        )

    # -- storage helper ----------------------------------------------------------

    def _store(self, kore_id: str, payload: Any, namespace: str) -> Optional[str]:
        try:
            rec = self._mesh.store(kore_id, payload, None, namespace=namespace)
        except TypeError:
            # mesh.store signature without keyword namespace
            rec = self._mesh.store(kore_id, payload)
        return getattr(rec, "record_id", None)
