from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DIRECTORY = ROOT / "deploy" / "k8s" / "mcp-bob"


def test_projection_uses_only_existing_bob_identity_objects_without_secret_sync():
    spc = yaml.safe_load((DIRECTORY / "executor-keyvault.proposal.yaml").read_text())
    assert spc["kind"] == "SecretProviderClass"
    assert spc["metadata"]["namespace"] == "korenet-copilot"
    parameters = spc["spec"]["parameters"]
    assert parameters["keyvaultName"] == "koreconfigsa"
    assert parameters["clientID"] == "fa3e9230-7400-47f2-8026-4588331f4689"
    assert parameters["tenantId"] == "c44685be-fd01-4433-a3b6-c46d3e11b82c"
    entries = [
        yaml.safe_load(item) for item in yaml.safe_load(parameters["objects"])["array"]
    ]
    assert [(entry["objectName"], entry["objectAlias"]) for entry in entries] == [
        ("fleet-bob-the-builder-mtls-cert", "tls.crt"),
        ("fleet-bob-the-builder-mtls-key", "tls.key"),
        ("fleet-bob-the-builder-jwt-superadmin", "token"),
    ]
    assert all(
        entry["objectType"] == "secret" and entry["filePermission"] == "0440"
        for entry in entries
    )
    assert "secretObjects" not in spc["spec"]


def test_patch_preserves_image_replicas_identity_and_unrelated_settings():
    patch = yaml.safe_load(
        (DIRECTORY / "executor-keyvault.deployment.proposal.yaml").read_text()
    )
    assert patch["metadata"] == {"name": "mcp-bob", "namespace": "korenet-copilot"}
    assert set(patch["spec"]) == {"template"}
    template = patch["spec"]["template"]
    assert template["metadata"]["labels"] == {"azure.workload.identity/use": "true"}
    pod = template["spec"]
    assert set(pod) == {"containers", "volumes"}
    assert len(pod["containers"]) == 1
    container = pod["containers"][0]
    assert set(container) == {"name", "env", "volumeMounts"}
    assert container["name"] == "mcp-bob"
    assert all(mount["readOnly"] is True for mount in container["volumeMounts"])
    settings = {item["name"]: item["value"] for item in container["env"]}
    assert settings == {
        "BOB_EXECUTOR_CLIENT_CERT_FILE": "/var/run/bob-executor-keyvault/tls.crt",
        "BOB_EXECUTOR_CLIENT_KEY_FILE": "/var/run/bob-executor-keyvault/tls.key",
        "BOB_EXECUTOR_TOKEN_FILE": "/var/run/bob-executor-keyvault/token",
        "BOB_EXECUTOR_CA_FILE": "/var/run/bob-executor-ca/ca.crt",
    }


def test_ca_mount_is_reference_only_and_proposals_are_not_automatically_applied():
    patch = yaml.safe_load(
        (DIRECTORY / "executor-keyvault.deployment.proposal.yaml").read_text()
    )
    volumes = patch["spec"]["template"]["spec"]["volumes"]
    assert volumes[0]["csi"] == {
        "driver": "secrets-store.csi.k8s.io",
        "readOnly": True,
        "volumeAttributes": {"secretProviderClass": "mcp-bob-executor-keyvault"},
    }
    assert volumes[1]["secret"] == {
        "secretName": "korenet-client-mtls",
        "optional": False,
        "defaultMode": 0o440,
        "items": [{"key": "ca.crt", "path": "ca.crt"}],
    }
    kustomization = (DIRECTORY / "kustomization.yaml").read_text()
    assert "executor-keyvault" not in kustomization
