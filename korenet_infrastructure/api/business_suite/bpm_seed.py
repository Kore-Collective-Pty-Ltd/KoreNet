"""Seed sovereign BPM workflow definitions so ecosystem orchestration stays live."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

logger = logging.getLogger("KoreNet.BusinessSuite.BpmSeed")

_ORCHESTRATION_PHASES = [
    "START",
    "ENHANCE",
    "VALIDATE",
    "REGULATORY_VALIDATE",
    "LIFE_GATE",
    "LIFE_LADDER",
    "TOPOLOGY_HYDRATION_STATUS",
    "CROSS_INTEGRATE",
    "ORCHESTRATE",
    "MONITOR",
    "DEPLOY",
    "APPLY_PARALLEL",
    "COMPLETE",
]

_CROSS_PHASES = [
    "START",
    "CROSS_KORECHAIN",
    "CROSS_KOREBRIDGE",
    "CROSS_KOREORACLE",
    "CROSS_MASTERVAULT",
    "CROSS_OMEGA777",
    "CROSS_SENTINEL",
    "COMPLETE",
]

_TREASURY_PHASES = [
    "START",
    "TREASURY_RELEASE_GATE",
    "VAULT_SEAL",
    "ULL_BROADCAST",
    "SETTLEMENT_COMPLETE",
    "CUSTOMER_VISIBLE",
    "SPENDABLE",
    "COMPLETE",
]

_INSTITUTION_PHASES = [
    "START",
    "INSTITUTION_INTAKE",
    "BPM_TASK",
    "TWO_WAY_COMMS",
    "EXECUTE",
    "AUDIT_PUBLISH",
    "COMPLETE",
]


def _linear_transitions(states: List[str]) -> List[Dict[str, Any]]:
    transitions: List[Dict[str, Any]] = []
    for idx in range(len(states) - 1):
        transitions.append({
            "from_state": states[idx],
            "to_state": states[idx + 1],
            "requires_approval": states[idx + 1] in {"SPENDABLE", "COMPLETE"},
        })
    return transitions


def _definition(name: str, description: str, states: List[str]) -> Dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "states": states,
        "initial_state": states[0],
        "terminal_states": [states[-1]],
        "transitions": _linear_transitions(states),
    }


SOVEREIGN_BPM_DEFINITIONS: List[Dict[str, Any]] = [
    _definition(
        "SOVEREIGN_ECOSYSTEM_ORCHESTRATE",
        "Live sovereign ecosystem orchestration - each state executes a real phase.",
        _ORCHESTRATION_PHASES,
    ),
    _definition(
        "SOVEREIGN_ECOSYSTEM_CROSS_INTEGRATE",
        "Cross-integration workflow with live fleet probes per target.",
        _CROSS_PHASES,
    ),
    _definition(
        "TREASURY_RELEASE_SOVEREIGN_GATE",
        "Treasury release gate through spendable customer visibility.",
        _TREASURY_PHASES,
    ),
    _definition(
        "SOVEREIGN_INSTITUTION_FLOW",
        "Institution BPM intake with two-way comms and audit publish.",
        _INSTITUTION_PHASES,
    ),
]


def ensure_sovereign_bpm_definitions() -> Dict[str, Any]:
    """Idempotently register sovereign workflow definitions in the BPM engine."""
    from .bpm_router import _DEFS

    created = 0
    existing = 0
    definition_ids: Dict[str, str] = {}

    current = {d.get("name", "").upper(): d for d in _DEFS.list()}
    for spec in SOVEREIGN_BPM_DEFINITIONS:
        name_key = spec["name"].upper()
        if name_key in current:
            existing += 1
            definition_ids[spec["name"]] = current[name_key]["definition_id"]
            continue
        row = _DEFS.create(spec)
        created += 1
        definition_ids[spec["name"]] = row["definition_id"]
        logger.info("Seeded BPM definition name=%s id=%s", spec["name"], row["definition_id"])

    return {
        "seeded": created,
        "existing": existing,
        "total": len(SOVEREIGN_BPM_DEFINITIONS),
        "definitionIds": definition_ids,
        "orchestrationMode": "LIVE",
    }
