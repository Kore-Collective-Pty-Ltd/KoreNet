from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
RUNBOOK_ID = "RB-TIER-ONE-TRADING-ROLLOUT-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
IMAGE = "korenetsacr.azurecr.io/korenet/tier-one-trading@sha256:" + "a" * 64


def load_runbook_module():
    path = ROOT / "Scripts/rb_tier_one_trading_rollout_001.py"
    spec = importlib.util.spec_from_file_location("tier_one_rollout", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def invoke(parameters, phrase=PHRASE):
    env = {
        **os.environ,
        "REPO_ROOT": str(ROOT),
        "KORENET_RUNBOOK_ID": RUNBOOK_ID,
        "KORENET_CORRELATION_ID": "00000000-0000-4000-8000-000000000001",
        "KORENET_CONFIRMATION_PHRASE": phrase,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(parameters),
    }
    return subprocess.run(
        [sys.executable, "Scripts/rb_tier_one_trading_rollout_001.py"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def valid_parameters(**overrides):
    parameters = {
        "image": IMAGE,
        "workloadIdentityClientId": "11111111-1111-4111-8111-111111111111",
        "manifestSha256": hashlib.sha256(
            (ROOT / "deploy/k8s/tier-one-trading/deployment.yaml").read_bytes()
        ).hexdigest(),
        "koretradexIngressSha256": hashlib.sha256(
            (ROOT / "clients/kcm1-trading/ingress.yaml").read_bytes()
        ).hexdigest(),
        "executionIntentObject": {"intent": "TIER_ONE_HOST_CUTOVER"},
        "execute": False,
    }
    parameters.update(overrides)
    return parameters


def test_dry_run_validates_both_hosts_without_kubectl():
    result = invoke(valid_parameters())

    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["mode"] == "DRY_RUN"
    assert payload["movesMoney"] is False
    assert payload["plan"]["tierOneHost"] == "trading.korenet.cloud"
    assert payload["plan"]["koreTradeXHost"] == "koretradex.korenet.cloud"
    assert payload["plan"]["requiredWorkspaceBackend"] == "postgresql"
    assert payload["plan"]["workspaceWritesRequired"] is True
    assert payload["plan"]["eventRoutingRequired"] is True
    assert payload["plan"]["rbacRequired"] is True
    assert payload["plan"]["orchestrationRequired"] is True
    assert payload["plan"]["m365AuthenticationRequired"] is True
    assert payload["plan"]["m365Callback"] == (
        "https://trading.korenet.cloud/auth/callback"
    )


def test_m365_contract_requires_configured_tenant_domain_and_exact_callback():
    module = load_runbook_module()
    result = module.validate_m365_auth_contract(
        200,
        {
            "m365_configured": True,
            "allow_all_m365_users": False,
            "required_domain": "korenet.cloud",
            "tenant_id": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
        },
        302,
        "https://login.microsoftonline.com/tenant/oauth2/v2.0/authorize?"
        "client_id=client&redirect_uri=https%3A%2F%2Ftrading.korenet.cloud%2Fauth%2Fcallback",
    )

    assert result["configured"] is True
    assert result["callback"] == "https://trading.korenet.cloud/auth/callback"


@pytest.mark.parametrize(
    ("status_payload", "location", "error"),
    [
        (
            {
                "m365_configured": False,
                "allow_all_m365_users": False,
                "required_domain": "korenet.cloud",
                "tenant_id": "tenant",
            },
            "https://login.microsoftonline.com/tenant/oauth2/v2.0/authorize?client_id=client",
            "not configured",
        ),
        (
            {
                "m365_configured": True,
                "allow_all_m365_users": False,
                "required_domain": "korenet.cloud",
                "tenant_id": "tenant",
            },
            "https://login.microsoftonline.com/tenant/oauth2/v2.0/authorize?"
            "client_id=client&redirect_uri=https%3A%2F%2Fevil.example%2Fauth%2Fcallback",
            "redirect contract",
        ),
    ],
)
def test_m365_contract_fails_closed(status_payload, location, error):
    module = load_runbook_module()
    with pytest.raises(RuntimeError, match=error):
        module.validate_m365_auth_contract(200, status_payload, 302, location)


def test_rejects_floating_image():
    result = invoke(
        valid_parameters(image="korenetsacr.azurecr.io/korenet/tier-one-trading:latest")
    )
    assert result.returncode == 5


def test_rejects_invalid_workload_identity_client_id():
    result = invoke(valid_parameters(workloadIdentityClientId="not-a-uuid"))
    assert result.returncode == 12


def test_rejects_manifest_drift():
    result = invoke(valid_parameters(manifestSha256="0" * 64))
    assert result.returncode == 7


def test_rejects_koretradex_ingress_drift():
    result = invoke(valid_parameters(koretradexIngressSha256="0" * 64))
    assert result.returncode == 8


def test_rejects_confirmation_mismatch():
    result = invoke(valid_parameters(), phrase="wrong")
    assert result.returncode == 3


def test_rollout_verifies_root_identity_and_tracks_secret_provider_rollback():
    script = (ROOT / "Scripts/rb_tier_one_trading_rollout_001.py").read_text()
    runbook = (
        ROOT / "config/runbooks/RB-TIER-ONE-TRADING-ROLLOUT-001.yaml"
    ).read_text()

    assert '"Tier One Trading Platform" not in root' in script
    assert '"KoreTradeX" in root' in script
    assert 'workspace.get("durable") is not True' in script
    assert 'workspace.get("backend") != "postgresql"' in script
    assert 'event_routing.get("ready") is not True' in script
    assert 'rbac.get("enforced") is not True' in script
    assert '"tier_one_operator" not in' in script
    assert '"request-review"' in script
    assert 'status_payload.get("m365_configured") is not True' in script
    assert 'redirect_uri != "https://trading.korenet.cloud/auth/callback"' in script
    assert "secretproviderclass/tier-one-trading-keyvault" in runbook


def test_rollout_uses_server_side_apply_for_validation_and_commit():
    script = (ROOT / "Scripts/rb_tier_one_trading_rollout_001.py").read_text()

    assert script.count('"--server-side"') == 4
    assert script.count('"--force-conflicts"') == 3
    assert 'f"--field-manager={FIELD_MANAGER}"' in script
    assert '"--dry-run=server"' in script


def test_reconciliation_manifest_limits_forced_field_ownership():
    module = load_runbook_module()
    manifest = (ROOT / "deploy/k8s/tier-one-trading/deployment.yaml").read_text()
    rendered = module.render_manifest(
        manifest, IMAGE, "11111111-1111-4111-8111-111111111111"
    )
    documents = [
        document
        for document in __import__("yaml").safe_load_all(
            module.build_reconciliation_manifest(rendered)
        )
        if document
    ]

    assert [document["kind"] for document in documents] == [
        "ConfigMap",
        "SecretProviderClass",
        "ServiceAccount",
        "Deployment",
    ]
    deployment = documents[3]
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    assert set(container) == {"name", "image", "envFrom", "env"}
    assert container["image"] == IMAGE
    assert [item["name"] for item in container["env"]] == [
        "M365_CLIENT_ID",
        "M365_CLIENT_SECRET",
        "M365_TENANT_ID",
    ]
    assert documents[1]["spec"] == {
        "parameters": {"clientID": "11111111-1111-4111-8111-111111111111"}
    }


def test_remaining_manifest_excludes_scoped_reconciliation_resources():
    module = load_runbook_module()
    manifest = (ROOT / "deploy/k8s/tier-one-trading/deployment.yaml").read_text()
    rendered = module.render_manifest(
        manifest, IMAGE, "11111111-1111-4111-8111-111111111111"
    )
    documents = [
        document
        for document in yaml.safe_load_all(module.build_remaining_manifest(rendered))
        if document
    ]

    assert [document["kind"] for document in documents] == [
        "NetworkPolicy",
        "Service",
        "Ingress",
    ]


def test_rollout_removes_only_legacy_azure_credentials():
    module = load_runbook_module()

    assert module.legacy_azure_env_cleanup_args(dry_run=False) == [
        "kubectl",
        "set",
        "env",
        "deployment/tier-one-trading",
        "AZURE_CLIENT_ID-",
        "AZURE_CLIENT_SECRET-",
        "AZURE_TENANT_ID-",
        "-n",
        "default",
    ]
    assert module.legacy_azure_env_cleanup_args(dry_run=True)[-3:] == [
        "--dry-run=server",
        "-o",
        "name",
    ]


def test_manifest_requires_runtime_image_substitution_and_optional_configmap():
    manifest = (ROOT / "deploy/k8s/tier-one-trading/deployment.yaml").read_text()

    assert "REPLACE_WITH_APPROVED_DIGEST" not in manifest
    module = load_runbook_module()
    rendered = module.render_manifest(
        manifest, IMAGE, "11111111-1111-4111-8111-111111111111"
    )
    rendered_documents = [
        document for document in yaml.safe_load_all(rendered) if document
    ]
    rendered_deployment = next(
        document for document in rendered_documents if document["kind"] == "Deployment"
    )
    assert (
        rendered_deployment["spec"]["template"]["spec"]["containers"][0]["image"]
        == IMAGE
    )
    documents = [document for document in yaml.safe_load_all(manifest) if document]
    deployment = next(
        document for document in documents if document["kind"] == "Deployment"
    )
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    assert container["envFrom"] == [
        {
            "configMapRef": {
                "name": "tier-one-trading-upstreams",
                "optional": False,
            }
        }
    ]
