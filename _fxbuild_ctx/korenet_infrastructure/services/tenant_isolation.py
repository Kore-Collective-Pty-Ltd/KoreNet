"""
KoreNet Multi-Tenant Isolation

Workspace-scoped data isolation for multi-tenant deployments.

Features:
- Tenant-scoped data stores (payments, ledger, config)
- Cross-tenant visibility controls
- Tenant context management for request scoping
- Workspace switching with data isolation guarantees
- Tenant resource quotas and usage tracking
- Tenant audit trail
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.TenantIsolation")


@dataclass
class TenantContext:
    """Current tenant context for request scoping."""
    tenant_id: str = ""
    workspace_name: str = ""
    tier: str = "STANDARD"
    permissions: List[str] = field(default_factory=list)
    is_admin: bool = False
    entered_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "workspace_name": self.workspace_name,
            "tier": self.tier,
            "permissions": self.permissions,
            "is_admin": self.is_admin,
            "entered_at": self.entered_at,
        }


@dataclass
class TenantDataStore:
    """Isolated data store for a tenant."""
    tenant_id: str = ""
    payments: List[Dict[str, Any]] = field(default_factory=list)
    ledger_entries: List[Dict[str, Any]] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)
    webhooks: List[Dict[str, Any]] = field(default_factory=list)
    api_calls: int = 0
    storage_bytes: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "payments_count": len(self.payments),
            "ledger_entries_count": len(self.ledger_entries),
            "webhooks_count": len(self.webhooks),
            "api_calls": self.api_calls,
            "storage_bytes": self.storage_bytes,
        }


@dataclass
class TenantWorkspace:
    """A tenant workspace with isolation boundaries."""
    workspace_id: str = field(default_factory=lambda: f"WS-{uuid.uuid4()}")
    tenant_id: str = ""
    name: str = ""
    display_name: str = ""
    tier: str = "STANDARD"
    is_active: bool = True
    data_store: TenantDataStore = field(default_factory=TenantDataStore)
    settings: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    # Resource quotas
    max_payments_per_day: int = 1000
    max_api_calls_per_hour: int = 10000
    max_storage_mb: int = 100
    # Usage tracking
    payments_today: int = 0
    api_calls_this_hour: int = 0
    last_reset_date: str = ""
    last_api_reset: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "workspace_id": self.workspace_id,
            "tenant_id": self.tenant_id,
            "name": self.name,
            "display_name": self.display_name,
            "tier": self.tier,
            "is_active": self.is_active,
            "data_store": self.data_store.to_dict(),
            "settings": self.settings,
            "created_at": self.created_at,
            "quotas": {
                "max_payments_per_day": self.max_payments_per_day,
                "max_api_calls_per_hour": self.max_api_calls_per_hour,
                "max_storage_mb": self.max_storage_mb,
            },
            "usage": {
                "payments_today": self.payments_today,
                "api_calls_this_hour": self.api_calls_this_hour,
            },
        }


# Tier-based quota defaults
TIER_QUOTAS = {
    "STANDARD": {"payments": 1000, "api_calls": 10000, "storage_mb": 100},
    "PROFESSIONAL": {"payments": 10000, "api_calls": 100000, "storage_mb": 1000},
    "ENTERPRISE": {"payments": 100000, "api_calls": 1000000, "storage_mb": 10000},
    "SOVEREIGN": {"payments": 1000000, "api_calls": 10000000, "storage_mb": 100000},
}


class TenantIsolationManager:
    """
    Multi-tenant isolation manager for KoreNet.

    Provides workspace-scoped data isolation with cross-tenant
    visibility controls and resource quota enforcement.
    """

    def __init__(self) -> None:
        self._workspaces: Dict[str, TenantWorkspace] = {}
        self._tenant_to_workspace: Dict[str, str] = {}  # tenant_id -> workspace_id
        self._active_contexts: Dict[str, TenantContext] = {}  # session_id -> context
        self._audit_log: List[Dict[str, Any]] = []
        logger.info("TenantIsolationManager initialized")

    def create_workspace(
        self,
        tenant_id: str,
        name: str,
        display_name: str = "",
        tier: str = "STANDARD",
        settings: Optional[Dict[str, Any]] = None,
    ) -> TenantWorkspace:
        """Create an isolated workspace for a tenant."""
        quotas = TIER_QUOTAS.get(tier, TIER_QUOTAS["STANDARD"])

        workspace = TenantWorkspace(
            tenant_id=tenant_id,
            name=name,
            display_name=display_name or name,
            tier=tier,
            data_store=TenantDataStore(tenant_id=tenant_id),
            settings=settings or {},
            max_payments_per_day=quotas["payments"],
            max_api_calls_per_hour=quotas["api_calls"],
            max_storage_mb=quotas["storage_mb"],
        )
        self._workspaces[workspace.workspace_id] = workspace
        self._tenant_to_workspace[tenant_id] = workspace.workspace_id

        self._log_audit(tenant_id, "workspace_created", {
            "workspace_id": workspace.workspace_id,
            "tier": tier,
        })

        logger.info("Workspace created: %s for tenant %s (tier=%s)",
                     workspace.workspace_id, tenant_id, tier)
        return workspace

    def get_workspace(self, workspace_id: str) -> Optional[TenantWorkspace]:
        """Get workspace by ID."""
        return self._workspaces.get(workspace_id)

    def get_workspace_by_tenant(self, tenant_id: str) -> Optional[TenantWorkspace]:
        """Get workspace for a tenant."""
        ws_id = self._tenant_to_workspace.get(tenant_id)
        if ws_id:
            return self._workspaces.get(ws_id)
        return None

    def list_workspaces(self, active_only: bool = False) -> List[TenantWorkspace]:
        """List all workspaces."""
        workspaces = list(self._workspaces.values())
        if active_only:
            workspaces = [w for w in workspaces if w.is_active]
        return workspaces

    def enter_workspace(
        self,
        session_id: str,
        tenant_id: str,
        is_admin: bool = False,
    ) -> Optional[TenantContext]:
        """Enter a tenant workspace context for request scoping."""
        workspace = self.get_workspace_by_tenant(tenant_id)
        if not workspace or not workspace.is_active:
            return None

        context = TenantContext(
            tenant_id=tenant_id,
            workspace_name=workspace.name,
            tier=workspace.tier,
            is_admin=is_admin,
        )
        self._active_contexts[session_id] = context

        self._log_audit(tenant_id, "workspace_entered", {
            "session_id": session_id,
        })

        return context

    def leave_workspace(self, session_id: str) -> bool:
        """Leave the current workspace context."""
        if session_id in self._active_contexts:
            ctx = self._active_contexts.pop(session_id)
            self._log_audit(ctx.tenant_id, "workspace_left", {
                "session_id": session_id,
            })
            return True
        return False

    def get_context(self, session_id: str) -> Optional[TenantContext]:
        """Get the current tenant context for a session."""
        return self._active_contexts.get(session_id)

    def store_payment(self, tenant_id: str, payment: Dict[str, Any]) -> bool:
        """Store a payment in the tenant's isolated data store."""
        workspace = self.get_workspace_by_tenant(tenant_id)
        if not workspace:
            return False

        # Check quota
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if workspace.last_reset_date != today:
            workspace.payments_today = 0
            workspace.last_reset_date = today

        if workspace.payments_today >= workspace.max_payments_per_day:
            logger.warning("Payment quota exceeded for tenant %s", tenant_id)
            return False

        payment["tenant_id"] = tenant_id
        payment["stored_at"] = datetime.now(timezone.utc).isoformat()
        workspace.data_store.payments.append(payment)
        workspace.payments_today += 1
        return True

    def get_payments(self, tenant_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get payments for a specific tenant (isolated)."""
        workspace = self.get_workspace_by_tenant(tenant_id)
        if not workspace:
            return []
        return workspace.data_store.payments[-limit:]

    def record_api_call(self, tenant_id: str) -> bool:
        """Record an API call against a tenant's quota."""
        workspace = self.get_workspace_by_tenant(tenant_id)
        if not workspace:
            return False

        workspace.data_store.api_calls += 1
        workspace.api_calls_this_hour += 1
        return workspace.api_calls_this_hour <= workspace.max_api_calls_per_hour

    def suspend_workspace(self, workspace_id: str, reason: str = "") -> bool:
        """Suspend a workspace."""
        workspace = self._workspaces.get(workspace_id)
        if not workspace:
            return False
        workspace.is_active = False
        workspace.settings["suspend_reason"] = reason
        workspace.settings["suspended_at"] = datetime.now(timezone.utc).isoformat()

        self._log_audit(workspace.tenant_id, "workspace_suspended", {
            "workspace_id": workspace_id,
            "reason": reason,
        })
        return True

    def activate_workspace(self, workspace_id: str) -> bool:
        """Activate a suspended workspace."""
        workspace = self._workspaces.get(workspace_id)
        if not workspace:
            return False
        workspace.is_active = True
        workspace.settings.pop("suspend_reason", None)
        workspace.settings.pop("suspended_at", None)

        self._log_audit(workspace.tenant_id, "workspace_activated", {
            "workspace_id": workspace_id,
        })
        return True

    def _log_audit(self, tenant_id: str, action: str, details: Dict[str, Any]) -> None:
        """Log a tenant isolation audit entry."""
        self._audit_log.append({
            "tenant_id": tenant_id,
            "action": action,
            "details": details,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        if len(self._audit_log) > 10000:
            self._audit_log = self._audit_log[-10000:]

    def get_audit_log(self, tenant_id: Optional[str] = None,
                      limit: int = 100) -> List[Dict[str, Any]]:
        """Get tenant isolation audit log."""
        entries = self._audit_log[:]
        if tenant_id:
            entries = [e for e in entries if e["tenant_id"] == tenant_id]
        return entries[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get tenant isolation dashboard data."""
        total_payments = sum(
            len(w.data_store.payments) for w in self._workspaces.values()
        )
        total_api_calls = sum(
            w.data_store.api_calls for w in self._workspaces.values()
        )

        return {
            "total_workspaces": len(self._workspaces),
            "active_workspaces": sum(1 for w in self._workspaces.values() if w.is_active),
            "suspended_workspaces": sum(1 for w in self._workspaces.values() if not w.is_active),
            "active_sessions": len(self._active_contexts),
            "total_payments_stored": total_payments,
            "total_api_calls": total_api_calls,
            "by_tier": {
                tier: sum(1 for w in self._workspaces.values() if w.tier == tier)
                for tier in TIER_QUOTAS
            },
            "audit_entries": len(self._audit_log),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
