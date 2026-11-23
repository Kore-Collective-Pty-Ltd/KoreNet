from __future__ import annotations

import importlib.util
from pathlib import Path

import yaml

MODULE_PATH = (
    Path(__file__).parents[1] / "deploy" / "korenet-prod" / "scripts" / "policy_preflight.py"
)
SPEC = importlib.util.spec_from_file_location("korenet_policy_preflight", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
policy_preflight = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policy_preflight)


def _deployment(env: list[dict[str, object]]) -> dict[str, object]:
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": "runbook-executor"},
        "spec": {
            "template": {
                "spec": {"containers": [{"name": "executor", "image": "example@sha256:abc", "env": env}]}
            }
        },
    }


def test_validate_workload_rejects_enabled_pnr_bypass() -> None:
    errors = policy_preflight.validate_workload_document(
        _deployment([{"name": "PNR_PREFLIGHT_DISABLED", "value": "true"}]),
        "deployment.yaml#1",
    )

    assert errors == [
        "deployment.yaml#1: executor sets forbidden PNR_PREFLIGHT_DISABLED=true"
    ]


def test_validate_workload_rejects_indirect_pnr_bypass() -> None:
    errors = policy_preflight.validate_workload_document(
        _deployment(
            [
                {
                    "name": "PNR_PREFLIGHT_DISABLED",
                    "valueFrom": {"secretKeyRef": {"name": "unsafe", "key": "disabled"}},
                }
            ]
        ),
        "deployment.yaml#1",
    )

    assert errors == [
        "deployment.yaml#1: executor must not source PNR_PREFLIGHT_DISABLED in production"
    ]


def test_validate_manifest_tree_scans_multi_document_yaml(tmp_path: Path) -> None:
    manifest = tmp_path / "workloads.yaml"
    manifest.write_text(
        yaml.safe_dump_all(
            [
                {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "ignored"}},
                _deployment([{"name": "PNR_PREFLIGHT_DISABLED", "value": "TRUE"}]),
            ]
        ),
        encoding="utf-8",
    )

    errors = policy_preflight.validate_manifest_tree(tmp_path)

    assert len(errors) == 1
    assert "sets forbidden PNR_PREFLIGHT_DISABLED=true" in errors[0]


def test_validate_manifest_tree_rejects_empty_render(tmp_path: Path) -> None:
    (tmp_path / "empty.yaml").write_text("", encoding="utf-8")

    errors = policy_preflight.validate_manifest_tree(tmp_path)

    assert errors == [f"{tmp_path}: no Kubernetes workloads found in rendered manifests"]


def test_validate_workload_rejects_privileged_host_access() -> None:
    deployment = _deployment([])
    pod_spec = deployment["spec"]["template"]["spec"]
    pod_spec["hostNetwork"] = True
    pod_spec["containers"][0]["securityContext"] = {
        "privileged": True,
        "allowPrivilegeEscalation": True,
    }

    errors = policy_preflight.validate_workload_document(deployment, "deployment.yaml#1")

    assert errors == [
        "deployment.yaml#1: hostNetwork=true is forbidden in production",
        "deployment.yaml#1: executor sets forbidden privileged=true",
        "deployment.yaml#1: executor sets forbidden allowPrivilegeEscalation=true",
    ]


def test_validate_values_rejects_mutable_image_and_missing_secret() -> None:
    errors = policy_preflight.validate_values(
        {
            "global": {
                "services": {
                    "chartedImages": {
                        "api": {"image": "registry/api:latest", "secrets": ["JWT_SECRET"]}
                    }
                },
                "secretsCatalog": {},
            }
        }
    )

    assert errors == ["Invalid image for api", "Missing secret JWT_SECRET for api"]