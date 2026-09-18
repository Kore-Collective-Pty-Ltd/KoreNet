from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
CHARTS = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts"


def render(chart: str, *args: str) -> subprocess.CompletedProcess[str]:
    helm = shutil.which("helm")
    assert helm is not None, "helm is required for deployment contract validation"
    return subprocess.run(
        [helm, "template", "validate", str(CHARTS / chart), *args],
        cwd=ROOT,
        capture_output=True,
        check=False,
        text=True,
    )


def documents(result: subprocess.CompletedProcess[str]) -> list[dict]:
    assert result.returncode == 0, result.stderr
    return [
        item for item in yaml.safe_load_all(result.stdout) if isinstance(item, dict)
    ]


def test_virtual_card_manager_uses_graph_specific_secret_keys() -> None:
    for overrides in ((), ("--set", "env[0].name=MicrosoftGraph__ClientId", "--set-string", "env[0].value=invalid-override")):
        items = documents(render("korevirtualcardmanager", "--set", "global.namespace=korenet", *overrides))
        deployment = next(item for item in items if item.get("kind") == "Deployment")
        environment = deployment["spec"]["template"]["spec"]["containers"][0]["env"]
        for name in ("MicrosoftGraph__TenantId", "MicrosoftGraph__ClientId", "MicrosoftGraph__ClientSecret"):
            matching = [entry for entry in environment if entry["name"] == name]
            assert matching == [{"name": name, "valueFrom": {
                "secretKeyRef": {"name": "korenet-secrets", "key": name}
            }}]


def test_orchestrators_use_graph_specific_secret_keys() -> None:
    for chart in ("accounts-orchestrator", "kore-orch"):
        items = documents(render(chart, "--set", "global.namespace=korenet"))
        deployment = next(item for item in items if item.get("kind") == "Deployment")
        environment = deployment["spec"]["template"]["spec"]["containers"][0]["env"]
        for name in (
            "MicrosoftGraph__TenantId",
            "MicrosoftGraph__ClientId",
            "MicrosoftGraph__ClientSecret",
        ):
            matching = [entry for entry in environment if entry["name"] == name]
            assert matching == [{"name": name, "valueFrom": {
                "secretKeyRef": {"name": "korenet-secrets", "key": name}
            }}], (chart, name)


def test_truelayer_external_secret_mode_binds_runtime_configuration() -> None:
    items = documents(
        render(
            "korenet-api",
            "--set",
            "trueLayerCredentials.enabled=true",
            "--set",
            "trueLayerCredentials.secretName=externally-managed-truelayer",
        )
    )
    deployment = next(item for item in items if item.get("kind") == "Deployment")
    pod_spec = deployment["spec"]["template"]["spec"]
    environment = {item["name"]: item for item in pod_spec["containers"][0]["env"]}

    for name in (
        "OpenBanking__TrueLayer__ClientId",
        "OpenBanking__TrueLayer__ClientSecret",
    ):
        assert environment[name]["valueFrom"]["secretKeyRef"]["name"] == (
            "externally-managed-truelayer"
        )
    assert not any(
        item.get("kind") == "SecretProviderClass"
        and item["metadata"]["name"].endswith("-truelayer-credentials")
        for item in items
    )
    assert not any(
        volume["name"] == "truelayer-credentials-store"
        for volume in pod_spec["volumes"]
    )


def test_truelayer_csi_mode_mounts_and_synchronizes_credentials() -> None:
    items = documents(
        render(
            "korenet-api",
            "--set",
            "trueLayerCredentials.enabled=true",
            "--set",
            "trueLayerCredentials.useKeyVaultCsi=true",
            "--set",
            "trueLayerCredentials.keyVaultName=validation-vault",
            "--set",
            "trueLayerCredentials.tenantId=00000000-0000-0000-0000-000000000001",
            "--set",
            "trueLayerCredentials.userAssignedIdentityID=00000000-0000-0000-0000-000000000002",
            "--set",
            "trueLayerCredentials.secretName=truelayer-validation",
            "--set",
            "trueLayerCredentials.clientIdKey=truelayer-client-id",
            "--set",
            "trueLayerCredentials.clientSecretKey=truelayer-client-secret",
        )
    )
    deployment = next(item for item in items if item.get("kind") == "Deployment")
    pod_spec = deployment["spec"]["template"]["spec"]
    provider = next(
        item
        for item in items
        if item.get("kind") == "SecretProviderClass"
        and item["metadata"]["name"].endswith("-truelayer-credentials")
    )
    volume = next(
        item
        for item in pod_spec["volumes"]
        if item["name"] == "truelayer-credentials-store"
    )
    mount = next(
        item
        for item in pod_spec["containers"][0]["volumeMounts"]
        if item["name"] == "truelayer-credentials-store"
    )

    assert provider["spec"]["secretObjects"][0]["secretName"] == "truelayer-validation"
    assert volume["csi"]["volumeAttributes"]["secretProviderClass"].endswith(
        "-truelayer-credentials"
    )
    assert mount == {
        "name": "truelayer-credentials-store",
        "mountPath": "/mnt/truelayer-credentials",
        "readOnly": True,
    }


def test_truelayer_csi_mode_rejects_incomplete_configuration() -> None:
    result = render(
        "korenet-api",
        "--set",
        "trueLayerCredentials.enabled=true",
        "--set",
        "trueLayerCredentials.useKeyVaultCsi=true",
    )

    assert result.returncode != 0
    assert "trueLayerCredentials.userAssignedIdentityID" in result.stderr


def test_operator_bridge_requires_complete_enabled_configuration() -> None:
    incomplete = render("controlcenter", "--set", "operatorBridge.enabled=true")
    assert incomplete.returncode != 0
    assert "operatorBridge.name is required" in incomplete.stderr

    items = documents(
        render(
            "controlcenter",
            "--set",
            "operatorBridge.enabled=true",
            "--set",
            "operatorBridge.name=korenet-operator-bridge",
            "--set",
            "operatorBridge.externalName=korenet-operator.default.svc.cluster.local",
        )
    )
    service = next(item for item in items if item.get("kind") == "Service")
    assert service["metadata"]["name"] == "korenet-operator-bridge"
    assert service["spec"]["type"] == "ExternalName"
    assert service["spec"]["externalName"] == (
        "korenet-operator.default.svc.cluster.local"
    )
