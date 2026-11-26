from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "generate_omegafinal_software_inventory.py"


def load_module():
    spec = importlib.util.spec_from_file_location("omega_inventory", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_inventory_is_deterministic_and_separates_cloud_nodes_from_assets() -> None:
    module = load_module()
    workload = {
        "kind": "Deployment",
        "metadata": {"namespace": "default", "name": "api"},
        "spec": {
            "replicas": 2,
            "template": {
                "spec": {"containers": [{"image": "registry/api@sha256:abc"}]}
            },
        },
        "status": {"readyReplicas": 2, "availableReplicas": 2, "observedGeneration": 3},
    }
    node = {
        "metadata": {"name": "node-1", "labels": {"agentpool": "apps"}},
        "status": {
            "nodeInfo": {
                "operatingSystem": "linux",
                "architecture": "amd64",
                "kubeletVersion": "v1.32.0",
            },
            "conditions": [{"type": "Ready", "status": "True"}],
        },
    }
    ingress = {
        "metadata": {"namespace": "default", "name": "banking-portal"},
        "spec": {
            "ingressClassName": "nginx",
            "rules": [
                {
                    "host": "korebank.korenet.cloud",
                    "http": {
                        "paths": [
                            {
                                "path": "/",
                                "pathType": "Prefix",
                                "backend": {
                                    "service": {
                                        "name": "banking-portal",
                                        "port": {"number": 8080},
                                    }
                                },
                            }
                        ]
                    },
                }
            ],
            "tls": [{"hosts": ["korebank.korenet.cloud"]}],
        },
    }
    kwargs = {
        "context": "test",
        "captured_at_utc": "2026-08-17T00:00:00+00:00",
        "workloads_payload": {"items": [workload]},
        "ingresses_payload": {"items": [ingress]},
        "nodes_payload": {"items": [node]},
    }
    first = module.build_inventory(**kwargs)
    second = module.build_inventory(**kwargs)
    assert first == second
    assert first["payloadSha256"] == second["payloadSha256"]
    assert first["counts"] == {
        "workloads": 1,
        "images": 1,
        "ingresses": 1,
        "cloudNodes": 1,
        "namespaces": 1,
    }
    assert first["cloudNodes"][0]["classification"] == (
        "LOGICAL_CLOUD_NODE_NOT_PHYSICAL_ASSET_EVIDENCE"
    )
    assert "providerID" not in first["cloudNodes"][0]
    assert first["ingresses"][0]["routes"] == [
        {
            "host": "korebank.korenet.cloud",
            "path": "/",
            "pathType": "Prefix",
            "service": "banking-portal",
            "port": 8080,
        }
    ]


def test_cronjob_and_init_images_preserve_suspension_and_ownership() -> None:
    module = load_module()
    cronjob = {
        "kind": "CronJob",
        "metadata": {
            "name": "reconcile",
            "namespace": "operations",
            "annotations": {
                "argocd.argoproj.io/tracking-id": "fleet:batch/CronJob:operations/reconcile"
            },
        },
        "spec": {
            "suspend": True,
            "schedule": "0 * * * *",
            "jobTemplate": {
                "spec": {
                    "template": {
                        "spec": {
                            "containers": [
                                {"name": "worker", "image": "registry/worker:release"}
                            ],
                            "initContainers": [
                                {"name": "init", "image": "registry/init@sha256:abc"}
                            ],
                        }
                    }
                }
            },
        },
    }
    inventory = module.build_inventory(
        context="test",
        captured_at_utc="2026-09-24T00:00:00Z",
        workloads_payload={"items": [cronjob]},
        ingresses_payload={"items": []},
        nodes_payload={"items": []},
    )
    record = inventory["workloads"][0]
    assert inventory["images"] == [
        "registry/init@sha256:abc",
        "registry/worker:release",
    ]
    assert record["suspended"] is True
    assert record["schedule"] == "0 * * * *"
    assert record["desiredReplicas"] is None
    assert record["gitOpsTrackingId"].startswith("fleet:")
    assert record["containers"][1]["role"] == "init"


def test_daemonset_desired_nodes_and_stopped_deployment_are_distinct() -> None:
    module = load_module()
    inventory = module.build_inventory(
        context="test",
        captured_at_utc="2026-09-24T00:00:00Z",
        workloads_payload={
            "items": [
                {
                    "kind": "DaemonSet",
                    "metadata": {"name": "agent"},
                    "status": {"desiredNumberScheduled": 4, "numberReady": 3},
                },
                {
                    "kind": "Deployment",
                    "metadata": {"name": "stopped"},
                    "spec": {"replicas": 0},
                },
            ]
        },
        ingresses_payload={"items": []},
        nodes_payload={"items": []},
    )
    assert [record["desiredReplicas"] for record in inventory["workloads"]] == [4, 0]


def test_running_digest_is_not_inferred_from_tag_and_secrets_are_not_copied() -> None:
    module = load_module()
    inventory = module.build_inventory(
        context="test",
        captured_at_utc="2026-09-24T00:00:00Z",
        workloads_payload={"items": []},
        ingresses_payload={"items": []},
        nodes_payload={"items": []},
        pods_payload={
            "items": [
                {
                    "metadata": {"namespace": "apps", "name": "worker"},
                    "spec": {
                        "nodeName": "node-1",
                        "containers": [
                            {
                                "name": "worker",
                                "image": "registry/worker:latest",
                                "env": [{"name": "SECRET", "value": "never-copy"}],
                            },
                            {"name": "pending", "image": "registry/pending:latest"},
                        ],
                    },
                    "status": {
                        "phase": "Running",
                        "containerStatuses": [
                            {
                                "name": "worker",
                                "image": "registry/worker:latest",
                                "imageID": "registry/worker@sha256:abc",
                                "ready": True,
                                "restartCount": 0,
                                "state": {"running": {}},
                            }
                        ],
                    },
                }
            ]
        },
        network_payload={
            "items": [
                {
                    "kind": "Service",
                    "metadata": {"name": "bridge", "namespace": "apps"},
                    "spec": {
                        "type": "ExternalName",
                        "externalName": "worker.other.svc.cluster.local",
                    },
                }
            ]
        },
    )
    pod = inventory["pods"][0]
    assert pod["node"] == "node-1"
    assert pod["containers"][0]["imageId"] == "registry/worker@sha256:abc"
    assert pod["containers"][1]["imageId"] is None
    assert "never-copy" not in str(inventory)
    assert inventory["network"][0]["externalName"] == "worker.other.svc.cluster.local"
    assert inventory["counts"]["pods"] == 1


def test_context_aliases_are_deduplicated_without_preferring_admin() -> None:
    module = load_module()
    config = {
        "clusters": [
            {"name": "normal", "cluster": {"server": "https://one"}},
            {"name": "admin", "cluster": {"server": "https://one"}},
        ],
        "contexts": [
            {"name": "fleet-admin", "context": {"cluster": "admin"}},
            {"name": "fleet", "context": {"cluster": "normal"}},
        ],
    }
    assert module.unique_contexts(config) == ["fleet"]


def test_available_replicas_do_not_hide_partial_rollout() -> None:
    module = load_module()
    inventory = module.build_inventory(
        context="test",
        captured_at_utc="2026-09-24T00:00:00Z",
        workloads_payload={
            "items": [
                {
                    "kind": "Deployment",
                    "metadata": {"name": "api", "generation": 3},
                    "spec": {"replicas": 2},
                    "status": {
                        "readyReplicas": 2,
                        "updatedReplicas": 1,
                        "observedGeneration": 3,
                    },
                }
            ]
        },
        ingresses_payload={"items": []},
        nodes_payload={"items": []},
    )
    record = inventory["workloads"][0]
    assert record["readyReplicas"] == 2
    assert record["updatedReplicas"] == 1


def test_five_passes_record_failures_and_never_claim_readiness(
    tmp_path, monkeypatch
) -> None:
    module = load_module()

    def collect(context, captured_at):
        if context == "unreachable":
            raise RuntimeError("sensitive raw stderr must not be persisted")
        return {"counts": {"pods": 1}, "payloadSha256": "abc"}

    monkeypatch.setattr(module, "collect", collect)
    output = tmp_path / "inventory"
    report = module.collect_fleet(["healthy", "unreachable"], output, 5, 2)
    assert len(report["passes"]) == 5
    assert report["status"] == "INCOMPLETE"
    assert report["deploymentStatus"] == "NOT_EXECUTED"
    assert report["registryCurrencyStatus"] == "NOT_VERIFIED"
    assert len(list(output.glob("pass-*/cluster-*.json"))) == 5
    saved = json.loads((output / "summary.json").read_text())
    assert saved == report
    assert "sensitive" not in str(saved)


def test_resume_reuses_verified_snapshots_and_rejects_tampering(
    tmp_path, monkeypatch
) -> None:
    import pytest

    module = load_module()
    calls = []

    def collect(context, captured_at):
        calls.append(context)
        return module.build_inventory(
            context=context,
            captured_at_utc=captured_at,
            workloads_payload={"items": []},
            ingresses_payload={"items": []},
            nodes_payload={"items": []},
        )

    monkeypatch.setattr(module, "collect", collect)
    output = tmp_path / "resume"
    first = module.collect_fleet(["cluster"], output, 1, 1)
    second = module.collect_fleet(["cluster"], output, 1, 1, resume=True)
    assert calls == ["cluster"]
    assert first["correlationId"] == second["correlationId"]
    assert first["passes"][0]["startedAtUtc"] == second["passes"][0]["startedAtUtc"]
    assert first["passes"][0]["finishedAtUtc"] == second["passes"][0]["finishedAtUtc"]
    snapshot = output / "pass-01" / "cluster-000.json"
    data = json.loads(snapshot.read_text())
    data["counts"]["workloads"] = 100
    snapshot.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="integrity"):
        module.collect_fleet(["cluster"], output, 1, 1, resume=True)
