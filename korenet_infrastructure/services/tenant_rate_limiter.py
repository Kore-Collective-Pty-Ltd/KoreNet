"""
KoreNet Per-Tenant API Rate Limiting

Token bucket rate limiting with per-tenant quotas, burst allowance,
and configurable limits per endpoint group.

Features:
- Token bucket algorithm with refill rate
- Per-tenant quota configuration (FREE, STANDARD, PREMIUM, ENTERPRISE)
- Burst allowance for temporary spikes
- Endpoint group limits (payments, queries, admin, webhooks)
- Rate limit headers (X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset)
- Quota usage analytics and dashboards
- Automatic throttling with 429 response generation
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.TenantRateLimiter")


class TenantTierRL(Enum):
    """Rate limit tiers."""
    FREE = "FREE"
    STANDARD = "STANDARD"
    PREMIUM = "PREMIUM"
    ENTERPRISE = "ENTERPRISE"


class EndpointGroup(Enum):
    """API endpoint groups for rate limiting."""
    PAYMENTS = "PAYMENTS"
    QUERIES = "QUERIES"
    ADMIN = "ADMIN"
    WEBHOOKS = "WEBHOOKS"
    BULK = "BULK"
    AUTH = "AUTH"


class ThrottleAction(Enum):
    """Action taken on rate limit check."""
    ALLOWED = "ALLOWED"
    THROTTLED = "THROTTLED"
    BURST_ALLOWED = "BURST_ALLOWED"
    QUOTA_EXCEEDED = "QUOTA_EXCEEDED"


# Default rate limits per tier per endpoint group (requests per minute)
DEFAULT_LIMITS: Dict[str, Dict[str, int]] = {
    "FREE": {"PAYMENTS": 10, "QUERIES": 30, "ADMIN": 5, "WEBHOOKS": 10, "BULK": 2, "AUTH": 20},
    "STANDARD": {"PAYMENTS": 60, "QUERIES": 200, "ADMIN": 30, "WEBHOOKS": 60, "BULK": 10, "AUTH": 60},
    "PREMIUM": {"PAYMENTS": 300, "QUERIES": 1000, "ADMIN": 100, "WEBHOOKS": 300, "BULK": 50, "AUTH": 200},
    "ENTERPRISE": {"PAYMENTS": 1000, "QUERIES": 5000, "ADMIN": 500, "WEBHOOKS": 1000, "BULK": 200, "AUTH": 1000},
}


@dataclass
class TokenBucket:
    """Token bucket for rate limiting."""
    bucket_id: str = field(default_factory=lambda: f"BKT-{uuid.uuid4().hex[:8]}")
    tenant_id: str = ""
    endpoint_group: str = "PAYMENTS"
    max_tokens: int = 60
    current_tokens: float = 60.0
    refill_rate: float = 1.0  # tokens per second
    burst_allowance: int = 10
    burst_used: int = 0
    last_refill: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def refill(self) -> None:
        now = datetime.now(timezone.utc)
        last = datetime.fromisoformat(self.last_refill)
        elapsed = (now - last).total_seconds()
        self.current_tokens = min(self.max_tokens, self.current_tokens + elapsed * self.refill_rate)
        self.last_refill = now.isoformat()

    def consume(self) -> ThrottleAction:
        self.refill()
        if self.current_tokens >= 1.0:
            self.current_tokens -= 1.0
            return ThrottleAction.ALLOWED
        elif self.burst_used < self.burst_allowance:
            self.burst_used += 1
            return ThrottleAction.BURST_ALLOWED
        else:
            return ThrottleAction.THROTTLED

    def to_dict(self) -> Dict[str, Any]:
        return {
            "bucket_id": self.bucket_id,
            "tenant_id": self.tenant_id,
            "endpoint_group": self.endpoint_group,
            "max_tokens": self.max_tokens,
            "current_tokens": round(self.current_tokens, 2),
            "refill_rate": self.refill_rate,
            "burst_allowance": self.burst_allowance,
            "burst_used": self.burst_used,
        }


@dataclass
class RateLimitCheck:
    """Result of a rate limit check."""
    check_id: str = field(default_factory=lambda: f"RLC-{uuid.uuid4().hex[:8]}")
    tenant_id: str = ""
    endpoint_group: str = ""
    action: ThrottleAction = ThrottleAction.ALLOWED
    tokens_remaining: float = 0.0
    limit: int = 0
    reset_at: str = ""
    checked_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "check_id": self.check_id,
            "tenant_id": self.tenant_id,
            "endpoint_group": self.endpoint_group,
            "action": self.action.value,
            "tokens_remaining": round(self.tokens_remaining, 2),
            "limit": self.limit,
            "reset_at": self.reset_at,
            "checked_at": self.checked_at,
        }

    def get_headers(self) -> Dict[str, str]:
        return {
            "X-RateLimit-Limit": str(self.limit),
            "X-RateLimit-Remaining": str(max(0, int(self.tokens_remaining))),
            "X-RateLimit-Reset": self.reset_at,
        }


@dataclass
class TenantQuota:
    """Quota configuration for a tenant."""
    tenant_id: str = ""
    tier: TenantTierRL = TenantTierRL.STANDARD
    limits: Dict[str, int] = field(default_factory=dict)
    total_requests: int = 0
    throttled_requests: int = 0
    burst_requests: int = 0
    daily_quota: int = 10000
    daily_used: int = 0
    quota_reset_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "tier": self.tier.value,
            "limits": self.limits,
            "total_requests": self.total_requests,
            "throttled_requests": self.throttled_requests,
            "burst_requests": self.burst_requests,
            "daily_quota": self.daily_quota,
            "daily_used": self.daily_used,
            "quota_reset_at": self.quota_reset_at,
            "created_at": self.created_at,
        }


class TenantRateLimiterManager:
    """Manages per-tenant API rate limiting with token buckets."""

    def __init__(self) -> None:
        self._buckets: Dict[str, TokenBucket] = {}  # key: "{tenant_id}:{endpoint_group}"
        self._quotas: Dict[str, TenantQuota] = {}
        self._checks: List[RateLimitCheck] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        logger.info("TenantRateLimiterManager initialized")

    def register_tenant(
        self,
        tenant_id: str,
        tier: str = "STANDARD",
        custom_limits: Optional[Dict[str, int]] = None,
        daily_quota: int = 0,
    ) -> TenantQuota:
        """Register a tenant with rate limit configuration."""
        try:
            t = TenantTierRL(tier)
        except ValueError:
            t = TenantTierRL.STANDARD

        limits = custom_limits or dict(DEFAULT_LIMITS.get(t.value, DEFAULT_LIMITS["STANDARD"]))

        daily_quotas = {"FREE": 1000, "STANDARD": 10000, "PREMIUM": 100000, "ENTERPRISE": 1000000}
        if not daily_quota:
            daily_quota = daily_quotas.get(t.value, 10000)

        quota = TenantQuota(
            tenant_id=tenant_id,
            tier=t,
            limits=limits,
            daily_quota=daily_quota,
            quota_reset_at=(datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        )
        self._quotas[tenant_id] = quota

        # Create token buckets per endpoint group
        for group_name, rpm in limits.items():
            key = f"{tenant_id}:{group_name}"
            self._buckets[key] = TokenBucket(
                tenant_id=tenant_id,
                endpoint_group=group_name,
                max_tokens=rpm,
                current_tokens=float(rpm),
                refill_rate=rpm / 60.0,
                burst_allowance=max(1, rpm // 10),
            )

        logger.info("Registered tenant %s with tier %s", tenant_id, t.value)
        return quota

    def check_rate_limit(self, tenant_id: str, endpoint_group: str = "PAYMENTS") -> RateLimitCheck:
        """Check if a request is allowed under rate limits."""
        quota = self._quotas.get(tenant_id)
        if not quota:
            # Auto-register with FREE tier
            quota = self.register_tenant(tenant_id, "FREE")

        # Check daily quota
        if quota.daily_used >= quota.daily_quota:
            check = RateLimitCheck(
                tenant_id=tenant_id,
                endpoint_group=endpoint_group,
                action=ThrottleAction.QUOTA_EXCEEDED,
                tokens_remaining=0,
                limit=quota.daily_quota,
                reset_at=quota.quota_reset_at,
            )
            quota.throttled_requests += 1
            self._checks.append(check)
            return check

        key = f"{tenant_id}:{endpoint_group}"
        bucket = self._buckets.get(key)
        if not bucket:
            # Create default bucket
            rpm = quota.limits.get(endpoint_group, 60)
            bucket = TokenBucket(
                tenant_id=tenant_id,
                endpoint_group=endpoint_group,
                max_tokens=rpm,
                current_tokens=float(rpm),
                refill_rate=rpm / 60.0,
                burst_allowance=max(1, rpm // 10),
            )
            self._buckets[key] = bucket

        action = bucket.consume()
        quota.total_requests += 1
        quota.daily_used += 1

        if action == ThrottleAction.THROTTLED:
            quota.throttled_requests += 1
        elif action == ThrottleAction.BURST_ALLOWED:
            quota.burst_requests += 1

        check = RateLimitCheck(
            tenant_id=tenant_id,
            endpoint_group=endpoint_group,
            action=action,
            tokens_remaining=bucket.current_tokens,
            limit=bucket.max_tokens,
            reset_at=(datetime.now(timezone.utc) + timedelta(seconds=60)).isoformat(),
        )
        self._checks.append(check)
        return check

    def get_tenant_quota(self, tenant_id: str) -> Optional[TenantQuota]:
        return self._quotas.get(tenant_id)

    def list_tenants(self) -> List[TenantQuota]:
        return list(self._quotas.values())

    def get_bucket(self, tenant_id: str, endpoint_group: str) -> Optional[TokenBucket]:
        return self._buckets.get(f"{tenant_id}:{endpoint_group}")

    def reset_daily_quotas(self) -> int:
        """Reset daily usage for all tenants."""
        count = 0
        for quota in self._quotas.values():
            quota.daily_used = 0
            quota.quota_reset_at = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
            count += 1
        return count

    def get_dashboard(self) -> Dict[str, Any]:
        all_quotas = list(self._quotas.values())
        return {
            "total_tenants": len(all_quotas),
            "total_requests": sum(q.total_requests for q in all_quotas),
            "total_throttled": sum(q.throttled_requests for q in all_quotas),
            "total_burst": sum(q.burst_requests for q in all_quotas),
            "tiers": {
                tier.value: sum(1 for q in all_quotas if q.tier == tier)
                for tier in TenantTierRL
            },
            "buckets_active": len(self._buckets),
            "recent_checks": len(self._checks),
            "initialized_at": self._initialized_at,
        }
