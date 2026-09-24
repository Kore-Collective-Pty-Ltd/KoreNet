"""Shared production fail-gate helpers for unified-API sovereign routers.

Provides:
- PNR preflight gate (refuses state changes unless PNR is Armed + killSwitch clear)
- LICK signing headers (via the in-process LICKEngine)
- Structured error events routed to the correct Service Bus topic
- A fail-closed cluster-service proxy (no stubs, no fallback data)

Fail-gating contract:
- No simulated responses. If an upstream service is unreachable, callers
  receive HTTP 503 with a structured error — never mock data.
- PNR preflight is mandatory on all state-changing operations.
"""
from __future__ import annotations

import base64
import os
import subprocess
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import HTTPException, status

try:
    import httpx
except ImportError:  # pragma: no cover
    httpx = None

from korenet_infrastructure.engines.lick_engine import LICKEngine

# ---------------------------------------------------------------------------
# Error routing — mandatory per KoreNet doctrine §7
# ---------------------------------------------------------------------------
ERROR_TOPICS = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "infrastructure": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
}

PNR_PREFLIGHT_URL = os.getenv("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud").rstrip("/")

_lick_engine = LICKEngine()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def error_event(
    code: str,
    message: str,
    correlation_id: str,
    *,
    category: str = "infrastructure",
    severity: str = "HIGH",
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build a structured error event routed to the correct Service Bus topic."""
    topic = ERROR_TOPICS.get(category, ERROR_TOPICS["infrastructure"])
    return {
        "correlationId": correlation_id,
        "severity": severity,
        "topic": topic,
        "source": "unified-api/sovereign-gate",
        "timestamp": now_iso(),
        "error": {"code": code, "message": message, "category": category},
        "context": context or {},
    }


def lick_headers(payload: Dict[str, Any], *, variant: str = "any") -> Dict[str, str]:
    """Generate LICK HMAC headers for an outbound request payload.

    Returns an empty dict if the LICK key is not configured (fail-open on
    signing is never silent — callers log the absence).
    """
    try:
        return _lick_engine.generate_headers(payload, variant=variant)
    except ValueError:
        # Key not configured — surface as empty so callers can detect + log.
        return {}


def _sentinel_bearer() -> str:
    """Resolve the PNR/SENTINEL bearer token from env, then cluster secret."""
    for name in ("PNR_PREFLIGHT_TOKEN", "SENTINEL_BEARER"):
        val = os.environ.get(name, "").strip()
        if val:
            return val
    for namespace in ("korenet", "default"):
        try:
            proc = subprocess.run(
                [
                    "kubectl",
                    "get",
                    "secret",
                    "pnr-ops-auth",
                    "-n",
                    namespace,
                    "-o",
                    "jsonpath={.data.SENTINEL_BEARER}",
                ],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return base64.b64decode(proc.stdout.strip()).decode("utf-8")
        except Exception:
            continue
    return ""


async def pnr_preflight(correlation_id: str) -> Dict[str, Any]:
    """Verify PNR is Armed and killSwitch is clear before a state change.

    Raises HTTPException(409) if PNR is not Armed, killSwitch is armed, or the
    PNR endpoint is unreachable. Set PNR_PREFLIGHT_DISABLED=true to bypass
    (operator policy — logged by the caller).
    """
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip().lower() == "true":
        return {"state": "BYPASSED", "killSwitchArmed": False, "bypassed": True}

    if httpx is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=error_event(
                "PNR_PREFLIGHT_UNAVAILABLE",
                "httpx is required to perform PNR preflight",
                correlation_id,
            ),
        )

    url = f"{PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status"
    headers = {"Accept": "application/json"}
    bearer = _sentinel_bearer()
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(url, headers=headers)
    except Exception as exc:  # network error — fail closed
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_event(
                "PNR_PREFLIGHT_UNREACHABLE",
                f"PNR preflight endpoint unreachable: {exc}",
                correlation_id,
            ),
        ) from exc

    if resp.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_event(
                "PNR_PREFLIGHT_HTTP_ERROR",
                f"PNR preflight returned HTTP {resp.status_code}",
                correlation_id,
                context={"body": resp.text[:500]},
            ),
        )

    body = resp.json()
    state_raw = body.get("state", body.get("State", "UNKNOWN"))
    kill = body.get("killSwitchArmed", body.get("KillSwitchArmed", True))
    armed = state_raw == 1 or str(state_raw).lower() == "armed"

    if kill:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_event(
                "PNR_KILLSWITCH_ARMED",
                "PNR killSwitch is armed — execution refused",
                correlation_id,
                context={"pnr": body},
            ),
        )
    if not armed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_event(
                "PNR_NOT_ARMED",
                f"PNR state is '{state_raw}', expected Armed",
                correlation_id,
                context={"pnr": body},
            ),
        )

    return {"state": "Armed", "killSwitchArmed": False, "raw": body}


async def proxy_to_cluster_service(
    method: str,
    base_url: str,
    path: str,
    correlation_id: str,
    *,
    category: str,
    json_body: Optional[Dict[str, Any]] = None,
    incoming_headers: Optional[Dict[str, str]] = None,
    sign_lick: bool = False,
    query_params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Fail-closed proxy to an in-cluster service.

    Returns the upstream JSON body on success. Raises HTTPException with a
    structured error on any failure — never returns synthetic/mock data.
    """
    if httpx is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=error_event(
                "PROXY_UNAVAILABLE",
                "httpx is required to proxy to cluster services",
                correlation_id,
                category=category,
            ),
        )

    url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"
    headers: Dict[str, str] = {
        "Accept": "application/json",
        "x-correlation-id": correlation_id,
    }
    # Forward auth + inbound LICK headers from the caller.
    for key, value in (incoming_headers or {}).items():
        if key.lower() in {
            "authorization",
            "x-lick-sig",
            "x-lick-ts",
            "x-lick-variant",
            "x-lick-nonce",
            "x-lick-domain",
        }:
            headers[key] = value
    if json_body is not None:
        headers["Content-Type"] = "application/json"
    if sign_lick and json_body is not None:
        headers.update(lick_headers(json_body))

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.request(
                method,
                url,
                headers=headers,
                json=json_body,
                params=query_params,
            )
    except Exception as exc:  # upstream unreachable — fail closed, no mock
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=error_event(
                "UPSTREAM_UNREACHABLE",
                f"Upstream service unreachable: {exc}",
                correlation_id,
                category=category,
                context={"url": url},
            ),
        ) from exc

    if resp.status_code >= 400:
        try:
            detail = resp.json()
        except Exception:
            detail = {"message": resp.text[:1000]}
        raise HTTPException(status_code=resp.status_code, detail=detail)

    if not resp.content:
        return {}
    try:
        return resp.json()
    except Exception:
        return {"result": resp.text}
