"""Shared sovereign stack protocol constants for gated runbook execution."""

from __future__ import annotations

import os

DEFAULT_SOVEREIGN_STACK = [
    "Omega777",
    "Godmode",
    "Eternal",
]

FULL_SOVEREIGN_STACK = [
    "Omega-Ultra-Apex-Sovereign",
    "Omega777",
    "Godmode",
    "Eternal",
    "LIFE",
    "Genesis",
    "Supreme-Satoshi",
    "PNR",
    "GBCC",
    "LICK",
]

# Maximum apex profile: Omega777 + Godmode + Eternal + Life/Genesis/Supreme Satoshi
# plus celestial/transcendental/totality/passport/symbolic/infinity/prime+++ tiers.
APEX_MAXIMUM_SOVEREIGN_STACK = [
    "Omega777",
    "Omega-Ultra",
    "Omega-Ultra-Apex-Sovereign",
    "Godmode",
    "Eternal",
    "LIFE",
    "Genesis",
    "SupremeSatoshi",
    "Supreme-Satoshi",
    "Celestial",
    "Transcendental",
    "Apex",
    "Sovereign",
    "Primeval-Grandmaster",
    "Totality",
    "Passport",
    "Symbolic",
    "Infinity",
    "Omega-Ultra-Prime-Infinity+++",
    "Quantum-Global-Audit",
    "Apex-Sovereign-Quantum-Global-Audit",
]

APEX_AUTH_TIERS = [
    "celestial",
    "transcendental",
    "totality",
    "passport",
    "symbolic",
    "infinite",
    "primeval grandmaster",
    "apex",
    "sovereign",
    "omega",
    "omega prime infinity++",
    "omega ultra prime infinity+++",
]


def parse_sovereign_stack(raw: str | None = None) -> list[str]:
    value = (raw or os.getenv("KORENET_SOVEREIGN_STACK", "")).strip()
    if not value:
        return list(DEFAULT_SOVEREIGN_STACK)
    return [part.strip() for part in value.split(",") if part.strip()]


def sovereign_stack_parameters(extra: dict | None = None) -> dict:
    stack = parse_sovereign_stack()
    params = {
        "sovereignStack": stack,
        "sovereignStackMode": True,
        "authTiers": list(APEX_AUTH_TIERS),
        "protocols": {name: name in stack for name in stack},
        "protocolFlags": {
            "Omega777": "Omega777" in stack,
            "Godmode": "Godmode" in stack,
            "Eternal": "Eternal" in stack,
            "LIFE": any(x in stack for x in ("LIFE", "Life")),
            "Genesis": "Genesis" in stack,
            "SupremeSatoshi": any(
                x in stack for x in ("SupremeSatoshi", "Supreme-Satoshi", "SupremeLife")
            ),
            "Celestial": "Celestial" in stack,
            "Transcendental": "Transcendental" in stack,
            "Apex": "Apex" in stack,
            "Sovereign": "Sovereign" in stack,
            "PrimevalGrandmaster": "Primeval-Grandmaster" in stack,
            "Totality": "Totality" in stack,
            "Passport": "Passport" in stack,
            "Symbolic": "Symbolic" in stack,
            "Infinity": "Infinity" in stack,
            "OmegaUltraPrimeInfinityPlusPlusPlus": "Omega-Ultra-Prime-Infinity+++" in stack,
        },
    }
    if extra:
        params.update(extra)
    return params


def apex_sovereign_enhancement_env(
    stack: list[str] | None = None,
) -> dict[str, str]:
    """Environment overrides for maximum apex sovereign profile runs."""
    resolved = stack or list(APEX_MAXIMUM_SOVEREIGN_STACK)
    return {
        "KORENET_SOVEREIGN_STACK": ",".join(resolved),
        "KORENET_SOVEREIGN_STACK_OVERRIDE": "1",
        "KORENET_QUANTUM_SOVEREIGN_OVERRIDE": "1",
        "KORENET_AUTH_TIERS": ",".join(APEX_AUTH_TIERS),
        "ORCHESTRATION_LEVEL": "Grandmaster",
        "OMEGA777_ENABLED": "1",
        "OMEGA_ULTRA_PRIME_INFINITY_ENABLED": "1",
        "LICK_VARIANT_OMEGA_ULTRA_PRIME_INFINITY_ENABLED": "1",
        "GRANDMASTER_MODE": "1",
        "PRIMEVAL_SOVEREIGN_MODE": "1",
        "PRIMEVAL_MODE": "1",
        "APEX_SOVEREIGN_MODE": "1",
        "SOVEREIGN_APEX_MODE": "1",
        "QUANTUM_GLOBAL_AUDIT_ENABLED": "1",
        "QUANTUM_GLOBAL_AUDIT": "1",
        "MILITARY_MODE": "1",
        "WORLD_MODE": "1",
        "ENTERPRISE_MODE": "1",
        "GODMODE_ACTIVE": "1",
        "SOVEREIGN_OVERRIDE_ACTIVE": "1",
    }
