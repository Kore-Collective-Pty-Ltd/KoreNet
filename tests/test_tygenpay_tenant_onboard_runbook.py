import base64
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "Scripts" / "rb_tygenpay_tenant_onboard_001.py"
SPEC = importlib.util.spec_from_file_location("tygenpay_tenant_runbook", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
MODULE.MANIFEST_PATH = ROOT / "deploy" / "k8s" / "tygenpay-tenant.yaml"


def valid_parameters() -> dict:
    return {
        "applicationId": "TENANT-TYGENPAY",
        "institutionName": "TygenPay",
        "bankSlug": "tygenpay",
        "operatorEmail": "operator@tygenpay.example",
        "workloadIdentityClientId": "00000000-0000-4000-8000-000000000001",
        "manifestSha256": MODULE.manifest_digest(),
        "executionIntentObject": {"purpose": "provision TygenPay tenant"},
    }


def configure(monkeypatch, parameters: dict) -> None:
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", MODULE.CONFIRMATION)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "TEST-TYGENPAY")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))


def test_dry_run_performs_no_network_or_kubernetes_calls(monkeypatch, capsys):
    configure(monkeypatch, valid_parameters())
    monkeypatch.setattr(
        MODULE,
        "acquire_service_token",
        lambda: pytest.fail("dry-run must not acquire a token"),
    )
    monkeypatch.setattr(
        MODULE,
        "api_json",
        lambda *args, **kwargs: pytest.fail("dry-run must not call the tenant API"),
    )
    monkeypatch.setattr(
        MODULE,
        "kubectl",
        lambda *args, **kwargs: pytest.fail("dry-run must not call Kubernetes"),
    )

    assert MODULE.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["mode"] == "DRY_RUN"
    assert result["movesMoney"] is False
    assert result["jwtAlgorithm"] == "RS256"
    assert result["manifestSha256"] == MODULE.manifest_digest()


def test_validation_rejects_manifest_drift():
    parameters = valid_parameters()
    parameters["manifestSha256"] = "0" * 64

    with pytest.raises(MODULE.RunbookError, match="manifestSha256"):
        MODULE.validate_parameters(parameters)


def test_validation_rejects_unapproved_operator_shape():
    parameters = valid_parameters()
    parameters["operatorEmail"] = "not-an-email"

    with pytest.raises(MODULE.RunbookError, match="operatorEmail"):
        MODULE.validate_parameters(parameters)


def test_validation_rejects_non_uuid_managed_identity():
    parameters = valid_parameters()
    parameters["workloadIdentityClientId"] = "not-a-uuid"

    with pytest.raises(MODULE.RunbookError, match="workloadIdentityClientId"):
        MODULE.validate_parameters(parameters)


def test_render_manifest_resolves_only_dedicated_identity():
    client_id = valid_parameters()["workloadIdentityClientId"]
    rendered = MODULE.render_manifest(client_id)

    assert "__TYGENPAY_" not in rendered
    assert client_id in rendered
    assert "tygenpay-mtls-client-cert" in rendered
    assert "tygenpay-mtls-client-key" in rendered
    assert "tygenpay-mtls-client-ca" in rendered


def test_workload_identity_rejects_non_rs256_token(monkeypatch):
    header = base64.urlsafe_b64encode(b'{"alg":"HS256"}').rstrip(b"=").decode()
    fake_credential = types.SimpleNamespace(
        get_token=lambda scope: types.SimpleNamespace(
            token=f"{header}.payload.signature"
        )
    )
    fake_identity = types.ModuleType("azure.identity")
    fake_identity.DefaultAzureCredential = lambda: fake_credential
    fake_azure = types.ModuleType("azure")
    fake_azure.identity = fake_identity
    monkeypatch.setitem(sys.modules, "azure", fake_azure)
    monkeypatch.setitem(sys.modules, "azure.identity", fake_identity)

    with pytest.raises(MODULE.RunbookError, match="not RS256"):
        MODULE.acquire_service_token()


def test_verify_tenant_rejects_persisted_domain_mismatch():
    tenant = {
        "applicationId": "TENANT-TYGENPAY",
        "institutionName": "TygenPay",
        "bankSlug": "tygenpay",
        "operatorEmail": "operator@tygenpay.example",
        "primaryDomain": "wrong.korenet.cloud",
        "adminDomain": "tygenpay-admin.korenet.cloud",
    }

    with pytest.raises(MODULE.RunbookError, match="primaryDomain"):
        MODULE.verify_tenant(tenant, "operator@tygenpay.example")


def test_live_mode_never_emits_token(monkeypatch, capsys):
    parameters = valid_parameters()
    parameters["execute"] = True
    configure(monkeypatch, parameters)
    token = "eyJhbGciOiJSUzI1NiJ9.payload.signature"
    monkeypatch.setattr(MODULE, "acquire_service_token", lambda: token)

    def fake_api(method, *args, **kwargs):
        if method == "POST":
            return {
                "success": True,
                "tenantId": "TNT-TYGENPAY",
                "status": "provisioning",
            }
        return {
            "applicationId": "TENANT-TYGENPAY",
            "institutionName": "TygenPay",
            "bankSlug": "tygenpay",
            "operatorEmail": "operator@tygenpay.example",
            "primaryDomain": "tygenpay.korenet.cloud",
            "adminDomain": "tygenpay-admin.korenet.cloud",
        }

    monkeypatch.setattr(MODULE, "api_json", fake_api)

    class Completed:
        def __init__(self, returncode=0, stdout=""):
            self.returncode = returncode
            self.stdout = stdout

    calls = []

    def fake_kubectl(arguments, input_text=None, check=True):
        calls.append((arguments, input_text))
        if arguments[:4] == ["-n", "default", "get", "deployment"]:
            if arguments[-2:] == ["-o", "json"]:
                return Completed(
                    stdout=json.dumps(
                        {
                            "spec": {
                                "template": {
                                    "spec": {
                                        "serviceAccountName": "tygenpay-gateway",
                                        "containers": [{"image": MODULE.GATEWAY_IMAGE}],
                                    }
                                }
                            },
                            "status": {"readyReplicas": 2},
                        }
                    )
                )
            return Completed(returncode=1)
        return Completed()

    monkeypatch.setattr(MODULE, "kubectl", fake_kubectl)
    assert MODULE.main() == 0
    output = capsys.readouterr().out
    assert token not in output
    assert any(arguments[:3] == ["apply", "-f", "-"] for arguments, _ in calls)
    assert "gatewayReadyReplicas" in output
