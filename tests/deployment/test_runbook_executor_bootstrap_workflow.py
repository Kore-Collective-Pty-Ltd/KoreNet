"""Governance checks for the runbook-executor bootstrap workflow."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml"
SELF_ROLLOUT_RBAC = ROOT / "deploy/k8s/mcp-runbook-executor/self-rollout-rbac.yaml"
GLOBALPIPELINES_RBAC = (
    ROOT / "deploy/k8s/mcp-runbook-executor/rbac-globalpipelines.yaml"
)


def test_bootstrap_checks_job_create_for_bound_executor_service_account():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    rbac = SELF_ROLLOUT_RBAC.read_text(encoding="utf-8")
    check_start = workflow.index("kubectl auth can-i create jobs.batch")
    check_end = workflow.index(
        "kubectl auth can-i patch deployment/mcp-runbook-executor", check_start
    )
    job_create_check = workflow[check_start:check_end]
    patch_check_end = workflow.index(
        "kubectl auth can-i patch applications.argoproj.io", check_end
    )
    patch_check = workflow[check_end:patch_check_end]

    assert "name: mcp-runbook-executor-sa" in rbac
    assert "mcp-runbook-executor-sa" in job_create_check
    assert "mcp-eventbus-sa" not in job_create_check
    assert "mcp-runbook-executor-sa" in patch_check
    assert "mcp-eventbus-sa" not in patch_check


def test_bootstrap_restores_uid_bound_prior_pod_template():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert 'DEPLOYMENT_SNAPSHOT="$(mktemp)"' in workflow
    assert "trap 'rm -f \"${DEPLOYMENT_SNAPSHOT}\"' EXIT" in workflow
    assert "ROLLOUT_STARTED=false" in workflow
    assert 'if [ "${ROLLOUT_STARTED}" = "true" ]; then' in workflow
    assert '--type=json --patch-file "${DEPLOYMENT_SNAPSHOT}"' in workflow
    assert workflow.index("ROLLOUT_STARTED=true") < workflow.index(
        'patch "deployment/${DEPLOYMENT}" --type=strategic'
    )
    assert "for name in AZURE_CONFIG_DIR" not in workflow
    assert '"name": "AZURE_CONFIG_DIR", "value": "/tmp/.azure"' in workflow


def test_bootstrap_snapshot_preserves_all_template_fields():
    import json
    import os
    import re
    import subprocess
    import sys

    workflow = WORKFLOW.read_text(encoding="utf-8")
    emitter = re.search(r"python -c '([^']*document=json.load[^']*)'", workflow).group(
        1
    )
    template = {
        "metadata": {"annotations": {"existing": "retained"}},
        "spec": {
            "containers": [
                {
                    "name": "executor",
                    "image": "prior",
                    "env": [{"name": "EXISTING", "value": "test-only"}],
                }
            ],
            "volumes": [
                {"name": "evidence", "persistentVolumeClaim": {"claimName": "durable"}}
            ],
        },
    }
    document = {
        "metadata": {"uid": "original-deployment"},
        "spec": {"template": template},
    }
    env = {**os.environ, "DEPLOY_HOLDER": "test-lock-holder"}
    result = subprocess.run(
        [sys.executable, "-c", emitter],
        input=json.dumps(document),
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    assert json.loads(result.stdout) == [
        {"op": "test", "path": "/metadata/uid", "value": "original-deployment"},
        {
            "op": "add",
            "path": "/metadata/annotations/deploy.korenet~1lock-holder",
            "value": "test-lock-holder",
        },
        {"op": "replace", "path": "/spec/template", "value": template},
    ]
    missing = subprocess.run(
        [sys.executable, "-c", emitter],
        input="{}",
        capture_output=True,
        text=True,
        env=env,
    )
    assert missing.returncode != 0
    assert missing.stdout == ""


def test_bootstrap_attempts_deployment_recovery_after_csi_failure(tmp_path):
    import os
    import shutil
    import subprocess

    import pytest

    bash = (
        str(
            Path(os.environ.get("ProgramFiles", "C:/Program Files"))
            / "Git/bin/bash.exe"
        )
        if os.name == "nt"
        else shutil.which("bash")
    )
    if not bash or not Path(bash).is_file():
        pytest.skip("Bash is unavailable")
    workflow = WORKFLOW.read_text(encoding="utf-8")
    rollback = (
        "rollback() {"
        + workflow.split("rollback() {", 1)[1].split("trap rollback ERR", 1)[0]
    )
    script = tmp_path / "rollback-test.sh"
    script.write_text(
        "set -euo pipefail\nNAMESPACE=test\nDEPLOYMENT=executor\nCSI_UPDATED=true\nROLLOUT_STARTED=true\nCSI_SNAPSHOT=unused-csi.json\nDEPLOYMENT_SNAPSHOT=unused-deployment.json\n"
        + 'kubectl() { printf "%s\\n" "$*"; case "$*" in *secretproviderclass*) return 9;; esac; }\n'
        + rollback
        + "\ntrap rollback ERR\nfalse\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [bash, str(script)], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 1
    assert (
        "patch deployment/executor --type=json --patch-file unused-deployment.json"
        in result.stdout
    )
    assert "rollout status deployment/executor" in result.stdout
    assert "rollback incomplete" in result.stdout


def test_bootstrap_preserves_sa_bank_executor_target_environment():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    expected = {
        "AZURE_SUBSCRIPTION_ID": "5ebb02ce-71f3-409b-91d3-e33bd7352b03",
        "SA_BANK_AKS_SUBSCRIPTION_ID": "5ebb02ce-71f3-409b-91d3-e33bd7352b03",
        "SA_BANK_AKS_RESOURCE_GROUP": "rg-korenet-banks-southafricanorth",
        "SA_BANK_AKS_CLUSTER_NAME": "aks-korenet-banks-southafricanorth",
    }
    for name, value in expected.items():
        assert f'{{"name": "{name}", "value": "{value}"}}' in workflow
        assert f"env[?(@.name=='{name}')].value" in workflow


def test_bootstrap_verifies_globalpipelines_registration_contract():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "RB-GLOBALPIPELINES-ROLLOUT-001" in workflow
    assert "GlobalPipelines rollout runbook is not registered" in workflow
    assert "globalPipelines.executable !== true" in workflow
    assert "globalPipelines.movesMoney !== false" in workflow


def test_bootstrap_binds_globalpipelines_rollout_to_actual_executor_identity():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    rbac = GLOBALPIPELINES_RBAC.read_text(encoding="utf-8")

    assert "name: globalpipelines-rollout-executor" in rbac
    assert "name: mcp-runbook-executor-sa" in rbac
    assert "name: mcp-eventbus-sa" not in rbac
    assert "rbac-globalpipelines.yaml" in workflow
    for resource in (
        "deployments.apps/globalpipelines",
        "services/globalpipelines",
        "secretproviderclasses.secrets-store.csi.x-k8s.io/globalpipelines-keyvault",
    ):
        assert f"kubectl auth can-i patch {resource}" in workflow
    assert (
        workflow.count(
            "--as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa"
        )
        >= 4
    )


def test_globalpipelines_rollout_rbac_scopes_existing_object_mutation():
    docs = [
        doc
        for doc in yaml.safe_load_all(GLOBALPIPELINES_RBAC.read_text(encoding="utf-8"))
        if doc
    ]
    role = next(doc for doc in docs if doc.get("kind") == "Role")

    for resource, resource_name in (
        ("deployments", "globalpipelines"),
        ("services", "globalpipelines"),
        ("secretproviderclasses", "globalpipelines-keyvault"),
    ):
        mutation_rules = [
            rule
            for rule in role["rules"]
            if resource in rule.get("resources", [])
            and any(
                verb in rule.get("verbs", []) for verb in ("patch", "update", "delete")
            )
        ]
        assert mutation_rules
        assert all(
            rule.get("resourceNames") == [resource_name] for rule in mutation_rules
        )

    assert any(
        rule.get("resources") == ["deployments"] and rule.get("verbs") == ["create"]
        for rule in role["rules"]
    )


def test_bootstrap_applies_and_rolls_back_prologis_signing_key_csi():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "CSI_SNAPSHOT=/tmp/runbook-executor-governance-spc.json" in workflow
    assert "-o jsonpath='{.spec}' >> \"${CSI_SNAPSHOT}\"" in workflow
    assert '--type=merge --patch-file "${CSI_SNAPSHOT}"' in workflow
    assert 'kubectl replace -f "${CSI_SNAPSHOT}"' not in workflow
    assert (
        "kubectl apply -f deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml"
        in workflow
    )
    assert "objectAlias: KORENET_TENANT_PROVISIONING_SIGNING_KEY" in workflow
    assert "objectAlias: KORENET_API_JWT_SECRET" in workflow
    assert "get secret korenet-api-jwt" in workflow
    assert (
        "test -s /mnt/runbook-executor-kv/KORENET_TENANT_PROVISIONING_SIGNING_KEY"
        in workflow
    )
    assert "test -s /mnt/runbook-executor-kv/KORENET_API_JWT_SECRET" in workflow


def test_bootstrap_projects_api_jwt_from_key_vault():
    provider = (
        ROOT / "deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml"
    ).read_text(encoding="utf-8")

    assert "objectName: JWT--SecretKey" in provider
    assert "objectAlias: KORENET_API_JWT_SECRET" in provider
    assert "secretName: korenet-api-jwt" in provider
    assert "key: jwt-secret" in provider
