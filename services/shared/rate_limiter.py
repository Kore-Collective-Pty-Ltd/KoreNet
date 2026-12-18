"""Rate limiting & backpressure for KoreNet (Genesis Block 07, E091).

Deterministic token-bucket rate limiting plus a bounded work queue for
backpressure. Both are fail-closed: over-limit requests are rejected (not
silently dropped or queued unboundedly), protecting value-moving services from
overload. Time is driven by an injectable clock so behaviour is fully
reproducible and offline-testable.

Pure standard library, exact ``Decimal`` token maths, deterministic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Callable, Dict, Mapping, Optional

try:
    import koreid  # noqa: F401  (kept for parity / future anchoring)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef] # noqa: F401

__all__ = [
    "RateLimitError",
    "TokenBucket",
    "RateLimiter",
    "BackpressureQueue",
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RateLimitError(Exception):
    """Raised when a request is rejected by a limiter/queue. Fail-closed."""


@dataclass
class TokenBucket:
    """A single token bucket. ``capacity`` tokens, refilled ``refill_per_sec``/s."""

    capacity: Decimal
    refill_per_sec: Decimal
    tokens: Decimal = field(default=Decimal(0))
    last_refill: Optional[datetime] = None

    def __post_init__(self) -> None:
        if self.capacity <= 0:
            raise RateLimitError("capacity must be positive")
        if self.refill_per_sec <= 0:
            raise RateLimitError("refill_per_sec must be positive")
        if self.tokens == 0:
            self.tokens = self.capacity  # start full

    def _refill(self, now: datetime) -> None:
        if self.last_refill is None:
            self.last_refill = now
            return
        elapsed = Decimal(str((now - self.last_refill).total_seconds()))
        if elapsed <= 0:
            return
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_per_sec)
        self.last_refill = now

    def try_consume(self, now: datetime, cost: Decimal = Decimal(1)) -> bool:
        if cost <= 0:
            raise RateLimitError("cost must be positive")
        self._refill(now)
        if self.tokens >= cost:
            self.tokens -= cost
            return True
        return False


class RateLimiter:
    """Per-key token-bucket rate limiter."""

    def __init__(
        self,
        capacity: Any,
        refill_per_sec: Any,
        *,
        clock: Optional[Callable[[], datetime]] = None,
    ) -> None:
        self._capacity = Decimal(str(capacity))
        self._refill = Decimal(str(refill_per_sec))
        if self._capacity <= 0 or self._refill <= 0:
            raise RateLimitError("capacity and refill_per_sec must be positive")
        self._clock = clock or _utcnow
        self._buckets: Dict[str, TokenBucket] = {}

    def _bucket(self, key: str) -> TokenBucket:
        if key not in self._buckets:
            self._buckets[key] = TokenBucket(
                capacity=self._capacity,
                refill_per_sec=self._refill,
                last_refill=self._clock().astimezone(timezone.utc),
            )
        return self._buckets[key]

    def allow(self, key: str, cost: Any = 1) -> bool:
        """Return True if the request for ``key`` is within budget (never raises)."""
        if not key:
            raise RateLimitError("key is required")
        now = self._clock().astimezone(timezone.utc)
        return self._bucket(key).try_consume(now, Decimal(str(cost)))

    def require(self, key: str, cost: Any = 1) -> None:
        """Fail-closed gate: raise if the request exceeds the rate budget."""
        if not self.allow(key, cost):
            raise RateLimitError(f"rate limit exceeded for {key!r}")

    def tokens_remaining(self, key: str) -> Decimal:
        now = self._clock().astimezone(timezone.utc)
        bucket = self._bucket(key)
        bucket._refill(now)
        return bucket.tokens


class BackpressureQueue:
    """A bounded FIFO work queue that rejects (fail-closed) when full."""

    def __init__(self, max_depth: int) -> None:
        if max_depth <= 0:
            raise RateLimitError("max_depth must be positive")
        self._max = max_depth
        self._items: list = []

    @property
    def depth(self) -> int:
        return len(self._items)

    @property
    def is_full(self) -> bool:
        return len(self._items) >= self._max

    def offer(self, item: Any) -> None:
        """Enqueue ``item``; raise if the queue is at capacity (backpressure)."""
        if self.is_full:
            raise RateLimitError(
                f"backpressure: queue full at depth {self.depth}/{self._max}"
            )
        self._items.append(item)

    def poll(self) -> Any:
        """Dequeue the oldest item; raise if empty."""
        if not self._items:
            raise RateLimitError("queue is empty")
        return self._items.pop(0)
