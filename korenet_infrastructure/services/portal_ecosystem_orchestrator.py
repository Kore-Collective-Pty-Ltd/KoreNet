"""Portal ecosystem orchestrator - FastAPI layer with Omega777 envelope."""

from __future__ import annotations

import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

_SHARED = Path(__file__).resolve().parents[2] / "services" / "shared"
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))

from portal_ecosystem_orchestrator import (  # noqa: E402
    cross_integrate as _cross_integrate,
    deploy as _deploy,
    enhance as _enhance,
    monitor as _monitor,
    orchestrate_cycle,
    orchestrate_triple_validate_monitor_deploy,
    validate as _validate,
)
from portal_sovereign_profile import CANONICAL_PASSPORT_TIER  # noqa: E402

from korenet_infrastructure.services.omega777_sovereign_seal import (
    GFO_CODE,
    OMEGA_VERSION,
    SOVEREIGN_MODE,
    triple_omega_seal,
)


def apply_portal_omega_envelope(
    payload: Dict[str, Any], *, operation: str = "PORTAL_ECOSYSTEM"
) -> Dict[str, Any]:
    cid = str(payload.get("correlationId") or uuid.uuid4())
    oid = str(payload.get("operation") or operation)
    uetr = str(uuid.uuid4())
    seals = triple_omega_seal(oid, uetr, operation)
    payload.setdefault("correlationId", cid)
    payload["omega777"] = {
        "version": OMEGA_VERSION,
        "gfoCode": GFO_CODE,
        "sovereignMode": SOVEREIGN_MODE,
        "seals": seals,
    }
    payload["passportTier"] = CANONICAL_PASSPORT_TIER
    payload["dataPolicy"] = "LIVE_SOURCES_ONLY_NO_MOCKS"
    return payload


def enhance(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    return apply_portal_omega_envelope(_enhance(correlation_id=correlation_id), operation="ENHANCE")


def validate(
    *, correlation_id: Optional[str] = None, fail_closed: bool = True
) -> Dict[str, Any]:
    return apply_portal_omega_envelope(
        _validate(correlation_id=correlation_id, fail_closed=fail_closed),
        operation="VALIDATE",
    )


def cross_integrate(
    *,
    correlation_id: Optional[str] = None,
    targets: Optional[List[str]] = None,
) -> Dict[str, Any]:
    return apply_portal_omega_envelope(
        _cross_integrate(correlation_id=correlation_id, targets=targets),
        operation="CROSS_INTEGRATE",
    )


def monitor(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    return apply_portal_omega_envelope(_monitor(correlation_id=correlation_id), operation="MONITOR")


def deploy(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    return apply_portal_omega_envelope(_deploy(correlation_id=correlation_id), operation="DEPLOY")


def orchestrate(
    *,
    correlation_id: Optional[str] = None,
    phases: Optional[List[str]] = None,
) -> Dict[str, Any]:
    return apply_portal_omega_envelope(
        orchestrate_cycle(correlation_id=correlation_id, phases=phases),
        operation="ORCHESTRATE",
    )


def triple_cycle(
    *,
    correlation_id: Optional[str] = None,
    repeat: int = 3,
) -> Dict[str, Any]:
    return apply_portal_omega_envelope(
        orchestrate_triple_validate_monitor_deploy(correlation_id=correlation_id, repeat=repeat),
        operation="TRIPLE_VALIDATE_MONITOR_DEPLOY",
    )


def ecosystem_health(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    mon = _monitor(correlation_id=correlation_id)
    return apply_portal_omega_envelope(
        {
            "status": mon.get("status", "UNKNOWN"),
            "portalsLive": mon.get("portalsLive"),
            "portalsTotal": mon.get("portalsTotal"),
            "degradedPortals": mon.get("degradedPortals"),
            "correlationId": correlation_id or mon.get("correlationId"),
        },
        operation="HEALTH",
    )
