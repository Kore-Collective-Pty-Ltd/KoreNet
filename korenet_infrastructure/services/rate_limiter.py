"""
KoreNet Rate Limiter

Production-grade rate limiting for API endpoints.

Features:
- Token bucket algorithm
- Per-user and per-IP rate limiting
- Configurable limits per endpoint group
- Burst allowance
- Rate limit headers in responses
"""

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

logger = logging.getLogger("KoreNet.RateLimiter")


@dataclass
class RateLimitConfig:
    """Rate limit configuration for an endpoint group."""
    requests_per_minute: int = 60
    requests_per_hour: int = 1000
    burst_size: int = 10
    group_name: str = "default"


@dataclass
class RateLimitBucket:
    """Token bucket for rate limiting."""
    tokens: float = 60.0
    max_tokens: float = 60.0
    refill_rate: float = 1.0
    last_refill: float = field(default_factory=time.time)
    total_requests: int = 0
    total_rejected: int = 0

    def consume(self) -> bool:
        """Try to consume a token. Returns True if allowed."""
        now = time.time()
        elapsed = now - self.last_refill
        self.tokens = min(self.max_tokens, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now
        self.total_requests += 1

        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        self.total_rejected += 1
        return False

    def remaining(self) -> int:
        """Get remaining tokens."""
        now = time.time()
        elapsed = now - self.last_refill
        return int(min(self.max_tokens, self.tokens + elapsed * self.refill_rate))


DEFAULT_RATE_LIMITS: Dict[str, RateLimitConfig] = {
    "payments": RateLimitConfig(requests_per_minute=30, burst_size=5, group_name="payments"),
    "batch": RateLimitConfig(requests_per_minute=10, burst_size=2, group_name="batch"),
    "compliance": RateLimitConfig(requests_per_minute=20, burst_size=3, group_name="compliance"),
    "webhooks": RateLimitConfig(requests_per_minute=60, burst_size=10, group_name="webhooks"),
    "grpc": RateLimitConfig(requests_per_minute=120, burst_size=20, group_name="grpc"),
    "fx": RateLimitConfig(requests_per_minute=60, burst_size=10, group_name="fx"),
    "audit": RateLimitConfig(requests_per_minute=60, burst_size=10, group_name="audit"),
    "admin": RateLimitConfig(requests_per_minute=30, burst_size=5, group_name="admin"),
    "default": RateLimitConfig(requests_per_minute=60, burst_size=10, group_name="default"),
}


class RateLimiter:
    """
    Rate limiting service for KoreNet API.

    Uses token bucket algorithm with per-client tracking.
    """

    def __init__(self, configs: Optional[Dict[str, RateLimitConfig]] = None) -> None:
        self._configs = configs or DEFAULT_RATE_LIMITS
        self._buckets: Dict[str, RateLimitBucket] = {}
        self._enabled = True
        logger.info("RateLimiter initialized with %d endpoint groups", len(self._configs))

    def _get_bucket(self, client_id: str, group: str = "default") -> RateLimitBucket:
        """Get or create a rate limit bucket for a client+group."""
        key = f"{client_id}:{group}"
        if key not in self._buckets:
            config = self._configs.get(group, self._configs["default"])
            self._buckets[key] = RateLimitBucket(
                tokens=float(config.burst_size),
                max_tokens=float(config.requests_per_minute),
                refill_rate=config.requests_per_minute / 60.0,
            )
        return self._buckets[key]

    def check_rate_limit(self, client_id: str, group: str = "default") -> Dict[str, Any]:
        """Check if a request is within rate limits."""
        if not self._enabled:
            return {"allowed": True, "remaining": 999, "limit": 999}

        bucket = self._get_bucket(client_id, group)
        allowed = bucket.consume()
        config = self._configs.get(group, self._configs["default"])

        return {
            "allowed": allowed,
            "remaining": bucket.remaining(),
            "limit": config.requests_per_minute,
            "group": group,
            "reset_seconds": int(60 / max(config.requests_per_minute, 1)),
        }

    def get_status(self, client_id: str, group: str = "default") -> Dict[str, Any]:
        """Get rate limit status without consuming a token (read-only)."""
        if not self._enabled:
            return {"allowed": True, "remaining": 999, "limit": 999}

        bucket = self._get_bucket(client_id, group)
        config = self._configs.get(group, self._configs["default"])

        return {
            "remaining": bucket.remaining(),
            "limit": config.requests_per_minute,
            "group": group,
            "reset_seconds": int(60 / max(config.requests_per_minute, 1)),
            "total_requests": bucket.total_requests,
            "total_rejected": bucket.total_rejected,
        }

    def get_headers(self, client_id: str, group: str = "default") -> Dict[str, str]:
        """Get rate limit headers for HTTP response."""
        bucket = self._get_bucket(client_id, group)
        config = self._configs.get(group, self._configs["default"])
        return {
            "X-RateLimit-Limit": str(config.requests_per_minute),
            "X-RateLimit-Remaining": str(bucket.remaining()),
            "X-RateLimit-Reset": str(int(time.time()) + 60),
        }

    def set_enabled(self, enabled: bool) -> None:
        """Enable or disable rate limiting."""
        self._enabled = enabled

    def get_dashboard(self) -> Dict[str, Any]:
        """Get rate limiter dashboard data."""
        total_requests = sum(b.total_requests for b in self._buckets.values())
        total_rejected = sum(b.total_rejected for b in self._buckets.values())
        return {
            "enabled": self._enabled,
            "total_clients": len(self._buckets),
            "total_requests": total_requests,
            "total_rejected": total_rejected,
            "rejection_rate": (
                round(total_rejected / total_requests, 4)
                if total_requests > 0 else 0.0
            ),
            "groups": {
                group_name: {
                    "total_requests": sum(
                        b.total_requests for key, b in self._buckets.items()
                        if key.endswith(f":{group_name}")
                    ),
                    "total_rejected": sum(
                        b.total_rejected for key, b in self._buckets.items()
                        if key.endswith(f":{group_name}")
                    ),
                }
                for group_name in self._configs.keys()
            },
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
