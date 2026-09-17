from __future__ import annotations

import subprocess
from pathlib import Path
from xml.etree import ElementTree

import yaml

ROOT = Path(__file__).resolve().parents[2]
UMBRELLA = ROOT / "Infrastructure" / "helm" / "korenet-umbrella"
EXPECTED_APPROVALS_DIGEST = (
    "sha256:e146297fad872247f98d627e093eccf671dba346338a0a6416a062bb2f7d5c10"
)
EXPECTED_ORCHESTRATION_DIGEST = (
    "sha256:07695fc024c3c3ce0a7038767eeb19c28b0b79af6ff44b61e92875be123b8871"
)


def _package_versions(project: Path) -> dict[str, str]:
    root = ElementTree.parse(project).getroot()
    return {
        package.attrib["Include"]: package.attrib["Version"]
        for package in root.findall(".//PackageReference")
        if "Include" in package.attrib and "Version" in package.attrib
    }


def _render(chart: Path, release: str, *args: str) -> list[dict]:
    result = subprocess.run(
        ["helm", "template", release, str(chart), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return [document for document in yaml.safe_load_all(result.stdout) if document]


def _env_by_name(deployment: dict) -> dict[str, dict]:
    env = deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    names = [entry["name"] for entry in env]
    assert len(names) == len(set(names))
    return {entry["name"]: entry for entry in env}


def test_orchestration_uses_canonical_graph_and_azure_secret_keys() -> None:
    documents = _render(UMBRELLA / "charts" / "orchestration", "orchestration")
    deployment = next(doc for doc in documents if doc["kind"] == "Deployment")
    env = _env_by_name(deployment)

    assert (
        deployment["spec"]["template"]["metadata"]["labels"][
            "azure.workload.identity/use"
        ]
        == "true"
    )
    assert deployment["spec"]["template"]["spec"]["containers"][0]["image"] == (
        f"korenetsacr.azurecr.io/korenet-api@{EXPECTED_ORCHESTRATION_DIGEST}"
    )

    expected_keys = {
        "MicrosoftGraph__TenantId": "MicrosoftGraph__TenantId",
        "MicrosoftGraph__ClientId": "MicrosoftGraph__ClientId",
        "MicrosoftGraph__ClientSecret": "MicrosoftGraph__ClientSecret",
        "AZURE_TENANT_ID": "AZURE_TENANT_ID",
        "AZURE_CLIENT_ID": "AZURE_CLIENT_ID",
        "AZURE_CLIENT_SECRET": "AZURE_CLIENT_SECRET",
        "REDIS_CONNECTION_STRING": "REDIS_CONNECTION_STRING",
        "ConnectionStrings__Redis": "REDIS_CONNECTION_STRING",
    }
    for env_name, secret_key in expected_keys.items():
        secret_ref = env[env_name]["valueFrom"]["secretKeyRef"]
        assert secret_ref == {"name": "korenet-secrets", "key": secret_key}

    for env_name in ("VECTOR_ZULU_JWT_SECRET", "VECTOR_ZULU_LICK_KEY"):
        assert env[env_name]["valueFrom"]["secretKeyRef"] == {
            "name": "korenet-api-vector-zulu-credentials",
            "key": env_name,
        }

    assert all(
        entry.get("valueFrom", {}).get("secretKeyRef", {}).get("key")
        != "azure-client-secret"
        for entry in env.values()
    )


def test_umbrella_values_pin_verified_approvals_digest_and_disable_msteams_ingress() -> (
    None
):
    values = yaml.safe_load((UMBRELLA / "values.yaml").read_text(encoding="utf-8"))

    assert (
        values["teams-approval-integration"]["image"]["digest"]
        == EXPECTED_APPROVALS_DIGEST
    )
    assert "env" not in values["teams-approval-integration"]
    assert values["korenet-msteams"]["ingress"]["enabled"] is False


def test_approvals_runs_as_the_numeric_dotnet_app_user() -> None:
    documents = _render(UMBRELLA / "charts" / "teams-approval-integration", "approvals")
    deployment = next(doc for doc in documents if doc["kind"] == "Deployment")
    pod_spec = deployment["spec"]["template"]["spec"]
    container_security = pod_spec["containers"][0]["securityContext"]

    assert pod_spec["securityContext"]["runAsNonRoot"] is True
    assert container_security["runAsUser"] == 1654
    assert container_security["readOnlyRootFilesystem"] is True


def test_approvals_inherits_all_required_secret_projections() -> None:
    documents = _render(
        UMBRELLA,
        "korenet-akskoreneet",
        "-f",
        str(UMBRELLA / "values.yaml"),
        "-f",
        str(UMBRELLA / "values-prod.yaml"),
        "-f",
        str(UMBRELLA / "values-prod-tls.yaml"),
        "-f",
        str(UMBRELLA / "values-prod-endpoints.yaml"),
        "-f",
        str(UMBRELLA / "values-eastus.yaml"),
        "--set",
        "microsoftfabric-integration.serviceAccount.workloadIdentityClientId=153559a8-cfd1-4b80-b370-44b03a2ba721",
    )
    deployment = next(
        doc
        for doc in documents
        if doc["kind"] == "Deployment"
        and doc["metadata"]["name"] == "korenet-akskoreneet-teams-approval-integration"
    )
    env = _env_by_name(deployment)

    expected = {
        "POSTGRES_CONNECTION_STRING": (
            "teams-approval-integration-secrets",
            "POSTGRES_CONNECTION_STRING",
        ),
        "APPROVALS_SERVICEBUS_CONNECTION_STRING": (
            "korenet-secrets",
            "SERVICEBUS_CONNECTION_STRING",
        ),
        "KORE_LICK_HMAC_KEY": (
            "teams-approval-integration-secrets",
            "KORE_LICK_HMAC_KEY",
        ),
        "JWT__SecretKey": ("korenet-secrets", "jwt-secret"),
        "Azure__Storage__ConnectionString": (
            "korenet-secrets",
            "storage-connection-string",
        ),
    }
    for env_name, (secret_name, secret_key) in expected.items():
        assert env[env_name]["valueFrom"]["secretKeyRef"] == {
            "name": secret_name,
            "key": secret_key,
        }


def test_omega_engine_supports_validated_workload_identity_fqdn() -> None:
    program = (ROOT / "KoreNet.API" / "Program.cs").read_text(encoding="utf-8")
    registration = (
        ROOT
        / "KoreNet.OmegaEngine"
        / "Extensions"
        / "OmegaEngineServiceCollectionExtensions.cs"
    ).read_text(encoding="utf-8")

    # Namespace resolution and FQDN validation moved out of Program.cs into the
    # dedicated, unit-tested ServiceBusAuthenticationConfiguration in #7289.
    # Assert the contract where it now lives rather than where it was inlined.
    authentication = (
        ROOT
        / "src"
        / "KoreNet.Messaging"
        / "ServiceBus"
        / "ServiceBusAuthenticationConfiguration.cs"
    ).read_text(encoding="utf-8")

    assert "AZURE_SERVICEBUS_NAMESPACE" in authentication
    assert (
        r"\A[a-z][a-z0-9-]{4,48}[a-z0-9]\.servicebus\.windows\.net\z" in authentication
    )
    assert (
        "builder.Services.AddOmegaEngine("
        "serviceBusAuthentication.ConnectionString, "
        "serviceBusAuthentication.NamespaceFqdn)"
    ) in program
    assert (
        "new ServiceBusClient(serviceBusNamespaceFqdn, new WorkloadIdentityCredential())"
        in registration
    )


def test_api_openapi_versions_match_loaded_validator_module() -> None:
    api_packages = _package_versions(ROOT / "KoreNet.API" / "KoreNet.API.csproj")
    validator_packages = _package_versions(
        ROOT / "KoreChain.Validators" / "KoreChain.Validators.csproj"
    )

    assert (
        api_packages["Microsoft.AspNetCore.OpenApi"]
        == validator_packages["Microsoft.AspNetCore.OpenApi"]
        == "10.0.11"
    )
    assert api_packages["Microsoft.OpenApi"] == "2.7.5"


def test_default_comms_routing_releases_teams_host_but_keeps_bridge_service() -> None:
    routing = ROOT / "k8s" / "production-comms-routing.yaml"
    documents = [
        doc for doc in yaml.safe_load_all(routing.read_text(encoding="utf-8")) if doc
    ]

    teams_owners = [
        doc
        for doc in documents
        if doc["kind"] == "Ingress"
        and any(
            rule.get("host") == "teams.korenet.cloud"
            for rule in doc["spec"].get("rules", [])
        )
    ]
    bridge_services = [
        doc
        for doc in documents
        if doc["kind"] == "Service"
        and doc["metadata"]["name"] == "teams-integration-bridge"
    ]

    assert teams_owners == []
    assert len(bridge_services) == 1


def test_effective_ingress_ownership_is_unique_and_targets_teams_integration() -> None:
    root_values = yaml.safe_load((UMBRELLA / "values.yaml").read_text(encoding="utf-8"))
    msteams_enabled = str(root_values["korenet-msteams"]["ingress"]["enabled"]).lower()
    msteams = _render(
        UMBRELLA / "charts" / "korenet-msteams",
        "korenet",
        "--set",
        f"ingress.enabled={msteams_enabled}",
    )
    teams = _render(
        UMBRELLA / "charts" / "teams-integration",
        "korenet-akskoreneet-teams",
        "--set",
        "ingress.enabled=true",
        "--set",
        "grpcIngress.enabled=false",
    )

    ingresses = [doc for doc in [*msteams, *teams] if doc["kind"] == "Ingress"]
    teams_owners = [
        doc
        for doc in ingresses
        if any(
            rule.get("host") == "teams.korenet.cloud" for rule in doc["spec"]["rules"]
        )
    ]

    assert all(
        all(
            rule.get("host") != "msteams.korenet.cloud" for rule in doc["spec"]["rules"]
        )
        for doc in ingresses
    )
    assert len(teams_owners) == 1
    backend = teams_owners[0]["spec"]["rules"][0]["http"]["paths"][0]["backend"]
    assert backend["service"]["name"] == "korenet-akskoreneet-teams-teams-integration"
