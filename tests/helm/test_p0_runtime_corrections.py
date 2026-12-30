"""P0 pre-go-live runtime routing/credential chart contracts."""

from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CHARTS = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts"


def render(chart: str) -> list[dict]:
    result = subprocess.run(
        [
            "helm",
            "template",
            "p0-contract",
            str(CHARTS / chart),
            "--namespace",
            "korenet",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return [doc for doc in yaml.safe_load_all(result.stdout) if doc]


def deployment_env(chart: str) -> tuple[dict, dict]:
    deployment = next(doc for doc in render(chart) if doc.get("kind") == "Deployment")
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    env = {item["name"]: item for item in container.get("env", [])}
    return deployment, env


def test_settlement_authority_clears_legacy_client_secret_for_workload_identity():
    deployment, env = deployment_env("settlement-authority")

    labels = deployment["spec"]["template"]["metadata"]["labels"]
    assert labels.get("azure.workload.identity/use") == "true"

    service_account = next(
        doc
        for doc in render("settlement-authority")
        if doc.get("kind") == "ServiceAccount"
    )
    assert (
        service_account["metadata"]["annotations"]["azure.workload.identity/client-id"]
        == "2438044d-cb48-4287-8883-88cab2736873"
    )
    assert (
        service_account["metadata"]["annotations"]["azure.workload.identity/use"]
        == "true"
    )

    assert env["AZURE_CLIENT_SECRET"] == {"name": "AZURE_CLIENT_SECRET", "value": ""}
    assert "AZURE_CLIENT_ID" not in env
    assert "AZURE_TENANT_ID" not in env


def test_settlement_authority_binds_live_swift_gpi_key_without_simulation():
    _, env = deployment_env("settlement-authority")

    expected = {
        "name": "korenet-secrets",
        "key": "swift-gpi-api-key",
        "optional": False,
    }
    assert env["SwiftGpi__ApiKey"]["valueFrom"]["secretKeyRef"] == expected
    assert env["SWIFT_GPI_API_KEY"]["valueFrom"]["secretKeyRef"] == expected


def test_ledger_core_public_ingress_uses_http_for_http_service_port():
    docs = render("ledger-core")
    ingress = next(doc for doc in docs if doc.get("kind") == "Ingress")
    service_account = next(doc for doc in docs if doc.get("kind") == "ServiceAccount")

    assert (
        service_account["metadata"]["annotations"]["azure.workload.identity/client-id"]
        == "3341be5d-c099-4d9d-8649-019164ec667f"
    )
    assert (
        ingress["metadata"]["annotations"][
            "nginx.ingress.kubernetes.io/backend-protocol"
        ]
        == "HTTP"
    )
    paths = ingress["spec"]["rules"][0]["http"]["paths"]
    assert paths
    assert all(path["backend"]["service"]["port"]["number"] == 80 for path in paths)


def test_ledger_services_pin_current_production_runtime_digest():
    expected = (
        "korenetsacr.azurecr.io/korenet-api@sha256:"
        "7c676b80f51cf03993d7acdda6a4ac1c15f5403dbc878cf165d4c8708cdaece3"
    )

    for chart in ("ledger-core", "settlement-authority"):
        deployment, _ = deployment_env(chart)
        image = deployment["spec"]["template"]["spec"]["containers"][0]["image"]
        assert image == expected


def test_fabric_data_service_template_does_not_model_clusterip_externalname_hybrid():
    template = (CHARTS / "fabric-data" / "templates" / "service.yaml").read_text(
        encoding="utf-8"
    )

    assert "externalName" not in template
    assert "selector:" in template
    assert "type: {{ .Values.service.type }}" in template


def test_fabric_data_uses_existing_fleet_workload_identity_not_client_secret():
    docs = render("fabric-data")
    deployment = next(doc for doc in docs if doc.get("kind") == "Deployment")
    service_account = next(doc for doc in docs if doc.get("kind") == "ServiceAccount")
    containers = deployment["spec"]["template"]["spec"]["containers"]
    env = {item["name"]: item for item in containers[0].get("env", [])}

    assert (
        deployment["spec"]["template"]["metadata"]["labels"][
            "azure.workload.identity/use"
        ]
        == "true"
    )
    assert (
        service_account["metadata"]["annotations"]["azure.workload.identity/client-id"]
        == "6e421e10-a0d3-4dc0-9cf1-77a3f56bef55"
    )
    assert env["AZURE_CLIENT_SECRET"] == {"name": "AZURE_CLIENT_SECRET", "value": ""}
    assert "AZURE_CLIENT_ID" not in env
    assert "AZURE_TENANT_ID" not in env
    assert [container["name"] for container in containers] == [
        "fabric-data",
        "fabric-ledger-api",
    ]

    service = next(doc for doc in docs if doc.get("kind") == "Service")
    ports = {port["name"]: port for port in service["spec"]["ports"]}
    assert ports["ledger"]["port"] == 8081
    assert ports["ledger"]["targetPort"] == "ledger-api"


def test_fabric_data_cross_namespace_alias_does_not_collide_or_remap_ports():
    manifest = yaml.safe_load(
        (ROOT / "Infrastructure" / "k8s" / "fabric-data-korenet-alias.yaml").read_text(
            encoding="utf-8"
        )
    )

    assert manifest["metadata"]["name"] == "fabric-data-xns"
    assert manifest["spec"]["type"] == "ExternalName"
    assert manifest["spec"]["externalName"] == "fabric-data.default.svc.cluster.local"
    ports = {port["name"]: port["port"] for port in manifest["spec"]["ports"]}
    assert ports == {"grpc": 50051, "http": 8080}


def test_settlement_authority_http_and_grpc_ingress_documents_render_together():
    docs = render("settlement-authority")
    ingresses = [doc for doc in docs if doc.get("kind") == "Ingress"]

    assert len(ingresses) == 2
    by_name = {ingress["metadata"]["name"]: ingress for ingress in ingresses}
    assert "p0-contract-settlement-authority" in by_name
    assert "p0-contract-settlement-authority-grpc" in by_name
    assert (
        by_name["p0-contract-settlement-authority"]["spec"]["rules"][0]["http"][
            "paths"
        ][0]["backend"]["service"]["port"]["number"]
        == 80
    )
    assert (
        by_name["p0-contract-settlement-authority-grpc"]["spec"]["rules"][0]["http"][
            "paths"
        ][0]["backend"]["service"]["port"]["number"]
        == 50051
    )


def test_gateway_exposes_registered_scope_with_execution_disabled():
    manifest = ROOT / "deploy" / "k8s" / "mcp-sovereign-gateway" / "deployment.yaml"
    docs = yaml.safe_load_all(manifest.read_text(encoding="utf-8"))
    deployment = next(d for d in docs if d and d.get("kind") == "Deployment")
    containers = deployment["spec"]["template"]["spec"]["containers"]
    gateway = next(c for c in containers if c["name"] == "mcp-sovereign-gateway")
    env = {item["name"]: item.get("value") for item in gateway["env"]}
    assert len(env) == len(gateway["env"])
    assert env["ENTRA_TENANT_ID"] == "c44685be-fd01-4433-a3b6-c46d3e11b82c"
    assert env["ENTRA_CLIENT_ID"] == "b145aae8-d696-45db-b2f3-edb06cf75c32"
    assert env["KORENET_EXECUTE_SCOPE_REGISTERED"] == "true"
    assert env["KORENET_BOB_EXECUTE_ENABLED"] == "false"
    assert env["KORENET_BOB_READ_ENABLED"] == "true"
    # This rollout only changes scope discovery. No execution credential
    # or operator grant can be sourced from the readiness mount.
    assert {k for k in env if k.startswith("KORENET_BOB_EXECUTE_")} == {
        "KORENET_BOB_EXECUTE_ENABLED"
    }


def test_sovereign_gateway_enables_dedicated_bob_readiness_binding():
    manifest = ROOT / "deploy" / "k8s" / "mcp-sovereign-gateway" / "deployment.yaml"
    docs = [
        doc for doc in yaml.safe_load_all(manifest.read_text(encoding="utf-8")) if doc
    ]
    deployment = next(doc for doc in docs if doc.get("kind") == "Deployment")
    template_spec = deployment["spec"]["template"]["spec"]
    container = template_spec["containers"][0]
    env = {item["name"]: item for item in container["env"]}
    mounts = {item["name"]: item for item in container["volumeMounts"]}
    volumes = {item["name"]: item for item in template_spec["volumes"]}

    assert env["KORENET_BOB_READ_ENABLED"]["value"] == "true"
    assert (
        env["KORENET_BOB_READ_ENTRA_AUDIENCE"]["value"]
        == "b145aae8-d696-45db-b2f3-edb06cf75c32"
    )
    assert env["KORENET_BOB_READ_CERT_FILE"]["value"] == "/mnt/bob-read-mtls/tls.crt"
    assert env["KORENET_BOB_READ_KEY_FILE"]["value"] == "/mnt/bob-read-mtls/tls.key"
    assert (
        env["KORENET_BOB_READ_CA_FILE"]["value"] == "/etc/ssl/certs/ca-certificates.crt"
    )
    assert mounts["bob-read-mtls"]["mountPath"] == "/mnt/bob-read-mtls"
    assert mounts["bob-read-mtls"]["readOnly"] is True

    secret = volumes["bob-read-mtls"]["secret"]
    assert secret["secretName"] == "mcp-sovereign-gateway-bob-read-mtls"
    assert secret["optional"] is True
    assert [(item["key"], item["path"]) for item in secret["items"]] == [
        ("tls.crt", "tls.crt"),
        ("tls.key", "tls.key"),
    ]


def test_bob_readiness_client_uses_workload_identity_entra_bearer():
    source = (
        ROOT / "Tools" / "mcp-sovereign-gateway-server" / "src" / "executorRead.ts"
    ).read_text(encoding="utf-8")

    assert "WorkloadIdentityCredential" in source
    assert "KORENET_BOB_READ_ENTRA_AUDIENCE" in source
    assert "b145aae8-d696-45db-b2f3-edb06cf75c32" in source
    assert "authorization" in source
    assert "Bearer ${await bearerToken()}" in source


def test_bob_mcp_http_transport_fail_closed_entra_source_and_config_are_present():
    auth_source = (
        ROOT / "Tools" / "mcp-bob-server" / "src" / "entraAuth.ts"
    ).read_text(encoding="utf-8")
    index_source = (ROOT / "Tools" / "mcp-bob-server" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    config = yaml.safe_load(
        (ROOT / "deploy" / "k8s" / "mcp-bob" / "configmap.yaml").read_text(
            encoding="utf-8"
        )
    )

    assert "createEntraAuth" in index_source
    assert "app.use('/mcp', createEntraAuth())" in index_source
    assert "jwks fetch failed" in auth_source
    assert "audience mismatch" in auth_source
    assert "https://sts.windows.net/${tenantId}/" in auth_source
    assert "api://${audience}" in auth_source
    assert "payload.appid" in auth_source
    assert config["data"]["ENTRA_TENANT_ID"] == "c44685be-fd01-4433-a3b6-c46d3e11b82c"
    assert config["data"]["ENTRA_AUDIENCE"] == "b145aae8-d696-45db-b2f3-edb06cf75c32"


def test_bob_readiness_certificate_is_dedicated_gateway_owned_g3_client_cert():
    manifest = yaml.safe_load(
        (
            ROOT
            / "deploy"
            / "k8s"
            / "mcp-sovereign-gateway"
            / "certificate-bob-read.yaml"
        ).read_text(encoding="utf-8")
    )

    assert manifest["kind"] == "Certificate"
    assert manifest["metadata"]["name"] == "mcp-sovereign-gateway-bob-read"
    assert manifest["metadata"]["namespace"] == "korenet-copilot"
    spec = manifest["spec"]
    assert spec["secretName"] == "mcp-sovereign-gateway-bob-read-mtls"
    assert spec["issuerRef"] == {
        "group": "cert-manager.io",
        "kind": "ClusterIssuer",
        "name": "korenet-mtls-ca-g3",
    }
    assert spec["commonName"].startswith("mcp-sovereign-gateway-bob-read.")
    assert "client auth" in spec["usages"]
    assert "server auth" not in spec["usages"]
    assert spec["privateKey"]["rotationPolicy"] == "Always"


def test_runbook_executor_codifies_bob_rollout_mtls_binding():
    manifest = ROOT / "deploy" / "k8s" / "mcp-runbook-executor" / "deployment.yaml"
    docs = [
        doc for doc in yaml.safe_load_all(manifest.read_text(encoding="utf-8")) if doc
    ]
    deployment = next(doc for doc in docs if doc.get("kind") == "Deployment")
    template_spec = deployment["spec"]["template"]["spec"]
    container = next(
        item
        for item in template_spec["containers"]
        if item["name"] == "mcp-runbook-executor"
    )
    env = {item["name"]: item for item in container["env"]}
    mounts = {item["name"]: item for item in container["volumeMounts"]}
    volumes = {item["name"]: item for item in template_spec["volumes"]}

    assert (
        env["BOB_ROLLOUT_CLIENT_CERT_FILE"]["value"] == "/mnt/bob-rollout-mtls/tls.crt"
    )
    assert (
        env["BOB_ROLLOUT_CLIENT_KEY_FILE"]["value"] == "/mnt/bob-rollout-mtls/tls.key"
    )
    assert env["RUNBOOK_ENABLE_BOB_EXECUTOR_KEYVAULT_MOUNT"]["value"] == "true"
    assert env["BOB_ROLLOUT_CA_FILE"]["value"] == "/mnt/bob-rollout-mtls/ca.crt"
    assert mounts["bob-rollout-mtls"]["mountPath"] == "/mnt/bob-rollout-mtls"
    assert mounts["bob-rollout-mtls"]["readOnly"] is True
    secret = volumes["bob-rollout-mtls"]["secret"]
    assert secret["secretName"] == "github-actions-runbook-ci-mtls"
    assert secret["defaultMode"] == 288
    assert [(item["key"], item["path"]) for item in secret["items"]] == [
        ("tls.crt", "tls.crt"),
        ("tls.key", "tls.key"),
        ("ca.crt", "ca.crt"),
    ]
