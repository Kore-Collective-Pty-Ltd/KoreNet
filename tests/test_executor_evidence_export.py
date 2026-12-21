import base64
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

SPEC = importlib.util.spec_from_file_location(
    "executor_evidence_export",
    Path(__file__).resolve().parents[1] / "Scripts/operations/export_executor_evidence.py",
)
exporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)
CORRELATION = "a88613b3-f22a-47c3-a73e-97af340eaef5"


def evidence(name="runbook/evidence.json", data=b"{}"):
    return {"path": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "data": base64.b64encode(data).decode()}


@pytest.fixture
def source(monkeypatch):
    state = {"deploymentUid": "deployment-uid", "deploymentResourceVersion": "12",
             "pods": [{"name": "executor-1", "uid": "pod-uid", "node": "node-1",
                       "imageID": "sha256:abc", "restartCount": 0}]}
    monkeypatch.setattr(exporter, "inventory", Mock(return_value=state))
    monkeypatch.setattr(exporter, "scan", Mock(return_value=[evidence()]))
    return state


def test_export_roundtrip_is_exclusive_and_offline(tmp_path, source, monkeypatch):
    destination = tmp_path / "bundle.json"
    digest = exporter.export_evidence(destination, CORRELATION, True)
    assert exporter.scan.call_count == 2
    assert exporter.inventory.call_count == 2
    monkeypatch.setattr(exporter, "kubectl", Mock(side_effect=AssertionError("Offline only")))
    document = exporter.verify_export(destination, digest)
    assert document["inventory"] == source
    assert document["exports"][0]["files"] == [evidence()]
    with pytest.raises(FileExistsError):
        exporter.export_evidence(destination, CORRELATION, True)


@pytest.mark.parametrize("path", ["../escape", "/absolute", "dir/../escape", "dir\\file", "dir//file", "a:b", "", "./file"])
def test_unsafe_paths_are_rejected(path):
    with pytest.raises(ValueError):
        exporter.validate_files([evidence(path)])


def test_duplicates_and_corruption_are_rejected():
    with pytest.raises(ValueError):
        exporter.validate_files([evidence(), evidence()])
    bad = evidence()
    bad["sha256"] = "0" * 64
    with pytest.raises(ValueError):
        exporter.validate_files([bad])
    bad = evidence()
    bad["size"] = True
    with pytest.raises(ValueError):
        exporter.validate_files([bad])


def test_changing_evidence_and_pods_never_publish_bundle(tmp_path, source):
    destination = tmp_path / "bundle.json"
    exporter.scan.side_effect = [[evidence()], [evidence(data=b"changed")]]
    with pytest.raises(ValueError, match="changed between scans"):
        exporter.export_evidence(destination, CORRELATION, True)
    assert not destination.exists()
    exporter.scan.side_effect = None
    changed = copy.deepcopy(source)
    changed["pods"][0]["uid"] = "replacement"
    exporter.inventory.side_effect = [source, changed]
    with pytest.raises(ValueError, match="identity changed"):
        exporter.export_evidence(destination, CORRELATION, True)
    assert not destination.exists()


def test_quiescence_required_before_any_read(tmp_path, source):
    with pytest.raises(ValueError, match="quiesce"):
        exporter.export_evidence(tmp_path / "bundle.json", CORRELATION, False)
    exporter.inventory.assert_not_called()


def test_cli_invalid_destination_reports_actionable_reason_without_cluster_read(monkeypatch, capsys, tmp_path):
    destination = tmp_path / "missing-parent" / "bundle.json"
    monkeypatch.setattr(exporter.sys, "argv", ["export_executor_evidence.py", "export",
        "--destination", str(destination), "--correlation-id", CORRELATION, "--execution-quiesced"])
    inventory = Mock(side_effect=AssertionError("Must not access cluster"))
    monkeypatch.setattr(exporter, "inventory", inventory)
    assert exporter.main() == 1
    captured = capsys.readouterr()
    event = json.loads(captured.err)
    assert event["reasonCode"] == "EXPORT_DESTINATION_INVALID"
    assert event["correlationId"] == CORRELATION
    assert event["deploymentPerformed"] is False
    assert "outside the repository" in event["nextAction"]
    assert str(destination) not in captured.err
    assert captured.out == ""
    inventory.assert_not_called()


@pytest.mark.parametrize("message,code", [
    ("Executor rollout is not stable", "EXECUTOR_ROLLOUT_UNSTABLE"),
    ("Pod inventory differs from stable replica count", "EXECUTOR_POD_INVENTORY_MISMATCH"),
    ("Evidence changed between scans", "EVIDENCE_CHANGED_DURING_EXPORT"),
    ("Evidence digest mismatch", "EVIDENCE_FILE_HASH_MISMATCH"),
    ("Deployment or pod identity changed during export", "SOURCE_IDENTITY_CHANGED"),
])
def test_known_export_failures_have_distinct_safe_reason_codes(message, code):
    assert exporter.failure_diagnostic(ValueError(message))["reasonCode"] == code


@pytest.mark.parametrize("error", [ValueError("private-token-and-evidence"),
    FileExistsError("private-token-and-evidence"), PermissionError("private-token-and-evidence")])
def test_cli_never_emits_arbitrary_exception_details(monkeypatch, capsys, tmp_path, error):
    monkeypatch.setattr(exporter.sys, "argv", ["export_executor_evidence.py", "export",
        "--destination", str(tmp_path / "bundle.json"), "--correlation-id", CORRELATION, "--execution-quiesced"])
    monkeypatch.setattr(exporter, "export_evidence", Mock(side_effect=error))
    assert exporter.main() == 1
    captured = capsys.readouterr()
    assert "private-token-and-evidence" not in captured.err
    assert json.loads(captured.err)["reasonCode"]


def test_tampered_bundle_and_missing_pod_coverage_fail(tmp_path, source):
    destination = tmp_path / "bundle.json"
    digest = exporter.export_evidence(destination, CORRELATION, True)
    data = json.loads(destination.read_bytes())
    data["exports"] = []
    raw = exporter.encode(data)
    destination.write_bytes(raw)
    with pytest.raises(ValueError, match="digest mismatch"):
        exporter.verify_export(destination, digest)
    with pytest.raises(ValueError, match="coverage mismatch"):
        exporter.verify_export(destination, hashlib.sha256(raw).hexdigest())


def test_empty_inventory_of_files_is_valid(tmp_path, source):
    exporter.scan.return_value = []
    destination = tmp_path / "bundle.json"
    digest = exporter.export_evidence(destination, CORRELATION, True)
    assert exporter.verify_export(destination, digest)["exports"][0]["files"] == []


def test_remote_program_compiles_and_disallows_links():
    compile(exporter.REMOTE_SCAN, "remote_scan", "exec")
    assert "os.O_NOFOLLOW" in exporter.REMOTE_SCAN
    assert "before.st_nlink != 1" in exporter.REMOTE_SCAN


def test_kubectl_pins_context_and_withholds_failure_details(monkeypatch):
    run = Mock(return_value=Mock(returncode=1, stdout=b"", stderr=b"private evidence"))
    monkeypatch.setattr(exporter.subprocess, "run", run)
    with pytest.raises(RuntimeError, match="raw output withheld"):
        exporter.kubectl(["get", "pods", "-o", "json"])
    assert run.call_args.args[0][:5] == ["kubectl", "--context", "akskoreneet", "-n", "korenet-copilot"]


def test_plan_grants_only_named_operator_access_and_isolates_helpers(source):
    source["pods"].append({"name": "executor-2", "uid": "other-pod", "node": "node-2"})
    plan = exporter.migration_plan({"inventory": source, "correlationId": CORRELATION}, CORRELATION, "pvc-bound-123",
                                   "korenetsacr.azurecr.io/mcp/runbook-executor@sha256:" + "a" * 64)
    roles = [item for item in plan["items"] if item["kind"] in {"Role", "ClusterRole"}]
    assert all(rule.get("resourceNames") for role in roles for rule in role["rules"])
    assert all("*" not in json.dumps(role) for role in roles)
    bindings = [item for item in plan["items"] if item["kind"].endswith("Binding")]
    assert all(item["subjects"] == [
        {"kind": "Group", "name": CORRELATION, "apiGroup": "rbac.authorization.k8s.io"},
        {"kind": "ServiceAccount", "name": "mcp-runbook-executor-sa", "namespace": "korenet-copilot"},
    ] for item in bindings)
    helpers = [item for item in plan["items"] if item["kind"] == "Pod"]
    assert len(helpers) == 2
    assert len({item["spec"]["affinity"]["nodeAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"]["nodeSelectorTerms"][0]["matchFields"][0]["values"][0] for item in helpers}) == 2
    for helper in helpers:
        assert helper["spec"]["automountServiceAccountToken"] is False
        assert helper["spec"]["containers"][0]["securityContext"]["readOnlyRootFilesystem"] is True
        assert helper["spec"]["volumes"][0]["persistentVolumeClaim"]["claimName"] == "runbook-executor-evidence"


def test_plan_rejects_single_node_and_mutable_image(source):
    document = {"inventory": source, "correlationId": CORRELATION}
    with pytest.raises(ValueError, match="immutable"):
        exporter.migration_plan(document, CORRELATION, "pvc-bound", "image:latest")
    with pytest.raises(ValueError, match="distinct"):
        exporter.migration_plan(document, CORRELATION, "pvc-bound", "korenetsacr.azurecr.io/mcp/runbook-executor@sha256:" + "a" * 64)


def test_restore_is_idempotent_and_refuses_conflicts(tmp_path, source, monkeypatch):
    bundle = tmp_path / "bundle.json"
    digest = exporter.export_evidence(bundle, CORRELATION, True)
    target = tmp_path / "mounted"
    target.mkdir()
    monkeypatch.setattr(exporter, "ROOT", str(target))
    document = json.loads(bundle.read_bytes())
    document["root"] = str(target)
    bundle.write_bytes(exporter.encode(document))
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    monkeypatch.setattr(exporter.sys, "platform", "linux")
    monkeypatch.setattr(exporter.os, "O_NOFOLLOW", 0, raising=False)
    with pytest.raises(ValueError, match="missing"):
        exporter.restore_export(bundle, digest, target, verify_only=True)
    exporter.restore_export(bundle, digest, target)
    exporter.restore_export(bundle, digest, target)
    exporter.restore_export(bundle, digest, target, verify_only=True)
    (target / "runbook/evidence.json").write_bytes(b"conflict")
    with pytest.raises(ValueError, match="Conflicting"):
        exporter.restore_export(bundle, digest, target)
    assert (target / "runbook/evidence.json").read_bytes() == b"conflict"


@pytest.mark.parametrize("foreign_owner,terminating", [(False, False), (True, False), (False, True)])
def test_inventory_requires_controller_ownership_and_stable_pods(monkeypatch, foreign_owner, terminating):
    deployment = {"metadata": {"uid": "deploy-uid", "resourceVersion": "1", "generation": 1},
                  "spec": {"replicas": 1}, "status": {"observedGeneration": 1, "replicas": 1,
                  "updatedReplicas": 1, "readyReplicas": 1, "availableReplicas": 1}}
    replica_set = {"metadata": {"uid": "rs-uid", "ownerReferences": [
        {"kind": "Deployment", "uid": "other" if foreign_owner else "deploy-uid", "controller": True}]}}
    pod = {"metadata": {"uid": "pod-uid", "name": "executor-1", "ownerReferences": [
        {"kind": "ReplicaSet", "uid": "rs-uid", "controller": True}]},
        "spec": {"nodeName": "node-1", "containers": [{"name": exporter.DEPLOYMENT,
            "volumeMounts": [{"name": "evidence", "mountPath": exporter.ROOT}]}],
            "volumes": [{"name": "evidence", "emptyDir": {}}]},
        "status": {"phase": "Running", "containerStatuses": [{"name": exporter.DEPLOYMENT,
            "ready": True, "imageID": "sha256:fixture", "restartCount": 0, "state": {"running": {}}}]}}
    if terminating:
        pod["metadata"]["deletionTimestamp"] = "2026-09-10T00:00:00Z"
    def read(arguments):
        return {"deployment": deployment, "replicasets": {"items": [replica_set]}, "pods": {"items": [pod]}}[arguments[1]]
    monkeypatch.setattr(exporter, "kubectl", read)
    if foreign_owner or terminating:
        with pytest.raises(ValueError):
            exporter.inventory()
    else:
        assert exporter.inventory()["pods"][0]["uid"] == "pod-uid"