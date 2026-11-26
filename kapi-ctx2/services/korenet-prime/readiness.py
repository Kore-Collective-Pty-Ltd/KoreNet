"""Production readiness checks, separate from process liveness."""

import os
import threading
import time
from datetime import datetime, timezone
from typing import Callable, Dict, Optional

import db

_recovery_lock = threading.Lock()
_last_recovery_attempt = float("-inf")


def _recovery_interval() -> float:
    try:
        return max(
            0.0, float(os.getenv("KORENET_PRIME_SQL_RECOVERY_INTERVAL_SECONDS", "5"))
        )
    except ValueError:
        return 5.0


def recover_required_sql(memory, registry) -> None:
    """Bounded, synchronized retry of required SQL backends after a startup outage."""
    global _last_recovery_attempt
    pending = [
        component
        for component, durable in (
            (
                memory,
                all(memory.backends().get(s) == "SqlBackend" for s in ("agent", "org")),
            ),
            (registry, registry.backend() == "SqlServerBackend"),
        )
        if not durable and callable(getattr(component, "restore_required_sql", None))
    ]
    if not pending or not _recovery_lock.acquire(blocking=False):
        return
    try:
        now = time.monotonic()
        if now - _last_recovery_attempt < _recovery_interval():
            return
        _last_recovery_attempt = now
        for component in pending:
            try:
                component.restore_required_sql()
            except Exception:
                # restore_required_sql reports its own redacted failure events.
                continue
    finally:
        _recovery_lock.release()


def check_dependencies(
    memory,
    registry,
    trust_ephemeral: bool,
    publisher,
    cid: str,
    on_durable_registry: Optional[Callable[[str], None]] = None,
) -> Dict[str, bool]:
    recover_required_sql(memory, registry)
    if on_durable_registry is not None and registry.backend() == "SqlServerBackend":
        on_durable_registry(cid)
    backends = memory.backends()
    checks = {
        "durableMemory": all(
            backends.get(scope) == "SqlBackend" for scope in ("agent", "org")
        ),
        "durableRegistry": registry.backend() == "SqlServerBackend",
        "trust": not trust_ephemeral,
        "database": False,
        "audit": False,
    }

    def failure(component: str, error: Exception) -> None:
        publisher.emit(
            "korenet_prime.readiness.dependency_failed",
            cid,
            {
                "component": component,
                "reasonType": type(error).__name__,
                "topic": "korenet-infrastructure-errors",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
            },
            "HIGH",
            causation_id=cid,
        )

    if checks["durableMemory"] and checks["durableRegistry"]:
        try:
            checks["database"] = db.readiness()
        except Exception as error:
            failure("database", error)
    if all(value for name, value in checks.items() if name != "audit"):
        try:
            checks["audit"] = publisher.servicebus_ready(cid)
        except Exception as error:
            failure("audit", error)
    return checks
