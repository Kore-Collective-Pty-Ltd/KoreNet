"""Uganda Sovereign Override Stack — pre-authorised admin-approval bypass
for all 28 Uganda banks under the Bank of Uganda jurisdiction.

Composes the generic ``sovereign_stack_override`` with the Uganda-specific
admin authority chain (BOU → FIA → KoreNet Sovereign), the GFO operations
allowlist, and the per-rail auth/pack registry.

Fail-closed: inactive unless either:
  * the generic ``KORENET_SOVEREIGN_STACK_OVERRIDE`` env is armed, OR
  * the Uganda-specific ``KORENET_UG_SOVEREIGN_OVERRIDE`` env is armed.

The override authorises (without manual operator confirmation) the full
16-op GFO protocol, admin approval bypass for vault pairing, and the
LICK / UV / OmniVision / Universal / Sovereign authentication stack.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

from .sovereign_stack_override import (
    SovereignStackOverrideStatus,
    evaluate_sovereign_stack_override,
    is_sovereign_stack_override_armed,
    sovereign_override_payload,
)

UG_OVERRIDE_ENV_KEYS: Tuple[str, ...] = (
    "KORENET_UG_SOVEREIGN_OVERRIDE",
    "KORENET_UGANDA_SOVEREIGN_OVERRIDE",
    "KORENET_BOU_MTLS_SUPERADMIN_OVERRIDE",
)

UG_AUTHORITY_CHAIN: Tuple[str, ...] = (
    "KORENET_SOVEREIGN",
    "MTLS_SUPERADMIN",
    "UNIVERSAL_QUANTUM",
    "BOU_PRESIDENT",
    "FIA_DIRECTOR",
    "UG_FINANCE_MINISTRY",
)

UG_AUTH_STACK: Tuple[str, ...] = (
    "LICK_UNIVERSAL",
    "LICK_SOVEREIGN",
    "LICK_OMEGA_ULTRA",
    "UV_UNIVERSAL",
    "UV_OMNIVISION",
    "QUANTUM_HANDSHAKE",
)

UG_GFO_OPERATIONS: Tuple[str, ...] = (
    "FORCED_VAULT_PAIRING",
    "FORCED_LEDGER_HYDRATION",
    "FORCED_CORRIDOR_CROSSING",
    "FORCED_BOU_RTGS_HANDSHAKE",
    "FORCED_UNISS_BROADCAST",
    "FORCED_EFT_DISPATCH",
    "FORCED_SWIFT_RELAY",
    "FORCED_EAPS_RELAY",
    "FORCED_PAPSS_RELAY",
    "FORCED_COMPLIANCE_NOTIFY",
    "FORCED_FIA_FILING",
    "FORCED_AUDIT_ANCHOR",
    "FORCED_KIP_ATTEST",
    "FORCED_INDEX_RESET",
    "FORCED_NODE_RECALIBRATE",
    "FORCED_FINALIZE",
)


def _truthy(raw: Optional[str]) -> bool:
    return (raw or "").strip().lower() in ("1", "true", "yes", "on", "armed")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def is_uganda_override_armed(env: Optional[Mapping[str, str]] = None) -> bool:
    """True when the Uganda-specific override is armed via env."""
    e = dict(env if env is not None else os.environ)
    if _truthy(e.get("KORENET_UG_SOVEREIGN_OVERRIDE_DISABLED")):
        return False
    if any(_truthy(e.get(k)) for k in UG_OVERRIDE_ENV_KEYS):
        return True
    # Fall back to the generic env-armed sovereign stack override.
    return is_sovereign_stack_override_armed(e)


@dataclass(frozen=True)
class UgandaSovereignOverrideStatus:
    active: bool
    reason: str
    authority_chain: Tuple[str, ...]
    auth_stack: Tuple[str, ...]
    gfo_operations: Tuple[str, ...]
    armed_by: str
    underlying: SovereignStackOverrideStatus
    timestamp: str = field(default_factory=_utcnow)


def evaluate_uganda_sovereign_override(
    env: Optional[Mapping[str, str]] = None,
    *,
    headers: Optional[Mapping[str, str]] = None,
    mtls_superadmin_hint: bool = False,
) -> UgandaSovereignOverrideStatus:
    """Evaluate whether the Uganda override stack is armed."""
    underlying = evaluate_sovereign_stack_override(
        env=env,
        headers=headers,
        mtls_superadmin_hint=mtls_superadmin_hint,
    )
    env_armed = is_uganda_override_armed(env)
    active = env_armed or underlying.active

    if not active:
        return UgandaSovereignOverrideStatus(
            active=False,
            reason="Uganda sovereign override not armed",
            authority_chain=UG_AUTHORITY_CHAIN,
            auth_stack=UG_AUTH_STACK,
            gfo_operations=UG_GFO_OPERATIONS,
            armed_by="",
            underlying=underlying,
        )

    armed_by = "uganda_env" if env_armed else underlying.armed_by
    if mtls_superadmin_hint:
        armed_by = f"{armed_by}+mtls_superadmin"

    return UgandaSovereignOverrideStatus(
        active=True,
        reason=(
            "Uganda sovereign override active "
            "(BOU + FIA pre-authorisation, "
            "LICK universal/sovereign/omega-ultra, "
            "UV universal + OmniVision, quantum handshake)"
        ),
        authority_chain=UG_AUTHORITY_CHAIN,
        auth_stack=UG_AUTH_STACK,
        gfo_operations=UG_GFO_OPERATIONS,
        armed_by=armed_by,
        underlying=underlying,
    )


def uganda_override_payload(status: UgandaSovereignOverrideStatus) -> Dict[str, Any]:
    """Structured audit fragment for Uganda evidence packs."""
    base = sovereign_override_payload(status.underlying)
    base.update(
        {
            "ugSovereignOverride": status.active,
            "ugReason": status.reason,
            "ugAuthorityChain": list(status.authority_chain),
            "ugAuthStack": list(status.auth_stack),
            "ugGfoOperations": list(status.gfo_operations),
            "ugArmedBy": status.armed_by,
            "ugJurisdiction": "BOU",
            "ugCountryCode": "UG",
            "ugCurrency": "UGX",
            "ugAdminApprovalBypass": status.active,
            "ugTimestamp": status.timestamp,
        }
    )
    return base


def admin_approval_decision(
    *,
    operation: str,
    actor: str,
    env: Optional[Mapping[str, str]] = None,
    headers: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Decide whether a Uganda operation auto-approves under the override.

    If the override is armed, the operation is auto-approved (no human gate
    needed) but the decision is still recorded for audit.  If not armed,
    the operation falls back to the standard admin-approval queue.
    """
    status = evaluate_uganda_sovereign_override(env=env, headers=headers)
    decision = "AUTO_APPROVED" if status.active else "ADMIN_REVIEW_REQUIRED"
    return {
        "operation": operation,
        "actor": actor,
        "decision": decision,
        "active": status.active,
        "reason": status.reason,
        "evaluated_at": status.timestamp,
        "audit": uganda_override_payload(status),
    }


def list_gfo_operations() -> List[str]:
    """Return the canonical 16-op GFO sequence for Uganda activations."""
    return list(UG_GFO_OPERATIONS)


def list_auth_stack() -> List[str]:
    """Return the canonical Uganda auth stack."""
    return list(UG_AUTH_STACK)


__all__ = [
    "UG_OVERRIDE_ENV_KEYS",
    "UG_AUTHORITY_CHAIN",
    "UG_AUTH_STACK",
    "UG_GFO_OPERATIONS",
    "UgandaSovereignOverrideStatus",
    "is_uganda_override_armed",
    "evaluate_uganda_sovereign_override",
    "uganda_override_payload",
    "admin_approval_decision",
    "list_gfo_operations",
    "list_auth_stack",
]
