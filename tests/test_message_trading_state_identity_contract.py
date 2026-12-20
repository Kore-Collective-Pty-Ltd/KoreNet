from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
BICEP = ROOT / "infra" / "bicep" / "message-trading-workload-identities.bicep"
MESSAGE_CHART = ROOT / "KoreEcoSystem" / "repos" / "KoreMessages" / "deploy" / "helm"
TRADING_CHART = (
    ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "koretradex"
)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _helm(
    *arguments: str, expect_success: bool = True
) -> subprocess.CompletedProcess[str]:
    executable = shutil.which("helm")
    if executable is None:
        raise AssertionError("helm is required for deployment contract validation")
    result = subprocess.run(
        [executable, *arguments],
        cwd=ROOT,
        capture_output=True,
        check=False,
        text=True,
    )
    if expect_success:
        assert result.returncode == 0, result.stderr
    else:
        assert (
            result.returncode != 0
        ), "chart unexpectedly rendered without required deployment values"
    return result


def _documents(rendered: str) -> list[dict[str, object]]:
    return [
        document
        for document in yaml.safe_load_all(rendered)
        if isinstance(document, dict)
    ]


def test_bicep_scopes_koremessages_identity_to_its_dedicated_table() -> None:
    source = _read(BICEP)

    assert (
        "subject: 'system:serviceaccount:${kubernetesNamespace}:koremessages'" in source
    )
    assert "param kubernetesNamespace string\n" in source
    assert "param kubernetesNamespace string =" not in source
    assert "output kubernetesNamespace string = kubernetesNamespace" in source
    assert "scope: messageReplayTable" in source
    assert "simulationApproval" not in source
    assert source.count("storageTableDataContributorRoleId") == 3
    assert "Storage Blob Data" not in source
    assert "Storage Account Contributor" not in source


def test_bicep_scopes_koretradex_to_infrastructure_error_topic_send_only() -> None:
    source = _read(BICEP)

    assert (
        "subject: 'system:serviceaccount:${kubernetesNamespace}:koretradex'" in source
    )
    assert "name: 'korenet-koretradex-mi'" in source
    assert "scope: infrastructureErrorsTopic" in source
    assert (
        "serviceBusDataSenderRoleId = '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'" in source
    )
    assert "Azure Service Bus Data Owner" not in source
    assert "Azure Service Bus Data Receiver" not in source
    assert "output tradingIdentityClientId" in source
    assert "output serviceBusNamespaceFqdn" in source


def test_koremessages_requires_workload_identity_and_replay_table_configuration() -> (
    None
):
    deployment = _read(MESSAGE_CHART / "templates" / "deployment.yaml")
    service_account = _read(MESSAGE_CHART / "templates" / "serviceaccount.yaml")

    assert 'azure.workload.identity/use: "true"' in deployment
    assert "serviceAccountName: {{ .Values.serviceAccount.name }}" in deployment
    assert "KoreMessages__ReplayTableEndpoint" in deployment
    assert 'required "replayTable.endpoint is required"' in deployment
    assert "KoreMessages__ReplayTableName" in deployment
    assert 'required "serviceAccount.clientId is required"' in service_account


def test_koretradex_requires_publish_only_workload_identity_configuration() -> None:
    deployment = _read(TRADING_CHART / "templates" / "deployment.yaml")
    service_account = _read(TRADING_CHART / "templates" / "serviceaccount.yaml")

    assert (
        'serviceAccountName: {{ include "koretradex.serviceAccountName" . }}'
        in deployment
    )
    assert "SimulationApproval" not in deployment
    assert "simulationApproval" not in _read(TRADING_CHART / "values.yaml")
    assert "simulation" not in deployment.lower()
    assert "simulation" not in _read(TRADING_CHART / "values.yaml").lower()
    assert 'azure.workload.identity/use: "true"' in deployment
    assert 'required "serviceAccount.clientId is required"' in service_account
    assert "SERVICE_BUS_NAMESPACE_FQDN" in deployment
    assert 'required "serviceBus.namespaceFqdn is required"' in deployment
    assert "SERVICEBUS_CONNECTION_STRING" not in deployment
    assert "NO_SIMULATION" not in _read(TRADING_CHART / "values.yaml")
    assert "FLASHMINT_ENABLED" not in _read(TRADING_CHART / "values.yaml")
    assert "STABLECOIN_MINTING" not in _read(TRADING_CHART / "values.yaml")
    values = yaml.safe_load(_read(TRADING_CHART / "values.yaml"))
    assert [item["name"] for item in values["env"]] == [
        "LICK__HmacKey",
        "ASPNETCORE_ENVIRONMENT",
        "ASPNETCORE_URLS",
    ]
    assert "AZURE_CLIENT_SECRET" not in deployment
    assert "azure-client-secret" not in deployment


def test_koremessages_chart_lints_and_renders_workload_identity_contract() -> None:
    client_id = "00000000-0000-0000-0000-000000000001"
    endpoint = "https://example.table.core.windows.net"
    chart = str(MESSAGE_CHART)

    _helm(
        "lint",
        chart,
        "--set-string",
        f"serviceAccount.clientId={client_id}",
        "--set-string",
        f"replayTable.endpoint={endpoint}",
    )
    rendered = _helm(
        "template",
        "koremessages",
        chart,
        "--namespace",
        "korenet",
        "--set-string",
        f"serviceAccount.clientId={client_id}",
        "--set-string",
        f"replayTable.endpoint={endpoint}",
    ).stdout
    documents = _documents(rendered)
    service_account = next(
        document for document in documents if document.get("kind") == "ServiceAccount"
    )
    deployment = next(
        document for document in documents if document.get("kind") == "Deployment"
    )

    assert (
        service_account["metadata"]["annotations"]["azure.workload.identity/client-id"]
        == client_id
    )
    pod = deployment["spec"]["template"]
    assert pod["metadata"]["labels"]["azure.workload.identity/use"] == "true"
    assert pod["spec"]["serviceAccountName"] == "koremessages"
    assert pod["spec"]["securityContext"] == {
        "runAsNonRoot": True,
        "runAsUser": 1654,
        "runAsGroup": 1654,
        "seccompProfile": {"type": "RuntimeDefault"},
    }
    container = pod["spec"]["containers"][0]
    assert container["securityContext"] == {
        "allowPrivilegeEscalation": False,
        "readOnlyRootFilesystem": True,
        "capabilities": {"drop": ["ALL"]},
    }
    assert {mount["mountPath"] for mount in container["volumeMounts"]} == {
        "/mnt/secrets-store",
        "/tmp",
    }
    environment = {item["name"]: item.get("value") for item in container["env"]}
    assert environment["KoreMessages__ReplayTableEndpoint"] == endpoint
    assert environment["KoreMessages__ReplayTableName"] == "KoreMessagesReplay"


def test_koretradex_chart_lints_and_renders_without_client_secret() -> None:
    chart = str(TRADING_CHART)
    client_id = "00000000-0000-4000-8000-000000000002"
    namespace_fqdn = "korenet-sbus-alias.servicebus.windows.net"

    _helm(
        "lint",
        chart,
        "--set-string",
        f"serviceAccount.clientId={client_id}",
        "--set-string",
        f"serviceBus.namespaceFqdn={namespace_fqdn}",
    )
    rendered = _helm(
        "template",
        "koretradex",
        chart,
        "--namespace",
        "korenet",
        "--set-string",
        f"serviceAccount.clientId={client_id}",
        "--set-string",
        f"serviceBus.namespaceFqdn={namespace_fqdn}",
    ).stdout
    documents = _documents(rendered)
    service_account = next(
        document for document in documents if document.get("kind") == "ServiceAccount"
    )
    deployment = next(
        document for document in documents if document.get("kind") == "Deployment"
    )

    assert (
        service_account["metadata"]["annotations"]["azure.workload.identity/client-id"]
        == client_id
    )
    pod = deployment["spec"]["template"]
    assert pod["metadata"]["labels"]["azure.workload.identity/use"] == "true"
    assert pod["spec"]["serviceAccountName"] == "koretradex"
    assert pod["spec"]["securityContext"] == {
        "runAsNonRoot": True,
        "runAsUser": 1654,
        "runAsGroup": 1654,
        "seccompProfile": {"type": "RuntimeDefault"},
    }
    container = pod["spec"]["containers"][0]
    assert container["securityContext"] == {
        "allowPrivilegeEscalation": False,
        "readOnlyRootFilesystem": True,
        "capabilities": {"drop": ["ALL"]},
    }
    assert "/tmp" in {mount["mountPath"] for mount in container["volumeMounts"]}
    environment = {item["name"]: item.get("value") for item in container["env"]}
    assert all("simulation" not in name.lower() for name in environment)
    assert environment["SERVICE_BUS_NAMESPACE_FQDN"] == namespace_fqdn
    assert "SERVICEBUS_CONNECTION_STRING" not in environment
    assert "AZURE_CLIENT_SECRET" not in environment
    assert "MicrosoftGraph__ClientSecret" not in environment
    assert "azure-client-secret" not in rendered


def test_charts_fail_closed_without_identity_and_table_outputs() -> None:
    message = _helm(
        "template", "koremessages", str(MESSAGE_CHART), expect_success=False
    )
    trading = _helm("template", "koretradex", str(TRADING_CHART), expect_success=False)

    assert "serviceAccount.clientId is required" in message.stderr
    assert "serviceAccount.clientId is required" in trading.stderr
