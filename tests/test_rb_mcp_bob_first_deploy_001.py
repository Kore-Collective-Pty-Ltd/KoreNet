from __future__ import annotations

import json
from pathlib import Path

from Scripts import rb_mcp_bob_first_deploy_001 as runbook

ROOT = Path(__file__).resolve().parents[1]
CORRELATION_ID = "11111111-1111-4111-8111-111111111111"


def parameters(**overrides: object) -> dict[str, object]:
    result: dict[str, object] = {
        "sourceSha": "a" * 40,
        "manifestSha256": "b" * 64,
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": "DEPLOY_MCP_BOB_FIRST_RELEASE",
            "movesMoney": False,
        },
        "execute": False,
    }
    result.update(overrides)
    return result


def configure(monkeypatch, value: dict[str, object]) -> None:
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION_ID)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(value))


def test_dry_run_accepts_exact_fixed_package(monkeypatch):
    configure(monkeypatch, parameters())
    assert runbook.main() == 0


def test_rejects_unknown_parameter(monkeypatch):
    configure(monkeypatch, parameters(arbitraryManifest="evil.yaml"))
    assert runbook.main() == 5


def test_rejects_wrong_intent(monkeypatch):
    configure(
        monkeypatch, parameters(executionIntentObject={"runbookId": runbook.RUNBOOK_ID})
    )
    assert runbook.main() == 6


def test_confirmation_phrase_is_mandatory(monkeypatch):
    configure(monkeypatch, parameters())
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "wrong")
    assert runbook.main() == 3


def test_manifest_and_workflow_are_fixed_and_fail_closed():
    deployment = (ROOT / "deploy/k8s/mcp-bob/deployment.yaml").read_text(
        encoding="utf-8"
    )
    workflow = (ROOT / ".github/workflows/mcp-bob-first-deploy.yml").read_text(
        encoding="utf-8"
    )
    assert (
        "mcp/bob@sha256:8df77cecd40512ca1216ce6a38f46ec6b054f04dea5a27936a7f69f67d2fc9f2"
        in deployment
    )
    assert (
        "EXPECTED_IMAGE: korenetsacr.azurecr.io/mcp/bob@sha256:8df77cecd40512ca1216ce6a38f46ec6b054f04dea5a27936a7f69f67d2fc9f2"
        in workflow
    )
    assert 'auth-tls-verify-client: "on"' in (
        ROOT / "deploy/k8s/mcp-bob/ingress.yaml"
    ).read_text(encoding="utf-8")
    for required in [
        "Verify PNR",
        "rollback",
        "rollout status",
        "bob_listVerificationTools",
        "azure/login@v2",
    ]:
        assert required in workflow
    assert (
        "AZURE_CONFIG_DIR: ${{ github.workspace }}/.azure-${{ github.run_id }}-${{ github.run_attempt }}"
        in workflow
    )
