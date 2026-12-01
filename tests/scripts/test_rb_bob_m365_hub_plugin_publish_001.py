from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from zipfile import ZipFile

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "rb_bob_m365_hub_plugin_publish_001.py"
SPEC = importlib.util.spec_from_file_location("bob_m365_hub_publish", SCRIPT)
assert SPEC and SPEC.loader
RUNBOOK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNBOOK)


def valid_parameters() -> dict:
    return {
        "slug": RUNBOOK.EXPECTED_SLUG,
        "version": RUNBOOK.EXPECTED_VERSION,
        "externalId": RUNBOOK.EXPECTED_EXTERNAL_ID,
        "teamsAppId": RUNBOOK.EXPECTED_TEAMS_APP_ID,
        "zipSha256": RUNBOOK.EXPECTED_ZIP_SHA256,
        "teamName": RUNBOOK.EXPECTED_TEAM_NAME,
        "install": True,
        "execute": True,
        "executionFlag": True,
        "executionIntentObject": {
            "runbookId": RUNBOOK.RUNBOOK_ID,
            "requestedAction": RUNBOOK.EXPECTED_ACTION,
            "zipSha256": RUNBOOK.EXPECTED_ZIP_SHA256,
        },
    }


def package_path() -> Path:
    return (
        REPO
        / "MSTeamsNotification.Module"
        / "TeamsAgentManifests"
        / "production_zips"
        / f"{RUNBOOK.EXPECTED_SLUG}-copilot-manifest-v{RUNBOOK.EXPECTED_VERSION}.zip"
    )


def test_registered_parameters_and_package_pass() -> None:
    assert RUNBOOK.validate_parameters(valid_parameters()) is None
    assert RUNBOOK.validate_package(package_path()) is None


def test_arbitrary_version_digest_and_action_fail_closed() -> None:
    other_version = f"{int(RUNBOOK.EXPECTED_VERSION.split('.')[0]) + 1}.0.0"
    for key, value in (("version", other_version), ("zipSha256", "0" * 64)):
        parameters = valid_parameters()
        parameters[key] = value
        assert key in RUNBOOK.validate_parameters(parameters)
    parameters = valid_parameters()
    parameters["executionIntentObject"]["requestedAction"] = "PUBLISH_ANYTHING"
    assert "requestedAction" in RUNBOOK.validate_parameters(parameters)


def test_executor_registration_and_app_only_publisher_are_bound() -> None:
    index = (REPO / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (REPO / "Tools" / "runbook-executor" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    payload = (
        (REPO / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    dockerignore = (REPO / ".dockerignore").read_text(encoding="utf-8")
    source = SCRIPT.read_text(encoding="utf-8")
    package_name = package_path().name
    package_relative = (
        f"MSTeamsNotification.Module/TeamsAgentManifests/production_zips/{package_name}"
    )
    assert RUNBOOK.RUNBOOK_ID in index
    assert "rb_bob_m365_hub_plugin_publish_001.py" in index
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    assert f"Scripts/{SCRIPT.name}|Scripts/{SCRIPT.name}" in payload
    assert "DefaultAzureCredential" in source
    assert RUNBOOK.PUBLISHER_APP_ID_SECRET in source
    assert RUNBOOK.PUBLISHER_CLIENT_SECRET in source
    assert "fleet-deploy-refresh.dat" not in source
    assert "subprocess" not in source
    assert f"{package_relative}|{package_relative}" in payload
    assert f"!{package_relative}" in dockerignore


def test_package_exposes_all_governed_operations_to_m365() -> None:
    assert RUNBOOK.validate_package(package_path()) is None
    with ZipFile(package_path()) as archive:
        plugin = json.loads(archive.read("korenet-tools-plugin.json"))
        openapi = json.loads(archive.read("korenet-tools-openapi.json"))

    operations = {
        operation["operationId"]
        for path_item in openapi["paths"].values()
        for operation in path_item.values()
        if "operationId" in operation
    }
    functions = {function["name"] for function in plugin["functions"]}
    runtime_bindings = set(plugin["runtimes"][0]["run_for_functions"])
    required_operations = {
        "requestRunbookRegistration",
        "requestBoardQuorumApproval",
        "requestSovereignSignature",
        "requestTeamsApproval",
        "writeSharePointDocument",
    }
    assert plugin["namespace"] == "KoreNetTools"
    assert operations == functions == runtime_bindings
    assert len(operations) == 65
    assert {
        "getPipelineProject",
        "getPnrGoLiveStatus",
        "prepareApprovalEnvelopeSigningRequest",
        *required_operations,
    } <= operations
    registration = next(
        function
        for function in plugin["functions"]
        if function["name"] == "requestRunbookRegistration"
    )
    assert registration["capabilities"]["security_info"]["data_handling"] == [
        "ResourceStateUpdate"
    ]
    assert registration["capabilities"]["confirmation"]["type"] == "AdaptiveCard"


def test_published_version_detection_is_fail_closed() -> None:
    assert RUNBOOK._version_is_published(
        {
            "appDefinitions": [
                {
                    "version": RUNBOOK.EXPECTED_VERSION,
                    "publishingState": "published",
                }
            ]
        }
    )
    assert not RUNBOOK._version_is_published(
        {
            "appDefinitions": [
                {
                    "version": RUNBOOK.EXPECTED_VERSION,
                    "publishingState": "submitted",
                }
            ]
        }
    )
