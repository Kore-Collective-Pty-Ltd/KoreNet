import importlib.util
import json
import os
import sys
import types
from pathlib import Path

import pytest
import yaml

SCRIPT = (
    Path(__file__).parents[1] / "Scripts" / "rb_investec_pb_secret_provision_001.py"
)
SPEC = importlib.util.spec_from_file_location("investec_runbook", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def dormant_deployment():
    return {
        "metadata": {"resourceVersion": "42"},
        "spec": {
            "replicas": 2,
            "strategy": {"rollingUpdate": {"maxSurge": 0, "maxUnavailable": "100%"}},
            "template": {
                "spec": {
                    "serviceAccountName": "investec-pb",
                    "containers": [
                        {
                            "name": "investec-pb",
                            "env": [
                                {
                                    "name": "INVESTEC_CLIENT_ID",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": "investec-pb-secrets",
                                            "key": "clientId",
                                            "optional": True,
                                        }
                                    },
                                },
                                {
                                    "name": "INVESTEC_CLIENT_SECRET",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": "investec-pb-secrets",
                                            "key": "clientSecret",
                                            "optional": True,
                                        }
                                    },
                                },
                                {
                                    "name": "INVESTEC_API_KEY",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": "investec-pb-secrets",
                                            "key": "apiKey",
                                            "optional": True,
                                        }
                                    },
                                },
                            ],
                        }
                    ],
                }
            },
        },
    }


def valid_parameters():
    return {
        "operatorIdentity": "Investec platform operator",
        "reason": "Activate the approved dormant Investec credential projection.",
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": runbook.REQUESTED_ACTION,
            "movesMoney": False,
            "financialExecution": False,
            "quorumRequired": True,
        },
    }


def test_committed_manifest_preserves_exact_dormant_spc_contract():
    manifest_path = Path(__file__).parents[1] / "services" / "investec-pb" / "k8s.yaml"
    documents = list(yaml.safe_load_all(manifest_path.read_text(encoding="utf-8")))
    deployment = next(
        document
        for document in documents
        if document.get("kind") == "Deployment"
        and document.get("metadata", {}).get("name") == runbook.DEPLOYMENT
    )
    spc = next(
        document
        for document in documents
        if document.get("kind") == "SecretProviderClass"
        and document.get("metadata", {}).get("name") == runbook.SPC
    )

    assert runbook.deployment_mode(deployment) == "DORMANT"
    runbook.validate_spc(spc)


def test_rejects_override_and_missing_quorum():
    with pytest.raises(runbook.RunbookError, match="cannot override fixed"):
        runbook.validate_parameters({**valid_parameters(), "keyVaultName": "other"})
    parameters = valid_parameters()
    parameters["executionIntentObject"]["quorumRequired"] = False
    with pytest.raises(runbook.RunbookError, match="quorumRequired"):
        runbook.validate_parameters(parameters)


def test_packaged_sovereign_quorum_verifies_and_tampering_fails(monkeypatch, tmp_path):
    authority = (
        Path(__file__).parents[1]
        / "docs"
        / "runbooks"
        / "registration"
        / "QUORUM_REQUEST_RB-INVESTEC-PB-SECRET-PROVISION-001.json"
    )
    monkeypatch.setenv("KORENET_QUORUM_REQUEST_PATH", os.fspath(authority))
    runbook.verify_quorum()

    document = json.loads(authority.read_text(encoding="utf-8"))
    document["quorumPolicy"]["note"] += " tampered"
    tampered = tmp_path / "tampered-quorum.json"
    tampered.write_text(json.dumps(document), encoding="utf-8")
    monkeypatch.setenv("KORENET_QUORUM_REQUEST_PATH", os.fspath(tampered))
    with pytest.raises(runbook.RunbookError, match="quorum is not satisfied"):
        runbook.verify_quorum()


def test_dormant_patch_uses_correct_driver_and_resource_version_guard():
    deployment = dormant_deployment()
    assert runbook.deployment_mode(deployment) == "DORMANT"
    patch = runbook.activation_patch(deployment)
    assert patch[0] == {
        "op": "test",
        "path": "/metadata/resourceVersion",
        "value": "42",
    }
    serialized = str(patch)
    assert "secrets-store.csi.k8s.io" in serialized
    assert "secrets-store.csi.x-k8s.io" not in serialized


def test_partial_activation_is_rejected():
    deployment = dormant_deployment()
    deployment["spec"]["template"]["spec"]["volumes"] = []
    with pytest.raises(runbook.RunbookError, match="partial CSI activation"):
        runbook.deployment_mode(deployment)


def test_key_vault_preflight_uses_exact_metadata_endpoints(monkeypatch):
    requested_urls = []

    class Credential:
        def get_token(self, _scope):
            return types.SimpleNamespace(token="not-a-secret-value")

    class Response:
        def __init__(self, url):
            self.url = url

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            name = self.url.split("/secrets/", 1)[1].split("/versions", 1)[0]
            return json.dumps(
                {
                    "value": [
                        {
                            "id": f"https://koreconfigsa.vault.azure.net/secrets/{name}/v1",
                            "attributes": {"enabled": True},
                        }
                    ]
                }
            ).encode()

    def urlopen(request, timeout):
        assert timeout == 30
        requested_urls.append(request.full_url)
        return Response(request.full_url)

    azure = types.ModuleType("azure")
    identity = types.ModuleType("azure.identity")
    identity.DefaultAzureCredential = Credential
    monkeypatch.setitem(sys.modules, "azure", azure)
    monkeypatch.setitem(sys.modules, "azure.identity", identity)
    monkeypatch.setattr(runbook.urllib.request, "urlopen", urlopen)

    assert runbook.key_vault_object_metadata() == set(runbook.KEY_VAULT_OBJECTS)
    assert len(requested_urls) == 3
    assert all(
        "/versions?api-version=7.4&maxresults=1" in url for url in requested_urls
    )
    assert all("/secrets?" not in url for url in requested_urls)


def test_rollback_restores_only_owned_deployment_fields(monkeypatch):
    previous = dormant_deployment()
    active = dormant_deployment()
    active["metadata"]["resourceVersion"] = "43"
    active["spec"]["strategy"]["rollingUpdate"] = {
        "maxSurge": 1,
        "maxUnavailable": 0,
    }
    active["spec"]["template"]["spec"]["volumes"] = [
        {
            "name": runbook.VOLUME,
            "csi": {
                "driver": runbook.CSI_DRIVER,
                "readOnly": True,
                "volumeAttributes": {"secretProviderClass": runbook.SPC},
            },
        }
    ]
    active["spec"]["template"]["spec"]["containers"][0]["volumeMounts"] = [
        {
            "name": runbook.VOLUME,
            "mountPath": runbook.MOUNT_PATH,
            "readOnly": True,
        }
    ]
    resources = iter([active, previous])
    patches = []
    monkeypatch.setattr(runbook, "kubectl_json", lambda *_: next(resources))
    monkeypatch.setattr(
        runbook, "patch_deployment", lambda patch: patches.append(patch)
    )
    result = runbook.rollback_deployment(previous)

    assert result == {
        "deploymentMode": "DORMANT",
        "secretAction": "preserved",
    }
    tests = [operation for operation in patches[0] if operation["op"] == "test"]
    assert tests[0] == {
        "op": "test",
        "path": "/metadata/resourceVersion",
        "value": "43",
    }
    assert {operation["path"] for operation in tests[1:]} == {
        "/spec/strategy/rollingUpdate/maxSurge",
        "/spec/strategy/rollingUpdate/maxUnavailable",
        "/spec/template/spec/containers/0/volumeMounts",
        "/spec/template/spec/volumes",
    }
    assert {
        operation["path"] for operation in patches[0] if operation["op"] == "remove"
    } == {
        "/spec/template/spec/containers/0/volumeMounts",
        "/spec/template/spec/volumes",
    }


def test_patch_uses_kubectl_argument_array_and_field_manager(monkeypatch):
    commands = []
    monkeypatch.setattr(
        runbook,
        "run",
        lambda args, timeout=120: commands.append(args)
        or __import__("subprocess").CompletedProcess(args, 0, "", ""),
    )

    runbook.patch_deployment(
        runbook.activation_patch(dormant_deployment()), dry_run=True
    )

    assert commands[0][:4] == ["kubectl", "patch", "deployment", "investec-pb"]
    assert "--field-manager=korenet-investec-runbook" in commands[0]
    assert "--dry-run=server" in commands[0]
    assert all(isinstance(argument, str) for argument in commands[0])
