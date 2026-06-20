# -*- coding: utf-8 -*-
"""Load and validate fleet production orchestration quorum assignments."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML is a repo dependency
    yaml = None  # type: ignore


DEFAULT_QUORUM_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "fleet"
    / "production-orchestration-quorum.yaml"
)
DEFAULT_REGISTRY_PATH = (
    Path(__file__).resolve().parents[2] / "infra" / "agent-registry" / "agents.yaml"
)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def load_yaml(path: Path) -> Dict[str, Any]:
    if yaml is None:
        raise RuntimeError("PyYAML is required to load fleet quorum config")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def load_agent_registry(path: Path | None = None) -> List[Dict[str, Any]]:
    registry_path = path or DEFAULT_REGISTRY_PATH
    data = load_yaml(registry_path)
    agents = data.get("agents") or []
    return [a for a in agents if isinstance(a, dict)]


def load_fleet_quorum_config(path: Path | None = None) -> Dict[str, Any]:
    cfg_path = path or DEFAULT_QUORUM_PATH
    return load_yaml(cfg_path)


def assigned_agent_slugs(config: Dict[str, Any]) -> Set[str]:
    slugs: Set[str] = set()
    triad = config.get("commandTriad") or {}
    for value in triad.values():
        if value:
            slugs.add(str(value).strip())

    for phase in config.get("phases") or []:
        if not isinstance(phase, dict):
            continue
        primary = phase.get("primary")
        if primary:
            slugs.add(str(primary).strip())
        for slug in phase.get("support") or []:
            if slug:
                slugs.add(str(slug).strip())

    for step in config.get("bankIntegrationPhases") or []:
        if not isinstance(step, dict):
            continue
        for slug in step.get("agents") or []:
            if slug:
                slugs.add(str(slug).strip())
    return slugs


def validate_fleet_quorum_coverage(
    config: Dict[str, Any],
    registry_agents: List[Dict[str, Any]] | None = None,
) -> Tuple[bool, List[str], Dict[str, Any]]:
    """Return (ok, errors, summary). Ensures all registry agents appear in quorum config."""
    registry = registry_agents if registry_agents is not None else load_agent_registry()
    registry_slugs = {str(a.get("slug", "")).strip() for a in registry if a.get("slug")}
    assigned = assigned_agent_slugs(config)
    expected = int(config.get("expectedAgentCount") or len(registry_slugs))

    errors: List[str] = []
    missing = sorted(registry_slugs - assigned)
    unknown = sorted(assigned - registry_slugs)

    if missing:
        errors.append(f"quorum missing {len(missing)} registry agent(s): {', '.join(missing)}")
    if unknown:
        errors.append(f"quorum references unknown agent(s): {', '.join(unknown)}")
    if len(registry_slugs) != expected:
        errors.append(
            f"registry count {len(registry_slugs)} != expectedAgentCount {expected}"
        )

    summary = {
        "registryCount": len(registry_slugs),
        "assignedCount": len(assigned),
        "expectedAgentCount": expected,
        "missingAgents": missing,
        "unknownAgents": unknown,
        "commandTriad": config.get("commandTriad") or {},
        "phaseCount": len(config.get("phases") or []),
        "bankIntegrationPhaseCount": len(config.get("bankIntegrationPhases") or []),
    }
    return (not errors, errors, summary)


def agents_for_phase(phase_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
    for phase in config.get("phases") or []:
        if isinstance(phase, dict) and str(phase.get("id", "")).upper() == phase_id.upper():
            support = [str(s) for s in (phase.get("support") or []) if s]
            primary = str(phase.get("primary") or "")
            all_agents = ([primary] if primary else []) + support
            return {
                "phaseId": phase.get("id"),
                "title": phase.get("title"),
                "primary": primary,
                "support": support,
                "allAgents": all_agents,
            }
    return {"phaseId": phase_id, "primary": "", "support": [], "allAgents": []}


def agents_for_bank_step(step_id: str, config: Dict[str, Any]) -> List[str]:
    for step in config.get("bankIntegrationPhases") or []:
        if isinstance(step, dict) and str(step.get("id", "")).upper() == step_id.upper():
            return [str(s) for s in (step.get("agents") or []) if s]
    return []


def build_fleet_quorum_envelope(
    *,
    correlation_id: str,
    orchestrator_id: str,
    active_phase: str = "",
    config: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    cfg = config or load_fleet_quorum_config()
    ok, errors, summary = validate_fleet_quorum_coverage(cfg)
    phase = agents_for_phase(active_phase, cfg) if active_phase else {}
    return {
        "correlationId": correlation_id,
        "orchestratorId": orchestrator_id,
        "quorumValid": ok,
        "quorumErrors": errors,
        "summary": summary,
        "commandTriad": cfg.get("commandTriad") or {},
        "activePhase": phase,
        "requiredAgents": sorted(assigned_agent_slugs(cfg)),
        "highlightAgents": [
            "sovereign-cloud",
            "admiral-togo",
            "eternal-dragon-kingdom",
            "emperor-satoshi",
            "king-kong",
            "hachiko",
            "tokoloshe",
            "general-benjii",
            "mass",
            "copilot-prime",
        ],
    }


def write_quorum_evidence(
    envelope: Dict[str, Any],
    *,
    evidence_dir: Path | None = None,
    filename: str = "fleet-quorum-envelope.json",
) -> Path:
    root = evidence_dir or (_repo_root() / "evidence" / "fleet-production-quorum")
    root.mkdir(parents=True, exist_ok=True)
    out = root / filename
    out.write_text(json.dumps(envelope, indent=2) + "\n", encoding="utf-8")
    latest = root / "fleet-quorum-latest.json"
    latest.write_text(json.dumps(envelope, indent=2) + "\n", encoding="utf-8")
    return out
