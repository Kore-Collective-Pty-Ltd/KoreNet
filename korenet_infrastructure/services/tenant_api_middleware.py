"""
KoreNet Tenant-Aware API Middleware

Auto-scopes all API queries by tenant based on JWT claims.

Features:
- Extract tenant context from JWT token claims
- Automatic query scoping for all data access
- Tenant header injection for downstream services
- Cross-tenant access control with admin override
- Per-tenant request logging and audit trail
- Tenant context propagation through request lifecycle
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Set

logger = logging.getLogger("KoreNet.TenantApiMiddleware")


@dataclass
class TenantClaim:
    """Tenant information extracted from JWT claims."""
    tenant_id: str = ""
    workspace_name: str = ""
    tier: str = "STANDARD"
    permissions: List[str] = field(default_factory=list)
    is_admin: bool = False
    user_id: str = ""
    session_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "workspace_name": self.workspace_name,
            "tier": self.tier,
            "permissions": self.permissions,
            "is_admin": self.is_admin,
            "user_id": self.user_id,
            "session_id": self.session_id,
        }


@dataclass
class ScopedQuery:
    """A query that has been scoped to a tenant."""
    query_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    tenant_id: str = ""
    resource_type: str = ""
    original_filters: Dict[str, Any] = field(default_factory=dict)
    scoped_filters: Dict[str, Any] = field(default_factory=dict)
    is_cross_tenant: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query_id": self.query_id,
            "tenant_id": self.tenant_id,
            "resource_type": self.resource_type,
            "original_filters": self.original_filters,
            "scoped_filters": self.scoped_filters,
            "is_cross_tenant": self.is_cross_tenant,
        }


@dataclass
class TenantRequestLog:
    """Log entry for a tenant-scoped request."""
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    tenant_id: str = ""
    user_id: str = ""
    method: str = ""
    path: str = ""
    resource_type: str = ""
    status_code: int = 0
    duration_ms: float = 0.0
    scoped: bool = True
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "tenant_id": self.tenant_id,
            "user_id": self.user_id,
            "method": self.method,
            "path": self.path,
            "resource_type": self.resource_type,
            "status_code": self.status_code,
            "duration_ms": self.duration_ms,
            "scoped": self.scoped,
            "timestamp": self.timestamp,
        }


# Resource types that require tenant scoping
SCOPED_RESOURCES: Set[str] = {
    "payments",
    "transactions",
    "vaults",
    "pipelines",
    "webhooks",
    "compliance_results",
    "ledger_entries",
    "audit_logs",
    "batch_jobs",
    "scheduled_payments",
}

# Paths that are exempt from tenant scoping (admin-only or system)
EXEMPT_PATHS: Set[str] = {
    "/api/v1/health",
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/refresh",
    "/dashboard",
    "/api/v1/system/stats",
}


class TenantApiMiddleware:
    """
    Middleware that automatically scopes API queries by tenant.

    Extracts tenant context from JWT claims and injects tenant_id
    filters into all data access queries. Supports admin override
    for cross-tenant operations.
    """

    def __init__(
        self,
        tenant_isolation: Any = None,
        auth: Any = None,
    ) -> None:
        self._tenant_isolation = tenant_isolation
        self._auth = auth
        self._active_claims: Dict[str, TenantClaim] = {}  # session_id -> claim
        self._request_logs: List[TenantRequestLog] = []
        self._total_requests = 0
        self._total_scoped = 0
        self._total_cross_tenant = 0
        self._total_exempt = 0

        logger.info("TenantApiMiddleware initialized")

    def extract_tenant_from_jwt(self, token_claims: Dict[str, Any]) -> TenantClaim:
        """Extract tenant information from JWT token claims."""
        claim = TenantClaim(
            tenant_id=token_claims.get("tenant_id", ""),
            workspace_name=token_claims.get("workspace", ""),
            tier=token_claims.get("tier", "STANDARD"),
            permissions=token_claims.get("permissions", []),
            is_admin=token_claims.get("role", "") in ("admin", "superadmin"),
            user_id=token_claims.get("sub", token_claims.get("user_id", "")),
            session_id=token_claims.get("session_id", str(uuid.uuid4())),
        )

        if not claim.tenant_id and self._tenant_isolation:
            # Try to resolve tenant from user profile
            user_id = claim.user_id
            if user_id:
                workspaces = self._tenant_isolation.list_workspaces()
                for ws in workspaces:
                    if hasattr(ws, 'tenant_id'):
                        claim.tenant_id = ws.tenant_id
                        claim.workspace_name = ws.name if hasattr(ws, 'name') else ""
                        break

        self._active_claims[claim.session_id] = claim
        return claim

    def scope_query(
        self,
        tenant_claim: TenantClaim,
        resource_type: str,
        filters: Optional[Dict[str, Any]] = None,
    ) -> ScopedQuery:
        """
        Scope a data query to a specific tenant.

        Adds tenant_id filter to the query unless the user is admin
        and explicitly requests cross-tenant access.
        """
        original = dict(filters) if filters else {}

        scoped = ScopedQuery(
            tenant_id=tenant_claim.tenant_id,
            resource_type=resource_type,
            original_filters=original,
        )

        if resource_type not in SCOPED_RESOURCES:
            scoped.scoped_filters = original
            return scoped

        cross_tenant = original.pop("cross_tenant", False)

        if cross_tenant and tenant_claim.is_admin:
            scoped.is_cross_tenant = True
            scoped.scoped_filters = original
            self._total_cross_tenant += 1
        else:
            scoped.scoped_filters = {**original, "tenant_id": tenant_claim.tenant_id}
            self._total_scoped += 1

        return scoped

    def process_request(
        self,
        method: str,
        path: str,
        token_claims: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Process an incoming API request through tenant middleware.

        Returns context dict with tenant claim and scoping info.
        """
        self._total_requests += 1
        start = time.time()

        # Check exempt paths
        for exempt in EXEMPT_PATHS:
            if path.startswith(exempt):
                self._total_exempt += 1
                return {
                    "scoped": False,
                    "exempt": True,
                    "path": path,
                    "tenant_id": "",
                }

        # Extract tenant from JWT
        claim = None
        if token_claims:
            claim = self.extract_tenant_from_jwt(token_claims)

        if not claim or not claim.tenant_id:
            return {
                "scoped": False,
                "exempt": False,
                "error": "No tenant context in JWT claims",
                "path": path,
            }

        # Detect resource type from path
        resource_type = self._detect_resource_type(path)

        duration_ms = (time.time() - start) * 1000

        # Log request
        log = TenantRequestLog(
            tenant_id=claim.tenant_id,
            user_id=claim.user_id,
            method=method,
            path=path,
            resource_type=resource_type,
            duration_ms=duration_ms,
            scoped=resource_type in SCOPED_RESOURCES,
        )
        self._request_logs.append(log)

        return {
            "scoped": resource_type in SCOPED_RESOURCES,
            "exempt": False,
            "tenant_id": claim.tenant_id,
            "workspace": claim.workspace_name,
            "tier": claim.tier,
            "is_admin": claim.is_admin,
            "resource_type": resource_type,
            "path": path,
            "claim": claim.to_dict(),
        }

    def _detect_resource_type(self, path: str) -> str:
        """Detect the resource type from the API path."""
        path_lower = path.lower()
        mappings = {
            "/payment": "payments",
            "/transaction": "transactions",
            "/vault": "vaults",
            "/pipeline": "pipelines",
            "/webhook": "webhooks",
            "/compliance": "compliance_results",
            "/ledger": "ledger_entries",
            "/audit": "audit_logs",
            "/batch": "batch_jobs",
            "/schedule": "scheduled_payments",
        }
        for pattern, resource in mappings.items():
            if pattern in path_lower:
                return resource
        return "unknown"

    def get_active_tenant(self, session_id: str) -> Optional[TenantClaim]:
        """Get the active tenant claim for a session."""
        return self._active_claims.get(session_id)

    def get_request_logs(self, tenant_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get tenant request logs."""
        logs = self._request_logs
        if tenant_id:
            logs = [l for l in logs if l.tenant_id == tenant_id]
        return [l.to_dict() for l in logs[-limit:]]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get tenant middleware dashboard data."""
        active_tenants = set(c.tenant_id for c in self._active_claims.values() if c.tenant_id)
        return {
            "total_requests": self._total_requests,
            "total_scoped": self._total_scoped,
            "total_cross_tenant": self._total_cross_tenant,
            "total_exempt": self._total_exempt,
            "active_sessions": len(self._active_claims),
            "active_tenants": len(active_tenants),
            "scoped_resources": sorted(SCOPED_RESOURCES),
            "exempt_paths_count": len(EXEMPT_PATHS),
            "scoping_rate": (
                round(self._total_scoped / self._total_requests, 4)
                if self._total_requests > 0 else 0.0
            ),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
