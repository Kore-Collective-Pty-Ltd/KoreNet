"""Fleet governance helpers for agent routability posture."""

from __future__ import annotations

from typing import Any, Dict, List

_ACTIVE_FLEET_STATUSES = frozenset({"active", "healthy", "running", "online"})


def resolve_fleet_agent_field(agent: Dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = agent.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def normalize_fleet_agent_label(value: str) -> str:
    return "".join(ch for ch in value.lower() if ch.isalnum())


def build_manifest_lookup_index(
    manifest_agents: List[Dict[str, Any]],
) -> Dict[str, Dict[str, Any]]:
    index: Dict[str, Dict[str, Any]] = {}
    for entry in manifest_agents:
        if not isinstance(entry, dict):
            continue
        identifiers = {
            entry.get("agentId"),
            entry.get("folder"),
            entry.get("name"),
        }
        for identifier in identifiers:
            if identifier:
                index[str(identifier)] = entry
        normalized_name = normalize_fleet_agent_label(str(entry.get("name") or ""))
        if normalized_name:
            index[normalized_name] = entry
    return index


def lookup_manifest_entry_for_fleet_agent(
    agent: Dict[str, Any],
    manifest_index: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    agent_id = resolve_fleet_agent_field(agent, "agent_id", "agentId", "id")
    agent_name = resolve_fleet_agent_field(agent, "agent_name", "agentName", "name")
    for candidate in (agent_id, agent_name, normalize_fleet_agent_label(agent_name)):
        if candidate and candidate in manifest_index:
            entry = manifest_index[candidate]
            return entry if isinstance(entry, dict) else {}
    return {}


def fleet_agent_is_active(status: str) -> bool:
    return status.lower() in _ACTIVE_FLEET_STATUSES


def fleet_agent_is_operational(agent_id: str, agent_name: str) -> bool:
    return agent_id.startswith("AGT-") or bool(agent_name)


def build_fleet_governance_rows(
    agents: List[Dict[str, Any]],
    manifest_agents: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    manifest_index = build_manifest_lookup_index(manifest_agents)
    rows: List[Dict[str, Any]] = []
    for agent in agents:
        if not isinstance(agent, dict):
            continue
        agent_id = resolve_fleet_agent_field(agent, "agent_id", "agentId", "id")
        agent_name = resolve_fleet_agent_field(agent, "agent_name", "agentName", "name")
        status = str(agent.get("status") or "unknown")
        manifest_entry = lookup_manifest_entry_for_fleet_agent(agent, manifest_index)
        health = manifest_entry.get("health", {}) if isinstance(manifest_entry, dict) else {}
        manifest_healthy = bool(health.get("healthy", False)) if isinstance(health, dict) else False
        operational = fleet_agent_is_operational(agent_id, agent_name)
        routable = fleet_agent_is_active(status) and (manifest_healthy or operational)
        rows.append(
            {
                "agentId": agent_id,
                "name": agent_name or agent_id,
                "status": status,
                "routable": routable,
                "manifestHealthy": manifest_healthy,
                "operationalFleet": operational,
            }
        )
    return rows
