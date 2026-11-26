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
TEAMS_PATCH_PATH = ROOT / "config/releases/teams-approval-pod-template.v1.json"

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
    assert all(
        value is not None
        for value in treasury_targets[0]["approvedPodTemplate"]["spec"]
        .get("nodeSelector", {})
        .values()
    )
    assert (
        worker.canonical_json_sha256(json.loads(PATCH_PATH.read_text(encoding="utf-8")))
        == treasury_targets[0]["podTemplatePatchSha256"]
    )


def test_teams_target_binds_current_image_and_canonical_graph_keys() -> None:
    contract = worker.load_pod_template_patches(
        worker.load_contract(CONTRACT_PATH), CONTRACT_PATH
    )
    target = next(
        item
        for item in contract["targets"]
        if item["workload"] == "korenet-akskoreneet-teams-approval-integration"
    )
    container = target["approvedPodTemplate"]["spec"]["containers"][0]
    graph_keys = {
        item["valueFrom"]["secretKeyRef"]["key"]
        for item in container["env"]
        if item["name"].startswith("MicrosoftGraph__")
    }

    assert target["currentImage"] == (
        "korenetsacr.azurecr.io/korenet-api:deploy-20260613-prime-infinity"
    )
    assert graph_keys == {
        "MicrosoftGraph__TenantId",
        "MicrosoftGraph__ClientId",
        "MicrosoftGraph__ClientSecret",
    }
    assert not any(
        item["name"] == "ConnectionStrings__PostgresConnection"
        for item in container["env"]
    )
    sql = next(
        item
        for item in container["env"]
        if item["name"] == "ConnectionStrings__FabricSqlDb"
    )
    assert sql["valueFrom"]["secretKeyRef"] == {
        "name": "korenet-secrets",
        "key": "sql-connection-string",
    }
    assert (
        worker.canonical_json_sha256(
            json.loads(TEAMS_PATCH_PATH.read_text(encoding="utf-8"))
        )
        == target["podTemplatePatchSha256"]
    )


def test_unapproved_workload_cannot_request_template_mutation(tmp_path: Path) -> None:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    contract["targets"][0][
        "podTemplatePatch"
    ] = "config/releases/teams-approval-pod-template.v1.json"
    contract["targets"][0]["podTemplatePatchSha256"] = "0" * 64
    contract_path = tmp_path / "contract.json"
    contract_path.write_text(json.dumps(contract), encoding="utf-8")

    with pytest.raises(worker.RemediationError, match="patch contract is invalid"):
        worker.load_contract(contract_path)


def test_contract_binds_all_missing_service_accounts() -> None:
    contract = worker.load_contract(CONTRACT_PATH)
    bindings = {
        (target["cluster"], target["workload"]): target.get("serviceAccountName")
        for target in contract["targets"]
        if target.get("serviceAccountName")
    }

    assert len(bindings) == 16
    assert bindings[("akskoreneet-australiaeast", "treasury")] == "treasury-sa"
    assert bindings[("akskoreneet-canadacentral", "omniview")] == "omniview-sa"
    assert bindings[("akskoreneet-eastus2", "ull")] == "ull-sa"


def test_tampered_template_is_rejected(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    contract_dir = repository / "config/releases"
    contract_dir.mkdir(parents=True)
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    contract_path = contract_dir / CONTRACT_PATH.name
    contract_path.write_text(json.dumps(contract), encoding="utf-8")
    (contract_dir / PATCH_PATH.name).write_text("{}", encoding="utf-8")
    (contract_dir / TEAMS_PATCH_PATH.name).write_text(
        TEAMS_PATCH_PATH.read_text(encoding="utf-8"), encoding="utf-8"
    )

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


def test_apply_rolls_back_created_service_account_after_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = {
        "cluster": "akskoreneet-canadacentral",
        "namespace": "korenet-prod",
        "workload": "omniview",
        "container": "omniview",
        "currentImage": "old",
        "targetImage": "new",
        "observedImage": "old",
        "originalPodTemplate": {
            "metadata": {"labels": {"component": "omniview"}},
            "spec": {
                "containers": [{"name": "omniview", "image": "old"}],
                "serviceAccountName": "omniview-sa",
            },
        },
        "serviceAccountName": "omniview-sa",
        "serviceAccountMissing": True,
    }
    created: list[str] = []
    deleted: list[str] = []
    monkeypatch.setattr(worker, "preflight", lambda contract: [copy.deepcopy(target)])
    monkeypatch.setattr(
        worker,
        "deployment",
        lambda _: {
            "spec": {
                "template": copy.deepcopy(target["originalPodTemplate"]),
            }
        },
    )
    monkeypatch.setattr(worker, "patch_image", lambda *_: None)
    monkeypatch.setattr(worker, "patch_pod_template", lambda *_: None)
    monkeypatch.setattr(worker, "wait_for_rollout", lambda _: None)
    monkeypatch.setattr(
        worker,
        "create_service_account",
        lambda item: created.append(item["serviceAccountName"]),
    )
    monkeypatch.setattr(
        worker,
        "delete_service_account",
        lambda item: deleted.append(item["serviceAccountName"]),
    )
    monkeypatch.setattr(
        worker,
        "require_ready",
        lambda _: (_ for _ in ()).throw(worker.RemediationError("not ready")),
    )

    with pytest.raises(worker.RemediationError, match="rollout failed"):
        worker.apply({"targets": [target]})

    assert created == ["omniview-sa"]
    assert deleted == ["omniview-sa"]
