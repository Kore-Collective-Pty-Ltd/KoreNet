from __future__ import annotations

import importlib.util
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
