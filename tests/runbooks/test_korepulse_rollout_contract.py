"""Focused tests for the deterministic KorePulse rollout contract."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts/rb_korepulse_rollout_001.py"
SPEC = ROOT / "config/runbooks/RB-KOREPULSE-ROLLOUT-001.yaml"
CHART = ROOT / "Infrastructure/helm/korenet-umbrella/charts/korepulse"
RBAC = ROOT / "deploy/k8s/mcp-runbook-executor/rbac-korepulse-rollout.yaml"


def load_script():
    spec = importlib.util.spec_from_file_location("rb_korepulse_rollout_001", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_chart_is_digest_aware_and_preserves_8080_to_8081_contract():
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    deployment = (CHART / "templates/deployment.yaml").read_text(encoding="utf-8")
    service = (CHART / "templates/service.yaml").read_text(encoding="utf-8")
    ingress = (CHART / "templates/ingress.yaml").read_text(encoding="utf-8")

    assert values["image"]["repository"] == "korenetsacr.azurecr.io/korepulse"
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", values["image"]["digest"])
    assert values["service"]["http"] == {"port": 8080, "targetPort": 8081}
    assert values["service"]["grpc"] == {"port": 50051, "targetPort": 50051}
    assert "@{{ .Values.image.digest }}" in deployment
    assert "containerPort: {{ .Values.service.http.targetPort }}" in deployment
    assert "containerPort: 50051" in deployment
    assert "targetPort: http" in service
    assert "targetPort: grpc" in service
    assert "ownerNamespace: korenet" in (CHART / "values.yaml").read_text(
        encoding="utf-8"
    )
    assert "ownerRelease: korenet-akskoreneet" in (CHART / "values.yaml").read_text(
        encoding="utf-8"
    )
    assert "eq (.Values.ingress.ownerNamespace" in ingress
    assert "eq (.Values.ingress.ownerRelease" in ingress

    for digest, suffix in ((values["image"]["digest"], "@" + values["image"]["digest"]), ("", ":test-tag")):
        rendered = subprocess.run(
            ["helm", "template", "test", str(CHART), "--show-only", "templates/deployment.yaml",
             "--set", "enabled=true", "--set-string", "image.tag=test-tag",
             "--set-string", "image.digest=" + digest],
            check=True, capture_output=True, text=True, encoding="utf-8",
        ).stdout
        document = yaml.safe_load(rendered)
        container = document["spec"]["template"]["spec"]["containers"][0]
        assert container["image"] == values["image"]["repository"] + suffix


def test_rollout_scope_and_default_dry_run(monkeypatch, capsys):
    module = load_script()
    correlation_id = "123e4567-e89b-42d3-a456-426614174000"
    chart_hash = module.chart_sha256(CHART)
    monkeypatch.setenv("REPO_ROOT", str(ROOT))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", correlation_id)
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "image": "korenetsacr.azurecr.io/korepulse@sha256:" + ("a" * 64),
                "chartSha256": chart_hash,
                "executionIntentObject": {
                    "runbookId": module.RUNBOOK_ID,
                    "movesMoney": False,
                },
            }
        ),
    )
    monkeypatch.setattr(module, "render_chart", lambda chart, image: "rendered")

    assert module.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["mode"] == "DRY_RUN"
    assert result["plan"]["namespace"] == "korenet"
    assert result["plan"]["deployment"] == "korenet-akskoreneet-korepulse"
    assert result["plan"]["container"] == "korepulse"
    assert result["plan"]["canonicalIngress"] == "korenet-akskoreneet-korepulse"
    assert result["plan"]["legacyIngressRemovedAfterHealth"] == "korepulse"
    assert result["plan"]["mutatesArgoApplication"] is False


def test_render_validation_rejects_scope_escape():
    module = load_script()
    image = "korenetsacr.azurecr.io/korepulse@sha256:" + ("a" * 64)
    escaped = yaml.safe_dump_all(
        [
            {
                "apiVersion": "argoproj.io/v1alpha1",
                "kind": "Application",
                "metadata": {"name": "forbidden"},
            }
        ]
    )

    try:
        module.validate_rendered_resources(escaped, image)
    except module.RunbookError as error:
        assert "escaped" in str(error)
    else:
        raise AssertionError("out-of-scope resource was accepted")


def test_render_validation_rejects_duplicate_service_ports():
    module = load_script()
    image = "korenetsacr.azurecr.io/korepulse@sha256:" + ("a" * 64)
    rendered = yaml.safe_dump_all(
        [
            {
                "apiVersion": "apps/v1",
                "kind": "Deployment",
                "metadata": {"name": module.DEPLOYMENT},
                "spec": {
                    "template": {
                        "spec": {
                            "containers": [
                                {
                                    "name": module.CONTAINER,
                                    "image": image,
                                    "ports": [{"name": "http", "containerPort": 8081}],
                                }
                            ]
                        }
                    }
                },
            },
            {
                "apiVersion": "v1",
                "kind": "Service",
                "metadata": {"name": module.SERVICE},
                "spec": {
                    "ports": [
                        {"name": "http", "port": 8080, "targetPort": "http"},
                        {"name": "grpc", "port": 50051, "targetPort": "grpc"},
                        {"name": "legacy", "port": 8081, "targetPort": "http"},
                    ]
                },
            },
            {
                "apiVersion": "networking.k8s.io/v1",
                "kind": "Ingress",
                "metadata": {"name": module.CANONICAL_INGRESS},
            },
        ]
    )

    try:
        module.validate_rendered_resources(rendered, image)
    except module.RunbookError as error:
        assert "exactly named http and grpc ports" in str(error)
    else:
        raise AssertionError("duplicate Service ports were accepted")


def test_snapshot_preserves_exact_live_resource_bytes(monkeypatch, tmp_path):
    module = load_script()
    snapshots = {
        resource: json.dumps(
            {
                "apiVersion": "v1",
                "kind": resource_type.title(),
                "metadata": {
                    "name": name,
                    "resourceVersion": str(index + 100),
                    "uid": f"uid-{index}",
                },
                "status": {"observed": True},
            },
            separators=(",", ":"),
        )
        for index, (resource_type, name) in enumerate(module.RESOURCES)
        for resource in [(resource_type, name)]
    }

    def fake_run(args, timeout=600):
        resource = (args[2], args[3])
        return module.subprocess.CompletedProcess(args, 0, snapshots[resource], "")

    monkeypatch.setattr(module, "run", fake_run)
    existed = module.snapshot_resources(tmp_path)

    assert all(existed.values())
    for resource_type, name in module.RESOURCES:
        assert (tmp_path / f"{resource_type}-{name}.json").read_bytes() == snapshots[
            (resource_type, name)
        ].encode("utf-8")


def test_legacy_ingress_is_deleted_only_between_two_health_gates():
    text = SCRIPT.read_text(encoding="utf-8")
    first_health = text.index("health_before_cleanup = verify_health()")
    delete_legacy = text.index(
        '"delete",\n                        "ingress",\n                        LEGACY_INGRESS'
    )
    second_health = text.index("health_after_cleanup = verify_health()")

    assert first_health < delete_legacy < second_health
    assert "rollback(directory, existed)" in text


def test_apply_commands_pin_the_korenet_namespace():
    text = SCRIPT.read_text(encoding="utf-8")

    assert (
        '"--dry-run=server",\n                    "-n",\n                    NAMESPACE,'
        in text
    )
    assert '["kubectl", "apply", "-n", NAMESPACE, "-f", str(rendered_path)]' in text


def test_spec_and_rbac_exclude_argo_and_financial_execution():
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    rbac_documents = list(yaml.safe_load_all(RBAC.read_text(encoding="utf-8")))
    role = rbac_documents[0]

    assert spec["contract"]["pnrPreflightRequired"] is True
    assert spec["contract"]["approvalEnvelopeRequired"] is True
    assert spec["contract"]["executionIntentRequired"] is True
    # owner-directive-2026-11-22 amended this runbook to live-production
    # posture (79443ce60c); the contract must carry that amendment explicitly.
    assert spec["contract"]["dryRunByDefault"] is False
    assert spec["contract"]["amendedBy"] == "owner-directive-2026-11-22"
    assert spec["contract"]["executablePosture"] == "live-production"
    assert spec["scope"]["argoApplicationMutation"] == "forbidden"
    resources = {resource for rule in role["rules"] for resource in rule["resources"]}
    assert resources == {"deployments", "replicasets", "services", "ingresses", "pods"}
    assert "applications" not in resources
    assert all("create" not in rule["verbs"] for rule in role["rules"])
