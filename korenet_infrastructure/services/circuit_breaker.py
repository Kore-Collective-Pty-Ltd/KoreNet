"""
KoreNet Circuit Breaker Pattern

Resilience pattern for external service calls (bank APIs, SWIFT, HSM, etc.).

Features:
- Three states: CLOSED (normal), OPEN (failing), HALF_OPEN (testing recovery)
- Configurable failure thresholds and recovery timeouts
- Per-service circuit breakers
- Automatic state transitions based on failure rates
- Fallback handlers for graceful degradation
- Metrics tracking (success rate, latency, error rate)
- Manual circuit control (force open/close)
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.CircuitBreaker")


class CircuitState(Enum):
    """State of a circuit breaker."""
    CLOSED = "CLOSED"        # Normal operation — requests pass through
    OPEN = "OPEN"            # Failing — requests are rejected immediately
    HALF_OPEN = "HALF_OPEN"  # Testing recovery — limited requests pass through


class ServiceCategory(Enum):
    """Category of external service."""
    BANKING_API = "BANKING_API"
    SWIFT_GATEWAY = "SWIFT_GATEWAY"
    HSM = "HSM"
    DATABASE = "DATABASE"
    REDIS = "REDIS"
    EVENT_HUB = "EVENT_HUB"
    KEY_VAULT = "KEY_VAULT"
    COMPLIANCE_API = "COMPLIANCE_API"
    NOTIFICATION = "NOTIFICATION"


@dataclass
class CircuitMetrics:
    """Metrics for a circuit breaker."""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    rejected_requests: int = 0
    timeout_requests: int = 0
    avg_latency_ms: float = 0.0
    max_latency_ms: float = 0.0
    last_failure_time: str = ""
    last_success_time: str = ""
    consecutive_failures: int = 0
    consecutive_successes: int = 0

    def to_dict(self) -> Dict[str, Any]:
        success_rate = (
            round(self.successful_requests / self.total_requests * 100, 1)
            if self.total_requests > 0 else 0.0
        )
        return {
            "total_requests": self.total_requests,
            "successful": self.successful_requests,
            "failed": self.failed_requests,
            "rejected": self.rejected_requests,
            "timeouts": self.timeout_requests,
            "success_rate_pct": success_rate,
            "avg_latency_ms": round(self.avg_latency_ms, 2),
            "max_latency_ms": round(self.max_latency_ms, 2),
            "consecutive_failures": self.consecutive_failures,
            "consecutive_successes": self.consecutive_successes,
        }


@dataclass
class CircuitBreaker:
    """A circuit breaker for an external service."""
    breaker_id: str = field(default_factory=lambda: f"CB-{uuid.uuid4().hex[:8]}")
    service_name: str = ""
    category: ServiceCategory = ServiceCategory.BANKING_API
    state: CircuitState = CircuitState.CLOSED
    failure_threshold: int = 5       # Failures before opening
    recovery_timeout_sec: int = 30   # Seconds before trying half-open
    half_open_max_calls: int = 3     # Max calls in half-open state
    half_open_calls: int = 0
    metrics: CircuitMetrics = field(default_factory=CircuitMetrics)
    state_changed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    state_history: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "breaker_id": self.breaker_id,
            "service_name": self.service_name,
            "category": self.category.value,
            "state": self.state.value,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout_sec": self.recovery_timeout_sec,
            "metrics": self.metrics.to_dict(),
            "state_changed_at": self.state_changed_at,
            "created_at": self.created_at,
            "state_history_count": len(self.state_history),
        }


class CircuitBreakerManager:
    """Manages circuit breakers for all external services."""

    def __init__(self) -> None:
        self._breakers: Dict[str, CircuitBreaker] = {}
        self._fallbacks: Dict[str, Callable] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        self._setup_default_breakers()
        logger.info("CircuitBreakerManager initialized")

    def _setup_default_breakers(self) -> None:
        """Set up circuit breakers for known external services."""
        defaults = [
            ("standard_bank_api", ServiceCategory.BANKING_API, 5, 60),
            ("fnb_api", ServiceCategory.BANKING_API, 5, 60),
            ("absa_api", ServiceCategory.BANKING_API, 5, 60),
            ("nedbank_api", ServiceCategory.BANKING_API, 5, 60),
            ("capitec_api", ServiceCategory.BANKING_API, 5, 60),
            ("investec_api", ServiceCategory.BANKING_API, 5, 60),
            ("swift_gateway", ServiceCategory.SWIFT_GATEWAY, 3, 120),
            ("azure_hsm", ServiceCategory.HSM, 3, 30),
            ("postgresql", ServiceCategory.DATABASE, 10, 15),
            ("redis_cache", ServiceCategory.REDIS, 10, 10),
            ("azure_event_hub", ServiceCategory.EVENT_HUB, 5, 30),
            ("azure_key_vault", ServiceCategory.KEY_VAULT, 3, 30),
            ("sarb_compliance", ServiceCategory.COMPLIANCE_API, 3, 120),
            ("pasa_api", ServiceCategory.COMPLIANCE_API, 3, 120),
        ]
        for name, category, threshold, timeout in defaults:
            cb = CircuitBreaker(
                service_name=name,
                category=category,
                failure_threshold=threshold,
                recovery_timeout_sec=timeout,
            )
            self._breakers[name] = cb

    def register_breaker(
        self,
        service_name: str,
        category: str = "BANKING_API",
        failure_threshold: int = 5,
        recovery_timeout_sec: int = 30,
    ) -> CircuitBreaker:
        """Register a new circuit breaker for a service."""
        try:
            cat = ServiceCategory(category)
        except ValueError:
            cat = ServiceCategory.BANKING_API

        cb = CircuitBreaker(
            service_name=service_name,
            category=cat,
            failure_threshold=failure_threshold,
            recovery_timeout_sec=recovery_timeout_sec,
        )
        self._breakers[service_name] = cb
        logger.info("Registered circuit breaker for %s (%s)", service_name, cat.value)
        return cb

    def can_execute(self, service_name: str) -> bool:
        """Check if a request can be executed (circuit is not open)."""
        cb = self._breakers.get(service_name)
        if not cb:
            return True  # No breaker = allow

        if cb.state == CircuitState.CLOSED:
            return True

        if cb.state == CircuitState.OPEN:
            # Check if recovery timeout has elapsed
            try:
                changed = datetime.fromisoformat(cb.state_changed_at)
                elapsed = (datetime.now(timezone.utc) - changed).total_seconds()
                if elapsed >= cb.recovery_timeout_sec:
                    self._transition_state(cb, CircuitState.HALF_OPEN)
                    return True
            except (ValueError, TypeError):
                pass
            cb.metrics.rejected_requests += 1
            return False

        if cb.state == CircuitState.HALF_OPEN:
            if cb.half_open_calls < cb.half_open_max_calls:
                return True
            cb.metrics.rejected_requests += 1
            return False

        return True

    def record_success(self, service_name: str, latency_ms: float = 0.0) -> CircuitBreaker:
        """Record a successful call to a service."""
        cb = self._breakers.get(service_name)
        if not cb:
            raise ValueError(f"No circuit breaker for {service_name}")

        now = datetime.now(timezone.utc)
        cb.metrics.total_requests += 1
        cb.metrics.successful_requests += 1
        cb.metrics.consecutive_successes += 1
        cb.metrics.consecutive_failures = 0
        cb.metrics.last_success_time = now.isoformat()

        # Update latency
        if latency_ms > 0:
            total = cb.metrics.avg_latency_ms * (cb.metrics.total_requests - 1) + latency_ms
            cb.metrics.avg_latency_ms = total / cb.metrics.total_requests
            cb.metrics.max_latency_ms = max(cb.metrics.max_latency_ms, latency_ms)

        if cb.state == CircuitState.HALF_OPEN:
            cb.half_open_calls += 1
            if cb.half_open_calls >= cb.half_open_max_calls:
                self._transition_state(cb, CircuitState.CLOSED)

        return cb

    def record_failure(self, service_name: str, error: str = "", is_timeout: bool = False) -> CircuitBreaker:
        """Record a failed call to a service."""
        cb = self._breakers.get(service_name)
        if not cb:
            raise ValueError(f"No circuit breaker for {service_name}")

        now = datetime.now(timezone.utc)
        cb.metrics.total_requests += 1
        cb.metrics.failed_requests += 1
        cb.metrics.consecutive_failures += 1
        cb.metrics.consecutive_successes = 0
        cb.metrics.last_failure_time = now.isoformat()

        if is_timeout:
            cb.metrics.timeout_requests += 1

        # Check if we should open the circuit
        if cb.state == CircuitState.CLOSED:
            if cb.metrics.consecutive_failures >= cb.failure_threshold:
                self._transition_state(cb, CircuitState.OPEN)

        elif cb.state == CircuitState.HALF_OPEN:
            # Any failure in half-open → back to open
            self._transition_state(cb, CircuitState.OPEN)

        return cb

    def force_open(self, service_name: str) -> CircuitBreaker:
        """Manually force a circuit breaker open."""
        cb = self._breakers.get(service_name)
        if not cb:
            raise ValueError(f"No circuit breaker for {service_name}")
        self._transition_state(cb, CircuitState.OPEN)
        return cb

    def force_close(self, service_name: str) -> CircuitBreaker:
        """Manually force a circuit breaker closed."""
        cb = self._breakers.get(service_name)
        if not cb:
            raise ValueError(f"No circuit breaker for {service_name}")
        self._transition_state(cb, CircuitState.CLOSED)
        cb.metrics.consecutive_failures = 0
        return cb

    def _transition_state(self, cb: CircuitBreaker, new_state: CircuitState) -> None:
        """Transition a circuit breaker to a new state."""
        old_state = cb.state
        cb.state = new_state
        cb.state_changed_at = datetime.now(timezone.utc).isoformat()

        if new_state == CircuitState.HALF_OPEN:
            cb.half_open_calls = 0

        cb.state_history.append({
            "from": old_state.value,
            "to": new_state.value,
            "timestamp": cb.state_changed_at,
        })

        logger.info("Circuit breaker %s: %s → %s", cb.service_name, old_state.value, new_state.value)

    def get_breaker(self, service_name: str) -> Optional[CircuitBreaker]:
        """Get a circuit breaker by service name."""
        return self._breakers.get(service_name)

    def list_breakers(self, state: Optional[str] = None, category: Optional[str] = None) -> List[CircuitBreaker]:
        """List all circuit breakers with optional filters."""
        breakers = list(self._breakers.values())
        if state:
            try:
                s = CircuitState(state)
                breakers = [b for b in breakers if b.state == s]
            except ValueError:
                pass
        if category:
            try:
                c = ServiceCategory(category)
                breakers = [b for b in breakers if b.category == c]
            except ValueError:
                pass
        return breakers

    def get_dashboard(self) -> Dict[str, Any]:
        """Get circuit breaker dashboard data."""
        all_breakers = list(self._breakers.values())
        return {
            "total_breakers": len(all_breakers),
            "closed": sum(1 for b in all_breakers if b.state == CircuitState.CLOSED),
            "open": sum(1 for b in all_breakers if b.state == CircuitState.OPEN),
            "half_open": sum(1 for b in all_breakers if b.state == CircuitState.HALF_OPEN),
            "total_requests": sum(b.metrics.total_requests for b in all_breakers),
            "total_failures": sum(b.metrics.failed_requests for b in all_breakers),
            "total_rejections": sum(b.metrics.rejected_requests for b in all_breakers),
            "breakers_by_category": {
                cat.value: [
                    {"service": b.service_name, "state": b.state.value, "success_rate": b.metrics.to_dict()["success_rate_pct"]}
                    for b in all_breakers if b.category == cat
                ]
                for cat in ServiceCategory
                if any(b.category == cat for b in all_breakers)
            },
            "initialized_at": self._initialized_at,
        }
