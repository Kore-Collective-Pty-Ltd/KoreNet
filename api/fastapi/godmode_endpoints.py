# -*- coding: utf-8 -*-
"""GODMODE orchestrator health - live authority + LICK posture (no synthetic 200)."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(tags=["Godmode"])


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _env_present(key: str) -> bool:
    return bool(os.environ.get(key, "").strip())


def _godmode_health_payload() -> Dict[str, Any]:
    checks: Dict[str, str] = {
        "sovereignAuthority": (
            "ASSERTED" if _env_present("KORENET_SOVEREIGN_AUTHORITY") else "missing"
        ),
        "godmodeToggle": (
            "ON" if os.environ.get("KORENET_GODMODE_TOGGLE", "").upper() == "ON"
            else "off_or_missing"
        ),
        "lickHmacKey": (
            "configured" if _env_present("KORE_LICK_HMAC_KEY") or _env_present("LICK_HMAC_KEY")
            else "missing"
        ),
        "pnrPreflightUrl": (
            "configured" if _env_present("PNR_PREFLIGHT_URL") else "missing"
        ),
        "omega777": (
            "enabled" if _env_present("OMEGA777_ENABLED") else "disabled"
        ),
        "stackMode": os.environ.get("SOVEREIGN_STACK_MODE", "unset"),
    }

    lick_ok = False
    try:
        from korenet_infrastructure.godmode.godmode_supervisor import assert_sovereign_authority

        authority = assert_sovereign_authority(dict(os.environ))
        checks["authorityLegs"] = "verified"
        checks["jwtSuperadmin"] = (
            "configured" if authority.jwt_superadmin_subject else "missing"
        )
        lick_ok = True
    except Exception as exc:
        checks["authorityLegs"] = f"error:{exc}"

    required = ("sovereignAuthority", "godmodeToggle", "lickHmacKey")
    configured = all(
        checks.get(k) not in ("missing", "off_or_missing") for k in required
    )
    healthy = configured and (lick_ok or checks["lickHmacKey"] == "configured")

    return {
        "success": healthy,
        "healthy": healthy,
        "ready": healthy,
        "service": "GodmodeOrchestrator",
        "status": "healthy" if healthy else "degraded",
        "checks": checks,
        "timestamp": _utcnow(),
    }


@router.get("/api/v1/godmode/health")
async def godmode_health():
    payload = _godmode_health_payload()
    status = 200 if payload["healthy"] else 503
    return JSONResponse(status_code=status, content=payload)
