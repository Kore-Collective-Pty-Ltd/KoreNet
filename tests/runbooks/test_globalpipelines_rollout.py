"""Offline tests for RB-GLOBALPIPELINES-ROLLOUT-001."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from Scripts import rb_globalpipelines_rollout_001 as rollout

RUNBOOK_ID = "RB-GLOBALPIPELINES-ROLLOUT-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
IMAGE = "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:" + "a" * 64


def invoke(repo_root: Path, params: dict, phrase: str = PHRASE):
    env = {
        **os.environ,
        "REPO_ROOT": str(repo_root),
        "KORENET_RUNBOOK_ID": RUNBOOK_ID,
        "KORENET_CORRELATION_ID": "00000000-0000-0000-0000-000000000001",
        "KORENET_CONFIRMATION_PHRASE": phrase,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
    }
    return subprocess.run(
        [sys.executable, "Scripts/rb_globalpipelines_rollout_001.py"],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_dry_run_validates_digest_and_manifest_without_kubectl():
    root = Path(__file__).resolve().parents[2]
    manifest = root / "deploy/k8s/globalpipelines/deployment.yaml"
    result = invoke(
        root,
        {
            "image": IMAGE,
            "manifestSha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
            "execute": False,
        },
    )
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["status"] == "COMPLETED"
    assert payload["mode"] == "DRY_RUN"
    assert payload["movesMoney"] is False


def test_rejects_floating_image():
    root = Path(__file__).resolve().parents[2]
    result = invoke(
        root,
        {
            "image": "korenetsacr.azurecr.io/korenet/globalpipelines:latest",
            "manifestSha256": "x",
        },
    )
    assert result.returncode == 5
    assert "immutable ACR digest" in result.stdout


def test_rejects_manifest_drift():
    root = Path(__file__).resolve().parents[2]
    result = invoke(root, {"image": IMAGE, "manifestSha256": "0" * 64})
    assert result.returncode == 7
    assert "Manifest SHA-256 mismatch" in result.stdout


def test_rejects_confirmation_phrase_mismatch():
    root = Path(__file__).resolve().parents[2]
    result = invoke(root, {"image": IMAGE, "manifestSha256": "0" * 64}, phrase="wrong")
    assert result.returncode == 3
    assert "Confirmation phrase mismatch" in result.stdout


@pytest.mark.parametrize("failure_stage", ["apply", "rollout", "readiness"])
@pytest.mark.parametrize("previously_existed", [False, True])
def test_failed_rollout_reverses_resource_changes(
    monkeypatch, capsys, failure_stage, previously_existed
):
    root = Path(__file__).resolve().parents[2]
    manifest = root / rollout.MANIFEST
    commands = []
    monkeypatch.setenv("REPO_ROOT", str(root))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "test-offline-rollout")
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "image": IMAGE,
                "manifestSha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
                "execute": True,
            }
        ),
    )

    def fake_run(args, timeout=600):
        commands.append(args)
        assert args[0] == "kubectl"
        if args[1] == "get":
            snapshot = json.dumps({"metadata": {"name": args[3]}})
            return subprocess.CompletedProcess(
                args, 0 if previously_existed else 1, snapshot, ""
            )
        if args[1] == "apply":
            source = Path(args[args.index("-f") + 1])
            if source.name == "rendered.yaml":
                documents = list(yaml.safe_load_all(source.read_text(encoding="utf-8")))
                deployment = next(
                    doc for doc in documents if doc["kind"] == "Deployment"
                )
                containers = deployment["spec"]["template"]["spec"]["containers"]
                target = next(
                    item for item in containers if item["name"] == rollout.DEPLOYMENT
                )
                assert target["image"] == IMAGE
                failed = failure_stage == "apply" and "--dry-run=server" not in args
                return subprocess.CompletedProcess(
                    args, int(failed), "", "apply failed" if failed else ""
                )
            assert source.is_file()
            return subprocess.CompletedProcess(args, 0, "", "")
        if args[1:3] == ["rollout", "status"]:
            failed = failure_stage == "rollout"
            return subprocess.CompletedProcess(
                args, int(failed), "", "rollout failed" if failed else ""
            )
        assert args[1] == "delete"
        assert not previously_existed
        return subprocess.CompletedProcess(args, 0, "", "")

    def fake_ready():
        assert failure_stage == "readiness"
        raise RuntimeError("readiness failed")

    monkeypatch.setattr(rollout, "run", fake_run)
    monkeypatch.setattr(rollout, "verify_ready", fake_ready)

    assert rollout.main() == 10
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "FAILED"
    assert payload["error"] == f"{failure_stage} failed"
    action = "restore" if previously_existed else "delete"
    assert payload["rollback"] == [
        f"{action} {kind}/{name}: 0" for kind, name in reversed(rollout.RESOURCES)
    ]
    for command, (kind, name) in zip(
        commands[-len(rollout.RESOURCES) :], reversed(rollout.RESOURCES), strict=True
    ):
        if previously_existed:
            assert command[:3] == ["kubectl", "apply", "-f"]
            assert Path(command[3]).name == f"{kind}-{name}.json"
        else:
            assert command == [
                "kubectl",
                "delete",
                kind,
                name,
                "-n",
                rollout.NAMESPACE,
                "--ignore-not-found=true",
            ]
