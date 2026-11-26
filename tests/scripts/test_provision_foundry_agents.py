"""Contract tests for Scripts/provision_foundry_agents.py (Foundry Agent Service)."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "provision_foundry_agents", REPO / "Scripts" / "provision_foundry_agents.py"
)
mod = importlib.util.module_from_spec(SPEC)
sys.modules["provision_foundry_agents"] = mod
SPEC.loader.exec_module(mod)

AGENTS_MD = (REPO / "AGENTS.md").read_text(encoding="utf-8")
REGISTRY = json.loads(mod.FLEET_REGISTRY.read_text(encoding="utf-8"))["agents"]
MAPPED = json.loads(mod.OUTPUT_MAP.read_text(encoding="utf-8"))


def test_every_fleet_agent_has_valid_unique_name():
    names = [mod.agent_name(a["folder"]) for a in REGISTRY]
    assert len(names) == len(set(names))


def test_governance_is_embedded_verbatim():
    gov = mod.extract_governance(AGENTS_MD)
    for heading in mod.GOVERNANCE_SECTIONS:
        assert heading in gov
    assert "No agent may amend this section." in gov
    text = mod.instructions(REGISTRY[0], gov)
    assert gov in text
    assert "confirmation phrase + PNR preflight" in text


def test_missing_governance_fails_closed():
    with pytest.raises(mod.ProvisionError):
        mod.extract_governance("# AGENTS\n\n## Mission\n")


def test_payload_is_prompt_agent_with_digest():
    gov = mod.extract_governance(AGENTS_MD)
    payload = mod.version_payload(REGISTRY[0], "gpt-5.4-pro", gov)
    assert payload["definition"]["kind"] == "prompt"
    assert payload["definition"]["model"] == "gpt-5.4-pro"
    assert payload["metadata"]["korenet_bot_id"] == REGISTRY[0]["botId"]
    assert payload["metadata"]["korenet_definition_sha"] == mod.definition_digest(
        "gpt-5.4-pro", payload["definition"]["instructions"]
    )


def test_refuses_without_force(monkeypatch):
    monkeypatch.delenv("FOUNDRY_AGENTS_FORCE", raising=False)
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://x/api/projects/p")
    assert mod.main([]) == 2


def test_committed_map_covers_registry_with_derived_names():
    agents = MAPPED["agents"]
    assert MAPPED["generatedBy"] == "provision_foundry_agents.py"
    assert set(agents) == {a["botId"] for a in REGISTRY}
    for a in REGISTRY:
        assert agents[a["botId"]]["name"] == mod.agent_name(a["folder"])
        assert agents[a["botId"]]["version"].isdigit()
