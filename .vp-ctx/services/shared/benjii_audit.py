"""Benjii Prime runtime — append-only, hash-chained audit trail.

Every critical step in the runtime loop is recorded as an immutable
:class:`AuditRecord`. Records are hash-chained (each record's ``record_hash``
covers the previous ``record_hash``) so any tampering is detectable via
:meth:`AuditTrail.validate`. Optional durability to a JSONL file (one record per
line) mirrors the KoreChain ``KORECHAIN_PATH`` pattern used elsewhere in the
repo, so the trail survives restarts when a persistent volume is mounted.

Fail-closed: a persistence error is raised (NO_SILENT_FAILURES), never swallowed.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import datetime
from typing import Any, Dict, List, Mapping, Optional

from benjii_runtime_domain import AuditRecord, iso, new_id, utcnow
from benjii_sqga import SqgaError, SqgaPlane

__all__ = ["AuditError", "AuditTrail", "GENESIS_HASH"]

GENESIS_HASH = "GENESIS-07"


class AuditError(Exception):
    """Raised on any audit persistence/integrity failure."""


def _hash_record(
    index: int,
    correlation_id: str,
    category: str,
    action: str,
    detail: Mapping[str, Any],
    actor: str,
    timestamp: str,
    prev_hash: str,
) -> str:
    payload = json.dumps(
        {
            "index": index,
            "correlationId": correlation_id,
            "category": category,
            "action": action,
            "detail": detail,
            "actor": actor,
            "timestamp": timestamp,
            "prevHash": prev_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class AuditTrail:
    """Thread-safe, append-only, hash-chained audit log.

    When a :class:`~benjii_sqga.SqgaPlane` is supplied, every appended record is
    additionally LICK-signed and KoreChain-anchored on the Sovereign Quantum
    Global Audit plane before it is returned — fail-closed: an SQGA failure
    raises :class:`AuditError`, so the authoritative action that produced the
    record is refused (no unauditable authoritative act proceeds).
    """

    def __init__(
        self, path: Optional[str] = None, *, sqga: Optional[SqgaPlane] = None
    ) -> None:
        self._lock = threading.RLock()
        self._records: List[AuditRecord] = []
        self._sqga = sqga
        self._path = (path or "").strip() or None
        if self._path and os.path.exists(self._path):
            self._load()

    # ------------------------------------------------------------------ append
    def append(
        self,
        category: str,
        action: str,
        detail: Optional[Mapping[str, Any]] = None,
        *,
        correlation_id: str = "",
        actor: str = "benjii-prime",
    ) -> AuditRecord:
        with self._lock:
            index = len(self._records)
            prev_hash = self._records[-1].record_hash if self._records else GENESIS_HASH
            ts = utcnow()
            ts_iso = iso(ts) or ""
            clean_detail = dict(detail or {})
            record_hash = _hash_record(
                index,
                correlation_id,
                category,
                action,
                clean_detail,
                actor,
                ts_iso,
                prev_hash,
            )
            # Sovereign Quantum Global Audit: LICK-sign + KoreChain-anchor BEFORE
            # the record is treated as authoritative. Fail-closed.
            sig = sig_ts = sig_nonce = chain_bh = None
            chain_idx = None
            if self._sqga is not None:
                try:
                    sig, sig_ts, sig_nonce, chain_idx, chain_bh = (
                        self._sqga.sign_and_anchor(
                            record_hash,
                            {
                                "correlationId": correlation_id,
                                "category": category,
                                "action": action,
                            },
                        )
                    )
                except SqgaError as exc:
                    raise AuditError(
                        f"SQGA commit refused audit record: {exc}"
                    ) from exc
            record = AuditRecord(
                index=index,
                record_id=new_id("aud"),
                correlation_id=correlation_id,
                category=category,
                action=action,
                detail=clean_detail,
                actor=actor,
                timestamp=ts,
                prev_hash=prev_hash,
                record_hash=record_hash,
                sqga_signature=sig,
                sqga_timestamp=sig_ts,
                sqga_nonce=sig_nonce,
                chain_index=chain_idx,
                chain_block_hash=chain_bh,
            )
            self._records.append(record)
            if self._path:
                self._persist(record)
            return record

    # --------------------------------------------------------------- integrity
    def validate(self) -> bool:
        with self._lock:
            prev = GENESIS_HASH
            for i, rec in enumerate(self._records):
                if rec.index != i or rec.prev_hash != prev:
                    return False
                expected = _hash_record(
                    rec.index,
                    rec.correlation_id,
                    rec.category,
                    rec.action,
                    rec.detail,
                    rec.actor,
                    iso(rec.timestamp) or "",
                    rec.prev_hash,
                )
                if expected != rec.record_hash:
                    return False
                prev = rec.record_hash
            return True

    def records(
        self, *, correlation_id: Optional[str] = None, limit: int = 200
    ) -> List[Dict[str, Any]]:
        with self._lock:
            items = self._records
            if correlation_id:
                items = [r for r in items if r.correlation_id == correlation_id]
            return [r.to_dict() for r in items[-limit:]]

    def head(self) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._records[-1].to_dict() if self._records else None

    def __len__(self) -> int:
        with self._lock:
            return len(self._records)

    # ----------------------------------------------------------------- SQGA
    @property
    def sqga_enforced(self) -> bool:
        return bool(self._sqga is not None and self._sqga.enforced)

    def sqga_status(self) -> Dict[str, Any]:
        """SQGA plane state: signed-record count, LICK verification, chain proof."""
        with self._lock:
            signed = [r for r in self._records if r.sqga_signature]
            verified = True
            if self._sqga is not None:
                for rec in signed:
                    if not self._sqga.verify(
                        rec.record_hash,
                        rec.sqga_signature,
                        rec.sqga_timestamp,
                        rec.sqga_nonce,
                    ):
                        verified = False
                        break
            head = self._sqga.chain_head() if self._sqga is not None else None
            return {
                "enabled": self._sqga is not None,
                "enforced": self.sqga_enforced,
                "records": len(self._records),
                "signedRecords": len(signed),
                "lickVerified": verified,
                "chainValid": (
                    self._sqga.chain_valid() if self._sqga is not None else None
                ),
                "chainHead": head,
            }

    # ------------------------------------------------------------- persistence
    def _persist(self, record: AuditRecord) -> None:
        try:
            with open(self._path, "a", encoding="utf-8") as fh:  # type: ignore[arg-type]
                fh.write(json.dumps(record.to_dict(), separators=(",", ":")) + "\n")
        except Exception as exc:  # noqa: BLE001 - fail-closed
            raise AuditError(
                f"audit persistence to '{self._path}' failed: {exc}"
            ) from exc

    def _load(self) -> None:
        try:
            with open(self._path, "r", encoding="utf-8") as fh:  # type: ignore[arg-type]
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    d = json.loads(line)
                    self._records.append(
                        AuditRecord(
                            index=d["index"],
                            record_id=d["record_id"],
                            correlation_id=d["correlation_id"],
                            category=d["category"],
                            action=d["action"],
                            detail=d["detail"],
                            actor=d["actor"],
                            timestamp=datetime.fromisoformat(d["timestamp"]),
                            prev_hash=d["prev_hash"],
                            record_hash=d["record_hash"],
                            sqga_signature=d.get("sqga_signature"),
                            sqga_timestamp=d.get("sqga_timestamp"),
                            sqga_nonce=d.get("sqga_nonce"),
                            chain_index=d.get("chain_index"),
                            chain_block_hash=d.get("chain_block_hash"),
                        )
                    )
        except Exception as exc:  # noqa: BLE001 - fail-closed on corrupt trail
            raise AuditError(f"audit load from '{self._path}' failed: {exc}") from exc
