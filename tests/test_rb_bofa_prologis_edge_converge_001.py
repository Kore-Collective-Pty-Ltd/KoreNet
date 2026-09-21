import copy
import hashlib
import importlib.util
from pathlib import Path

import pytest
import yaml

SCRIPT = Path(__file__).parents[1] / "Scripts" / "rb_bofa_prologis_edge_converge_001.py"
SPEC = importlib.util.spec_from_file_location("rb_bofa_prologis_edge_converge_001", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def ingress():
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {
            "name": "korenet-api",
            "namespace": "default",
            "resourceVersion": "123",
            "uid": "uid",
            "managedFields": [],
            "annotations": {
                "kubectl.kubernetes.io/last-applied-configuration": "old",
            },
        },
        "spec": {
            "rules": [
                {"host": runbook.HOST, "http": {"paths": []}},
                {"host": "api.korenet.cloud", "http": {"paths": []}},
            ],
            "tls": [
                {
                    "hosts": [runbook.HOST, "api.korenet.cloud"],
                    "secretName": "bank-wildcard-korenet-cloud-tls",
                }
            ],
        },
        "status": {"loadBalancer": {}},
    }


def test_remove_host_preserves_other_routes_and_tls():
    original = ingress()
    updated = runbook.remove_host(original)

    assert original["spec"]["rules"][0]["host"] == runbook.HOST
    assert [rule["host"] for rule in updated["spec"]["rules"]] == ["api.korenet.cloud"]
    assert updated["spec"]["tls"] == [
        {
            "hosts": ["api.korenet.cloud"],
            "secretName": "bank-wildcard-korenet-cloud-tls",
        }
    ]
    assert "status" not in updated
    assert "resourceVersion" not in updated["metadata"]
    assert "kubectl.kubernetes.io/last-applied-configuration" not in updated["metadata"]["annotations"]


def test_remove_host_drops_empty_tls_entry():
    document = ingress()
    document["spec"]["rules"] = [document["spec"]["rules"][0]]
    document["spec"]["tls"][0]["hosts"] = [runbook.HOST]

    updated = runbook.remove_host(document)

    assert updated["spec"]["rules"] == []
    assert updated["spec"]["tls"] == []


def test_manifest_hash_is_bound(tmp_path):
    path = tmp_path / "manifest.yaml"
    path.write_text("kind: ConfigMap\n", encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()

    assert runbook.require_manifest_hash({"manifestSha256": digest}, path) == digest
    with pytest.raises(runbook.RunbookError, match="mismatch"):
        runbook.require_manifest_hash({"manifestSha256": "0" * 64}, path)


def test_restore_input_is_not_mutated():
    document = ingress()
    original = copy.deepcopy(document)
    runbook.sanitize_resource(document)
    assert document == original


def test_missing_generic_ingress_is_rejected_before_rollback_scope():
    snapshots = {
        ("ingress", namespace, name): ingress()
        for namespace, name in runbook.GENERIC_OWNERS
    }
    snapshots[("ingress", "default", "korenet-api")] = None

    with pytest.raises(runbook.RunbookError, match="Expected generic ingress is missing"):
        runbook.require_generic_ingress_snapshots(snapshots)


def test_main_rejects_direct_invocation(monkeypatch):
    monkeypatch.delenv("KORENET_RUNBOOK_ID", raising=False)
    monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    with pytest.raises(runbook.RunbookError, match="KORENET_RUNBOOK_ID"):
        runbook.main()


def test_executor_registration_is_gated_and_dispatches_reviewed_handler():
    root = Path(__file__).parents[1]
    source = (root / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )

    assert (
        "const BOFA_PROLOGIS_EDGE_CONVERGE_RUNBOOK_ID = "
        "'RB-BOFA-PROLOGIS-EDGE-CONVERGE-001'"
    ) in source
    assert "parseBooleanEnv('RUNBOOK_DISABLE_BOFA_PROLOGIS_EDGE_CONVERGE', false)" in source
    assert "pnrPreflightRequired: true" in source
    assert "approvalEnvelopeRequired: true" in source
    assert "movesMoney: false" in source
    assert "setsCustomerVisible: true" in source
    assert "Scripts/rb_bofa_prologis_edge_converge_001.py" in source


def test_executor_image_deployment_and_rbac_include_edge_runbook():
    root = Path(__file__).parents[1]
    dockerfile = (root / "Tools" / "runbook-executor" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    deployment = (
        root / "deploy" / "k8s" / "mcp-runbook-executor" / "deployment.yaml"
    ).read_text(encoding="utf-8")
    rbac = (
        root
        / "deploy"
        / "k8s"
        / "mcp-runbook-executor"
        / "rbac-bofa-prologis-edge.yaml"
    ).read_text(encoding="utf-8")
    staging = (
        root / "Scripts" / "deploy" / "stage-runbook-executor-context.ps1"
    ).read_text(encoding="utf-8")
    phase0_deploy = (
        root / "Scripts" / "Deploy-Phase0RunbookExecutor.ps1"
    ).read_text(encoding="utf-8")
    bootstrap = (
        root / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"
    ).read_text(encoding="utf-8")

    assert "COPY Scripts/rb_bofa_prologis_edge_converge_001.py" in dockerfile
    assert "COPY deploy/k8s/bofa-prologis-edge.yaml" in dockerfile
    assert "RUNBOOK_DISABLE_BOFA_PROLOGIS_H2H_SUBMIT" in deployment
    assert 'value: "true"' in deployment
    assert "RUNBOOK_DISABLE_BOFA_PROLOGIS_EDGE_CONVERGE" in deployment
    assert 'namespace: default' in rbac
    assert 'namespace: korenet' in rbac
    assert 'resources: ["ingresses"]' in rbac
    assert 'resources: ["certificates"]' in rbac
    assert "kind: ClusterRole" not in rbac
    assert '"Scripts/rb_bofa_prologis_edge_converge_001.py"' in staging
    assert 'Copy-RepoPath "deploy/k8s/bofa-prologis-edge.yaml"' in staging
    assert 'Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-bofa-prologis-edge.yaml"' in staging
    assert "kubectl apply -f $BofaEdgeRbacPath" in phase0_deploy
    assert "kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-bofa-prologis-edge.yaml" in bootstrap
    assert 'RB-BOFA-PROLOGIS-EDGE-CONVERGE-001' in bootstrap
    assert 'RB-BOFA-PROLOGIS-H2H-SUBMIT-001' in bootstrap
    assert "BofA Prologis H2H runbook must remain disabled" in bootstrap


def test_bofa_edge_rbac_limits_delete_to_rollback_resources():
    root = Path(__file__).parents[1]
    documents = list(
        yaml.safe_load_all(
            (
                root
                / "deploy"
                / "k8s"
                / "mcp-runbook-executor"
                / "rbac-bofa-prologis-edge.yaml"
            ).read_text(encoding="utf-8")
        )
    )
    default_role = next(
        document
        for document in documents
        if document["kind"] == "Role"
        and document["metadata"]["namespace"] == "default"
    )

    delete_rules = [
        rule for rule in default_role["rules"] if "delete" in rule["verbs"]
    ]
    assert all(rule.get("resourceNames") for rule in delete_rules)
    assert {
        (tuple(rule["resources"]), tuple(rule["resourceNames"]))
        for rule in delete_rules
    } == {
        (("configmaps",), ("bofa-prologis-edge-network-contract",)),
        (("ingresses",), ("bofa-prologis-edge",)),
        (("certificates",), ("bank-wildcard-korenet-cloud-tls",)),
    }


def test_handler_does_not_require_cluster_wide_ingress_list():
    source = SCRIPT.read_text(encoding="utf-8")
    assert '["get", "ingress", "-A"' not in source
