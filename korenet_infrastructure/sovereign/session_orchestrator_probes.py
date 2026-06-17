"""Live HTTP probes for session orchestrators - no SIMULATED/DRY_RUN evidence in production."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger("KoreNet.SessionOrchestratorProbes")

SOVEREIGN_API = os.environ.get("SOVEREIGN_API_URL", "https://api.korenet.cloud").rstrip("/")


def _is_production() -> bool:
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def default_session_mode(requested: Optional[str] = None) -> str:
    if requested and requested.upper() not in ("", "RECONCILE", "SIMULATE", "DRY_RUN"):
        return requested.upper()
    return "LIVE" if _is_production() else "RECONCILE"


def _http_get(path: str, timeout: int = 12) -> Tuple[int, Dict[str, Any]]:
    try:
        import requests

        url = f"{SOVEREIGN_API}{path}"
        response = requests.get(url, timeout=timeout)
        body: Dict[str, Any] = {}
        try:
            parsed = response.json()
            if isinstance(parsed, dict):
                body = parsed
        except Exception:
            body = {"raw": response.text[:500]}
        return response.status_code, body
    except Exception as exc:
        logger.warning("Session probe failed for %s: %s", path, exc)
        return 0, {"error": str(exc)}


def probe_gbcc() -> Dict[str, Any]:
    code, body = _http_get("/api/v1/gbcc/health")
    return {
        "http_status": code,
        "reachable": code in (200, 401, 403),
        "gbcc_arming_complete": code == 200 and body.get("success", body.get("healthy", False)),
        "body": body,
    }


def probe_kors() -> Dict[str, Any]:
    code, body = _http_get("/api/v1/fleet/governance/health")
    armed = body.get("state") == "Armed" or body.get("armed") is True
    return {
        "http_status": code,
        "reachable": code in (200, 401, 403),
        "kors_state": "ARMED" if armed else body.get("state", "UNKNOWN"),
        "routing_tables_valid": code == 200,
        "body": body,
    }


def probe_sentinel() -> Dict[str, Any]:
    code, body = _http_get("/api/v1/fleet/agents/health")
    active = code == 200 and (
        body.get("healthy") is True or body.get("success") is True or body.get("agents")
    )
    return {
        "http_status": code,
        "reachable": code in (200, 401, 403),
        "sentinel_nodes_armed": active,
        "threat_detection": "ACTIVE" if active else "DEGRADED",
        "anomaly_detection": "ACTIVE" if active else "DEGRADED",
        "body": body,
    }


def probe_life_go_live() -> Dict[str, Any]:
    code, body = _http_get("/api/v1/sovereign/ecosystem/health")
    live = code == 200 and (body.get("success") is True or body.get("healthy") is True)
    return {
        "http_status": code,
        "reachable": code in (200, 401, 403),
        "go_live_state": "LIVE" if live else "NOT_READY",
        "body": body,
    }


def probe_license_registration() -> Dict[str, Any]:
    code, body = _http_get("/api/v1/compliance/health")
    registered = code == 200
    return {
        "http_status": code,
        "reachable": code in (200, 401, 403),
        "registration_state": "LIVE" if registered else "NOT_READY",
        "body": body,
    }


def probe_production_activation() -> Dict[str, Any]:
    code, body = _http_get("/health")
    active = code == 200
    return {
        "http_status": code,
        "reachable": code in (200, 401, 403),
        "production_flag": "ACTIVE" if active else "NOT_READY",
        "mesh_broadcast": "LIVE" if active else "PENDING",
        "body": body,
    }
