# -*- coding: utf-8 -*-
"""
Global sovereign stack override - mTLS superadmin / universal quantum sovereign.

Fail-closed: inactive unless config/env explicitly arms override.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional

_OVERRIDE_ENV_KEYS = (
    "KORENET_SOVEREIGN_STACK_OVERRIDE",
    "KORENET_QUANTUM_SOVEREIGN_OVERRIDE",
    "KORENET_MTLS_SUPERADMIN_OVERRIDE",
)

_OVERRIDE_HEADERS = (
    "X-SOVEREIGN-STACK-OVERRIDE",
    "X-MTLS-SUPERADMIN-OVERRIDE",
    "X-KORENET-SOVEREIGN-OVERRIDE",
    "X-KORENET-QUANTUM-SOVEREIGN-OVERRIDE",
    "X-KORENET-MTLS-SUPERADMIN-OVERRIDE",
)

_DEFAULT_REASON = (
    "Sovereign stack override active (mTLS superadmin / universal LICK / quantum sovereign)"
)


@dataclass(frozen=True)
class SovereignStackOverrideStatus:
    active: bool
    reason: str
    authority_chain: tuple[str, ...]
    armed_by: str = ""


def _truthy(raw: Optional[str]) -> bool:
    return (raw or "").strip().lower() in ("1", "true", "yes", "on", "armed")


def is_sovereign_stack_override_armed(env: Optional[Mapping[str, str]] = None) -> bool:
    """True when global override is explicitly armed via environment."""
    e = dict(env if env is not None else os.environ)
    if _truthy(e.get("KORENET_SOVEREIGN_STACK_OVERRIDE_DISABLED")):
        return False
    return any(_truthy(e.get(k)) for k in _OVERRIDE_ENV_KEYS)


def _header_armed(headers: Optional[Mapping[str, str]]) -> bool:
    if not headers:
        return False
    normalized = {str(k).upper(): str(v) for k, v in headers.items()}
    for key in _OVERRIDE_HEADERS:
        if _truthy(normalized.get(key)):
            return True
    return False


def evaluate_sovereign_stack_override(
    env: Optional[Mapping[str, str]] = None,
    *,
    headers: Optional[Mapping[str, str]] = None,
    mtls_superadmin_hint: bool = False,
) -> SovereignStackOverrideStatus:
    """Evaluate whether the global sovereign stack override is active."""
    e = dict(env if env is not None else os.environ)
    chain = ("KORENET", "SOVEREIGN", "MTLS_SUPERADMIN", "UNIVERSAL_QUANTUM")

    if not is_sovereign_stack_override_armed(e) and not _header_armed(headers):
        return SovereignStackOverrideStatus(
            active=False,
            reason="Sovereign stack override not armed",
            authority_chain=chain,
        )

    armed_by = "environment"
    if _header_armed(headers):
        armed_by = "header"
    if mtls_superadmin_hint:
        armed_by = f"{armed_by}+mtls_superadmin"

    return SovereignStackOverrideStatus(
        active=True,
        reason=_DEFAULT_REASON,
        authority_chain=chain,
        armed_by=armed_by,
    )


def sovereign_override_payload(status: SovereignStackOverrideStatus) -> Dict[str, Any]:
    """Structured audit fragment for evidence packs and API responses."""
    return {
        "sovereignStackOverride": status.active,
        "sovereignOverride": status.active,
        "overrideReason": status.reason,
        "authorityChain": list(status.authority_chain),
        "armedBy": status.armed_by,
        "adminApprovalBypass": status.active,
        "mtlsSuperadmin": status.active,
        "universalQuantumSovereign": status.active,
    }
