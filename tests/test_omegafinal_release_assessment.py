from __future__ import annotations

import hashlib
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "Scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def setup(tmp_path):
    collector = load("generate_omegafinal_software_inventory")
    assessor = load("assess_omegafinal_release")
    now = datetime(2026, 9, 24, 2, tzinfo=timezone.utc)
    image = "registry/api@sha256:" + "a" * 64
    workload = {
        "kind": "Deployment",
        "metadata": {"name": "api", "namespace": "apps", "generation": 1},
        "spec": {
            "replicas": 2,
            "selector": {"matchLabels": {"app": "api"}},
            "template": {"spec": {"containers": [{"name": "api", "image": image}]}},
        },
        "status": {"readyReplicas": 2, "updatedReplicas": 2, "observedGeneration": 1},
    }
    snapshot = collector.build_inventory(
        context="cluster",
        captured_at_utc=now.isoformat(),
        workloads_payload={"items": [workload]},
        ingresses_payload={"items": []},
        nodes_payload={
            "items": [
                {
                    "metadata": {"name": "node"},
                    "status": {
                        "nodeInfo": {
                            "operatingSystem": "linux",
                            "architecture": "amd64",
                        },
                        "conditions": [{"type": "Ready", "status": "True"}],
                    },
                }
            ]
        },
        pods_payload={
            "items": [
                {
                    "metadata": {
                        "name": f"api-{number}",
                        "namespace": "apps",
                        "labels": {"app": "api"},
                    },
                    "spec": {
                        "nodeName": "node",
                        "containers": [{"name": "api", "image": image}],
                    },
                    "status": {
                        "phase": "Running",
                        "containerStatuses": [
                            {
                                "name": "api",
                                "image": image,
                                "imageID": image,
                                "ready": True,
                                "state": {"running": {}},
                            }
                        ],
                    },
                }
                for number in range(2)
            ]
        },
    )
    summary = {
        "schema": "korenet.omegafinal-fleet-inventory/v1",
        "readOnly": True,
        "correlationId": "00000000-0000-4000-8000-000000000001",
        "contexts": ["cluster"],
        "passes": [],
    }
    for number in range(1, 6):
        filename = f"snapshot-{number}.json"
        (tmp_path / filename).write_text(json.dumps(snapshot))
        summary["passes"].append(
            {
                "pass": number,
                "clusters": [
                    {
                        "context": "cluster",
                        "status": "OBSERVED",
                        "file": filename,
                        "counts": snapshot["counts"],
                        "payloadSha256": snapshot["payloadSha256"],
                    }
                ],
            }
        )
    (tmp_path / "summary.json").write_text(json.dumps(summary))
    target = {
        "targetId": "cluster/apps/Deployment/api/application/api",
        "targetImage": image,
        "rollbackImage": "registry/api@sha256:" + "b" * 64,
        "sourceCommit": "c" * 40,
        "owner": "gitops",
        "releaseLine": "production",
        "runbookId": "RB-TEST-001",
        "parametersSha256": "d" * 64,
        "platformDigests": {"linux/amd64": "sha256:" + "a" * 64},
        "evidence": {},
    }
    target["parameters"] = {"image": image, "execute": False}
    target["parametersSha256"] = assessor.digest(target["parameters"])
    plan = {
        "schema": "korenet.omegafinal-release-plan/v1",
        "tenantId": "00000000-0000-4000-8000-000000000002",
        "correlationId": summary["correlationId"],
        "inventorySha256": assessor.digest(summary),
        "expectedContexts": ["cluster"],
        "evidence": {},
        "targets": [target],
    }
    for subject, checks, destination, bindings in (
        (
            "fleet",
            assessor.GLOBAL_CHECKS,
            plan["evidence"],
            {"expectedContexts": ["cluster"]},
        ),
        (
            target["targetId"],
            assessor.TARGET_CHECKS,
            target["evidence"],
            {
                key: target[key]
                for key in (
                    "targetImage",
                    "rollbackImage",
                    "sourceCommit",
                    "runbookId",
                    "parametersSha256",
                    "releaseLine",
                    "owner",
                    "platformDigests",
                )
            },
        ),
    ):
        for check in checks:
            bindings["inventorySha256"] = assessor.digest(summary)
            record = {
                "check": check,
                "subject": subject,
                "status": "PASS",
                "tenantId": plan["tenantId"],
                "correlationId": summary["correlationId"],
                "receiptId": "test-receipt",
                "observedAtUtc": now.isoformat(),
                "bindings": bindings,
            }
            raw = json.dumps(record).encode()
            filename = check + ".json"
            (tmp_path / filename).write_bytes(raw)
            destination[check] = {
                "path": filename,
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
    return assessor, now, tmp_path, plan


def test_complete_supplied_evidence_never_authorizes_execution(setup):
    assessor, now, root, plan = setup
    result = assessor.assess(root, plan, now=now)
    assert result["status"] == "EVIDENCE_COMPLETE_FOR_HUMAN_REVIEW"
    assert result["executionAuthorized"] is False
    assert result["deploymentPerformed"] is False
    assert result["verifiedSnapshots"] == 5


@pytest.mark.parametrize(
    "mutation,code",
    [
        (
            lambda plan: plan["targets"][0].update(targetImage="registry/api:latest"),
            "IMMUTABLE_IMAGES_REQUIRED",
        ),
        (lambda plan: plan.update(targets=[]), "TARGET_COVERAGE_MISMATCH"),
        (
            lambda plan: plan.update(expectedContexts=[]),
            "PLAN_CONTEXT_COVERAGE_MISMATCH",
        ),
        (lambda plan: plan.update(correlationId="wrong"), "PLAN_LINEAGE_INVALID"),
        (
            lambda plan: plan["targets"][0]["evidence"].pop("monitoring"),
            "EVIDENCE_MISSING_OR_INVALID",
        ),
        (lambda plan: plan["targets"].append(plan["targets"][0]), "DUPLICATE_TARGET"),
    ],
)
def test_release_requirements_fail_closed(setup, mutation, code):
    assessor, now, root, plan = setup
    mutation(plan)
    result = assessor.assess(root, plan, now=now)
    assert result["status"] == "BLOCKED"
    assert code in {finding["code"] for finding in result["findings"]}


def test_tampered_snapshot_and_receipt_are_rejected(setup):
    assessor, now, root, plan = setup
    snapshot = json.loads((root / "snapshot-1.json").read_text())
    snapshot["counts"]["pods"] = 99
    (root / "snapshot-1.json").write_text(json.dumps(snapshot))
    (root / "tests.json").write_text("{}")
    result = assessor.assess(root, plan, now=now)
    assert {"SNAPSHOT_INVALID", "EVIDENCE_MISSING_OR_INVALID"} <= {
        entry["code"] for entry in result["findings"]
    }


def test_stale_and_future_evidence_cannot_pass(setup):
    assessor, now, root, plan = setup
    from datetime import timedelta

    for offset in (-1, 3601):
        result = assessor.assess(root, plan, now=now + timedelta(seconds=offset))
        assert result["status"] == "BLOCKED"
        assert "SNAPSHOT_STALE_OR_FUTURE" in {
            entry["code"] for entry in result["findings"]
        }


def test_unknown_context_and_missing_pass_block(setup):
    assessor, now, root, plan = setup
    summary = json.loads((root / "summary.json").read_text())
    summary["passes"].pop()
    summary["passes"][0]["clusters"][0]["status"] = "UNKNOWN"
    (root / "summary.json").write_text(json.dumps(summary))
    result = assessor.assess(root, plan, now=now)
    assert {"FIVE_PASSES_REQUIRED", "CONTEXT_UNOBSERVED"} <= {
        entry["code"] for entry in result["findings"]
    }


def test_paths_cannot_escape_inventory(setup):
    assessor, now, root, plan = setup
    plan["evidence"]["cluster-discovery"]["path"] = "../outside.json"
    result = assessor.assess(root, plan, now=now)
    assert result["status"] == "BLOCKED"
    with pytest.raises(assessor.EvidenceError):
        assessor.read_json(root, "../outside.json")


def rewrite_snapshot(assessor, root, mutate):
    summary = json.loads((root / "summary.json").read_text())
    row = summary["passes"][-1]["clusters"][0]
    snapshot = json.loads((root / row["file"]).read_text())
    snapshot.pop("payloadSha256")
    mutate(snapshot)
    snapshot["payloadSha256"] = assessor.digest(snapshot)
    row["payloadSha256"] = snapshot["payloadSha256"]
    row["counts"] = snapshot["counts"]
    (root / row["file"]).write_text(json.dumps(snapshot))
    (root / "summary.json").write_text(json.dumps(summary))


@pytest.mark.parametrize(
    "mutation,code",
    [
        (
            lambda snapshot: snapshot["workloads"][0].update(updatedReplicas=1),
            "ROLLOUT_NOT_CONVERGED",
        ),
        (
            lambda snapshot: snapshot["workloads"][0].update(observedGeneration=0),
            "GENERATION_NOT_OBSERVED",
        ),
        (
            lambda snapshot: snapshot["pods"][0]["containers"][0].update(
                imageId="registry/api@sha256:" + "e" * 64
            ),
            "RUNTIME_PLATFORM_DIGEST_MISMATCH",
        ),
        (
            lambda snapshot: snapshot["cloudNodes"][0].update(ready=False),
            "NODE_NOT_READY",
        ),
    ],
)
def test_actual_runtime_evidence_overrides_pass_receipts(setup, mutation, code):
    assessor, now, root, plan = setup
    rewrite_snapshot(assessor, root, mutation)
    result = assessor.assess(root, plan, now=now)
    assert code in {finding["code"] for finding in result["findings"]}


def test_selector_expressions_and_empty_selector():
    assessor = load("assess_omegafinal_release")
    assert not assessor.matches({}, {"app": "api"})
    assert assessor.matches(
        {"matchExpressions": [{"key": "app", "operator": "In", "values": ["api"]}]},
        {"app": "api"},
    )
    assert not assessor.matches(
        {"matchExpressions": [{"key": "app", "operator": "In", "values": ["api"]}]}, {}
    )
    assert assessor.matches(
        {"matchExpressions": [{"key": "app", "operator": "DoesNotExist"}]}, {}
    )


def test_new_snapshot_invalidates_old_plan_and_receipts(setup):
    assessor, now, root, plan = setup
    rewrite_snapshot(
        assessor,
        root,
        lambda snapshot: snapshot["workloads"][0].update(gitOpsTrackingId="new-owner"),
    )
    result = assessor.assess(root, plan, now=now)
    assert {"PLAN_INVENTORY_BINDING_INVALID", "EVIDENCE_MISSING_OR_INVALID"} <= {
        entry["code"] for entry in result["findings"]
    }


def test_cli_malformed_input_is_blocked_and_does_not_overwrite(setup, monkeypatch):
    assessor, now, root, plan = setup
    (root / "summary.json").write_text('{"contexts": null}')
    output = root / "assessment.json"
    monkeypatch.setattr(
        "sys.argv", ["assess", "--inventory", str(root), "--output", str(output)]
    )
    assert assessor.main() == 2
    result = json.loads(output.read_text())
    assert result["findings"][0]["code"] == "INPUT_INVALID"
    assert result["executionAuthorized"] is False
    original = output.read_bytes()
    with pytest.raises(FileExistsError):
        assessor.main()
    assert output.read_bytes() == original


@pytest.mark.parametrize("check", load("assess_omegafinal_release").GLOBAL_CHECKS)
def test_every_global_check_is_required(setup, check):
    assessor, now, root, plan = setup
    del plan["evidence"][check]
    result = assessor.assess(root, plan, now=now)
    assert any(entry["subject"] == f"fleet:{check}" for entry in result["findings"])
    assert result["status"] == "BLOCKED"


@pytest.mark.parametrize("check", load("assess_omegafinal_release").TARGET_CHECKS)
def test_every_target_check_is_required(setup, check):
    assessor, now, root, plan = setup
    del plan["targets"][0]["evidence"][check]
    result = assessor.assess(root, plan, now=now)
    assert any(entry["subject"].endswith(f":{check}") for entry in result["findings"])
    assert result["status"] == "BLOCKED"


def test_changing_executor_parameters_invalidates_binding(setup):
    assessor, now, root, plan = setup
    plan["targets"][0]["parameters"]["execute"] = True
    result = assessor.assess(root, plan, now=now)
    assert "RUNBOOK_PARAMETERS_HASH_MISMATCH" in {
        entry["code"] for entry in result["findings"]
    }


def test_stopped_suspended_and_jobs_are_never_release_targets(setup):
    assessor, now, root, plan = setup

    def add_preserved(snapshot):
        for kind, name, extra in (
            ("Deployment", "stopped", {"desiredReplicas": 0}),
            ("CronJob", "paused", {"suspended": True}),
            ("Job", "historical", {}),
        ):
            snapshot["workloads"].append(
                {"namespace": "apps", "kind": kind, "name": name, **extra}
            )
        snapshot["counts"]["workloads"] += 3

    rewrite_snapshot(assessor, root, add_preserved)
    result = assessor.assess(root, plan, now=now)
    assert len(result["targets"]) == 1
    assert len(result["preserved"]) == 3
    assert all(
        entry["target"].endswith(("stopped", "paused", "historical"))
        for entry in result["preserved"]
    )


def test_active_cronjob_is_included_without_starting_a_job(setup):
    assessor, now, root, plan = setup

    def add_cronjob(snapshot):
        snapshot["workloads"].append(
            {
                "namespace": "apps",
                "kind": "CronJob",
                "name": "scheduled",
                "suspended": False,
                "desiredReplicas": None,
                "containers": [
                    {
                        "name": "worker",
                        "role": "application",
                        "image": "registry/worker:release",
                    }
                ],
            }
        )
        snapshot["counts"]["workloads"] += 1

    rewrite_snapshot(assessor, root, add_cronjob)
    result = assessor.assess(root, plan, now=now)
    assert any(
        target["targetId"] == "cluster/apps/CronJob/scheduled/application/worker"
        for target in result["targets"]
    )
    assert result["executionAuthorized"] is False
    assert "TARGET_COVERAGE_MISMATCH" in {entry["code"] for entry in result["findings"]}


def test_invalid_tenant_identifier_blocks_plan(setup):
    assessor, now, root, plan = setup
    plan["tenantId"] = ""
    result = assessor.assess(root, plan, now=now)
    assert "PLAN_LINEAGE_INVALID" in {entry["code"] for entry in result["findings"]}
