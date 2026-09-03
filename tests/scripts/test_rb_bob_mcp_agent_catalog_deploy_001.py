from __future__ import annotations

import importlib.util
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "rb_bob_mcp_agent_catalog_deploy_001.py"
SPEC = importlib.util.spec_from_file_location("bob_mcp_catalog_runbook", SCRIPT)
assert SPEC and SPEC.loader
RUNBOOK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNBOOK)


def valid_parameters() -> dict:
    return {
        "version": RUNBOOK.EXPECTED_VERSION,
        "teamName": RUNBOOK.EXPECTED_TEAM_NAME,
        "install": True,
        "execute": True,
        "executionFlag": True,
        "executionIntentObject": {
            "runbookId": RUNBOOK.RUNBOOK_ID,
            "requestedAction": RUNBOOK.EXPECTED_ACTION,
        },
    }


def test_package_set_is_exact_and_digest_locked() -> None:
    assert [package["slug"] for package in RUNBOOK.EXPECTED_PACKAGES] == [
        "hardkore-team",
        "copilot-prime",
        "benjii-prime",
    ]
    assert all(len(package["sha256"]) == 64 for package in RUNBOOK.EXPECTED_PACKAGES)


def test_registered_parameters_pass() -> None:
    assert RUNBOOK.validate_parameters(valid_parameters()) is None


def test_arbitrary_version_and_action_fail_closed() -> None:
    parameters = valid_parameters()
    parameters["version"] = "115.0.0"
    assert "version" in RUNBOOK.validate_parameters(parameters)
    parameters = valid_parameters()
    parameters["executionIntentObject"]["requestedAction"] = "PUBLISH_ANYTHING"
    assert "requestedAction" in RUNBOOK.validate_parameters(parameters)


def test_executor_registration_is_gated() -> None:
    source = (REPO / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(encoding="utf-8")
    assert "RB-BOB-MCP-AGENT-CATALOG-DEPLOY-001" in source
    assert "eligibleOnlyAfterArming: true" in source
    assert "executionIntentRequired: true" in source
    assert "setsCustomerVisible: true" in source