import copy
import importlib.util
import json
from pathlib import Path

import pytest
from test_prepare_koretradex_gitops import snapshot

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "gitops_runbook", ROOT / "Scripts/rb_koretradex_gitops_prepare_001.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
CORRELATION = "5e0c08a0-7835-48aa-a185-5a3674546011"
OPERATION = "bd434232-349a-4c68-a161-56d1f4d6a206"


def parameters(snapshot, action="PAUSE", execute=False):
    return {
        "action": action,
        "execute": execute,
        "operationId": OPERATION,
        "snapshot": copy.deepcopy(snapshot),
        "snapshotSha256": MODULE.planner.prepare_plan(snapshot)["snapshotSha256"],
        "executionIntentObject": {
            "runbookId": MODULE.RUNBOOK_ID,
            "requestedAction": MODULE.ACTION,
            "movesMoney": False,
            "financialExecution": False,
        },
    }


class Cluster:
    def __init__(self, snapshot):
        self.snapshot = copy.deepcopy(snapshot)
        self.calls = []
        self.propagate = True
        self.fail_after_write = False

    def run(self, arguments, payload=None):
        self.calls.append((arguments, payload))
        assert arguments[:2] == ["-n", "argocd"]
        assert arguments[2] in {"get", "patch"}
        if arguments[2] == "get":
            key = (
                "applicationSet" if arguments[3] == "applicationset" else "application"
            )
            return json.dumps(self.snapshot[key])
        assert arguments[3:5] == ["applicationset", MODULE.planner.APPLICATION_SET]
        operations = json.loads(payload)
        owner = self.snapshot["applicationSet"]
        assert operations[0]["value"] == owner["metadata"]["uid"]
        assert operations[1]["value"] == owner["metadata"]["resourceVersion"]
        assert operations[2]["value"] == owner["spec"]
        if "--dry-run=server" not in arguments:
            owner["spec"] = operations[3]["value"]
            if self.fail_after_write:
                raise OSError("ambiguous transport result")
            if self.propagate:
                self.snapshot["application"]["spec"] = copy.deepcopy(
                    owner["spec"]["template"]["spec"]
                )
        return "applicationset patched"


def test_dry_run_has_no_writes_or_evidence(snapshot, tmp_path):
    cluster = Cluster(snapshot)
    result = MODULE.perform(parameters(snapshot), CORRELATION, cluster.run, tmp_path)
    assert result["phase"] == "DRY_RUN_VALIDATED"
    assert cluster.snapshot == snapshot
    assert list(tmp_path.iterdir()) == []
    assert all(
        "--dry-run=server" in args for args, _ in cluster.calls if args[2] == "patch"
    )


def test_pause_override_verify_and_rollback_keep_revision(snapshot, tmp_path):
    cluster = Cluster(snapshot)
    for action, phase in (
        ("PAUSE", "AUTOMATION_PAUSED"),
        ("OVERRIDE", "PREPARED_AUTOMATION_PAUSED"),
        ("VERIFY", "PREPARED_AUTOMATION_PAUSED"),
        ("ROLLBACK_OVERRIDE", "AUTOMATION_PAUSED"),
    ):
        result = MODULE.perform(
            parameters(snapshot, action, True), CORRELATION, cluster.run, tmp_path
        )
        assert result["phase"] == phase
        assert result["automaticResume"] is False
        assert result["ingressDeleted"] is False
        assert (
            cluster.snapshot["application"]["spec"]["source"]["targetRevision"]
            == "a" * 40
        )
    assert "automated" not in cluster.snapshot["application"]["spec"]["syncPolicy"]
    assert (tmp_path / "koretradex-gitops-baseline.json").exists()
    assert not (tmp_path / "koretradex-gitops.lock").exists()


def test_phase_two_refuses_before_generated_application_pauses(snapshot, tmp_path):
    cluster = Cluster(snapshot)
    cluster.propagate = False
    result = MODULE.perform(
        parameters(snapshot, execute=True), CORRELATION, cluster.run, tmp_path
    )
    assert result["phase"] == "WAITING_FOR_APPLICATIONSET"
    count = len(cluster.calls)
    with pytest.raises(ValueError, match="must be paused"):
        MODULE.perform(
            parameters(snapshot, "OVERRIDE", True), CORRELATION, cluster.run, tmp_path
        )
    assert all(args[2] == "get" for args, _ in cluster.calls[count:])


def test_ambiguous_write_preserves_lock_and_baseline(snapshot, tmp_path):
    cluster = Cluster(snapshot)
    cluster.fail_after_write = True
    with pytest.raises(OSError):
        MODULE.perform(
            parameters(snapshot, execute=True), CORRELATION, cluster.run, tmp_path
        )
    assert (tmp_path / "koretradex-gitops.lock").exists()
    assert (tmp_path / "koretradex-gitops-baseline.json").exists()
    with pytest.raises(FileExistsError):
        MODULE.perform(
            parameters(snapshot, execute=True), CORRELATION, cluster.run, tmp_path
        )


def test_active_operation_blocks_patch(snapshot, tmp_path):
    cluster = Cluster(snapshot)
    cluster.snapshot["application"]["operation"] = {"sync": {}}
    with pytest.raises(ValueError, match="Active application"):
        MODULE.perform(parameters(snapshot), CORRELATION, cluster.run, tmp_path)
    assert all(args[2] == "get" for args, _ in cluster.calls)


def test_concurrent_spec_change_blocks_patch(snapshot, tmp_path):
    cluster = Cluster(snapshot)
    cluster.snapshot["applicationSet"]["spec"]["template"]["spec"]["source"][
        "targetRevision"
    ] = ("b" * 40)
    with pytest.raises(ValueError, match="Concurrent"):
        MODULE.perform(parameters(snapshot), CORRELATION, cluster.run, tmp_path)
    assert all(args[2] == "get" for args, _ in cluster.calls)


def test_snapshot_tampering_blocks_all_cluster_calls(snapshot, tmp_path):
    cluster = Cluster(snapshot)
    request = parameters(snapshot)
    request["snapshotSha256"] = "0" * 64
    with pytest.raises(ValueError, match="hash mismatch"):
        MODULE.perform(request, CORRELATION, cluster.run, tmp_path)
    assert not cluster.calls


def test_live_phase_requires_durable_directory(snapshot):
    cluster = Cluster(snapshot)
    with pytest.raises(ValueError, match="durable evidence"):
        MODULE.perform(parameters(snapshot, execute=True), CORRELATION, cluster.run)
    assert not cluster.calls


def test_completed_phase_retry_is_idempotent(snapshot, tmp_path):
    cluster = Cluster(snapshot)
    request = parameters(snapshot, execute=True)
    MODULE.perform(request, CORRELATION, cluster.run, tmp_path)
    cluster.calls.clear()
    result = MODULE.perform(request, CORRELATION, cluster.run, tmp_path)
    assert result["changesApplied"] is False
    assert all(args[2] == "get" for args, _ in cluster.calls)


@pytest.mark.parametrize(
    "failure_file",
    ["koretradex-gitops-baseline.json", "koretradex-gitops-events.jsonl"],
)
def test_prewrite_evidence_failure_prevents_mutation(
    snapshot, tmp_path, monkeypatch, failure_file
):
    cluster = Cluster(snapshot)
    original = MODULE.write_evidence

    def failing_write(path, document, mode):
        if path.name == failure_file:
            raise OSError("storage unavailable")
        original(path, document, mode)

    monkeypatch.setattr(MODULE, "write_evidence", failing_write)
    with pytest.raises(OSError):
        MODULE.perform(
            parameters(snapshot, execute=True), CORRELATION, cluster.run, tmp_path
        )
    assert cluster.snapshot == snapshot
    assert all(
        "--dry-run=server" in args for args, _ in cluster.calls if args[2] == "patch"
    )


def test_postwrite_evidence_failure_retains_lock(snapshot, tmp_path, monkeypatch):
    cluster = Cluster(snapshot)
    original = MODULE.write_evidence

    def failing_write(path, document, mode):
        if document.get("phase"):
            raise OSError("result persistence failed")
        original(path, document, mode)

    monkeypatch.setattr(MODULE, "write_evidence", failing_write)
    with pytest.raises(OSError):
        MODULE.perform(
            parameters(snapshot, execute=True), CORRELATION, cluster.run, tmp_path
        )
    assert (tmp_path / "koretradex-gitops.lock").exists()
    assert "automated" not in cluster.snapshot["application"]["spec"]["syncPolicy"]


@pytest.mark.parametrize("change", ["spec", "operation", "uid"])
def test_drift_after_dry_run_blocks_real_patch(snapshot, tmp_path, change):
    cluster = Cluster(snapshot)

    def drifting_run(arguments, payload=None):
        outcome = cluster.run(arguments, payload)
        if "--dry-run=server" in arguments:
            if change == "spec":
                cluster.snapshot["application"]["spec"]["source"]["targetRevision"] = (
                    "b" * 40
                )
            elif change == "operation":
                cluster.snapshot["application"]["operation"] = {"sync": {}}
            else:
                cluster.snapshot["applicationSet"]["metadata"][
                    "uid"
                ] = "replacement-uid"
        return outcome

    with pytest.raises(ValueError):
        MODULE.perform(
            parameters(snapshot, execute=True), CORRELATION, drifting_run, tmp_path
        )
    assert all(
        "--dry-run=server" in args for args, _ in cluster.calls if args[2] == "patch"
    )


def test_another_operation_cannot_reuse_recovery_state(snapshot, tmp_path):
    cluster = Cluster(snapshot)
    MODULE.perform(
        parameters(snapshot, execute=True), CORRELATION, cluster.run, tmp_path
    )
    request = parameters(snapshot, "OVERRIDE", True)
    request["operationId"] = CORRELATION
    cluster.calls.clear()
    with pytest.raises(ValueError, match="Another operation"):
        MODULE.perform(request, CORRELATION, cluster.run, tmp_path)
    assert not cluster.calls


def test_override_without_pause_evidence_is_rejected(snapshot, tmp_path):
    cluster = Cluster(snapshot)
    with pytest.raises(ValueError, match="Pause evidence"):
        MODULE.perform(
            parameters(snapshot, "OVERRIDE", True), CORRELATION, cluster.run, tmp_path
        )
    assert not cluster.calls


def test_ci_covers_both_planner_and_adapter():
    workflow = (ROOT / ".github/workflows/koretradex-gitops-plan.yml").read_text(
        encoding="utf-8"
    )
    assert "'Scripts/rb_koretradex_gitops_prepare_001.py'" in workflow
    assert "'tests/test_rb_koretradex_gitops_prepare_001.py'" in workflow
    assert (
        "tests/test_prepare_koretradex_gitops.py tests/test_rb_koretradex_gitops_prepare_001.py --noconftest"
        in workflow
    )
