import copy
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

SCRIPT = Path(__file__).parents[1] / "Scripts" / "rb_bofa_prologis_edge_converge_001.py"
SPEC = importlib.util.spec_from_file_location(
    "rb_bofa_prologis_edge_converge_001", SCRIPT
)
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
    assert (
        "kubectl.kubernetes.io/last-applied-configuration"
        not in updated["metadata"]["annotations"]
    )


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

    with pytest.raises(
        runbook.RunbookError, match="Expected generic ingress is missing"
    ):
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
    assert (
        "parseBooleanEnv('RUNBOOK_DISABLE_BOFA_PROLOGIS_EDGE_CONVERGE', false)"
        in source
    )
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
    phase0_deploy = (root / "Scripts" / "Deploy-Phase0RunbookExecutor.ps1").read_text(
        encoding="utf-8"
    )
    bootstrap = (
        root / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"
    ).read_text(encoding="utf-8")

    payload_manifest = (
        (root / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    )

    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    for path in (
        "Scripts/rb_bofa_prologis_edge_converge_001.py",
        "deploy/k8s/bofa-prologis-edge.yaml",
    ):
        assert f"{path}|{path}" in payload_manifest
    assert "RUNBOOK_DISABLE_BOFA_PROLOGIS_H2H_SUBMIT" in deployment
    assert 'value: "true"' in deployment
    assert "RUNBOOK_DISABLE_BOFA_PROLOGIS_EDGE_CONVERGE" in deployment
    assert "namespace: default" in rbac
    assert "namespace: korenet" in rbac
    assert 'resources: ["ingresses"]' in rbac
    assert 'resources: ["certificates"]' in rbac
    assert "kind: ClusterRole" not in rbac
    assert '"Scripts/rb_bofa_prologis_edge_converge_001.py"' in staging
    assert 'Copy-RepoPath "deploy/k8s/bofa-prologis-edge.yaml"' in staging
    assert (
        'Copy-RepoPath "deploy/k8s/mcp-runbook-executor/rbac-bofa-prologis-edge.yaml"'
        in staging
    )
    assert "kubectl apply -f $BofaEdgeRbacPath" in phase0_deploy
    assert (
        "kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-bofa-prologis-edge.yaml"
        in bootstrap
    )
    assert "RB-BOFA-PROLOGIS-EDGE-CONVERGE-001" in bootstrap
    assert "RB-BOFA-PROLOGIS-H2H-SUBMIT-001" in bootstrap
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
        if document["kind"] == "Role" and document["metadata"]["namespace"] == "default"
    )

    delete_rules = [rule for rule in default_role["rules"] if "delete" in rule["verbs"]]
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


@pytest.fixture
def phase0_probe(tmp_path):
    powershell = shutil.which("pwsh")
    assert powershell, "PowerShell is required for offline Phase-0 gate tests"
    root = Path(__file__).parents[1]
    replica = tmp_path / "repo"
    script_path = "Scripts/Deploy-Phase0RunbookExecutor.ps1"
    rbac_path = "deploy/k8s/mcp-runbook-executor/rbac-bofa-prologis-edge.yaml"
    for relative in (
        script_path,
        rbac_path,
        "infra/phase0-runbook-executor.bicep",
        "deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml",
        "deploy/k8s/mcp-runbook-executor/deployment.yaml",
    ):
        destination = replica / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / relative, destination)
    registry = tmp_path / "test-authorities.json"
    registry.write_text(
        json.dumps(
            [
                {
                    "authorityId": "unit-test-authority",
                    "enabled": True,
                    "roles": ["unit-test"],
                    "sourceChannels": ["unit-test"],
                    "algorithms": ["RS256"],
                    "publicKeyPem": "-----BEGIN PUBLIC KEY-----\nunit-test\n-----END PUBLIC KEY-----",
                }
            ]
        ),
        encoding="utf-8",
    )
    wrapper = r"""
$ErrorActionPreference = 'Stop'
$global:Calls = [System.Collections.Generic.List[object]]::new()
function global:az {
    $global:Calls.Add(@{tool='az'; arguments=@($args)})
    $global:LASTEXITCODE = 0
    if ($args[0] -eq 'ad') { return 'unit-test-principal' }
    if ($args[0] -eq 'deployment' -and $args[2] -eq 'show') {
        return 'unit-test-receipt-key-id'
    }
}
function global:kubectl {
    $global:Calls.Add(@{tool='kubectl'; arguments=@($args)})
    $global:LASTEXITCODE = 0
    if ($args[0] -eq 'apply' -and $args[2] -eq $env:PHASE0_TEST_RBAC) {
        $global:LASTEXITCODE = [int]$env:PHASE0_TEST_RBAC_EXIT
    }
}
function global:Read-Host { return $env:PHASE0_TEST_CONFIRMATION }
$parameters = @{}
if ($env:PHASE0_TEST_EXECUTE -eq 'true') {
    $parameters.Execute = $true
    $parameters.TrustedAuthorityRegistryPath = $env:PHASE0_TEST_REGISTRY
    $parameters.TeamsWebhookUrl = 'https://example.invalid/unit-test'
}
$failure = $null
try { & $env:PHASE0_TEST_SCRIPT @parameters }
catch { $failure = $_.Exception.Message }
'PHASE0_TEST_RESULT=' + (@{error=$failure; calls=@($global:Calls)} | ConvertTo-Json -Depth 10 -Compress)
"""

    def invoke(*, execute=False, confirmation="rejected", rbac_exit=0, missing=False):
        if missing:
            (replica / rbac_path).unlink()
        result = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-Command", wrapper],
            env={
                **os.environ,
                "PHASE0_TEST_SCRIPT": str(replica / script_path),
                "PHASE0_TEST_RBAC": str(replica / rbac_path),
                "PHASE0_TEST_REGISTRY": str(registry),
                "PHASE0_TEST_EXECUTE": str(execute).lower(),
                "PHASE0_TEST_CONFIRMATION": confirmation,
                "PHASE0_TEST_RBAC_EXIT": str(rbac_exit),
            },
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            check=True,
        )
        payload = next(
            line.removeprefix("PHASE0_TEST_RESULT=")
            for line in result.stdout.splitlines()
            if line.startswith("PHASE0_TEST_RESULT=")
        )
        return json.loads(payload), result.stdout

    return invoke


def test_phase0_plan_lists_bofa_rbac_without_applying(phase0_probe):
    result, output = phase0_probe()
    assert result["error"] is None
    assert (
        "rbac-bofa-prologis-edge.yaml (requires confirmation phrase at runtime)"
        in output
    )
    assert not [call for call in result["calls"] if call["tool"] == "kubectl"]
    assert [call["arguments"][:3] for call in result["calls"]] == [["ad", "sp", "show"]]


def test_phase0_missing_bofa_rbac_fails_before_external_commands(phase0_probe):
    result, _ = phase0_probe(execute=True, missing=True)
    assert "Missing required artifact:" in result["error"]
    assert "rbac-bofa-prologis-edge.yaml" in result["error"]
    assert result["calls"] == []


def test_phase0_rejected_confirmation_never_applies_bofa_rbac(phase0_probe):
    result, _ = phase0_probe(execute=True)
    assert result["error"] == "Rollout not confirmed."
    arguments = [
        call["arguments"] for call in result["calls"] if call["tool"] == "kubectl"
    ]
    assert not any("rbac-bofa-prologis-edge.yaml" in str(args) for args in arguments)
    assert not any("deployment.yaml" in str(args) for args in arguments)


@pytest.mark.parametrize("rbac_exit", [0, 7])
def test_phase0_bofa_rbac_apply_controls_rollout(phase0_probe, rbac_exit):
    result, _ = phase0_probe(
        execute=True,
        confirmation="CONFIRM RUNBOOK EXECUTION: RB-PHASE0-EXECUTOR-BRINGUP-001",
        rbac_exit=rbac_exit,
    )
    arguments = [
        call["arguments"] for call in result["calls"] if call["tool"] == "kubectl"
    ]
    rbac_calls = [
        args for args in arguments if "rbac-bofa-prologis-edge.yaml" in str(args)
    ]
    deployment_calls = [args for args in arguments if "deployment.yaml" in str(args)]
    rollout_calls = [args for args in arguments if args[:2] == ["rollout", "status"]]
    assert len(rbac_calls) == 1
    if rbac_exit:
        assert result["error"] == "BofA Prologis edge RBAC apply failed."
        assert not deployment_calls
        assert not rollout_calls
    else:
        assert result["error"] is None
        assert len(deployment_calls) == len(rollout_calls) == 1
        assert arguments.index(rbac_calls[0]) < arguments.index(deployment_calls[0])
        assert arguments.index(deployment_calls[0]) < arguments.index(rollout_calls[0])
