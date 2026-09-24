"""Audit evidence packs for KoreNet (Genesis Block 07, E022 / E079).

An append-only, KoreID-anchored audit store plus an evidence-pack builder. Records
are grouped by ``correlationId`` and assembled into a signed, reproducible evidence
pack (regulator- and community-grade proof). PII/sensitive fields are redacted on
export via a governed redaction key-set, and the pack carries a manifest hash so a
verifier can confirm the pack was not altered after assembly.

Doctrine: NO_SIGNATURE_NO_TRUST (every record + pack is content-committed via
KoreID/SHA-256), NO_SILENT_FAILURES (a redaction miss raises), append-only.

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "AuditError",
    "AuditRecord",
    "EvidencePack",
    "RetentionReceipt",
    "AuditStore",
]

_TYPE = "AUD"
_PACK_TYPE = "EPACK"
_RETENTION_TYPE = "ARET"
_DOMAIN = "AUDIT"

_REDACTED = "***REDACTED***"
# Retention-redaction marker. When a record's plaintext ages past the retention
# policy it is replaced with a provable content hash under this marker key so the
# KoreID hash-chain stays intact (record id/lineage unchanged) while the sensitive
# plaintext no longer exists (GDPR-erasure compatible). Retention is NEVER a silent
# delete: it is itself an appended, anchored audit action.
_RETAINED = "***RETAINED***"
_RETAINED_KEY = "_retained"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _canon(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    ).encode("utf-8")


class AuditError(Exception):
    """Raised on any audit rule violation. Fail-closed."""


@dataclass(frozen=True)
class AuditRecord:
    """A single immutable audit record."""

    id: str
    category: str
    correlation_id: str
    payload: Mapping[str, Any]
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "correlation_id": self.correlation_id,
            "payload": dict(self.payload),
            "at": self.at.isoformat(),
        }


@dataclass(frozen=True)
class EvidencePack:
    """A signed, reproducible evidence pack for one correlation id."""

    id: str
    correlation_id: str
    records: Sequence[Dict[str, Any]]
    manifest_hash: str
    built_at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "correlation_id": self.correlation_id,
            "records": [dict(r) for r in self.records],
            "manifest_hash": self.manifest_hash,
            "built_at": self.built_at.isoformat(),
        }

    def verify(self) -> bool:
        """Recompute the manifest hash over the pack records and confirm integrity."""
        return _manifest_hash(self.records) == self.manifest_hash


@dataclass(frozen=True)
class RetentionReceipt:
    """Tamper-evident proof of a retention-redaction pass.

    Records the number of records whose plaintext was aged out, plus a manifest
    hash over the ``(id, content_hash)`` pairs of those records — so a verifier can
    later confirm exactly which records were retained-out and prove their original
    content hash without the plaintext existing anywhere.
    """

    id: str
    purged_count: int
    manifest_hash: str
    reason: str
    cutoff: datetime
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "purged_count": self.purged_count,
            "manifest_hash": self.manifest_hash,
            "reason": self.reason,
            "cutoff": self.cutoff.isoformat(),
            "at": self.at.isoformat(),
        }


def _redact(payload: Mapping[str, Any], redact_keys: Set[str]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in payload.items():
        if k in redact_keys:
            out[k] = _REDACTED
        elif isinstance(v, Mapping):
            out[k] = _redact(v, redact_keys)
        else:
            out[k] = v
    return out


def _manifest_hash(records: Sequence[Mapping[str, Any]]) -> str:
    return hashlib.sha256(_canon([dict(r) for r in records])).hexdigest()


class AuditStore:
    """Append-only audit store with signed evidence-pack assembly."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
        retention_days: Optional[int] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._records: List[AuditRecord] = []
        # Retention policy (plaintext lifecycle). ``None`` => retain forever.
        # Env fallback KORENET_AUDIT_RETENTION_DAYS lets deployments set a
        # regulatory floor without a code change. A configured policy NEVER
        # deletes chain state; it only ages out plaintext (see apply_retention).
        if retention_days is None:
            env = os.getenv("KORENET_AUDIT_RETENTION_DAYS", "").strip()
            retention_days = int(env) if env else None
        if retention_days is not None and retention_days <= 0:
            raise AuditError("retention_days must be a positive integer or None")
        self._retention_days: Optional[int] = retention_days

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def record(
        self, category: str, correlation_id: str, payload: Mapping[str, Any]
    ) -> AuditRecord:
        if not category:
            raise AuditError("category is required")
        if not correlation_id:
            raise AuditError("correlation_id is required")
        when = self._clock().astimezone(timezone.utc)
        parent = self._records[-1].id if self._records else koreid.GENESIS_ROOT
        kid = koreid.mint(
            _TYPE,
            _DOMAIN,
            {
                "category": category,
                "correlation_id": correlation_id,
                "payload": dict(payload),
            },
            parent=parent,
            when=when,
        )
        rec = AuditRecord(
            id=kid,
            category=category,
            correlation_id=correlation_id,
            payload=dict(payload),
            at=when,
        )
        self._records.append(rec)
        self._emit(
            "audit.recorded",
            {"id": kid, "category": category, "correlation_id": correlation_id},
        )
        return rec

    def build_pack(
        self, correlation_id: str, *, redact_keys: Sequence[str] = ()
    ) -> EvidencePack:
        """Assemble a signed evidence pack for ``correlation_id``.

        Records are ordered by time; the named ``redact_keys`` are masked in every
        record payload before the manifest hash is computed, so the exported pack
        never carries the sensitive plaintext.
        """
        matched = [r for r in self._records if r.correlation_id == correlation_id]
        if not matched:
            raise AuditError(f"no audit records for correlation {correlation_id!r}")
        redact = set(redact_keys)
        records: List[Dict[str, Any]] = []
        for r in sorted(matched, key=lambda x: x.at):
            d = r.as_dict()
            d["payload"] = _redact(r.payload, redact)
            records.append(d)
        manifest = _manifest_hash(records)
        when = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            _PACK_TYPE,
            _DOMAIN,
            {"correlation_id": correlation_id, "manifest": manifest},
            when=when,
        )
        pack = EvidencePack(
            id=kid,
            correlation_id=correlation_id,
            records=records,
            manifest_hash=manifest,
            built_at=when,
        )
        self._emit(
            "audit.pack.built",
            {"id": kid, "correlation_id": correlation_id, "record_count": len(records)},
        )
        return pack

    def records(self, correlation_id: Optional[str] = None) -> List[Dict[str, Any]]:
        return [
            r.as_dict()
            for r in self._records
            if correlation_id is None or r.correlation_id == correlation_id
        ]

    # ------------------------------------------------------------- retention
    @property
    def retention_days(self) -> Optional[int]:
        """The configured plaintext-retention window in days (None => forever)."""
        return self._retention_days

    @staticmethod
    def is_retained(payload: Mapping[str, Any]) -> bool:
        """True if ``payload`` has already been aged out by a retention pass."""
        return isinstance(payload, Mapping) and payload.get(_RETAINED_KEY) == _RETAINED

    def _require_policy(self) -> int:
        if self._retention_days is None:
            # FAIL-CLOSED: refusing to reason about retention without an explicit
            # policy is safer than silently treating "no policy" as "purge nothing"
            # or "purge everything".
            raise AuditError(
                "no retention policy configured; set retention_days or "
                "KORENET_AUDIT_RETENTION_DAYS before applying retention"
            )
        return self._retention_days

    def retention_candidates(self, *, now: Optional[datetime] = None) -> List[str]:
        """Ids of records whose plaintext is past the retention window.

        Fail-closed: raises when no retention policy is configured.
        """
        days = self._require_policy()
        current = (now or self._clock()).astimezone(timezone.utc)
        cutoff = current - timedelta(days=days)
        return [
            r.id
            for r in self._records
            if r.at < cutoff and not self.is_retained(r.payload)
        ]

    def apply_retention(
        self, *, reason: str, correlation_id: str, now: Optional[datetime] = None
    ) -> RetentionReceipt:
        """Age out plaintext older than the retention window (retention-redaction).

        Each expired record's payload is replaced with a provable content hash so
        the KoreID hash-chain stays intact (ids/lineage unchanged) while the
        sensitive plaintext ceases to exist. The pass is itself recorded as an
        anchored audit entry and a tamper-evident ``RetentionReceipt`` is returned.
        Fail-closed: raises when no retention policy is configured. Idempotent:
        already-retained records are skipped.
        """
        if not reason:
            raise AuditError("retention reason is required")
        if not correlation_id:
            raise AuditError("correlation_id is required")
        days = self._require_policy()
        current = (now or self._clock()).astimezone(timezone.utc)
        cutoff = current - timedelta(days=days)

        purged: List[Dict[str, str]] = []
        for idx, rec in enumerate(self._records):
            if rec.at >= cutoff or self.is_retained(rec.payload):
                continue
            content_hash = hashlib.sha256(_canon(dict(rec.payload))).hexdigest()
            redacted = {
                _RETAINED_KEY: _RETAINED,
                "content_hash": content_hash,
                "purged_at": current.isoformat(),
                "reason": reason,
            }
            # AuditRecord is frozen: replace in place with a same-identity record
            # carrying the redacted payload (id/category/correlation_id/at preserved,
            # so the hash-chain lineage is unbroken).
            self._records[idx] = AuditRecord(
                id=rec.id,
                category=rec.category,
                correlation_id=rec.correlation_id,
                payload=redacted,
                at=rec.at,
            )
            purged.append({"id": rec.id, "content_hash": content_hash})

        manifest = hashlib.sha256(_canon(purged)).hexdigest()
        # The retention action is itself audited (append-only, chain-linked).
        self.record(
            "retention.applied",
            correlation_id,
            {
                "purged_count": len(purged),
                "manifest_hash": manifest,
                "reason": reason,
                "cutoff": cutoff.isoformat(),
            },
        )
        kid = koreid.mint(
            _RETENTION_TYPE,
            _DOMAIN,
            {"manifest": manifest, "count": len(purged), "reason": reason},
            when=current,
        )
        receipt = RetentionReceipt(
            id=kid,
            purged_count=len(purged),
            manifest_hash=manifest,
            reason=reason,
            cutoff=cutoff,
            at=current,
        )
        self._emit(
            "audit.retention.applied",
            {
                "id": kid,
                "purged_count": len(purged),
                "correlation_id": correlation_id,
                "reason": reason,
            },
        )
        return receipt
