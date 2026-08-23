import copy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKER_PATH = ROOT / "Scripts/missing_image_remediation_worker.py"
CONTRACT_PATH = ROOT / "config/releases/missing-image-remediation.v1.json"
PATCH_PATH = ROOT / "config/releases/treasury-regional-pod-template.v1.json"

SPEC = importlib.util.spec_from_file_location("missing_image_worker", WORKER_PATH)
assert SPEC and SPEC.loader
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


def test_treasury_targets_bind_canonical_image_and_template() -> None:
    contract = worker.load_pod_template_patches(
        worker.load_contract(CONTRACT_PATH), CONTRACT_PATH
    )
    treasury_targets = [
        target for target in contract["targets"] if target["workload"] == "treasury"
    ]

    assert len(treasury_targets) == 2
    assert {target["targetImage"] for target in treasury_targets} == {
        "korenetsacr.azurecr.io/korenet/treasury@sha256:"
        "7556d1fb46fe17900f87287abfaf1e9b3e25dea3f82fac9822a26f5e92908440"
    }
    assert all(target["approvedPodTemplate"] for target in treasury_targets)
    assert (
        hashlib.sha256(PATCH_PATH.read_bytes()).hexdigest()
        == treasury_targets[0]["podTemplatePatchSha256"]
    )


def test_tampered_template_is_rejected(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    contract_dir = repository / "config/releases"
    contract_dir.mkdir(parents=True)
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    contract_path = contract_dir / CONTRACT_PATH.name
    contract_path.write_text(json.dumps(contract), encoding="utf-8")
    (contract_dir / PATCH_PATH.name).write_text("{}", encoding="utf-8")

    with pytest.raises(worker.RemediationError, match="SHA-256 mismatch"):
        worker.load_pod_template_patches(contract, contract_path)


def test_apply_rolls_back_exact_template_after_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_template = {
        "metadata": {"labels": {"component": "treasury"}},
        "spec": {
            "containers": [{"name": "treasury", "image": "old"}],
            "serviceAccountName": "treasury-sa",
        },
    }
    approved_template = {
        "metadata": {"labels": {"component": "treasury"}},
        "spec": {"containers": [{"name": "treasury", "image": "new"}]},
    }
    target = {
        "cluster": "akskoreneet-australiaeast",
        "namespace": "korenet-prod",
        "workload": "treasury",
        "container": "treasury",
        "currentImage": "old",
        "targetImage": "new",
        "observedImage": "old",
        "approvedPodTemplate": approved_template,
        "originalPodTemplate": original_template,
    }
    patches: list[dict] = []
    monkeypatch.setattr(worker, "preflight", lambda contract: [copy.deepcopy(target)])
    monkeypatch.setattr(
        worker,
        "deployment",
        lambda _: {"spec": {"template": copy.deepcopy(original_template)}},
    )
    monkeypatch.setattr(worker, "wait_for_rollout", lambda _: None)
    monkeypatch.setattr(
        worker, "patch_pod_template", lambda _, template: patches.append(template)
    )
    monkeypatch.setattr(
        worker,
        "require_ready",
        lambda _: (_ for _ in ()).throw(worker.RemediationError("not ready")),
    )

    with pytest.raises(worker.RemediationError, match="rollout failed"):
        worker.apply({"targets": [target]})

    assert patches == [approved_template, original_template]
