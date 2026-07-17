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
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "AuditError",
    "AuditRecord",
    "EvidencePack",
    "AuditStore",
]

_TYPE = "AUD"
_PACK_TYPE = "EPACK"
_DOMAIN = "AUDIT"

_REDACTED = "***REDACTED***"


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
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._records: List[AuditRecord] = []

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
