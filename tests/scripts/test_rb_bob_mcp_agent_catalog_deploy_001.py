from __future__ import annotations

import importlib.util
import json
import re
import urllib.error
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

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
    dockerignore = (REPO / ".dockerignore").read_text(encoding="utf-8")
    dockerfile = (REPO / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    payload_manifest = (
        REPO / "Tools/runbook-executor/runtime-payload-manifest.txt"
    ).read_text(encoding="utf-8")
    payload_entries = set(payload_manifest.splitlines())
    for package in RUNBOOK.EXPECTED_PACKAGES:
        package_path = RUNBOOK.validate_package(REPO, package)
        relative = package_path.relative_to(REPO).as_posix()
        assert "!" + relative in dockerignore
        assert f"{relative}|{relative}" in payload_entries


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
    source = (REPO / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    registration = re.search(
        r"runbookId: 'RB-BOB-MCP-AGENT-CATALOG-DEPLOY-001',.*?\n  },", source, re.S
    ).group()
    assert "eligibleOnlyAfterArming: true" in registration
    assert "executionIntentRequired: true" in registration
    assert "setsCustomerVisible: true" in registration
    assert (
        "parseBooleanEnv('RUNBOOK_DISABLE_BOB_MCP_AGENT_CATALOG_DEPLOY_001', true)"
        in registration
    )


@pytest.mark.parametrize(
    "scenario",
    [
        "new",
        "existing",
        "conflict",
        "unpublished",
        "uninstalled",
        "downgrade",
        "ambiguous-team",
        "incomplete-list",
    ],
)
def test_verified_graph_publication(monkeypatch, scenario):
    package = RUNBOOK.EXPECTED_PACKAGES[0]
    zip_path = RUNBOOK.validate_package(REPO, package)
    expected_bytes = zip_path.read_bytes()
    calls = []
    state = {
        "published": scenario in {"existing", "downgrade"},
        "installed": scenario == "existing",
    }
    root = "https://graph.microsoft.com/v1.0"
    newer_version = f"{int(RUNBOOK.EXPECTED_VERSION.split('.')[0]) + 1}.0.0"

    def request(url, *, token=None, method="GET", body=None, content_type=None):
        assert url.startswith(root)
        assert token == "test-only-not-a-token"
        calls.append((method, url, body))
        if "/groups?" in url:
            team = {
                "id": "test-team",
                "displayName": RUNBOOK.EXPECTED_TEAM_NAME,
                "resourceProvisioningOptions": ["Team"],
            }
            return 200, {
                "value": [team, team] if scenario == "ambiguous-team" else [team]
            }
        if "/teams/test-team/installedApps" in url:
            if method == "POST":
                assert (
                    json.loads(body)["teamsApp@odata.bind"]
                    == root + "/appCatalogs/teamsApps/test-app"
                )
                state["installed"] = scenario != "uninstalled"
                return 201, {}
            return 200, {
                "value": (
                    [{"teamsApp": {"id": "test-app"}}] if state["installed"] else []
                )
            }
        if method == "GET":
            app = {
                "id": "test-app",
                "externalId": package["externalId"],
                "appDefinitions": [
                    {
                        "version": (
                            newer_version
                            if scenario == "downgrade"
                            else RUNBOOK.EXPECTED_VERSION
                        ),
                        "publishingState": "published",
                    }
                ],
            }
            response = {"value": [app] if state["published"] else []}
            if scenario == "incomplete-list":
                response["@odata.nextLink"] = root + "/more"
            return 200, response
        assert body == expected_bytes
        assert content_type == "application/zip"
        state["published"] = scenario != "unpublished"
        if scenario == "conflict":
            raise urllib.error.HTTPError(url, 409, "conflict", {}, None)
        return 201, {}

    transport = SimpleNamespace(
        DefaultAzureCredential=lambda: nullcontext(object()),
        _get_graph_token=lambda credential: "test-only-not-a-token",
        _request_json=request,
    )
    monkeypatch.setattr(RUNBOOK, "_publisher_module", lambda: transport)
    if scenario in {
        "unpublished",
        "uninstalled",
        "downgrade",
        "ambiguous-team",
        "incomplete-list",
    }:
        with pytest.raises(RuntimeError):
            RUNBOOK.publish_packages([(package, zip_path)])
    else:
        assert RUNBOOK.publish_packages([(package, zip_path)]) == [package["slug"]]
    writes = [call for call in calls if call[0] == "POST"]
    if scenario in {"existing", "downgrade", "ambiguous-team", "incomplete-list"}:
        assert writes == []
    if scenario == "unpublished":
        assert len(writes) == 1


def test_package_mutation_rejected_before_authentication(monkeypatch, tmp_path):
    package = RUNBOOK.EXPECTED_PACKAGES[0]
    path = tmp_path / "mutated.zip"
    path.write_bytes(b"changed package")
    monkeypatch.setattr(
        RUNBOOK,
        "_publisher_module",
        lambda: pytest.fail("Authentication must not start"),
    )
    with pytest.raises(ValueError, match="changed"):
        RUNBOOK.publish_packages([(package, path)])
