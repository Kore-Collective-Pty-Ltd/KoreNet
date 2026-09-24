from __future__ import annotations

import json
from pathlib import Path

from Scripts import rb_ado_mcp_fleet_pipeline_setup_001 as runbook


class Token:
    token = "test-token"


class Credential:
    def get_token(self, scope: str) -> Token:
        assert scope == runbook.ADO_SCOPE
        return Token()


def configure(monkeypatch, *, execute: bool) -> None:
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "corr-test")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps({"execute": execute}))


def definition(pipeline_id: int = 12) -> dict:
    return {
        "id": pipeline_id,
        "name": runbook.PIPELINE_NAME,
        "process": {"yamlFilename": runbook.YAML_PATH},
        "repository": {
            "name": runbook.REPOSITORY_NAME,
            "url": runbook.REPOSITORY_URL,
            "type": "GitHub",
            "defaultBranch": "main",
            "properties": {"connectedServiceId": runbook.GITHUB_SERVICE_CONNECTION_ID},
        },
    }


def test_dry_run_performs_no_azure_call(monkeypatch):
    configure(monkeypatch, execute=False)
    monkeypatch.setattr(runbook, "api_request", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not call API")))
    assert runbook.main() == 0


def test_confirmation_phrase_is_required(monkeypatch):
    configure(monkeypatch, execute=False)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "wrong")
    assert runbook.main() == 3


def test_existing_matching_pipeline_is_idempotent(monkeypatch):
    configure(monkeypatch, execute=True)
    monkeypatch.setattr(runbook, "DefaultAzureCredential", lambda: Credential())
    monkeypatch.setattr(runbook, "api_request", lambda method, path, token, body=None: {"value": [{"id": 12}]} if method == "GET" and "definitions?" in path else definition())
    assert runbook.main() == 0


def test_existing_conflicting_pipeline_is_rejected(monkeypatch):
    configure(monkeypatch, execute=True)
    monkeypatch.setattr(runbook, "DefaultAzureCredential", lambda: Credential())
    conflict = definition()
    conflict["process"]["yamlFilename"] = "wrong.yml"
    monkeypatch.setattr(runbook, "api_request", lambda method, path, token, body=None: {"value": [{"id": 12}]} if "definitions?" in path else conflict)
    assert runbook.main() == 6


def test_creates_fixed_pipeline_when_absent(monkeypatch):
    configure(monkeypatch, execute=True)
    monkeypatch.setattr(runbook, "DefaultAzureCredential", lambda: Credential())
    calls: list[tuple[str, str, dict | None]] = []

    def request(method: str, path: str, token: str, body: dict | None = None) -> dict:
        calls.append((method, path, body))
        return {"value": []} if method == "GET" else definition(13)

    monkeypatch.setattr(runbook, "api_request", request)
    assert runbook.main() == 0
    assert calls[-1][0] == "POST"
    assert calls[-1][2]["name"] == runbook.PIPELINE_NAME
    assert calls[-1][2]["process"]["yamlFilename"] == runbook.YAML_PATH
    repository = calls[-1][2]["repository"]
    assert repository["type"] == "GitHub"
    assert repository["name"] == runbook.REPOSITORY_NAME
    assert repository["url"] == runbook.REPOSITORY_URL
    assert repository["properties"]["connectedServiceId"] == runbook.GITHUB_SERVICE_CONNECTION_ID


def test_pipeline_yaml_only_checks_out_bound_github_self_repository():
    pipeline = (Path(__file__).parents[1] / runbook.YAML_PATH).read_text(encoding="utf-8")
    assert "Source of truth: GitHub Kore-Collective-Pty-Ltd/KoreNet" in pipeline
    assert "checkout: self" in pipeline
    assert "azureReposGit" not in pipeline
    assert "KoreNet/_git" not in pipeline
    assert "resources:\n  repositories:" not in pipeline


def test_pipeline_supports_validated_executor_only_bootstrap():
    pipeline = (Path(__file__).parents[1] / runbook.YAML_PATH).read_text(encoding="utf-8")
    assert 'default: \'all\'' in pipeline
    assert 'Unknown MCP server: ${SERVER}' in pipeline
    assert 'Duplicate MCP server: ${SERVER}' in pipeline
    assert 'EXPECTED_COUNT="${#SERVERS[@]}"' in pipeline
    assert 'test "${BUILT}" -eq "${EXPECTED_COUNT}"' in pipeline
    assert "expected_count = int(os.environ['EXPECTED_COUNT'])" in pipeline