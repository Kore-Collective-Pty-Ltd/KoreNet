"""
Unified Omega Ultra / Military / Enterprise / Grandmaster profile for KoreNet layer-3 portals.
Aligns CRM and NCD portals with fabric-data sovereign stack env (ORCHESTRATION_LEVEL, LICK variants).
"""

from __future__ import annotations

import os
from typing import Any

OMEGA777_FRAMEWORKS_BASE = [
    "OneKore Universal Sovereign Framework",
    "Omega777 Quantum Identity Protocol",
    "Omega Infinity Omniversal Ledger Standard",
    "Quantum Global Apex Settlement Certification",
    "Universal Symbolic Instrument Registry",
    "Enterprise Passport Sovereign Authority",
    "Apex Sovereign Audit Trail System",
]

OMEGA777_FRAMEWORKS_ULTRA = [
    "Omega Ultra Prime Infinity Military Command",
    "World Expert Omniversal Workload Orchestration",
    "Enterprise Grandmaster Sovereign Stack Integration",
    "Military-Grade LICK HMAC-SHA256 FIPS Posture",
    "CRM-NCD Dual-Portal Apex Federation",
]

PORTAL_VERSION_OMEGA = "77.7.62-ultra"
_TIER_SEP = " | "


def _truthy(raw: str | None) -> bool:
    if raw is None or not str(raw).strip():
        return False
    v = str(raw).strip().lower()
    return v in ("1", "true", "yes", "on", "enabled")


def _env_flag(*keys: str, default: bool = False) -> bool:
    for key in keys:
        if _truthy(os.environ.get(key)):
            return True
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
        "quantum": _env_flag("QUANTUM_MODE", "ALPHAOMEGA_ENABLED", default=True),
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
    parts: list[str] = []
    if f.get("omega_ultra_prime_infinity"):
        parts.append("OMEGA ULTRA")
    if f.get("military"):
        parts.append("MILITARY")
    if f.get("world_expert"):
        parts.append("WORLD EXPERT")
    if f.get("enterprise"):
        parts.append("ENTERPRISE")
    if f.get("grandmaster"):
        parts.append("GRANDMASTER")
    return _TIER_SEP.join(parts) if parts else "SOVEREIGN APEX"


def sovereign_apex_grade(flags: dict[str, bool] | None = None) -> str:
    f = flags or sovereign_activation_flags()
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
) -> dict[str, Any]:
    flags = sovereign_activation_flags()
    frameworks = get_omega777_frameworks()
    return {
        "portal": portal.strip().lower().replace(" ", "-"),
        "version": PORTAL_VERSION_OMEGA,
        "public_url": public_url.rstrip("/"),
        "peer_portal_url": peer_portal_url.rstrip("/"),
        "korenet_api_url": korenet_api_url.rstrip("/"),
        "orchestration_level": os.environ.get("ORCHESTRATION_LEVEL", "Military"),
        "tier_label": sovereign_tier_label(flags),
        "apex_grade": sovereign_apex_grade(flags),
        "frameworks": frameworks,
        "activation": flags,
        "omega_ultra": flags["omega_ultra_prime_infinity"],
        "military": flags["military"],
        "world_expert": flags["world_expert"],
        "enterprise": flags["enterprise"],
        "grandmaster": flags["grandmaster"],
        "onekore_network": "ACTIVE",
        "omniversal_ledger": "SYNCHRONIZED",
    }


def render_sovereign_banner_html(profile: dict[str, Any]) -> str:
    tier = profile.get("tier_label", "SOVEREIGN APEX")
    grade = profile.get("apex_grade", "SOVEREIGN_APEX")
    orch = profile.get("orchestration_level", "Military")
    ver = profile.get("version", "")
    return (
        '<div id="omega-ultra-strip" class="sovereign-strip" '
        'style="margin:0;border-radius:0;border-left:none;border-right:none">'
        '<span class="ss-icon" style="font-size:20px;font-weight:900">O</span>'
        f'<span class="ss-label">{tier}</span>'
        f'<span class="ss-val">Orchestration: <b>{orch}</b> | Apex: <b>{grade}</b> | '
        f"CRM-NCD federated | v{ver}</span>"
        '<span class="quantum-badge qb-omega" style="margin-left:auto">OMEGA ULTRA</span>'
        "</div>"
    )


def render_ncd_tier_badges_html(profile: dict[str, Any]) -> str:
    tier = profile.get("tier_label", "SOVEREIGN APEX")
    return (
        '<span class="tier" style="background:linear-gradient(135deg,#ffd700,#a78bfa);margin-left:6px">'
        "OMEGA ULTRA PRIME</span>"
        '<span class="tier" style="background:linear-gradient(135deg,#0a0a1a,#05050f);'
        'color:#a78bfa;border:1px solid #3a2a6a;margin-left:6px">'
        f"{tier}</span>"
    )


def merge_health_payload(base: dict[str, Any], portal: str, **url_kwargs: str) -> dict[str, Any]:
    profile = build_sovereign_ui_config(portal, **url_kwargs)
    base["sovereign_profile"] = {
        "tier_label": profile["tier_label"],
        "apex_grade": profile["apex_grade"],
        "omega_ultra": profile["omega_ultra"],
        "activation": profile["activation"],
    }
    base["version"] = profile["version"]
    return base
