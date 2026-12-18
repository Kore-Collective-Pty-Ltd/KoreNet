"""
Payment Audit Trail - Round 15 Feature 6.
Immutable audit log for all payment lifecycle events.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import hashlib, uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class AuditEntry:
    entry_id: str = field(default_factory=lambda: f"AUD-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    event_type: str = ""
    actor: str = ""
    action: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    ip_address: str = ""
    previous_hash: str = ""
    entry_hash: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"entry_id": self.entry_id, "kore_id": self.kore_id, "event_type": self.event_type, "actor": self.actor, "action": self.action, "ip_address": self.ip_address, "entry_hash": self.entry_hash[:16], "created_at": self.created_at}

class PaymentAuditTrail:
    """Immutable hash-chained audit log."""
    def __init__(self) -> None:
        self._entries: List[AuditEntry] = []
        self._kore_id_index: Dict[str, List[int]] = {}
        self._last_hash = "GENESIS"
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def log_event(self, kore_id: str, event_type: str, action: str, actor: str = "system", details: Optional[Dict[str, Any]] = None, ip_address: str = "") -> AuditEntry:
        entry = AuditEntry(kore_id=kore_id, event_type=event_type, action=action, actor=actor, details=details or {}, ip_address=ip_address, previous_hash=self._last_hash)
        chain_data = f"{entry.entry_id}:{entry.kore_id}:{entry.event_type}:{entry.action}:{entry.created_at}:{self._last_hash}"
        entry.entry_hash = hashlib.sha256(chain_data.encode()).hexdigest()
        self._last_hash = entry.entry_hash
        idx = len(self._entries)
        self._entries.append(entry)
        if kore_id not in self._kore_id_index: self._kore_id_index[kore_id] = []
        self._kore_id_index[kore_id].append(idx)
        return entry

    def _post_state_sync(self) -> None:
        """Rebuild the positional kore_id index after shared-state hydration.

        ``_kore_id_index`` maps kore_id → positions inside ``_entries`` and is
        only valid for this pod's current list order, so it is deliberately
        NOT synced; the shared-state proxy calls this hook after every pull
        merge. ``_last_hash`` is advanced to the tail entry's hash so newly
        logged events chain off the merged view.
        """
        self._kore_id_index = {}
        for idx, entry in enumerate(self._entries):
            if entry.kore_id not in self._kore_id_index:
                self._kore_id_index[entry.kore_id] = []
            self._kore_id_index[entry.kore_id].append(idx)
        if self._entries:
            self._last_hash = self._entries[-1].entry_hash

    def get_trail(self, kore_id: str) -> List[AuditEntry]:
        indices = self._kore_id_index.get(kore_id, [])
        return [self._entries[i] for i in indices]

    def verify_chain(self) -> bool:
        expected_prev = "GENESIS"
        for entry in self._entries:
            if entry.previous_hash != expected_prev: return False
            expected_prev = entry.entry_hash
        return True

    def search_entries(self, event_type: Optional[str] = None, actor: Optional[str] = None, limit: int = 100) -> List[AuditEntry]:
        entries = self._entries
        if event_type: entries = [e for e in entries if e.event_type == event_type]
        if actor: entries = [e for e in entries if e.actor == actor]
        return entries[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_entries": len(self._entries), "unique_kore_ids": len(self._kore_id_index), "chain_valid": self.verify_chain(), "last_hash": self._last_hash[:16], "initialized_at": self._initialized_at}
