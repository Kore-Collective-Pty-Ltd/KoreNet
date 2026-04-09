import importlib.util
import sys
from pathlib import Path


def _load_agent_fleet_module():
    module_path = Path(__file__).resolve().parents[1] / "korenet_infrastructure" / "sovereign" / "agent_fleet_bots.py"
    spec = importlib.util.spec_from_file_location("agent_fleet_bots_v888_tests", module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_agent_fleet_wires_agents_to_teams_and_copilot_studio():
    afb = _load_agent_fleet_module()
    fleet = afb.AgentFleetManager()
    result = fleet.initialize()

    assert result["all_agents_wired"] is True
    assert result["all_agents_wired_to_teams"] is True
    assert result["all_agents_wired_to_copilot_studio"] is True

    bots = fleet.list_bots()
    assert any(bot["platform"] == afb.PLATFORM_TEAMS_BOT for bot in bots)
    assert any(bot["platform"] == afb.PLATFORM_COPILOT_STUDIO for bot in bots)


def test_each_agent_has_dual_platform_assignments():
    afb = _load_agent_fleet_module()
    fleet = afb.AgentFleetManager()
    fleet.initialize()

    for agent in fleet.list_agents():
        assert agent["assigned_bot"]
        assert len(agent["assigned_bots"]) >= 2

        assigned_bots = [fleet.get_bot(bot_id) for bot_id in agent["assigned_bots"]]
        platforms = {bot["platform"] for bot in assigned_bots if bot is not None}

        assert afb.PLATFORM_TEAMS_BOT in platforms
        assert afb.PLATFORM_COPILOT_STUDIO in platforms
