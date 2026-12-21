"""Fleet governance agent row builder - snake_case + operational routability."""

from korenet_infrastructure.sovereign.fleet_governance import build_fleet_governance_rows


def test_operational_agents_routable_with_snake_case_fields():
    agents = [
        {
            "agent_id": "AGT-ABC123DEF456",
            "agent_name": "Settlement Agent",
            "status": "ACTIVE",
        },
        {
            "agent_id": "AGT-XYZ789GHI012",
            "agent_name": "Treasury Agent",
            "status": "ACTIVE",
        },
    ]
    rows = build_fleet_governance_rows(agents, manifest_agents=[])
    assert len(rows) == 2
    assert all(row["routable"] for row in rows)
    assert all(row["agentId"].startswith("AGT-") for row in rows)
    assert rows[0]["name"] == "Settlement Agent"
    assert rows[0]["operationalFleet"] is True
    assert rows[0]["manifestHealthy"] is False


def test_manifest_matched_agent_routable_when_healthy():
    agents = [
        {
            "agent_id": "84e75303-7f8d-4f02-8f2d-09617fb86ac5",
            "agent_name": "Sentinel",
            "status": "active",
        }
    ]
    manifest_agents = [
        {
            "agentId": "84e75303-7f8d-4f02-8f2d-09617fb86ac5",
            "name": "Sentinel",
            "health": {"healthy": True},
        }
    ]
    rows = build_fleet_governance_rows(agents, manifest_agents)
    assert len(rows) == 1
    assert rows[0]["routable"] is True
    assert rows[0]["manifestHealthy"] is True


def test_inactive_operational_agent_not_routable():
    agents = [
        {
            "agent_id": "AGT-INACTIVE0001",
            "agent_name": "Repair Agent",
            "status": "offline",
        }
    ]
    rows = build_fleet_governance_rows(agents, manifest_agents=[])
    assert rows[0]["routable"] is False
