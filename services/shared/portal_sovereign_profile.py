"""
Unified Omega Ultra / Military / Enterprise / Grandmaster profile for KoreNet layer-3 portals.
Aligns CRM and NCD portals with fabric-data sovereign stack env (ORCHESTRATION_LEVEL, LICK variants).
"""

from __future__ import annotations

import os
from html import escape
from typing import Any

OMEGA777_FRAMEWORKS_BASE = [
    "OneKore Universal Sovereign Framework",
    "Omega777 Quantum Identity Protocol",
    "Omega Infinity Omniversal Ledger Standard",
    "Quantum Global Apex Settlement Certification",
    "Quantum Global Audit Certification Standard",
    "Universal Symbolic Instrument Registry",
    "Enterprise Passport Sovereign Authority",
    "Apex Sovereign Audit Trail System",
    "Primeval Sovereign Genesis Protocol",
]

OMEGA777_FRAMEWORKS_ULTRA = [
    "Omega Ultra Prime Infinity Military Command",
    "World Expert Omniversal Workload Orchestration",
    "Enterprise Grandmaster Sovereign Stack Integration",
    "Military-Grade LICK HMAC-SHA256 FIPS Posture",
    "CRM-NCD Dual-Portal Apex Federation",
    "Apex Sovereign Quantum Global Audit Framework",
    "Portal Ecosystem Omniversal Federation Mesh",
    "OneKore Universal Identity Handoff Protocol",
    "KoreHQ Executive SITREP Ingest Channel",
    "Infinite Prime Passport Symbolic Registry",
    "OmniVision Universal Command Center Integration",
    "KoreAcademy Sovereign Certification Bridge",
    "Business Suite Unified Module Orchestration",
]

PORTAL_VERSION_OMEGA = "77.7.62-ultra"
_TIER_SEP = " · "
CANONICAL_TIER_ID = "primeval-grandmaster-omega-ultra-apex-sovereign-quantum-global-audit"
CANONICAL_TIER_LABEL = (
    "World Expert · Enterprise · Military · Primeval Grandmaster Omega Ultra · "
    "Apex Sovereign · Quantum Global Audit"
)
CANONICAL_PASSPORT_TIER = (
    "PRIMEVAL_GRANDMASTER_OMEGA_ULTRA_APEX_SOVEREIGN_QUANTUM_GLOBAL_AUDIT"
)


def _truthy(raw: str | None) -> bool:
    if raw is None or not str(raw).strip():
        return False
    v = str(raw).strip().lower()
    return v in ("1", "true", "yes", "on", "enabled")


def _env_flag(*keys: str, default: bool = False) -> bool:
    for key in keys:
        value = os.environ.get(key)
        if value is not None and value.strip():
            return _truthy(value)
    return default


def sovereign_activation_flags() -> dict[str, bool]:
    return {
        "omega_ultra_prime_infinity": _env_flag(
            "OMEGA_ULTRA_PRIME_INFINITY_ENABLED",
            "LICK_VARIANT_OMEGA_ULTRA_PRIME_INFINITY_ENABLED",
            "OMEGA777_ENABLED",
            default=True,
        ),
        "military": _env_flag("MILITARY_MODE", "MILITARY_SOVEREIGN_MODE", default=True),
        "world_expert": _env_flag(
            "WORLD_MODE", "EXPERT_MODE", "OMNIVERSAL_WORKLOAD_EXPERT", default=True
        ),
        "enterprise": _env_flag("ENTERPRISE_MODE", "ENHANCED_INTEGRATION", default=True),
        "grandmaster": _env_flag("GRANDMASTER_MODE", "ORCHESTRATED_MODE", default=True),
        "primeval": _env_flag("PRIMEVAL_MODE", "PRIMEVAL_SOVEREIGN_MODE", default=True),
        "apex_sovereign": _env_flag(
            "APEX_SOVEREIGN_MODE", "SOVEREIGN_APEX_MODE", default=True
        ),
        "quantum": _env_flag("QUANTUM_MODE", "ALPHAOMEGA_ENABLED", default=True),
        "quantum_global_audit": _env_flag(
            "QUANTUM_GLOBAL_AUDIT", "QUANTUM_GLOBAL_AUDIT_ENABLED", default=True
        ),
        "orchestration_military": (
            os.environ.get("ORCHESTRATION_LEVEL", "Military").strip().lower()
            in ("military", "grandmaster", "apex", "sovereign")
        ),
    }


def get_omega777_frameworks() -> list[str]:
    flags = sovereign_activation_flags()
    frameworks = list(OMEGA777_FRAMEWORKS_BASE)
    if flags["omega_ultra_prime_infinity"] or flags["grandmaster"]:
        frameworks.extend(OMEGA777_FRAMEWORKS_ULTRA)
    return frameworks


def sovereign_tier_label(flags: dict[str, bool] | None = None) -> str:
    f = flags or sovereign_activation_flags()
    if all(
        f.get(k, True)
        for k in (
            "world_expert",
            "enterprise",
            "military",
            "primeval",
            "grandmaster",
            "omega_ultra_prime_infinity",
            "apex_sovereign",
            "quantum_global_audit",
        )
    ):
        return CANONICAL_TIER_LABEL
    parts: list[str] = []
    if f.get("world_expert"):
        parts.append("World Expert")
    if f.get("enterprise"):
        parts.append("Enterprise")
    if f.get("military"):
        parts.append("Military")
    if f.get("primeval"):
        parts.append("Primeval")
    if f.get("grandmaster"):
        parts.append("Grandmaster")
    if f.get("omega_ultra_prime_infinity"):
        parts.append("Omega Ultra")
    if f.get("apex_sovereign"):
        parts.append("Apex Sovereign")
    if f.get("quantum_global_audit"):
        parts.append("Quantum Global Audit")
    return _TIER_SEP.join(parts) if parts else CANONICAL_TIER_LABEL


def sovereign_apex_grade(flags: dict[str, bool] | None = None) -> str:
    f = flags or sovereign_activation_flags()
    if (
        f.get("grandmaster")
        and f.get("omega_ultra_prime_infinity")
        and f.get("apex_sovereign")
        and f.get("quantum_global_audit")
    ):
        return CANONICAL_PASSPORT_TIER
    if f.get("grandmaster") and f.get("omega_ultra_prime_infinity"):
        return "GRANDMASTER_OMEGA_ULTRA"
    if f.get("omega_ultra_prime_infinity"):
        return "SOVEREIGN_OMEGA_ULTRA"
    return "SOVEREIGN_APEX"


def build_sovereign_ui_config(
    portal: str,
    *,
    public_url: str = "",
    peer_portal_url: str = "",
    korenet_api_url: str = "",
    application_version: str | None = None,
) -> dict[str, Any]:
    flags = sovereign_activation_flags()
    frameworks = get_omega777_frameworks()
    return {
        "portal": portal.strip().lower().replace(" ", "-"),
        "version": (
            application_version if application_version is not None else PORTAL_VERSION_OMEGA
        ),
        "application_version": application_version,
        "profile_version": PORTAL_VERSION_OMEGA,
        "public_url": public_url.rstrip("/"),
        "peer_portal_url": peer_portal_url.rstrip("/"),
        "korenet_api_url": korenet_api_url.rstrip("/"),
        "orchestration_level": os.environ.get("ORCHESTRATION_LEVEL", "Military"),
        "tier_id": CANONICAL_TIER_ID,
        "tier_label": sovereign_tier_label(flags),
        "apex_grade": sovereign_apex_grade(flags),
        "passport_tier": CANONICAL_PASSPORT_TIER,
        "frameworks": frameworks,
        "frameworks_scope": "INTERNAL_CATALOGUE_NOT_CERTIFICATION",
        "evidence_scope": "CONFIGURED_PROFILE_ONLY",
        "externally_verified": False,
        "activation": flags,
        "omega_ultra": flags["omega_ultra_prime_infinity"],
        "military": flags["military"],
        "world_expert": flags["world_expert"],
        "enterprise": flags["enterprise"],
        "grandmaster": flags["grandmaster"],
        "onekore_network": "UNVERIFIED",
        "omniversal_ledger": "UNVERIFIED",
    }


def render_sovereign_banner_html(profile: dict[str, Any]) -> str:
    tier = profile.get("tier_label", "SOVEREIGN APEX")
    grade = profile.get("apex_grade", "SOVEREIGN_APEX")
    orch = profile.get("orchestration_level", "Military")
    profile_version = profile.get("profile_version", PORTAL_VERSION_OMEGA)
    application_version = profile.get("application_version")
    if "application_version" not in profile and profile.get("version") != profile_version:
        application_version = profile.get("version")
    version_label = f"Profile v{escape(str(profile_version))}"
    if application_version not in (None, ""):
        version_label = (
            f"Application v{escape(str(application_version))} | {version_label}"
        )
    return (
        '<div id="omega-ultra-strip" class="sovereign-strip" '
        'style="margin:0;border-radius:0;border-left:none;border-right:none">'
        '<span class="ss-icon" style="font-size:20px;font-weight:900">O</span>'
        f'<span class="ss-label">Configured profile: {escape(str(tier))}</span>'
        f'<span class="ss-val">Configured orchestration: <b>{escape(str(orch))}</b> | '
        f'Configured apex: <b>{escape(str(grade))}</b> | '
        f"CRM-NCD federation: unverified | {version_label}</span>"
        '<span class="quantum-badge qb-omega" style="margin-left:auto">OMEGA ULTRA</span>'
        "</div>"
    )


def render_ncd_tier_badges_html(profile: dict[str, Any]) -> str:
    tier = profile.get("tier_label", "SOVEREIGN APEX")
    return (
        '<span class="tier" style="background:linear-gradient(135deg,#ffd700,#a78bfa);margin-left:6px">'
        "OMEGA ULTRA PRIME profile</span>"
        '<span class="tier" style="background:linear-gradient(135deg,#0a0a1a,#05050f);'
        'color:#a78bfa;border:1px solid #3a2a6a;margin-left:6px">'
        f"Configured profile: {escape(str(tier))}</span>"
    )


def merge_health_payload(base: dict[str, Any], portal: str, **url_kwargs: str) -> dict[str, Any]:
    profile = build_sovereign_ui_config(portal, **url_kwargs)
    base["sovereign_profile"] = {
        "profile_version": profile["profile_version"],
        "tier_label": profile["tier_label"],
        "apex_grade": profile["apex_grade"],
        "omega_ultra": profile["omega_ultra"],
        "activation": profile["activation"],
        "evidence_scope": profile["evidence_scope"],
        "externally_verified": profile["externally_verified"],
    }
    return base


def build_instrument_sovereign_envelope(
    instrument: dict[str, Any] | None = None,
    *,
    omega: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Internal profile metadata and unverified caller claims, not an attestation."""
    flags = sovereign_activation_flags()
    frameworks = get_omega777_frameworks()
    tier = sovereign_tier_label(flags)
    grade = sovereign_apex_grade(flags)
    inst = instrument or {}
    audit_active = flags.get("quantum_global_audit", True)

    envelope: dict[str, Any] = {
        "sovereign_tier_label": tier,
        "sovereign_apex_grade": grade,
        "orchestration_level": os.environ.get("ORCHESTRATION_LEVEL", "Military"),
        "omega777_frameworks": frameworks,
        "frameworks": frameworks,
        "world_expert": flags["world_expert"],
        "enterprise": flags["enterprise"],
        "military": flags["military"],
        "grandmaster": flags["grandmaster"],
        "primeval": flags.get("primeval", True),
        "omega_ultra": flags["omega_ultra_prime_infinity"],
        "apex_sovereign": flags.get("apex_sovereign", True),
        "quantum": flags["quantum"],
        "quantum_global_audit": "CONFIGURED" if audit_active else "NOT_CONFIGURED",
        "quantum_global_audit_status": "UNVERIFIED",
        "sovereign_certified": False,
        "externally_verified": False,
        "evidence_scope": "CONFIGURED_PROFILE_ONLY",
        "frameworks_scope": "INTERNAL_CATALOGUE_NOT_CERTIFICATION",
        "onekore_network": "UNVERIFIED",
        "omniversal_ledger": "UNVERIFIED",
        "universal_registry": "UNVERIFIED",
    }

    instrument_claims: dict[str, Any] = {}
    for key in (
        "sovereign_cert_id",
        "sovereign_cert_hash",
        "sovereign_certified",
        "omega777_id",
        "omega_infinity_ref",
        "quantum_global_apex",
        "sovereign_signature",
        "certified_at",
        "verification_url",
    ):
        if inst.get(key) not in (None, ""):
            instrument_claims[key] = inst[key]

    envelope["unverified_claims"] = {
        "instrument": instrument_claims,
        "omega": dict(omega) if omega is not None else {},
    }

    return envelope
