"""
KoreNet Audit Log Service

Searchable history of all auth events, payments, state changes,
and system operations.

Features:
- Structured audit events with actor, action, resource, outcome
- Full-text search across audit entries
- Time-range filtering
- Category-based filtering (auth, payment, compliance, system)
- Export to JSON for compliance reporting
- Retention policy support
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.AuditLogger")


class AuditCategory(Enum):
    """Audit event categories."""
    AUTH = "AUTH"
    PAYMENT = "PAYMENT"
    COMPLIANCE = "COMPLIANCE"
    SYSTEM = "SYSTEM"
    ONBOARDING = "ONBOARDING"
    FX = "FX"
    WEBHOOK = "WEBHOOK"
    BATCH = "BATCH"
    TENANT = "TENANT"
    SCHEDULE = "SCHEDULE"


class AuditOutcome(Enum):
    """Outcome of an audited action."""
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    DENIED = "DENIED"
    ERROR = "ERROR"


@dataclass
class AuditEntry:
    """A single audit log entry."""
    entry_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    category: str = "SYSTEM"
    action: str = ""
    actor: str = ""
    actor_role: str = ""
    tenant_id: str = ""
    resource_type: str = ""
    resource_id: str = ""
    outcome: str = "SUCCESS"
    details: Dict[str, Any] = field(default_factory=dict)
    ip_address: str = ""
    user_agent: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entry_id": self.entry_id,
            "timestamp": self.timestamp,
            "category": self.category,
            "action": self.action,
            "actor": self.actor,
            "actor_role": self.actor_role,
            "tenant_id": self.tenant_id,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "outcome": self.outcome,
            "details": self.details,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
        }

    def matches_search(self, query: str) -> bool:
        """Check if this entry matches a search query."""
        query_lower = query.lower()
        searchable = " ".join([
            self.action, self.actor, self.resource_type,
            self.resource_id, self.category, self.outcome,
            str(self.details),
        ]).lower()
        return query_lower in searchable


class AuditLogger:
    """
    Audit logging service for KoreNet.

    Records and indexes all system events for compliance,
    debugging, and operational visibility.
    """

    def __init__(self, max_entries: int = 100000) -> None:
        self._entries: List[AuditEntry] = []
        self._max_entries = max_entries
        logger.info("AuditLogger initialized (max_entries=%d)", max_entries)

    def log(
        self,
        category: str,
        action: str,
        actor: str = "system",
        actor_role: str = "",
        tenant_id: str = "",
        resource_type: str = "",
        resource_id: str = "",
        outcome: str = "SUCCESS",
        details: Optional[Dict[str, Any]] = None,
        ip_address: str = "",
        user_agent: str = "",
    ) -> AuditEntry:
        """Record an audit event."""
        entry = AuditEntry(
            category=category,
            action=action,
            actor=actor,
            actor_role=actor_role,
            tenant_id=tenant_id,
            resource_type=resource_type,
            resource_id=resource_id,
            outcome=outcome,
            details=details or {},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self._entries.append(entry)

        # Enforce retention
        if len(self._entries) > self._max_entries:
            self._entries = self._entries[-self._max_entries:]

        logger.debug("Audit: %s %s %s -> %s", category, action, actor, outcome)
        return entry

    def log_auth(self, action: str, actor: str, outcome: str = "SUCCESS",
                 details: Optional[Dict[str, Any]] = None, **kwargs: Any) -> AuditEntry:
        """Convenience method for auth events."""
        return self.log(
            category=AuditCategory.AUTH.value,
            action=action, actor=actor, outcome=outcome,
            resource_type="auth", details=details, **kwargs,
        )

    def log_payment(self, action: str, resource_id: str, actor: str = "system",
                    outcome: str = "SUCCESS", details: Optional[Dict[str, Any]] = None,
                    **kwargs: Any) -> AuditEntry:
        """Convenience method for payment events."""
        return self.log(
            category=AuditCategory.PAYMENT.value,
            action=action, actor=actor, outcome=outcome,
            resource_type="payment", resource_id=resource_id,
            details=details, **kwargs,
        )

    def log_compliance(self, action: str, resource_id: str = "",
                       outcome: str = "SUCCESS", details: Optional[Dict[str, Any]] = None,
                       **kwargs: Any) -> AuditEntry:
        """Convenience method for compliance events."""
        return self.log(
            category=AuditCategory.COMPLIANCE.value,
            action=action, outcome=outcome,
            resource_type="compliance", resource_id=resource_id,
            details=details, **kwargs,
        )

    def search(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        action: Optional[str] = None,
        actor: Optional[str] = None,
        outcome: Optional[str] = None,
        tenant_id: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        from_time: Optional[str] = None,
        to_time: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """
        Search audit entries with filtering.

        Returns dict with entries, total count, and pagination info.
        """
        results = self._entries[:]

        if category:
            results = [e for e in results if e.category == category]
        if action:
            results = [e for e in results if action.lower() in e.action.lower()]
        if actor:
            results = [e for e in results if actor.lower() in e.actor.lower()]
        if outcome:
            results = [e for e in results if e.outcome == outcome]
        if tenant_id:
            results = [e for e in results if e.tenant_id == tenant_id]
        if resource_type:
            results = [e for e in results if e.resource_type == resource_type]
        if resource_id:
            results = [e for e in results if e.resource_id == resource_id]
        if from_time:
            _from = datetime.fromisoformat(from_time)
            results = [e for e in results if datetime.fromisoformat(e.timestamp) >= _from]
        if to_time:
            _to = datetime.fromisoformat(to_time)
            results = [e for e in results if datetime.fromisoformat(e.timestamp) <= _to]
        if query:
            results = [e for e in results if e.matches_search(query)]

        # Sort by timestamp descending
        results.sort(key=lambda e: e.timestamp, reverse=True)
        total = len(results)
        page = results[offset:offset + limit]

        return {
            "entries": [e.to_dict() for e in page],
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": (offset + limit) < total,
        }

    def get_categories(self) -> Dict[str, int]:
        """Get count of entries per category."""
        counts: Dict[str, int] = {}
        for entry in self._entries:
            counts[entry.category] = counts.get(entry.category, 0) + 1
        return counts

    def get_dashboard(self) -> Dict[str, Any]:
        """Get audit dashboard data."""
        total = len(self._entries)
        categories = self.get_categories()
        outcomes: Dict[str, int] = {}
        for entry in self._entries:
            outcomes[entry.outcome] = outcomes.get(entry.outcome, 0) + 1

        recent = sorted(self._entries, key=lambda e: e.timestamp, reverse=True)[:20]

        return {
            "total_entries": total,
            "categories": categories,
            "outcomes": outcomes,
            "recent_entries": [e.to_dict() for e in recent],
        }

    def export_json(self, category: Optional[str] = None,
                    from_time: Optional[str] = None,
                    to_time: Optional[str] = None) -> List[Dict[str, Any]]:
        """Export audit entries as JSON-serializable list."""
        result = self.search(
            category=category, from_time=from_time, to_time=to_time,
            limit=self._max_entries,
        )
        return result["entries"]

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
