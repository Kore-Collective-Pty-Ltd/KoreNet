from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNBOOK_ID = "RB-MISSING-IMAGE-REMEDIATION-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
CORRELATION = "00000000-0000-4000-8000-000000000001"
SOURCE_SHA = "a" * 40
CONTRACT = ROOT / "config/releases/missing-image-remediation.v1.json"


def module(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec and spec.loader
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def parameters(**overrides: object) -> dict:
    value = {
        "sourceSha": SOURCE_SHA,
        "contractSha256": __import__("hashlib")
        .sha256(CONTRACT.read_bytes())
        .hexdigest(),
        "executionIntentObject": {
            "runbookId": RUNBOOK_ID,
            "requestedAction": "REMEDIATE_MISSING_IMAGES_WITH_CANONICAL_DIGESTS",
            "movesMoney": False,
            "setsCustomerVisible": True,
        },
        "execute": False,
    }
    value.update(overrides)
    return value


def invoke(value: dict, phrase: str = PHRASE) -> subprocess.CompletedProcess[str]:
    env = {
        **os.environ,
        "REPO_ROOT": str(ROOT),
        "KORENET_RUNBOOK_ID": RUNBOOK_ID,
        "KORENET_CORRELATION_ID": CORRELATION,
        "KORENET_CONFIRMATION_PHRASE": phrase,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(value),
    }
    for key in (
        "GITHUB_APP_ID",
        "GITHUB_APP_INSTALLATION_ID",
        "GITHUB_APP_PRIVATE_KEY",
    ):
        env.pop(key, None)
    return subprocess.run(
        [sys.executable, "Scripts/rb_missing_image_remediation_001.py"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_contract_is_exactly_bounded_and_digest_pinned():
    worker = module(
        "missing_image_worker", "Scripts/missing_image_remediation_worker.py"
    )
    contract = worker.load_contract(CONTRACT)
    assert len(contract["targets"]) == 19
    assert {
        target["cluster"] for target in contract["targets"]
    } == worker.ALLOWED_CLUSTERS
    assert all(
        worker.IMAGE.fullmatch(target["targetImage"]) for target in contract["targets"]
    )


def test_dry_run_requires_hash_bound_contract_and_reports_no_deployment():
    result = invoke(parameters())
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["mode"] == "DRY_RUN"
    assert payload["deploymentPerformed"] is False
    assert payload["plan"]["targetCount"] == 19


@pytest.mark.parametrize(
    "overrides,message",
    [
        ({"contractSha256": "0" * 64}, "bundled contract"),
        ({"sourceSha": "main"}, "sourceSha"),
        ({"executionIntentObject": {}}, "executionIntentObject"),
    ],
)
def test_invalid_approval_bindings_fail_closed(overrides: dict, message: str):
    result = invoke(parameters(**overrides))
    assert result.returncode != 0
    assert message in result.stdout


def test_execute_requires_github_app_credentials():
    result = invoke(parameters(execute=True))
    assert result.returncode == 11
    assert "GitHub App credentials are not configured" in result.stdout


def test_worker_rejects_duplicate_and_unapproved_targets(tmp_path: Path):
    worker = module(
        "missing_image_worker_invalid", "Scripts/missing_image_remediation_worker.py"
    )
    contract = json.loads(CONTRACT.read_text())
    contract["targets"][1] = dict(contract["targets"][0])
    path = tmp_path / "contract.json"
    path.write_text(json.dumps(contract))
    with pytest.raises(worker.RemediationError, match="duplicate"):
        worker.load_contract(path)


def test_receipt_validation_rejects_rollback_or_wrong_count():
    dispatcher = module(
        "missing_image_dispatcher", "Scripts/rb_missing_image_remediation_001.py"
    )
    receipt = {
        "eventType": "missing_image.remediation.completed",
        "timestampUtc": "2026-08-23T00:00:00+00:00",
        "runbookId": RUNBOOK_ID,
        "correlationId": CORRELATION,
        "causationId": CORRELATION,
        "sourceSha": SOURCE_SHA,
        "contractSha256": parameters()["contractSha256"],
        "movesMoney": False,
        "setsCustomerVisible": True,
        "status": "COMPLETED",
        "targetCount": 19,
        "changedCount": 19,
        "alreadyCurrentCount": 0,
        "rolledBack": True,
    }
    with pytest.raises(dispatcher.RunbookError, match="approved request"):
        dispatcher.validate_receipt(receipt, parameters(), CORRELATION)


def test_worker_rolls_back_target_when_rollout_fails(monkeypatch):
    worker = module(
        "missing_image_worker_rollback", "Scripts/missing_image_remediation_worker.py"
    )
    target = json.loads(CONTRACT.read_text())["targets"][0]
    observed = {**target, "observedImage": target["currentImage"]}
    original_template = {"metadata": {"labels": {"app": "validator"}}, "spec": {}}
    observed["originalPodTemplate"] = original_template
    patched: list[str] = []
    restored_templates: list[dict] = []
    monkeypatch.setattr(worker, "preflight", lambda _contract: [observed])
    monkeypatch.setattr(worker, "deployment", lambda _target: {
        "spec": {"template": {"spec": {"containers": [
            {"name": target["container"], "image": target["currentImage"]}
        ]}}}
    })
    monkeypatch.setattr(
        worker, "patch_image", lambda _target, image: patched.append(image)
    )
    monkeypatch.setattr(
        worker,
        "patch_pod_template",
        lambda _target, pod_template: restored_templates.append(pod_template),
    )
    monkeypatch.setattr(
        worker,
        "wait_for_rollout",
        lambda _target: (
            (_ for _ in ()).throw(worker.RemediationError("timeout"))
            if len(patched) == 1 and not restored_templates
            else None
        ),
    )

    with pytest.raises(worker.RemediationError, match="rollout failed"):
        worker.apply({"targets": [target]})

    assert patched == [target["targetImage"]]
    assert restored_templates == [original_template]
