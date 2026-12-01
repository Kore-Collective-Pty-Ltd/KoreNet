import hashlib
import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
RUNBOOK_PATH = ROOT / "Scripts/rb_korenet_cloud_m365_signin_001.py"
SPEC = importlib.util.spec_from_file_location(
    "rb_korenet_cloud_m365_signin_001", RUNBOOK_PATH
)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def test_vip_ingress_is_apex_only():
    manifest = yaml.safe_load(
        (ROOT / "deploy/k8s/korenet-vip-cloud-ingress.yaml").read_text(encoding="utf-8")
    )

    assert manifest["metadata"]["namespace"] == "default"
    assert manifest["metadata"]["annotations"]["korenet.cloud/m365-required"] == "true"
    assert [rule["host"] for rule in manifest["spec"]["rules"]] == ["korenet.cloud"]
    assert manifest["spec"]["tls"][0]["hosts"] == ["korenet.cloud"]
    backend = manifest["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]
    assert backend == {"name": "korenet-vip-portal", "port": {"number": 80}}


def test_vip_login_is_m365_only():
    source = (ROOT / "frontend/src/components/VIPLogin.tsx").read_text(encoding="utf-8")

    assert "Sign in with Microsoft 365 Business" in source
    assert "https://api.korenet.cloud" in source
    assert "/api/Auth/login/m365" in source
    assert "m365_token" in source
    assert "endsWith('@korenet.cloud')" in source
    assert "endsWith('@korenet.vip')" not in source
    assert 'type="password"' not in source
    assert "Quick Login" not in source
    assert "/api/onboarding/login" not in source


def test_every_vip_route_requires_a_user():
    source = (ROOT / "frontend/src/App.tsx").read_text(encoding="utf-8")

    assert 'element={user ? <ProofOfReserves /> : <Navigate to="/login" />}' in source
    assert (
        'element={user ? <PayrollReadinessDashboard /> : <Navigate to="/login" />}'
        in source
    )


def test_runbook_removes_vip_hosts_from_tenant_ingress():
    snapshot = {
        "spec": {
            "rules": [
                {"host": "korenet.cloud"},
                {"host": "www.korenet.cloud"},
                {"host": "tenant.korenet.cloud"},
            ],
            "tls": [
                {
                    "hosts": [
                        "korenet.cloud",
                        "www.korenet.cloud",
                        "tenant.korenet.cloud",
                    ]
                }
            ],
        }
    }

    desired = runbook.tenant_ingress_without_vip_hosts(snapshot)

    assert [rule["host"] for rule in desired["spec"]["rules"]] == [
        "tenant.korenet.cloud"
    ]
    assert desired["spec"]["tls"][0]["hosts"] == ["tenant.korenet.cloud"]
    assert snapshot["spec"]["rules"][0]["host"] == "korenet.cloud"


def test_runbook_parameters_are_hash_and_intent_bound():
    manifest = (ROOT / runbook.MANIFEST).read_bytes()
    valid = {
        "vipImage": "korenetsacr.azurecr.io/vip-portal-frontend@sha256:" + "a" * 64,
        "ingressManifestSha256": hashlib.sha256(manifest).hexdigest(),
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": runbook.REQUESTED_ACTION,
            "verificationOnly": False,
        },
    }

    runbook.validate_parameters(valid, manifest)
    with pytest.raises(runbook.RunbookError, match="immutable"):
        runbook.validate_parameters(
            {**valid, "vipImage": "vip-portal-frontend:latest"}, manifest
        )
    with pytest.raises(runbook.RunbookError, match="does not match"):
        runbook.validate_parameters(
            {**valid, "ingressManifestSha256": "0" * 64}, manifest
        )


def test_executor_registration_and_build_context_are_complete():
    source = (ROOT / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    dockerfile = (ROOT / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    payload = (
        (ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    )

    assert "KORENET_CLOUD_M365_RUNBOOK_ID" in source
    assert "registrationStatus: 'ACTIVE'" in source
    assert "implementationStatus: 'READY'" in source
    assert "eligibleOnlyAfterArming: true" in source
    # The executor image stages runbook assets through the payload manifest.
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    for asset in (
        "Scripts/rb_korenet_cloud_m365_signin_001.py",
        "deploy/k8s/korenet-vip-cloud-ingress.yaml",
        "config/runbooks/RB-KORENET-CLOUD-M365-SIGNIN-001.yaml",
    ):
        assert f"{asset}|{asset}" in payload

    runbook_spec = yaml.safe_load(
        (ROOT / "config/runbooks/RB-KORENET-CLOUD-M365-SIGNIN-001.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert runbook_spec["status"] == "ACTIVE"
    assert runbook_spec["decision"]["canonicalHost"] == "korenet.cloud"
    assert runbook_spec["decision"]["forbiddenVipHosts"] == [
        "www.korenet.cloud",
        "vip.korenet.cloud",
    ]


def test_executor_rbac_is_resource_scoped():
    documents = list(
        yaml.safe_load_all(
            (
                ROOT / "deploy/k8s/mcp-runbook-executor/rbac-korenet-cloud-m365.yaml"
            ).read_text(encoding="utf-8")
        )
    )
    default_role, _, tenant_role, _ = documents
    assert default_role["rules"][0]["resourceNames"] == ["korenet-vip-portal"]
    assert default_role["rules"][1]["resourceNames"] == ["korenet-vip-cloud"]
    assert tenant_role["rules"][0]["resourceNames"] == ["korenet-portal"]
    assert all(
        "create" not in rule["verbs"]
        for role in (default_role, tenant_role)
        for rule in role["rules"]
    )
    assert all(
        "delete" not in rule["verbs"]
        for role in (default_role, tenant_role)
        for rule in role["rules"]
    )

    workflow = (
        ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml"
    ).read_text(encoding="utf-8")
    assert (
        "kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-korenet-cloud-m365.yaml"
        in workflow
    )
    assert "kubectl auth can-i patch ingress/korenet-portal" in workflow
