from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "Scripts" / "rb_omegafinal_product_fabric_deploy_001.py"
SPEC = (
    REPO_ROOT / "config" / "runbooks" / "RB-OMEGAFINAL-PRODUCT-FABRIC-DEPLOY-001.yaml"
)


def _load():
    spec = importlib.util.spec_from_file_location("product_fabric_deploy", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runbook = _load()
SOURCE_COMMIT = "a" * 40
CONTRACT_SHA256 = runbook.sha256((REPO_ROOT / runbook.CONTRACT_PATH).read_bytes())


def _parameters(execute: bool = True):
    return {
        "sourceCommit": SOURCE_COMMIT,
        "contractSha256": CONTRACT_SHA256,
        "execute": execute,
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": "DEPLOY_OMEGAFINAL_PRODUCT_FABRIC_CONFIGMAP",
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
    }


def _configmap(payload: str, uid: str = "uid-1"):
    return {
        "metadata": {"uid": uid},
        "immutable": True,
        "data": {runbook.CONTRACT_KEY: payload},
    }


def test_dry_run_is_non_mutating(monkeypatch, capsys) -> None:
    calls = []

    def fake_run(args):
        calls.append(args)
        if "get" in args:
            return runbook.subprocess.CompletedProcess(args, 1, "", "NotFound")
        return runbook.subprocess.CompletedProcess(args, 0, "configmap/test", "")

    monkeypatch.setattr(runbook, "run", fake_run)
    monkeypatch.setenv("REPO_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("KORENET_IMAGE_SOURCE_SHA", SOURCE_COMMIT)
    assert runbook.execute(_parameters(False), "corr") == 0
    assert any("--dry-run=server" in call for call in calls)
    assert not any("delete" in call for call in calls)
    assert '"mode": "DRY_RUN"' in capsys.readouterr().out


def test_create_verifies_exact_immutable_payload(monkeypatch, capsys) -> None:
    payload = (REPO_ROOT / runbook.CONTRACT_PATH).read_text(encoding="utf-8")
    observations = iter([None, _configmap(payload)])
    monkeypatch.setattr(runbook, "get_configmap", lambda: next(observations))
    monkeypatch.setattr(
        runbook,
        "run",
        lambda args: runbook.subprocess.CompletedProcess(
            args, 0, '{"metadata":{"uid":"uid-1"}}', ""
        ),
    )
    monkeypatch.setenv("REPO_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("KORENET_IMAGE_SOURCE_SHA", SOURCE_COMMIT)
    assert runbook.execute(_parameters(), "corr") == 0
    assert '"mode": "APPLIED"' in capsys.readouterr().out


def test_create_uses_structured_immutable_manifest(monkeypatch) -> None:
    payload = (REPO_ROOT / runbook.CONTRACT_PATH).read_text(encoding="utf-8")
    captured = {}

    def fake_run(args):
        if "--dry-run=server" not in args:
            manifest_path = Path(args[args.index("-f") + 1])
            captured.update(json.loads(manifest_path.read_text(encoding="utf-8")))
        return runbook.subprocess.CompletedProcess(
            args, 0, '{"metadata":{"uid":"uid-1"}}', ""
        )

    observations = iter([None, _configmap(payload)])
    monkeypatch.setattr(runbook, "get_configmap", lambda: next(observations))
    monkeypatch.setattr(runbook, "run", fake_run)
    monkeypatch.setenv("REPO_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("KORENET_IMAGE_SOURCE_SHA", SOURCE_COMMIT)

    assert runbook.execute(_parameters(), "corr") == 0
    assert captured["immutable"] is True
    assert captured["metadata"]["namespace"] == "default"
    assert captured["metadata"]["annotations"] == {
        "korenet.io/source-commit": SOURCE_COMMIT,
        "korenet.io/contract-sha256": CONTRACT_SHA256,
    }
    assert captured["data"][runbook.CONTRACT_KEY] == payload


def test_existing_different_payload_fails_closed(monkeypatch) -> None:
    monkeypatch.setattr(runbook, "get_configmap", lambda: _configmap("{}"))
    monkeypatch.setenv("REPO_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("KORENET_IMAGE_SOURCE_SHA", SOURCE_COMMIT)
    with pytest.raises(runbook.RunbookError, match="SHA-256"):
        runbook.execute(_parameters(), "corr")


def test_contract_invariants_and_registration_are_explicit() -> None:
    payload = (REPO_ROOT / runbook.CONTRACT_PATH).read_bytes()
    document = runbook.validate_contract(payload, CONTRACT_SHA256)
    assert len(document["sharedIntegration"]["controlGraph"]["routes"]) == 14
    source = (REPO_ROOT / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (REPO_ROOT / "Tools" / "runbook-executor" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    assert runbook.RUNBOOK_ID in source
    assert "eligibleOnlyAfterArming: true" in source
    assert "executionIntentRequired: true" in source
    payload_manifest = (
        (REPO_ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert "COPY payload-context/ /context/" in dockerfile
    script_path = f"Scripts/{runbook.SCRIPT.name}"
    contract_path = runbook.CONTRACT_PATH.as_posix()
    assert f"{script_path}|{script_path}" in payload_manifest
    assert f"{contract_path}|{contract_path}" in payload_manifest
    assert runbook.CONFIRMATION in SPEC.read_text(encoding="utf-8")


def test_duplicate_or_incomplete_control_routes_fail_closed() -> None:
    payload = (REPO_ROOT / runbook.CONTRACT_PATH).read_bytes()
    document = runbook.json.loads(payload)
    document["sharedIntegration"]["controlGraph"]["routes"].append(
        document["sharedIntegration"]["controlGraph"]["routes"][0]
    )
    duplicate_payload = runbook.json.dumps(document).encode("utf-8")
    with pytest.raises(runbook.RunbookError, match="control graph"):
        runbook.validate_contract(duplicate_payload, runbook.sha256(duplicate_payload))

    document["sharedIntegration"]["controlGraph"]["routes"] = document[
        "sharedIntegration"
    ]["controlGraph"]["routes"][:-1]
    document["sharedIntegration"]["controlGraph"]["routes"][0]["gateway"] = ""
    incomplete_payload = runbook.json.dumps(document).encode("utf-8")
    with pytest.raises(runbook.RunbookError, match="control graph"):
        runbook.validate_contract(
            incomplete_payload, runbook.sha256(incomplete_payload)
        )


def test_post_create_failure_rolls_back_only_created_uid(monkeypatch) -> None:
    payload = (REPO_ROOT / runbook.CONTRACT_PATH).read_text(encoding="utf-8")
    observations = iter([None, _configmap("{}", "uid-1")])
    calls = []

    def fake_run(args):
        calls.append(args)
        return runbook.subprocess.CompletedProcess(
            args, 0, '{"metadata":{"uid":"uid-1"}}', ""
        )

    monkeypatch.setattr(runbook, "get_configmap", lambda: next(observations))
    monkeypatch.setattr(runbook, "run", fake_run)
    monkeypatch.setenv("REPO_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("KORENET_IMAGE_SOURCE_SHA", SOURCE_COMMIT)

    with pytest.raises(runbook.RunbookError, match="SHA-256"):
        runbook.execute(_parameters(), "corr")

    assert any(
        "delete" in call and "--preconditions=uid=uid-1" in call for call in calls
    )


def test_rollback_failure_is_reported(monkeypatch) -> None:
    observations = iter([None, _configmap("{}", "uid-1")])

    def fake_run(args):
        if "delete" in args:
            return runbook.subprocess.CompletedProcess(args, 1, "", "denied")
        return runbook.subprocess.CompletedProcess(
            args, 0, '{"metadata":{"uid":"uid-1"}}', ""
        )

    monkeypatch.setattr(runbook, "get_configmap", lambda: next(observations))
    monkeypatch.setattr(runbook, "run", fake_run)
    monkeypatch.setenv("REPO_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("KORENET_IMAGE_SOURCE_SHA", SOURCE_COMMIT)

    with pytest.raises(runbook.RunbookError, match="rollback failed: denied"):
        runbook.execute(_parameters(), "corr")


def test_source_provenance_and_hash_mismatch_fail_closed(monkeypatch) -> None:
    monkeypatch.setenv("REPO_ROOT", str(REPO_ROOT))
    monkeypatch.delenv("KORENET_IMAGE_SOURCE_SHA", raising=False)
    with pytest.raises(runbook.RunbookError, match="provenance is unavailable"):
        runbook.execute(_parameters(False), "corr")

    monkeypatch.setenv("KORENET_IMAGE_SOURCE_SHA", "b" * 40)
    with pytest.raises(runbook.RunbookError, match="does not match"):
        runbook.execute(_parameters(False), "corr")

    monkeypatch.setenv("KORENET_IMAGE_SOURCE_SHA", SOURCE_COMMIT)
    parameters = _parameters(False)
    parameters["contractSha256"] = "0" * 64
    with pytest.raises(runbook.RunbookError, match="approval-bound payload"):
        runbook.execute(parameters, "corr")
