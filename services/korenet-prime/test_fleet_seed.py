"""Tests for fleet self-seeding + the SSE stream route registration."""

from __future__ import annotations

import app as app_module
from commandcentre import CommandCentre
from fleet_seed import FLEET_ROSTER, seed_fleet
from registry import AgentRegistry


def test_seed_fleet_registers_and_heartbeats():
    reg = AgentRegistry()
    cc = CommandCentre()
    n = seed_fleet(reg, cc)
    assert n == len(FLEET_ROSTER)
    assert reg.count() == len(FLEET_ROSTER)
    fh = cc.fleet_health()
    assert fh["total"] == len(FLEET_ROSTER)
    # Seeded heartbeats are 'unknown', never 'healthy': a synthetic seed must
    # not assert liveness no agent has reported. healthyRatio stays 0.0.
    assert fh["counts"]["unknown"] == len(FLEET_ROSTER)
    assert fh["counts"]["healthy"] == 0
    assert fh["healthyRatio"] == 0.0


def test_seed_fleet_is_idempotent():
    reg = AgentRegistry()
    cc = CommandCentre()
    seed_fleet(reg, cc)
    seed_fleet(reg, cc)
    assert reg.count() == len(FLEET_ROSTER)  # upsert, no duplicates


def test_roster_tiers_valid():
    for _id, _name, tier, caps in FLEET_ROSTER:
        assert tier in (0, 1, 2)
        assert isinstance(caps, list) and caps


def test_apex_agents_are_tier2_propose_only():
    tiers = {a[0]: a[2] for a in FLEET_ROSTER}
    for apex in ("sovereign-cloud", "copilot-prime", "benjii-prime"):
        assert tiers[apex] == 2  # money/settlement/arming -> propose-only


def test_stream_route_registered():
    paths = {getattr(r, "path", None) for r in app_module.app.routes}
    assert "/api/v1/gadget/stream" in paths


def test_startup_seeded_the_app_registry():
    # app.py seeds on import (FLEET_SEED_ON_STARTUP default true).
    agents = {a["agentId"] for a in app_module._registry.list()}
    assert "benjii-prime" in agents
    assert "sentinel" in agents


def test_reseed_preserves_live_heartbeats():
    registry, cc = AgentRegistry(), CommandCentre()
    cc.record_heartbeat("sentinel", "healthy")
    seed_fleet(registry, cc)
    seed_fleet(registry, cc)
    statuses = {a["agentId"]: a["status"] for a in cc.fleet_health()["agents"]}
    assert statuses["sentinel"] == "healthy"
    assert statuses["hachiko"] == "unknown"
