"""Offline tests for RB-KOREVAULTS-ROLLOUT-001."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RUNBOOK_ID = "RB-KOREVAULTS-ROLLOUT-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
IMAGE = "korenetsacr.azurecr.io/mcp/korevaults@sha256:" + "a" * 64
INTENT = {
    "runbookId": RUNBOOK_ID,
    "requestedAction": "ROLLOUT_KOREVAULTS_MCP_IMMUTABLE_DIGEST",
    "movesMoney": False,
}
MANIFEST_PARAMETERS = {
    "certificateSha256": "certificate.yaml",
    "deploymentSha256": "deployment.yaml",
    "serviceSha256": "service.yaml",
    "ingressSha256": "ingress.yaml",
}


def parameters(root: Path) -> dict[str, object]:
    directory = root / "deploy/k8s/mcp-korevaults"
    values: dict[str, object] = {
        "image": IMAGE,
        "executionIntentObject": INTENT,
        "execute": False,
    }
    for parameter, filename in MANIFEST_PARAMETERS.items():
        values[parameter] = hashlib.sha256(
            (directory / filename).read_bytes()
        ).hexdigest()
    return values


def invoke(repo_root: Path, params: dict[str, object], phrase: str = PHRASE):
    env = {
        **os.environ,
        "REPO_ROOT": str(repo_root),
        "KORENET_RUNBOOK_ID": RUNBOOK_ID,
        "KORENET_CORRELATION_ID": "00000000-0000-4000-8000-000000000001",
        "KORENET_CONFIRMATION_PHRASE": phrase,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
    }
    return subprocess.run(
        [sys.executable, "Scripts/rb_korevaults_rollout_001.py"],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def load_runbook():
    script = (
        Path(__file__).resolve().parents[2] / "Scripts/rb_korevaults_rollout_001.py"
    )
    spec = importlib.util.spec_from_file_location("korevaults_rollout", script)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_dry_run_validates_all_hashes_and_preserves_two_replicas(
    monkeypatch,
) -> None:
    root = Path(__file__).resolve().parents[2]
    runbook = load_runbook()
    params = parameters(root)
    monkeypatch.setenv("REPO_ROOT", str(root))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "00000000-0000-4000-8000-000000000001")
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", PHRASE)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(params))
    calls: list[list[str]] = []

    def fake_run(args: list[str], timeout: int = 600):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "validated", "")

    monkeypatch.setattr(runbook, "run", fake_run)
    emitted: list[dict[str, object]] = []
    monkeypatch.setattr(
        runbook,
        "emit",
        lambda status, correlation_id, reason, **extra: emitted.append(
            {"status": status, "reason": reason, **extra}
        ),
    )

    assert runbook.main() == 0

    payload = emitted[-1]
    assert payload["status"] == "COMPLETED"
    assert payload["mode"] == "DRY_RUN"
    assert payload["plan"]["replicas"] == 2
    assert set(payload["plan"]["manifestSha256"]) == set(MANIFEST_PARAMETERS)
    assert any("--dry-run=server" in call for call in calls)
    assert any("--force-conflicts" in call for call in calls)


def test_rejects_floating_image() -> None:
    root = Path(__file__).resolve().parents[2]
    params = parameters(root)
    params["image"] = "korenetsacr.azurecr.io/mcp/korevaults:latest"

    result = invoke(root, params)

    assert result.returncode == 5
    assert "immutable KoreVaults ACR digest" in result.stdout


def test_rejects_any_manifest_drift() -> None:
    root = Path(__file__).resolve().parents[2]
    params = parameters(root)
    params["serviceSha256"] = "0" * 64

    result = invoke(root, params)

    assert result.returncode == 8
    assert "service.yaml" in result.stdout


def test_rollback_restores_existing_and_deletes_new_resources(
    tmp_path, monkeypatch
) -> None:
    runbook = load_runbook()
    existed = {
        resource: index % 2 == 0 for index, resource in enumerate(runbook.RESOURCES)
    }
    for resource, was_present in existed.items():
        if was_present:
            (tmp_path / f"{resource[0]}-{resource[1]}.json").write_text(
                "{}", encoding="utf-8"
            )
    calls: list[list[str]] = []

    def fake_run(args: list[str], timeout: int = 600):
        calls.append(args)
        stdout = ""
        if len(args) > 3 and args[1] == "get":
            resource = (args[2], args[3])
            if existed[resource]:
                stdout = "{}"
        return subprocess.CompletedProcess(args, 0, stdout, "")

    monkeypatch.setattr(runbook, "run", fake_run)

    outcomes, succeeded = runbook.rollback(tmp_path, existed)

    assert succeeded is True
    assert len(outcomes) > len(runbook.RESOURCES)
    assert any("apply" in call and "--server-side" in call for call in calls)
    assert any("delete" in call and "--ignore-not-found=true" in call for call in calls)


def test_rollback_failure_is_reported(tmp_path, monkeypatch) -> None:
    runbook = load_runbook()
    existed = {resource: False for resource in runbook.RESOURCES}

    def failed_delete(args: list[str], timeout: int = 600):
        return subprocess.CompletedProcess(args, 1, "", "forbidden")

    monkeypatch.setattr(runbook, "run", failed_delete)

    outcomes, succeeded = runbook.rollback(tmp_path, existed)

    assert succeeded is False
    assert any("forbidden" in outcome for outcome in outcomes)


def test_rollback_rejects_restored_spec_drift(tmp_path, monkeypatch) -> None:
    runbook = load_runbook()
    existed = {resource: True for resource in runbook.RESOURCES}
    for resource in runbook.RESOURCES:
        (tmp_path / f"{resource[0]}-{resource[1]}.json").write_text(
            '{"apiVersion":"v1","spec":{"expected":true}}', encoding="utf-8"
        )

    def drifted_get(args: list[str], timeout: int = 600):
        if len(args) > 3 and args[1] == "get":
            return subprocess.CompletedProcess(
                args, 0, '{"apiVersion":"v1","spec":{"expected":false}}', ""
            )
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(runbook, "run", drifted_get)

    outcomes, succeeded = runbook.rollback(tmp_path, existed)

    assert succeeded is False
    assert any("spec: failed" in outcome for outcome in outcomes)


def test_snapshot_query_failure_is_not_treated_as_absent(tmp_path, monkeypatch) -> None:
    runbook = load_runbook()

    def failed_run(args: list[str], timeout: int = 600):
        return subprocess.CompletedProcess(args, 1, "", "forbidden")

    monkeypatch.setattr(runbook, "run", failed_run)

    with pytest.raises(RuntimeError, match="Snapshot query failed"):
        runbook.snapshot_resources(tmp_path)


def test_readyz_verifier_requires_the_security_contract() -> None:
    source = (
        Path(__file__).resolve().parents[2] / "Scripts/rb_korevaults_rollout_001.py"
    ).read_text(encoding="utf-8")

    assert 'payload.get("status") == "ready"' in source
    assert 'payload.get("security", {}).get("ready") is True' in source
    assert 'payload.get("ready") is True' not in source


def test_endpoint_verification_waits_for_two_ready_addresses(monkeypatch) -> None:
    runbook = load_runbook()
    responses = iter(
        [
            {"subsets": [{"addresses": [{"ip": "10.0.0.1"}]}]},
            {"subsets": [{"addresses": [{"ip": "10.0.0.1"}, {"ip": "10.0.0.2"}]}]},
        ]
    )
    monkeypatch.setattr(
        runbook,
        "run",
        lambda args, timeout=600: subprocess.CompletedProcess(
            args, 0, json.dumps(next(responses)), ""
        ),
    )
    monkeypatch.setattr(runbook.time, "sleep", lambda _seconds: None)

    assert runbook.verify_endpoints()["readyAddresses"] == 2


def test_deployment_verification_rejects_wrong_image(monkeypatch) -> None:
    runbook = load_runbook()
    deployment = {
        "spec": {
            "replicas": 2,
            "template": {
                "spec": {
                    "containers": [
                        {
                            "name": runbook.DEPLOYMENT,
                            "image": "wrong/image@sha256:" + "b" * 64,
                        }
                    ]
                }
            },
        },
        "status": {"readyReplicas": 2, "availableReplicas": 2, "updatedReplicas": 2},
    }
    monkeypatch.setattr(
        runbook,
        "run",
        lambda args, timeout=600: subprocess.CompletedProcess(
            args, 0, json.dumps(deployment), ""
        ),
    )

    with pytest.raises(RuntimeError, match="approved digest"):
        runbook.verify_deployment(IMAGE)
