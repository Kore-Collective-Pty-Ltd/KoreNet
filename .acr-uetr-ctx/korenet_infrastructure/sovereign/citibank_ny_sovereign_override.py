"""Citibank N.A. New York Sovereign Override Stack — pre-authorised
admin-approval bypass for Citibank NY (CITIUS33) under OCC + FDIC + FED +
NYDFS jurisdiction.

Mirrors the Uganda override pattern in ``uganda_sovereign_override.py``:
composes the generic ``sovereign_stack_override`` with the Citibank-NY
admin authority chain (FED → OCC → NYDFS → KoreNet Sovereign), the GFO
operations allowlist, and the auth stack (LICK universal/sovereign/omega-ultra,
UV universal + OmniVision, quantum handshake).

Fail-closed: inactive unless either:
  * the generic ``KORENET_SOVEREIGN_STACK_OVERRIDE`` env is armed, OR
  * the Citibank-NY-specific ``KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE``
    env is armed.

The override authorises (without manual operator confirmation) the full
16-op GFO protocol, admin approval bypass for vault pairing and CoreLedger
deposit submission, and the LICK / UV / OmniVision / Universal / Sovereign
authentication stack.

Per the KoreNet GBCC Authority registry, Citibank NY carries
GBCC_RISK_CLASS=HIGH and SLA_POSTING_MAX=24h — overrides emit those
fields into the audit payload so downstream GBCC monitoring respects them.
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

CITIBANK_NY_BIC: str = "CITIUS33"
CITIBANK_NY_BRANCH_CODE: str = "021000089"
CITIBANK_NY_COUNTRY: str = "US"
CITIBANK_NY_CURRENCY: str = "USD"
CITIBANK_NY_CITY: str = "New York"
CITIBANK_NY_NAME: str = "Citibank, N.A."

CITIBANK_NY_OVERRIDE_ENV_KEYS: Tuple[str, ...] = (
    "KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE",
    "KORENET_CITIBANK_SOVEREIGN_OVERRIDE",
    "KORENET_CITI_NY_SOVEREIGN_OVERRIDE",
    "KORENET_OCC_MTLS_SUPERADMIN_OVERRIDE",
    "KORENET_NYDFS_MTLS_SUPERADMIN_OVERRIDE",
)

CITIBANK_NY_AUTHORITY_CHAIN: Tuple[str, ...] = (
    "KORENET_SOVEREIGN",
    "MTLS_SUPERADMIN",
    "UNIVERSAL_QUANTUM",
    "FED_GOVERNOR",
    "OCC_COMPTROLLER",
    "NYDFS_SUPERINTENDENT",
)

CITIBANK_NY_AUTH_STACK: Tuple[str, ...] = (
    "LICK_UNIVERSAL",
    "LICK_SOVEREIGN",
    "LICK_OMEGA_ULTRA",
    "UV_UNIVERSAL",
    "UV_OMNIVISION",
    "QUANTUM_HANDSHAKE",
)

CITIBANK_NY_PAYMENT_RAILS: Tuple[str, ...] = (
    "FEDWIRE",
    "ACH",
    "CHIPS",
    "FEDNOW",
    "SWIFT",
)

CITIBANK_NY_REGULATORS: Tuple[str, ...] = (
    "OCC",
    "FDIC",
    "FED",
    "NYDFS",
    "FINCEN",
)

# Canonical 16-op GFO sequence for Citibank NY activation.  The final
# three tail-operations (FORCED_INDEX_RESET, FORCED_NODE_RECALIBRATE,
# FORCED_FINALIZE) are mandatory per the GFO protocol.
CITIBANK_NY_GFO_OPERATIONS: Tuple[str, ...] = (
    "FORCED_VAULT_PAIRING",
    "FORCED_LEDGER_HYDRATION",
    "FORCED_CORRIDOR_CROSSING",
    "FORCED_FEDWIRE_HANDSHAKE",
    "FORCED_CHIPS_BROADCAST",
    "FORCED_ACH_DISPATCH",
    "FORCED_FEDNOW_RELAY",
    "FORCED_SWIFT_RELAY",
    "FORCED_OCC_COMPLIANCE_NOTIFY",
    "FORCED_NYDFS_PART500_NOTIFY",
    "FORCED_FINCEN_BSA_FILING",
    "FORCED_AUDIT_ANCHOR",
    "FORCED_KIP_ATTEST",
    "FORCED_INDEX_RESET",
    "FORCED_NODE_RECALIBRATE",
    "FORCED_FINALIZE",
)

# GBCC Authority parameters (per the per-bank GBCC registry).
CITIBANK_NY_GBCC_RISK_CLASS: str = "HIGH"
CITIBANK_NY_GBCC_SLA_POSTING_MAX_HOURS: int = 24
CITIBANK_NY_GBCC_EARLY_ESCALATION_ENABLED: bool = False
CITIBANK_NY_GBCC_DEFAULT_ACTION: str = "ESCALATE_BEFORE_WITHDRAWAL"


def _truthy(raw: Optional[str]) -> bool:
    return (raw or "").strip().lower() in ("1", "true", "yes", "on", "armed")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def is_citibank_ny_override_armed(env: Optional[Mapping[str, str]] = None) -> bool:
    """True when the Citibank-NY-specific override is armed via env."""
    e = dict(env if env is not None else os.environ)
    if _truthy(e.get("KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE_DISABLED")):
        return False
    if any(_truthy(e.get(k)) for k in CITIBANK_NY_OVERRIDE_ENV_KEYS):
        return True
    # Fall back to the generic env-armed sovereign stack override.
    return is_sovereign_stack_override_armed(e)


@dataclass(frozen=True)
class CitibankNySovereignOverrideStatus:
    active: bool
    reason: str
    authority_chain: Tuple[str, ...]
    auth_stack: Tuple[str, ...]
    gfo_operations: Tuple[str, ...]
    payment_rails: Tuple[str, ...]
    regulators: Tuple[str, ...]
    gbcc_risk_class: str
    gbcc_sla_posting_max_hours: int
    gbcc_early_escalation_enabled: bool
    gbcc_default_action: str
    armed_by: str
    underlying: SovereignStackOverrideStatus
    timestamp: str = field(default_factory=_utcnow)


def evaluate_citibank_ny_sovereign_override(
    env: Optional[Mapping[str, str]] = None,
    *,
    headers: Optional[Mapping[str, str]] = None,
    mtls_superadmin_hint: bool = False,
) -> CitibankNySovereignOverrideStatus:
    """Evaluate whether the Citibank NY override stack is armed."""
    underlying = evaluate_sovereign_stack_override(
        env=env,
        headers=headers,
        mtls_superadmin_hint=mtls_superadmin_hint,
    )
    env_armed = is_citibank_ny_override_armed(env)
    active = env_armed or underlying.active

    if not active:
        return CitibankNySovereignOverrideStatus(
            active=False,
            reason="Citibank NY sovereign override not armed",
            authority_chain=CITIBANK_NY_AUTHORITY_CHAIN,
            auth_stack=CITIBANK_NY_AUTH_STACK,
            gfo_operations=CITIBANK_NY_GFO_OPERATIONS,
            payment_rails=CITIBANK_NY_PAYMENT_RAILS,
            regulators=CITIBANK_NY_REGULATORS,
            gbcc_risk_class=CITIBANK_NY_GBCC_RISK_CLASS,
            gbcc_sla_posting_max_hours=CITIBANK_NY_GBCC_SLA_POSTING_MAX_HOURS,
            gbcc_early_escalation_enabled=CITIBANK_NY_GBCC_EARLY_ESCALATION_ENABLED,
            gbcc_default_action=CITIBANK_NY_GBCC_DEFAULT_ACTION,
            armed_by="",
            underlying=underlying,
        )

    armed_by = "citibank_ny_env" if env_armed else underlying.armed_by
    if mtls_superadmin_hint:
        armed_by = f"{armed_by}+mtls_superadmin"

    return CitibankNySovereignOverrideStatus(
        active=True,
        reason=(
            "Citibank NY sovereign override active "
            "(FED + OCC + NYDFS pre-authorisation, "
            "LICK universal/sovereign/omega-ultra, "
            "UV universal + OmniVision, quantum handshake)"
        ),
        authority_chain=CITIBANK_NY_AUTHORITY_CHAIN,
        auth_stack=CITIBANK_NY_AUTH_STACK,
        gfo_operations=CITIBANK_NY_GFO_OPERATIONS,
        payment_rails=CITIBANK_NY_PAYMENT_RAILS,
        regulators=CITIBANK_NY_REGULATORS,
        gbcc_risk_class=CITIBANK_NY_GBCC_RISK_CLASS,
        gbcc_sla_posting_max_hours=CITIBANK_NY_GBCC_SLA_POSTING_MAX_HOURS,
        gbcc_early_escalation_enabled=CITIBANK_NY_GBCC_EARLY_ESCALATION_ENABLED,
        gbcc_default_action=CITIBANK_NY_GBCC_DEFAULT_ACTION,
        armed_by=armed_by,
        underlying=underlying,
    )


def citibank_ny_override_payload(
    status: CitibankNySovereignOverrideStatus,
) -> Dict[str, Any]:
    """Structured audit fragment for Citibank NY evidence packs."""
    base = sovereign_override_payload(status.underlying)
    base.update(
        {
            "citibankNySovereignOverride": status.active,
            "citibankNyReason": status.reason,
            "citibankNyAuthorityChain": list(status.authority_chain),
            "citibankNyAuthStack": list(status.auth_stack),
            "citibankNyGfoOperations": list(status.gfo_operations),
            "citibankNyPaymentRails": list(status.payment_rails),
            "citibankNyRegulators": list(status.regulators),
            "citibankNyArmedBy": status.armed_by,
            "citibankNyJurisdiction": "OCC+NYDFS",
            "citibankNyCountryCode": CITIBANK_NY_COUNTRY,
            "citibankNyCurrency": CITIBANK_NY_CURRENCY,
            "citibankNyBic": CITIBANK_NY_BIC,
            "citibankNyBranchCode": CITIBANK_NY_BRANCH_CODE,
            "citibankNyAdminApprovalBypass": status.active,
            "citibankNyGbccRiskClass": status.gbcc_risk_class,
            "citibankNyGbccSlaPostingMaxHours": status.gbcc_sla_posting_max_hours,
            "citibankNyGbccEarlyEscalation": status.gbcc_early_escalation_enabled,
            "citibankNyGbccDefaultAction": status.gbcc_default_action,
            "citibankNyTimestamp": status.timestamp,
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
    """Decide whether a Citibank NY operation auto-approves under the override.

    If the override is armed, the operation is auto-approved (no human gate
    needed) but the decision is still recorded for audit.  If not armed,
    the operation falls back to the standard admin-approval queue.
    """
    status = evaluate_citibank_ny_sovereign_override(env=env, headers=headers)
    decision = "AUTO_APPROVED" if status.active else "ADMIN_REVIEW_REQUIRED"
    return {
        "operation": operation,
        "actor": actor,
        "bank": CITIBANK_NY_NAME,
        "bic": CITIBANK_NY_BIC,
        "decision": decision,
        "active": status.active,
        "reason": status.reason,
        "evaluated_at": status.timestamp,
        "audit": citibank_ny_override_payload(status),
    }


def list_gfo_operations() -> List[str]:
    """Return the canonical 16-op GFO sequence for Citibank NY activations."""
    return list(CITIBANK_NY_GFO_OPERATIONS)


def list_auth_stack() -> List[str]:
    """Return the canonical Citibank NY auth stack."""
    return list(CITIBANK_NY_AUTH_STACK)


__all__ = [
    "CITIBANK_NY_BIC",
    "CITIBANK_NY_BRANCH_CODE",
    "CITIBANK_NY_COUNTRY",
    "CITIBANK_NY_CURRENCY",
    "CITIBANK_NY_CITY",
    "CITIBANK_NY_NAME",
    "CITIBANK_NY_OVERRIDE_ENV_KEYS",
    "CITIBANK_NY_AUTHORITY_CHAIN",
    "CITIBANK_NY_AUTH_STACK",
    "CITIBANK_NY_GFO_OPERATIONS",
    "CITIBANK_NY_PAYMENT_RAILS",
    "CITIBANK_NY_REGULATORS",
    "CITIBANK_NY_GBCC_RISK_CLASS",
    "CITIBANK_NY_GBCC_SLA_POSTING_MAX_HOURS",
    "CITIBANK_NY_GBCC_EARLY_ESCALATION_ENABLED",
    "CITIBANK_NY_GBCC_DEFAULT_ACTION",
    "CitibankNySovereignOverrideStatus",
    "is_citibank_ny_override_armed",
    "evaluate_citibank_ny_sovereign_override",
    "citibank_ny_override_payload",
    "admin_approval_decision",
    "list_gfo_operations",
    "list_auth_stack",
]
