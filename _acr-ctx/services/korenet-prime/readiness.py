"""Production readiness checks, separate from process liveness."""

from datetime import datetime, timezone
from typing import Dict

import db


def check_dependencies(
    memory, registry, trust_ephemeral: bool, publisher, cid: str
) -> Dict[str, bool]:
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
            checks["database"] = db.check_connection()
        except Exception as error:
            failure("database", error)
    if all(value for name, value in checks.items() if name != "audit"):
        try:
            checks["audit"] = publisher.check_servicebus(cid)
        except Exception as error:
            failure("audit", error)
    return checks
