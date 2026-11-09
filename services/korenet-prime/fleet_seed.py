"""Fleet self-seeding for the KoreNet Prime Agent OS.

On startup the Agent OS pre-registers the known KoreNet fleet into its registry
and seeds an 'unknown' heartbeat marker for each into the Command Centre, so
Mission Control (gadget.korenet.cloud / mission-control.korenet.cloud) reflects
the real fleet roster immediately instead of an empty graph — without asserting
liveness that no agent has actually reported.

This is an observability convenience only — it registers identities and records
heartbeats; it performs no financial action and grants no capability. Tier
mirrors the AGENTS.md authority posture (2 = money/settlement/arming → always
propose-only). Live heartbeats from the bus (sentinel-events) supersede these
seeds once event ingestion is wired.
"""

from __future__ import annotations

from typing import List, Tuple

# (agentId, displayName, tier, capabilities)
FLEET_ROSTER: List[Tuple[str, str, int, List[str]]] = [
    ("sovereign-cloud", "Sovereign Cloud", 2, ["apex", "engineering", "ops", "azure"]),
    ("copilot-prime", "KoreNet Prime", 2, ["apex", "engineering", "testing"]),
    (
        "benjii-prime",
        "Benjii Prime",
        2,
        ["orchestration", "koreid", "quest", "quantum"],
    ),
    ("the-commander", "The Commander", 2, ["tactical", "orchestration"]),
    ("admiral-togo", "Admiral Togo", 2, ["routing", "multi-rail-settlement"]),
    ("sentinel", "Sentinel", 1, ["security", "threat-detection", "blockchain"]),
    ("hachiko", "Hachiko", 1, ["watchdog", "uptime", "surveillance"]),
    ("mass", "MASS", 1, ["surveillance", "analytics-correlation"]),
    ("inspector-gadget", "Inspector Gadget", 1, ["audit", "compliance", "evidence"]),
    ("the-scribe", "The Scribe", 1, ["audit-trail", "evidence-packs"]),
    (
        "korenet-fleet-intel",
        "KoreNet Fleet Intel",
        1,
        ["sitrep", "settlement-observability"],
    ),
    ("the-oracle", "The Oracle", 1, ["predictive-analytics", "risk-forecasting"]),
    ("the-dominatrix", "The Dominatrix", 1, ["compliance", "pci-dss", "gdpr"]),
    ("lex", "Lex", 1, ["legal", "forensics"]),
    ("livinci-codex", "LiVinci Codex", 1, ["ml", "model-registry", "gpu"]),
    ("koremesh", "KoreMesh", 1, ["service-discovery", "state-sync", "routing"]),
    ("autonomous-operator", "Autonomous Operator", 1, ["self-healing", "monitoring"]),
    ("emperor-satoshi", "Emperor Satoshi", 2, ["btc", "utxo", "cross-chain"]),
    ("lord-vader", "Lord Vader", 2, ["banking-ops", "treasury", "nostro"]),
    ("king-kong", "King Kong", 2, ["bulk-settlement", "reconciliation"]),
]


def seed_fleet(registry, command_centre) -> int:
    """Register each roster agent and record an 'unknown' heartbeat marker.

    Seeded entries are explicitly NOT 'healthy': a synthetic seed must not
    assert liveness. Live bus/HTTP heartbeats supersede the marker once real
    signals arrive. Idempotent (registry upserts; existing heartbeats are kept).
    Returns the number seeded."""
    count = 0
    for agent_id, display_name, tier, capabilities in FLEET_ROSTER:
        registry.register(agent_id, display_name, capabilities, tier)
        command_centre.seed_heartbeat(agent_id)
        count += 1
    return count
