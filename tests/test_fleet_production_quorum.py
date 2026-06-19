# -*- coding: utf-8 -*-
"""Tests for fleet production orchestration quorum coverage."""

from __future__ import annotations

from pathlib import Path

from korenet_infrastructure.sovereign.fleet_production_quorum import (
    assigned_agent_slugs,
    build_fleet_quorum_envelope,
    load_agent_registry,
    load_fleet_quorum_config,
    validate_fleet_quorum_coverage,
)

REPO = Path(__file__).resolve().parents[1]
HIGHLIGHT = {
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
}


def test_all_registry_agents_covered_by_quorum():
    cfg = load_fleet_quorum_config()
    registry = load_agent_registry()
    ok, errors, summary = validate_fleet_quorum_coverage(cfg, registry)
    assert ok, errors
    assert summary["registryCount"] == 43
    assert summary["missingAgents"] == []


def test_highlight_agents_present_in_quorum():
    cfg = load_fleet_quorum_config()
    assigned = assigned_agent_slugs(cfg)
    missing = HIGHLIGHT - assigned
    assert not missing, f"missing highlight agents: {sorted(missing)}"


def test_build_envelope_includes_command_triad():
    envelope = build_fleet_quorum_envelope(
        correlation_id="test-correlation",
        orchestrator_id="test-orchestrator",
        active_phase="BANK_INTEGRATION",
    )
    assert envelope["quorumValid"] is True
    triad = envelope["commandTriad"]
    assert triad["quorumAuthority"] == "general-benjii"
    assert triad["executionEngine"] == "copilot-prime"
    assert triad["sitrepCorrelation"] == "mass"
    assert triad["apexOversight"] == "sovereign-cloud"
    assert set(envelope["highlightAgents"]) >= HIGHLIGHT
