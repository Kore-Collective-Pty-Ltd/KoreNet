"""
KoreNet Multi-Tenant Manager

Provides workspace isolation per bank/institution.

Features:
- Tenant registration and lifecycle management
- Tenant-scoped data isolation (payments, users, config)
- Tenant API key management
- Cross-tenant visibility controls
- Tenant usage metrics and quotas
"""

import logging
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.TenantManager")


class TenantStatus(Enum):
    """Tenant lifecycle status."""
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    DEACTIVATED = "DEACTIVATED"


class TenantTier(Enum):
    """Tenant service tier."""
    STANDARD = "STANDARD"
    PROFESSIONAL = "PROFESSIONAL"
    ENTERPRISE = "ENTERPRISE"
    SOVEREIGN = "SOVEREIGN"


@dataclass
class TenantQuota:
    """Quota limits for a tenant."""
    max_payments_per_day: int = 1000
    max_batch_size: int = 500
    max_webhooks: int = 10
    max_api_keys: int = 5
    max_users: int = 50

    def to_dict(self) -> Dict[str, Any]:
        return {
            "max_payments_per_day": self.max_payments_per_day,
            "max_batch_size": self.max_batch_size,
            "max_webhooks": self.max_webhooks,
            "max_api_keys": self.max_api_keys,
            "max_users": self.max_users,
        }


TIER_QUOTAS = {
    TenantTier.STANDARD: TenantQuota(1000, 100, 5, 3, 10),
    TenantTier.PROFESSIONAL: TenantQuota(10000, 500, 20, 10, 50),
    TenantTier.ENTERPRISE: TenantQuota(100000, 5000, 100, 50, 500),
    TenantTier.SOVEREIGN: TenantQuota(1000000, 50000, 500, 200, 5000),
}


@dataclass
class TenantApiKey:
    """API key for tenant authentication."""
    key_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    key_prefix: str = ""
    key_hash: str = ""
    name: str = ""
    permissions: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_used: str = ""
    is_active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key_id": self.key_id,
            "key_prefix": self.key_prefix,
            "name": self.name,
            "permissions": self.permissions,
            "created_at": self.created_at,
            "last_used": self.last_used,
            "is_active": self.is_active,
        }


@dataclass
class Tenant:
    """Tenant workspace for a bank or institution."""
    tenant_id: str = field(default_factory=lambda: f"TNT-{uuid.uuid4()}")
    name: str = ""
    display_name: str = ""
    institution_bic: str = ""
    status: TenantStatus = TenantStatus.PENDING
    tier: TenantTier = TenantTier.STANDARD
    quota: TenantQuota = field(default_factory=TenantQuota)
    api_keys: List[TenantApiKey] = field(default_factory=list)
    settings: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    activated_at: str = ""
    contact_email: str = ""
    payment_count: int = 0
    metadata: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "name": self.name,
            "display_name": self.display_name,
            "institution_bic": self.institution_bic,
            "status": self.status.value,
            "tier": self.tier.value,
            "quota": self.quota.to_dict(),
            "api_keys": [k.to_dict() for k in self.api_keys],
            "settings": self.settings,
            "created_at": self.created_at,
            "activated_at": self.activated_at,
            "contact_email": self.contact_email,
            "payment_count": self.payment_count,
            "metadata": self.metadata,
        }


class TenantManager:
    """
    Multi-tenant manager for KoreNet.

    Provides workspace isolation, API key management, and
    tenant lifecycle controls.
    """

    def __init__(self) -> None:
        self._tenants: Dict[str, Tenant] = {}
        self._api_key_index: Dict[str, str] = {}  # key_prefix -> tenant_id
        logger.info("TenantManager initialized")

    def create_tenant(
        self,
        name: str,
        display_name: str = "",
        institution_bic: str = "",
        tier: str = "STANDARD",
        contact_email: str = "",
        metadata: Optional[Dict[str, str]] = None,
    ) -> Tenant:
        """Create a new tenant workspace."""
        tier_enum = TenantTier[tier.upper()] if tier else TenantTier.STANDARD
        quota = TIER_QUOTAS.get(tier_enum, TenantQuota())

        tenant = Tenant(
            name=name,
            display_name=display_name or name,
            institution_bic=institution_bic,
            tier=tier_enum,
            quota=quota,
            contact_email=contact_email,
            metadata=metadata or {},
        )
        self._tenants[tenant.tenant_id] = tenant
        logger.info("Tenant created: %s (%s) tier=%s", tenant.name, tenant.tenant_id, tier)
        return tenant

    def activate_tenant(self, tenant_id: str) -> Optional[Tenant]:
        """Activate a pending tenant."""
        tenant = self._tenants.get(tenant_id)
        if not tenant:
            return None
        if tenant.status == TenantStatus.PENDING:
            tenant.status = TenantStatus.ACTIVE
            tenant.activated_at = datetime.now(timezone.utc).isoformat()
            logger.info("Tenant activated: %s", tenant_id)
        return tenant

    def suspend_tenant(self, tenant_id: str, reason: str = "") -> Optional[Tenant]:
        """Suspend a tenant."""
        tenant = self._tenants.get(tenant_id)
        if not tenant:
            return None
        tenant.status = TenantStatus.SUSPENDED
        tenant.metadata["suspend_reason"] = reason
        logger.info("Tenant suspended: %s reason=%s", tenant_id, reason)
        return tenant

    def deactivate_tenant(self, tenant_id: str) -> Optional[Tenant]:
        """Permanently deactivate a tenant."""
        tenant = self._tenants.get(tenant_id)
        if not tenant:
            return None
        tenant.status = TenantStatus.DEACTIVATED
        logger.info("Tenant deactivated: %s", tenant_id)
        return tenant

    def get_tenant(self, tenant_id: str) -> Optional[Tenant]:
        """Get tenant by ID."""
        return self._tenants.get(tenant_id)

    def get_tenant_by_bic(self, bic: str) -> Optional[Tenant]:
        """Get tenant by institution BIC."""
        for tenant in self._tenants.values():
            if tenant.institution_bic == bic:
                return tenant
        return None

    def list_tenants(self, status: Optional[str] = None) -> List[Tenant]:
        """List all tenants with optional status filter."""
        tenants = list(self._tenants.values())
        if status:
            tenants = [t for t in tenants if t.status.value == status]
        return tenants

    def create_api_key(self, tenant_id: str, name: str = "",
                       permissions: Optional[List[str]] = None) -> Optional[Dict[str, str]]:
        """Create an API key for a tenant. Returns the full key (shown only once)."""
        tenant = self._tenants.get(tenant_id)
        if not tenant or tenant.status != TenantStatus.ACTIVE:
            return None
        if len(tenant.api_keys) >= tenant.quota.max_api_keys:
            return None

        raw_key = secrets.token_hex(32)
        prefix = raw_key[:8]
        import hashlib
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

        api_key = TenantApiKey(
            key_prefix=prefix,
            key_hash=key_hash,
            name=name or f"key-{len(tenant.api_keys) + 1}",
            permissions=permissions or ["read", "write"],
        )
        tenant.api_keys.append(api_key)
        self._api_key_index[prefix] = tenant_id
        logger.info("API key created for tenant %s: %s...", tenant_id, prefix)
        return {"key": raw_key, "key_id": api_key.key_id, "prefix": prefix}

    def revoke_api_key(self, tenant_id: str, key_id: str) -> bool:
        """Revoke an API key."""
        tenant = self._tenants.get(tenant_id)
        if not tenant:
            return False
        for key in tenant.api_keys:
            if key.key_id == key_id:
                key.is_active = False
                return True
        return False

    def resolve_tenant_by_api_key(self, raw_key: str) -> Optional[Tenant]:
        """Resolve which tenant owns an API key."""
        prefix = raw_key[:8]
        tenant_id = self._api_key_index.get(prefix)
        if not tenant_id:
            return None
        tenant = self._tenants.get(tenant_id)
        if not tenant:
            return None
        import hashlib
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        for key in tenant.api_keys:
            if key.key_hash == key_hash and key.is_active:
                key.last_used = datetime.now(timezone.utc).isoformat()
                return tenant
        return None

    def record_payment(self, tenant_id: str) -> bool:
        """Record a payment against a tenant's quota."""
        tenant = self._tenants.get(tenant_id)
        if not tenant:
            return False
        tenant.payment_count += 1
        return True

    def get_dashboard(self) -> Dict[str, Any]:
        """Get tenant management dashboard data."""
        return {
            "total_tenants": len(self._tenants),
            "active": sum(1 for t in self._tenants.values() if t.status == TenantStatus.ACTIVE),
            "pending": sum(1 for t in self._tenants.values() if t.status == TenantStatus.PENDING),
            "suspended": sum(1 for t in self._tenants.values() if t.status == TenantStatus.SUSPENDED),
            "by_tier": {
                tier.value: sum(1 for t in self._tenants.values() if t.tier == tier)
                for tier in TenantTier
            },
            "total_payments": sum(t.payment_count for t in self._tenants.values()),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
