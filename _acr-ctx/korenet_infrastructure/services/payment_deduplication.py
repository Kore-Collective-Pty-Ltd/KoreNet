"""
Payment Deduplication Engine - Round 13 Feature 3.
Content-based duplicate detection using payment fingerprints.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import hashlib, uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

class DuplicateAction(Enum):
    BLOCK = "BLOCK"
    WARN = "WARN"
    ALLOW = "ALLOW"

@dataclass
class PaymentFingerprint:
    fingerprint: str = ""
    kore_id: str = ""
    sender_bic: str = ""
    receiver_bic: str = ""
    amount_zar: float = 0.0
    reference: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"fingerprint": self.fingerprint, "kore_id": self.kore_id, "sender_bic": self.sender_bic, "receiver_bic": self.receiver_bic, "amount_zar": self.amount_zar, "reference": self.reference, "created_at": self.created_at}

@dataclass
class DuplicateCheckResult:
    is_duplicate: bool = False
    action: DuplicateAction = DuplicateAction.ALLOW
    original_kore_id: str = ""
    fingerprint: str = ""
    confidence: float = 0.0
    def to_dict(self) -> Dict[str, Any]:
        return {"is_duplicate": self.is_duplicate, "action": self.action.value, "original_kore_id": self.original_kore_id, "fingerprint": self.fingerprint, "confidence": self.confidence}

class PaymentDeduplicationEngine:
    """Content-based duplicate detection.

    Replica-safe: fingerprints are written through to the shared scaffold
    store (Azure SQL with Redis mirror) so a duplicate submitted against a
    different pod is still detected. When no shared backend is configured
    (dev/test without KORENET_SQL_CONNECTION_STRING) the engine falls back
    to the in-process dict — identical to the previous behaviour.
    """

    _SERVICE_NAME = "payment-dedup-fingerprints"

    def __init__(self, window_hours: int = 24) -> None:
        self._fingerprints: Dict[str, PaymentFingerprint] = {}
        self._shared_store: Any = None
        self._shared_store_broken = False
        self._window_hours = window_hours
        self._checks = 0
        self._duplicates_found = 0
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def _store(self):
        """Lazily resolve the shared store; never touches infra at import."""
        if self._shared_store is None and not self._shared_store_broken:
            try:
                from korenet_infrastructure.services.scaffold_persistence import (
                    ScaffoldStore,
                )

                self._shared_store = ScaffoldStore(self._SERVICE_NAME)
            except Exception:  # noqa: BLE001 - fall back to in-process dict
                self._shared_store_broken = True
        return self._shared_store

    def _lookup_fingerprint(self, fp: str) -> Optional[PaymentFingerprint]:
        """Shared-store first (cross-replica), local dict as fallback."""
        store = self._store()
        if store is not None:
            try:
                payload = store.get(fp)
                if payload:
                    return PaymentFingerprint(**{
                        k: v for k, v in payload.items()
                        if k in PaymentFingerprint.__dataclass_fields__
                    })
            except Exception:  # noqa: BLE001 - degrade to local state
                pass
        return self._fingerprints.get(fp)

    def _record_fingerprint(self, fp: str, record: PaymentFingerprint) -> None:
        self._fingerprints[fp] = record
        store = self._store()
        if store is not None:
            try:
                store.upsert(fp, record.to_dict())
            except Exception:  # noqa: BLE001 - local write already landed
                pass

    def _compute_fingerprint(self, sender_bic: str, receiver_bic: str, amount_zar: float, reference: str = "") -> str:
        data = f"{sender_bic}:{receiver_bic}:{amount_zar:.2f}:{reference}"
        return hashlib.sha256(data.encode()).hexdigest()[:16]

    def check_payment(self, sender_bic: str, receiver_bic: str, amount_zar: float, reference: str = "", kore_id: str = "") -> DuplicateCheckResult:
        self._checks += 1
        fp = self._compute_fingerprint(sender_bic, receiver_bic, amount_zar, reference)
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(hours=self._window_hours)
        existing = self._lookup_fingerprint(fp)
        if existing is not None and datetime.fromisoformat(existing.created_at) > cutoff:
            self._duplicates_found += 1
            return DuplicateCheckResult(is_duplicate=True, action=DuplicateAction.BLOCK, original_kore_id=existing.kore_id, fingerprint=fp, confidence=1.0)
        self._record_fingerprint(fp, PaymentFingerprint(fingerprint=fp, kore_id=kore_id or f"KID-{uuid.uuid4().hex[:8]}", sender_bic=sender_bic, receiver_bic=receiver_bic, amount_zar=amount_zar, reference=reference))
        return DuplicateCheckResult(is_duplicate=False, action=DuplicateAction.ALLOW, fingerprint=fp)

    def cleanup_expired(self) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=self._window_hours)
        expired = [k for k, v in self._fingerprints.items() if datetime.fromisoformat(v.created_at) < cutoff]
        store = self._store()
        for k in expired:
            del self._fingerprints[k]
            if store is not None:
                try:
                    store.delete(k)
                except Exception:  # noqa: BLE001 - best-effort eviction
                    pass
        return len(expired)

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_fingerprints": len(self._fingerprints), "total_checks": self._checks, "duplicates_found": self._duplicates_found, "duplicate_rate": round(self._duplicates_found / max(self._checks, 1) * 100, 2), "window_hours": self._window_hours, "initialized_at": self._initialized_at}
