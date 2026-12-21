import importlib.util
import json
import shutil
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def runbook(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "koretradex_ingress_reconcile",
        ROOT / "Scripts/rb_koretradex_ingress_reconcile_001.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setenv("REPO_ROOT", str(ROOT))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "5e0c08a0-7835-48aa-a185-5a3674546011")
    monkeypatch.setattr(module, "run", Mock(side_effect=AssertionError("Unexpected cluster command")))
    return module


def parameters(module):
    return {
        "specSha256": module.sha256(ROOT / module.SPEC),
        "declaredIngressSha256": module.sha256(ROOT / module.DECLARED_SOURCE),
        "verificationOnly": True,
        "retireIngresses": [{"namespace": "default", "name": "korenet-koretradex"}],
    }


@pytest.mark.parametrize("mode", [True, False])
def test_competing_gitops_ingress_blocks_before_any_delete(runbook, monkeypatch, mode):
    payload = parameters(runbook)
    payload["verificationOnly"] = mode
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(payload))
    monkeypatch.setattr(runbook, "claimants", lambda host: [
        runbook.KEEP, *runbook.RETIRABLE,
        ("korenet", "korenet-akskoreneet-koretradex"),
    ])
    assert runbook.main() == 25
    runbook.run.assert_not_called()


@pytest.mark.parametrize("mode", [None, "false", 0])
def test_execution_mode_is_never_inferred(runbook, monkeypatch, mode):
    payload = parameters(runbook)
    payload["verificationOnly"] = mode
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(payload))
    assert runbook.main() == 22
    runbook.run.assert_not_called()


def test_gitops_target_cannot_be_requested(runbook, monkeypatch):
    payload = parameters(runbook)
    payload["retireIngresses"] = [
        {"namespace": "korenet", "name": "korenet-akskoreneet-koretradex"}
    ]
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(payload))
    assert runbook.main() == 11
    runbook.run.assert_not_called()


def test_duplicate_target_rejected(runbook, monkeypatch):
    payload = parameters(runbook)
    payload["retireIngresses"] *= 2
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(payload))
    assert runbook.main() == 23
    runbook.run.assert_not_called()


def test_discovery_error_does_not_mean_absence(runbook, monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters(runbook)))
    monkeypatch.setattr(runbook, "claimants", Mock(side_effect=RuntimeError("unreachable")))
    assert runbook.main() == 24
    runbook.run.assert_not_called()


def test_annotation_tracked_target_is_not_unmanaged(runbook, monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters(runbook)))
    monkeypatch.setattr(runbook, "claimants", lambda host: [runbook.KEEP, *runbook.RETIRABLE])
    monkeypatch.setattr(runbook, "get_ingress", lambda namespace, name: {
        "metadata": {"annotations": {"argocd.argoproj.io/tracking-id": "application:ingress"}},
        "spec": {"rules": [{"host": runbook.HOST}]},
    })
    assert runbook.main() == 26
    runbook.run.assert_not_called()


def test_chart_retires_only_the_duplicate_ingress():
    helm = shutil.which("helm")
    if helm is None:
        pytest.skip("Helm is required for render validation")
    chart = ROOT / "Infrastructure/helm/korenet-umbrella/charts/koretradex"
    production = yaml.safe_load(
        (ROOT / "Infrastructure/helm/korenet-umbrella/values-prod.yaml").read_text(encoding="utf-8")
    )["koretradex"]
    command = [
        helm, "template", "korenet-akskoreneet", str(chart), "--namespace", "korenet",
        "--set", f"serviceAccount.clientId={production['serviceAccount']['clientId']}",
        "--set", f"serviceBus.namespaceFqdn={production['serviceBus']['namespaceFqdn']}",
    ]
    before = list(yaml.safe_load_all(subprocess.run(
        [*command, "--set", "ingress.enabled=true"], check=True, capture_output=True, text=True
    ).stdout))
    after = list(yaml.safe_load_all(subprocess.run(
        command, check=True, capture_output=True, text=True
    ).stdout))
    retired = [document for document in before if document and document["kind"] == "Ingress"]
    assert len(retired) == 1
    assert retired[0]["metadata"]["name"] == "korenet-akskoreneet-koretradex"
    assert after == [document for document in before if document and document["kind"] != "Ingress"]
    assert {document["kind"] for document in after} >= {"Deployment", "Service"}


def test_dry_run_after_gitops_retirement_never_deletes(runbook, monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters(runbook)))
    declared = yaml.safe_load((ROOT / runbook.DECLARED_SOURCE).read_text(encoding="utf-8"))
    target = {"metadata": {}, "spec": {"rules": [{"host": runbook.HOST}]}}
    monkeypatch.setattr(runbook, "claimants", lambda host: [runbook.KEEP, *runbook.RETIRABLE])
    monkeypatch.setattr(runbook, "get_ingress", lambda namespace, name: (
        declared if (namespace, name) == runbook.KEEP else target
    ))
    monkeypatch.setattr(runbook, "backend_endpoint_count", lambda namespace, service: 1)
    command = Mock(return_value=subprocess.CompletedProcess([], 0, "", ""))
    monkeypatch.setattr(runbook, "run", command)
    assert runbook.main() == 0
    command.assert_called_once_with([
        "kubectl", "delete", "ingress", "korenet-koretradex", "-n", "default", "--dry-run=server"
    ])


def test_spec_and_receipt_agree_on_gitops_blocker():
    spec = yaml.safe_load((ROOT / "config/runbooks/RB-KORETRADEX-INGRESS-RECONCILE-001.yaml").read_text(encoding="utf-8"))
    receipt = json.loads((ROOT / "config/pipeline-project-trading-handoff-receipt.json").read_text(encoding="utf-8"))
    finding = next(item for item in receipt["adjacentFindings"] if item["id"] == "ADJ-001")
    assert spec["status"] == finding["runbookStatus"] == "BLOCKED_PENDING_GITOPS_RETIREMENT"
    assert spec["parameters"]["retireIngresses"]["exact"] == [
        {"namespace": "default", "name": "korenet-koretradex"}
    ]
    managed = next(item for item in spec["observedState"]["ingresses"] if item["namespace"] == "korenet")
    assert managed["managed"] is True
    assert managed["controller"] == "argocd/korenet-akskoreneet"


def test_rejected_release_is_not_replaced_with_pause_only_maintenance():
    spec = yaml.safe_load(
        (ROOT / "config/runbooks/RB-KORETRADEX-INGRESS-RECONCILE-001.yaml").read_text(
            encoding="utf-8"
        )
    )
    prerequisite = spec["gitopsPrerequisite"]
    assert prerequisite["candidateAssessment"]["status"] == (
        "REJECTED_FOR_FULL_APPLICATIONSET_RELEASE"
    )
    alternative = prerequisite["alternativeAssessment"]
    assert alternative["status"] == "NOT_A_DURABLE_INGRESS_RETIREMENT_PATH"
    assert alternative["executionAuthorizedByThisAssessment"] is False