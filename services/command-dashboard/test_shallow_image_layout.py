"""The image copies this service to /app, so repo-relative parents[N] lookups must not crash."""

import fleet_interaction
from consoles import agent_fleet


def test_fleet_enrichment_tolerates_shallow_path(monkeypatch):
    monkeypatch.setattr(fleet_interaction, "__file__", "/app/fleet_interaction.py")
    registry = [{"id": "sentinel"}]
    assert fleet_interaction._enrich_from_yaml(registry) == registry


def test_agent_fleet_default_root_tolerates_shallow_path(monkeypatch):
    monkeypatch.setattr(agent_fleet, "__file__", "/app/consoles/agent_fleet.py")
    assert str(agent_fleet._default_root()) == "/app/consoles"
