# -*- coding: utf-8 -*-
"""Pre-flight checks before emergency payroll sovereign orchestration."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Dict, List, Tuple

from korenet_infrastructure.sovereign.bank_channel_ack import (
    is_api_transport_failure,
    is_valid_ack_reference,
)


def resolve_api_base(env: Dict[str, str]) -> str:
    return (
        env.get("KORENET_API_BASE")
        or env.get("KORENET_API_URL")
        or "https://api.korenet.cloud"
    ).rstrip("/")


def probe_api_health(api_base: str, env: Dict[str, str], timeout: int = 45) -> Tuple[bool, str]:
    """GET health on KoreNet API; returns (ok, detail)."""
    token = (env.get("SENTINEL_BEARER") or env.get("PnrEmergencyPayroll:ApiBearer") or "").strip()
    paths = ("/api/v1/health", "/health", "/api/health")
    last_detail = "no health endpoint responded"
    for path in paths:
        url = f"{api_base}{path}"
        req = urllib.request.Request(url, method="GET")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if 200 <= resp.status < 300:
                    return True, f"{path} HTTP {resp.status}"
                last_detail = f"{path} HTTP {resp.status}"
        except urllib.error.HTTPError as exc:
            if exc.code == 401:
                last_detail = f"{path} HTTP 401 - set SENTINEL_BEARER for production API"
            else:
                last_detail = f"{path} HTTP {exc.code}: {exc.reason}"
        except Exception as exc:
            last_detail = f"{path}: {exc}"
            if is_api_transport_failure(str(exc)):
                return False, last_detail
    return False, last_detail


def run_emergency_payroll_preflight(
    env: Dict[str, str],
    *,
    readiness_only: bool = False,
    require_corridor_ack: bool = True,
    probe_health: bool = True,
) -> Tuple[bool, List[str]]:
    """
    Validate operator environment before a long payroll run.

    Returns (ok, errors). errors are human-readable strings for stderr.
    """
    errors: List[str] = []
    api_base = resolve_api_base(env)
    dry = env.get("PAYROLL_DRY_RUN", "").lower() in ("1", "true", "yes")
    token = (env.get("SENTINEL_BEARER") or env.get("PnrEmergencyPayroll:ApiBearer") or "").strip()

    if not readiness_only and not dry:
        if require_corridor_ack:
            ack = (env.get("PAYROLL_CORRIDOR_BANK_ACK") or "").strip()
            if not ack:
                errors.append(
                    "PAYROLL_CORRIDOR_BANK_ACK is required before dispatch "
                    "(corridor bank channel ACK / MT199 pre-advice). "
                    "Example: set PAYROLL_CORRIDOR_BANK_ACK=MT199-ACK-<bank-ref> "
                    "and PAYROLL_CORRIDOR_BANK_ACK_BY=<operator>"
                )
            elif not is_valid_ack_reference(ack):
                errors.append(
                    f"PAYROLL_CORRIDOR_BANK_ACK is not a valid bank ACK reference: {ack!r} "
                    "(synthetic ACK-AUTO / ACK-DRY are rejected for production)"
                )

        if not token:
            errors.append(
                "SENTINEL_BEARER is required for rails dispatch. "
                f"Set from Key Vault / korenet-secrets (API base: {api_base}). "
                "Without it, RTGS/SWIFT/IBAN calls fail auth."
            )

    if probe_health and not dry and not readiness_only:
        ok, detail = probe_api_health(api_base, env)
        if not ok:
            errors.append(f"API health probe failed ({api_base}): {detail}")

    return len(errors) == 0, errors


def preflight_errors_json(errors: List[str]) -> str:
    return json.dumps({"preflight": "failed", "errors": errors}, indent=2)
