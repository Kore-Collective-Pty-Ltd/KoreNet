"""
Agent UETR Search Services.
All agents can search by UETR with full EventBus + Graph API + Transaction Store integration.
"""

import logging

from korenet_infrastructure.uetr_search import (
    batch_search_by_uetr,
    search_by_kore_id,
    search_by_uetr,
    validate_topology_sync,
)

logger = logging.getLogger(__name__)

AGENT_TYPES = [
    "sentinel_agent",
    "watchdog_agent",
    "compliance_agent",
    "risk_agent",
    "settlement_agent",
    "reconciliation_agent",
    "audit_agent",
    "routing_agent",
    "monitoring_agent",
    "governance_agent",
    "sniffsniff_agent",
    "inspector_agent",
    "dead_man_switch_agent",
    "anomaly_hunt_agent",
    "escalation_agent",
]


class AgentUetrSearch:
    """Unified agent UETR search - all agents can search by UETR."""

    def __init__(self, agent_type: str = "generic_agent"):
        self.agent_type = agent_type

    async def search_by_uetr(self, uetr: str) -> dict:
        result = await search_by_uetr(uetr, f"Agent_{self.agent_type}")
        return result.to_dict()

    async def search_by_kore_id(self, kore_id: str) -> dict:
        result = await search_by_kore_id(kore_id, f"Agent_{self.agent_type}")
        return result.to_dict()

    async def validate_sync(self) -> dict:
        return await validate_topology_sync(f"Agent_{self.agent_type}")


def create_all_agents() -> dict:
    """Create UETR search instances for all agent types."""
    return {agent_type: AgentUetrSearch(agent_type) for agent_type in AGENT_TYPES}
