from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "deploy/k8s/tier-one-trading/deployment.yaml"
KORETRADEX_INGRESS = ROOT / "clients/kcm1-trading/ingress.yaml"
LEGACY_INGRESS = ROOT / "ops/ingress/trading.korenet.cloud.yaml"


def load_documents(path: Path):
    return [document for document in yaml.safe_load_all(path.read_text()) if document]


def test_manifest_owns_exact_tier_one_host_with_dedicated_service():
    documents = load_documents(MANIFEST)
    ingress = next(document for document in documents if document["kind"] == "Ingress")
    service = next(document for document in documents if document["kind"] == "Service")

    assert ingress["metadata"]["name"] == "korenet-trading"
    assert ingress["spec"]["rules"][0]["host"] == "trading.korenet.cloud"
    assert (
        ingress["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]["name"]
        == "tier-one-trading"
    )
    assert service["metadata"]["name"] == "tier-one-trading"


def test_legacy_trading_ingress_no_longer_defines_a_duplicate_route():
    assert load_documents(LEGACY_INGRESS) == []
    assert "deploy/k8s/tier-one-trading/deployment.yaml" in LEGACY_INGRESS.read_text()


def test_ingress_keeps_m365_callback_on_the_login_replica():
    ingress = next(
        document
        for document in load_documents(MANIFEST)
        if document["kind"] == "Ingress"
    )

    annotations = ingress["metadata"]["annotations"]
    assert annotations["nginx.ingress.kubernetes.io/affinity"] == "cookie"
    assert annotations["nginx.ingress.kubernetes.io/session-cookie-name"] == "tier-one-route"
    assert annotations["nginx.ingress.kubernetes.io/session-cookie-path"] == "/"
    assert annotations["nginx.ingress.kubernetes.io/session-cookie-samesite"] == "Lax"
    assert annotations["nginx.ingress.kubernetes.io/session-cookie-secure"] == "true"


def test_koretradex_remains_on_its_separate_host():
    ingress = load_documents(KORETRADEX_INGRESS)[0]

    assert ingress["spec"]["rules"][0]["host"] == "koretradex.korenet.cloud"
    assert (
        ingress["spec"]["rules"][0]["http"]["paths"][1]["backend"]["service"]["name"]
        == "kcm1-trading-frontend"
    )


def test_deployment_is_immutable_nonroot_and_resource_bounded():
    deployment = next(
        document
        for document in load_documents(MANIFEST)
        if document["kind"] == "Deployment"
    )
    pod = deployment["spec"]["template"]["spec"]
    container = pod["containers"][0]

    assert container["image"].startswith(
        "korenetsacr.azurecr.io/korenet/tier-one-trading@sha256:"
    )
    assert "REPLACE_WITH" not in container["image"]
    assert pod["securityContext"]["runAsNonRoot"] is True
    assert container["securityContext"]["readOnlyRootFilesystem"] is True
    assert container["securityContext"]["capabilities"]["drop"] == ["ALL"]
    assert container["resources"]["requests"]
    assert container["resources"]["limits"]
    assert container["readinessProbe"]["httpGet"]["path"] == "/readyz"
    assert container["livenessProbe"]["httpGet"]["path"] == "/healthz"


def test_fanout_uses_workload_identity_and_key_vault_csi():
    documents = load_documents(MANIFEST)
    secret_provider = next(
        document for document in documents if document["kind"] == "SecretProviderClass"
    )
    service_account = next(
        document for document in documents if document["kind"] == "ServiceAccount"
    )
    deployment = next(
        document for document in documents if document["kind"] == "Deployment"
    )
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    environment = {item["name"]: item for item in container["env"]}

    assert secret_provider["spec"]["parameters"]["keyvaultName"] == "koreconfigsa"
    assert (
        "azure.workload.identity/client-id"
        in service_account["metadata"]["annotations"]
    )
    assert (
        service_account["metadata"]["annotations"]["azure.workload.identity/client-id"]
        == "REPLACE_WITH_TIER_ONE_CLIENT_ID"
    )
    assert environment["SERVICE_BUS_NAMESPACE_FQDN"]["value"].endswith(
        ".servicebus.windows.net"
    )
    assert environment["TEAMS_WEBHOOK_URL"]["valueFrom"]["secretKeyRef"] == {
        "name": "tier-one-trading-secrets",
        "key": "TEAMS_WEBHOOK_URL",
    }


def test_m365_login_uses_shared_portal_auth_credentials():
    deployment = next(
        document
        for document in load_documents(MANIFEST)
        if document["kind"] == "Deployment"
    )
    environment = {
        item["name"]: item
        for item in deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    }

    assert environment["AUTH_SESSION_SECRET"]["valueFrom"]["secretKeyRef"] == {
        "name": "korenet-portal-auth",
        "key": "AUTH_SESSION_SECRET",
    }
    for name in ("CLIENT_ID", "CLIENT_SECRET", "TENANT_ID"):
        assert environment[f"M365_{name}"]["valueFrom"]["secretKeyRef"] == {
            "name": "korenet-portal-auth",
            "key": f"AZURE_{name}",
        }
        assert f"AZURE_{name}" not in environment

    assert (
        deployment["spec"]["template"]["metadata"]["labels"][
            "azure.workload.identity/use"
        ]
        == "true"
    )


def test_deployment_configures_durable_m365_sessions():
    deployment = next(
        document
        for document in load_documents(MANIFEST)
        if document["kind"] == "Deployment"
    )
    environment = {
        item["name"]: item.get("value")
        for item in deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    }

    assert environment["AUTH_SESSION_LIFETIME_HOURS"] == "8"
    assert environment["AUTH_SESSION_COOKIE_SAMESITE"] == "Lax"


def test_market_upstream_is_exact_allowlisted_koreoracle_contract():
    documents = load_documents(MANIFEST)
    deployment = next(
        document
        for document in documents
        if document["kind"] == "Deployment"
    )
    configmap = next(
        document for document in documents if document["kind"] == "ConfigMap"
    )
    env_from = deployment["spec"]["template"]["spec"]["containers"][0]["envFrom"]

    config = next(item["configMapRef"] for item in env_from if "configMapRef" in item)
    assert config == {"name": "tier-one-trading-upstreams", "optional": False}
    assert configmap["data"] == {
        "TIER_ONE_MARKET_DATA_URL": "http://koreoracle.korenet.svc.cluster.local:8080",
        "TIER_ONE_DATA_SOURCES_URL": "http://korenet-akskoreneet-cardportal.korenet.svc.cluster.local",
        "TIER_ONE_ALLOWED_UPSTREAM_HOSTS": (
            "koreoracle.korenet.svc.cluster.local,"
            "korenet-akskoreneet-cardportal.korenet.svc.cluster.local"
        ),
        "TIER_ONE_UPSTREAM_TOKEN_SCOPE": "api://korenet-production/.default",
    }

    environment = {
        item["name"]: item
        for item in deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    }
    # The client ID must come from the workload-identity webhook. A downward-API
    # fieldRef cannot read it: the annotation lives on the ServiceAccount and the
    # webhook never copies it onto the Pod, so the var silently resolved to "".
    assert "TIER_ONE_UPSTREAM_CLIENT_ID" not in environment
    assert (
        deployment["spec"]["template"]["metadata"]["labels"][
            "azure.workload.identity/use"
        ]
        == "true"
    )

    policy = next(
        document
        for document in documents
        if document["kind"] == "NetworkPolicy"
        and document["metadata"]["name"] == "allow-tier-one-trading-to-koreoracle"
    )
    assert policy["metadata"]["namespace"] == "korenet"
    assert policy["spec"]["podSelector"]["matchLabels"] == {
        "app.kubernetes.io/instance": "koreoracle",
        "app.kubernetes.io/name": "koreoracle",
    }
    assert policy["spec"]["ingress"] == [
        {
            "from": [
                {
                    "namespaceSelector": {
                        "matchLabels": {
                            "kubernetes.io/metadata.name": "default"
                        }
                    },
                    "podSelector": {
                        "matchLabels": {
                            "app.kubernetes.io/name": "tier-one-trading"
                        }
                    },
                }
            ],
            "ports": [{"protocol": "TCP", "port": 8080}],
        }
    ]


def test_production_writes_require_postgres_eventbus_and_teams():
    deployment = next(
        document
        for document in load_documents(MANIFEST)
        if document["kind"] == "Deployment"
    )
    env = {
        item["name"]: item
        for item in deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    }

    assert env["TIER_ONE_REQUIRE_PERSISTENCE"]["value"] == "true"
    assert env["TIER_ONE_REQUIRE_EVENTBUS"]["value"] == "true"
    assert env["TIER_ONE_REQUIRE_TEAMS"]["value"] == "true"
    assert env["KORENET_PG_CONNECTION_STRING"]["valueFrom"]["secretKeyRef"] == {
        "name": "korenet-secrets",
        "key": "KORENET_PG_CONNECTION_STRING",
    }
    assert env["SERVICE_BUS_NAMESPACE_FQDN"]["value"]
    assert env["TEAMS_WEBHOOK_URL"]["valueFrom"]["secretKeyRef"]
