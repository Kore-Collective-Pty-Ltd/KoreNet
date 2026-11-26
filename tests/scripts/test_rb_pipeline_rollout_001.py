from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from unittest.mock import Mock

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "rb_pipeline_rollout_001.py"
SPEC = importlib.util.spec_from_file_location("pipeline_rollout", SCRIPT)
assert SPEC and SPEC.loader
RUNBOOK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNBOOK)


def completed(returncode: int = 0, stdout: str = "", stderr: str = "") -> Mock:
    return Mock(returncode=returncode, stdout=stdout, stderr=stderr)


def deployment(name: str, image: str, ready: int = 2) -> str:
    return json.dumps(
        {
            "metadata": {"name": name},
            "spec": {
                "replicas": 2,
                "template": {"spec": {"containers": [{"name": name, "image": image}]}},
            },
            "status": {
                "updatedReplicas": ready,
                "readyReplicas": ready,
                "availableReplicas": ready,
            },
        }
    )


def test_artifacts_and_live_parameters_are_exact(monkeypatch) -> None:
    assert RUNBOOK.validate_artifacts(REPO) is None
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "execute": True,
                "executionFlag": True,
                "executionIntentObject": {
                    "runbookId": RUNBOOK.RUNBOOK_ID,
                    "requestedAction": "ROLLOUT_KORE_FINANCIAL_PIPELINE_20260725",
                },
            }
        ),
    )
    params, error = RUNBOOK.parse_parameters()
    assert error is None and params["execute"] is True
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps({"execute": True}))
    assert "executionFlag" in RUNBOOK.parse_parameters()[1]


def test_shadow_runs_server_dry_run_without_mutation(monkeypatch, capsys) -> None:
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RUNBOOK.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", RUNBOOK.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "corr-shadow")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", "{}")
    calls: list[list[str]] = []

    def fake_run(args, timeout=360):
        calls.append(args)
        if args[:3] == ["kubectl", "get", "deployment"] and args[3] == "koresettle":
            return completed(
                stdout=deployment(
                    "koresettle", RUNBOOK.EXPECTED_KORESETTLE_PREVIOUS_IMAGE
                )
            )
        if args[:3] == ["kubectl", "get", "deployment"] and args[3] == "korepipeline":
            return completed(1, stderr="NotFound")
        return completed(stdout="dry-run")

    monkeypatch.setattr(RUNBOOK, "run", fake_run)
    assert RUNBOOK.main() == 0
    assert len([call for call in calls if "--dry-run=server" in call]) == 2
    assert not any(
        "set" in call or ("apply" in call and "--dry-run=server" not in call)
        for call in calls
    )
    assert '"mode": "SHADOW"' in capsys.readouterr().out


def test_rollback_restores_image_and_deletes_first_deploy(monkeypatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(
        RUNBOOK, "run", lambda args, timeout=360: calls.append(args) or completed()
    )
    outcomes = RUNBOOK.rollback(RUNBOOK.EXPECTED_KORESETTLE_PREVIOUS_IMAGE)
    assert outcomes
    assert [
        "kubectl",
        "set",
        "image",
        "deployment/koresettle",
        f"koresettle={RUNBOOK.EXPECTED_KORESETTLE_PREVIOUS_IMAGE}",
        "-n",
        "default",
    ] in calls
    assert [
        "kubectl",
        "delete",
        "deployment/korepipeline",
        "-n",
        "default",
        "--ignore-not-found=true",
    ] in calls


def test_live_rollout_failure_invokes_full_rollback(monkeypatch, capsys) -> None:
    monkeypatch.setenv("KORENET_RUNBOOK_ID", RUNBOOK.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", RUNBOOK.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "corr-live-failure")
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "execute": True,
                "executionFlag": True,
                "executionIntentObject": {
                    "runbookId": RUNBOOK.RUNBOOK_ID,
                    "requestedAction": "ROLLOUT_KORE_FINANCIAL_PIPELINE_20260725",
                },
            }
        ),
    )
    calls: list[list[str]] = []

    def fake_run(args, timeout=360):
        calls.append(args)
        if args[:3] == ["kubectl", "get", "deployment"] and args[3] == "koresettle":
            return completed(
                stdout=deployment(
                    "koresettle", RUNBOOK.EXPECTED_KORESETTLE_PREVIOUS_IMAGE
                )
            )
        if args[:3] == ["kubectl", "get", "deployment"] and args[3] == "korepipeline":
            return completed(1, stderr="NotFound")
        if args[:4] == ["kubectl", "rollout", "status", "deployment/korepipeline"]:
            return completed(1, stderr="forced rollout failure")
        return completed(stdout="ok")

    monkeypatch.setattr(RUNBOOK, "run", fake_run)
    assert RUNBOOK.main() == 10
    assert any(
        call[:4] == ["kubectl", "set", "image", "deployment/koresettle"]
        for call in calls
    )
    assert [
        "kubectl",
        "delete",
        "ingress/korepipeline",
        "-n",
        "default",
        "--ignore-not-found=true",
    ] in calls
    assert '"status": "FAILED"' in capsys.readouterr().out


def test_service_ready_uses_direct_cluster_dns_without_proxy_rbac(monkeypatch) -> None:
    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        @staticmethod
        def read() -> bytes:
            return b'{"status":"READY"}'

    requested: list[str] = []

    def fake_urlopen(url, timeout=10):
        requested.append(url)
        return Response()

    monkeypatch.setattr(RUNBOOK.urllib.request, "urlopen", fake_urlopen)
    assert RUNBOOK.service_ready("korepipeline") == '{"status":"READY"}'
    assert requested == ["http://korepipeline.default.svc.cluster.local/readyz"]
    assert "services/proxy" not in SCRIPT.read_text(encoding="utf-8")


def test_executor_registration_is_executable_and_packaged() -> None:
    index = (REPO / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    dockerfile = (REPO / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    assert "RB-PIPELINE-ROLLOUT-001" in index
    registration = re.search(
        r"runbookId: 'RB-PIPELINE-ROLLOUT-001',.*?\n  },", index, re.S
    ).group()
    assert (
        "parseBooleanEnv('RUNBOOK_DISABLE_PIPELINE_ROLLOUT_001', true)" in registration
    )
    assert "eligibleOnlyAfterArming: true" in registration
    assert "executionIntentRequired: true" in registration
    assert "rb_pipeline_rollout_001.py" in index
    payload_manifest = (
        (REPO / "Tools/runbook-executor/runtime-payload-manifest.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert "COPY payload-context/ /context/" in dockerfile
    for path in (
        "Scripts/rb_pipeline_rollout_001.py",
        "services/korepipeline/k8s.yaml",
        "services/korepipeline/ingress.yaml",
    ):
        assert f"{path}|{path}" in payload_manifest
