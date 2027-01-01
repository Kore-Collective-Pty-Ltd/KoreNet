import json
import re
import subprocess
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]


def load_documents(path: Path) -> list[dict]:
    return [
        document
        for document in yaml.safe_load_all(path.read_text(encoding="utf-8"))
        if document
    ]


def resource(documents: list[dict], kind: str, name: str) -> dict:
    return next(
        document
        for document in documents
        if document["kind"] == kind and document["metadata"]["name"] == name
    )


def render_chart_image(chart: Path) -> str:
    rendered = subprocess.run(
        ["helm", "template", "digest-contract", str(chart)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    deployment = next(
        document
        for document in yaml.safe_load_all(rendered)
        if document and document.get("kind") == "Deployment"
    )
    return deployment["spec"]["template"]["spec"]["containers"][0]["image"]


def test_watchdog_runtime_and_service_use_kestrel_http_port() -> None:
    documents = load_documents(REPO / "Watchdog.Module" / "k8s.yaml")
    deployment = resource(documents, "Deployment", "watchdog")
    service = resource(documents, "Service", "watchdog")
    container = deployment["spec"]["template"]["spec"]["containers"][0]

    assert container["ports"] == [
        {"name": "http", "containerPort": 8080, "protocol": "TCP"}
    ]
    assert all(
        probe["httpGet"]["port"] == "http"
        for probe in (
            container["livenessProbe"],
            container["readinessProbe"],
            container["startupProbe"],
        )
    )
    assert not any(item["name"] == "ASPNETCORE_HTTP_PORTS" for item in container["env"])
    assert service["spec"]["ports"] == [
        {"name": "http", "port": 80, "targetPort": "http", "protocol": "TCP"}
    ]


def test_platform_is_the_unified_platform_and_agent_runtime() -> None:
    documents = load_documents(REPO / "deploy" / "k8s" / "korenet-platform.yaml")
    deployment = resource(documents, "Deployment", "korenet-platform")
    ingress = resource(documents, "Ingress", "korenet-platform")
    pod = deployment["spec"]["template"]["spec"]

    assert deployment["spec"]["replicas"] == 2
    assert pod["automountServiceAccountToken"] is False
    assert (
        "azure.workload.identity/use"
        not in deployment["spec"]["template"]["metadata"]["labels"]
    )
    assert ingress["spec"]["ingressClassName"] == "nginx"
    assert ingress["spec"]["rules"][0]["host"] == "platform.korenet.cloud"


def test_hub_control_plane_defaults_resolve_to_live_service_namespaces() -> None:
    hub = json.loads(
        (REPO / "config" / "fleet" / "mcp-hub.json").read_text(encoding="utf-8")
    )
    servers = {server["key"]: server for server in hub["servers"]}

    assert servers["apex-elite"]["defaultBaseUrl"] == "https://apex.korenet.cloud"
    assert servers["apex-elite"]["statusPath"] == "/health"
    assert (
        servers["pnr"]["defaultBaseUrl"]
        == "http://koreops-pnr.korenet.svc.cluster.local:8080"
    )
    assert servers["pnr"]["statusPath"] == "/health"
    assert servers["sentinel"]["defaultBaseUrl"] == (
        "http://mcp-sentinel.korenet-copilot.svc.cluster.local:8080"
    )
    assert servers["koreoracle"]["defaultBaseUrl"] == (
        "http://koreoracle.korenet.svc.cluster.local:8080"
    )
    assert servers["koreoracle"]["statusPath"] == "/health/ready"
    assert servers["koreops"]["defaultBaseUrl"] == (
        "http://korenet-akskoreneet-koreops.korenet.svc.cluster.local"
    )
    assert servers["watchdog"]["defaultBaseUrl"] == (
        "http://korenet-watchdog.korenet.svc.cluster.local:8080"
    )
    assert servers["watchdog"]["statusPath"] == "/health/ready"
    assert servers["korenet-platform"] == {
        "key": "korenet-platform",
        "kind": "ControlPlane",
        "baseUrlEnvVar": "KORENET_PLATFORM_URL",
        "defaultBaseUrl": "http://korenet-platform.korenet-copilot.svc.cluster.local:8080",
        "statusPath": "/health",
        "tier": "Read",
        "deployed": True,
        "description": "Unified Platform and Agent control plane (Tool Hub, MCP catalogue, governed agent registry).",
    }

    for key, tier in {
        "verification": "Read",
        "skills": "WriteGated",
        "testing": "WriteGated",
    }.items():
        assert servers[key]["kind"] == "Mcp"
        assert servers[key]["tier"] == tier
        assert servers[key]["deployed"] is True
        assert servers[key]["defaultBaseUrl"] == f"https://mcp-{key}.korenet.cloud/mcp"

    compiled_registry = (
        REPO / "KoreNet.API" / "Services" / "Gateway" / "SovereignEndpointRegistry.cs"
    ).read_text(encoding="utf-8")
    for endpoint in (
        "https://apex.korenet.cloud",
        "http://koreops-pnr.korenet.svc.cluster.local:8080",
        "http://korenet-platform.korenet-copilot.svc.cluster.local:8080",
        "http://mcp-sentinel.korenet-copilot.svc.cluster.local:8080",
        "http://koreoracle.korenet.svc.cluster.local:8080",
        "http://korenet-akskoreneet-koreops.korenet.svc.cluster.local",
        "http://korenet-watchdog.korenet.svc.cluster.local:8080",
        "http://signing-portal.default.svc.cluster.local:8080",
    ):
        assert endpoint in compiled_registry
    # #9971: readiness must stay a control-plane (GET-only) surface, never POSTable.
    assert servers["signing-portal"] == {
        "key": "signing-portal",
        "kind": "ControlPlane",
        "baseUrlEnvVar": "SIGNING_PORTAL_URL",
        "defaultBaseUrl": "http://signing-portal.default.svc.cluster.local:8080",
        "statusPath": "/health/ready",
        "tier": "Read",
        "deployed": True,
        "description": "Signing portal readiness (read status only; no signing via gateway).",
    }
    signing_entry = re.search(
        r'new\(\)\s*\{\s*Key\s*=\s*"signing-portal"\s*,(?P<entry>[^}]+)\}',
        compiled_registry,
    )
    assert signing_entry is not None
    assert re.search(
        r'\bKind\s*=\s*SovereignSurfaceKind\.ControlPlane\b', signing_entry["entry"]
    )
    assert re.search(
        r'\bStatusPath\s*=\s*"/health/ready"\s*,', signing_entry["entry"]
    )
    assert "http://apex-elite.default.svc.cluster.local" not in compiled_registry
    assert "http://koreops-pnr.default.svc.cluster.local" not in compiled_registry


def test_watchdog_helm_owner_uses_http_and_supports_immutable_digest() -> None:
    chart = (
        REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "watchdog"
    )
    values = yaml.safe_load((chart / "values.yaml").read_text(encoding="utf-8"))
    release = yaml.safe_load(
        (REPO / "Infrastructure" / "helm" / "releases" / "watchdog.yaml").read_text(
            encoding="utf-8"
        )
    )
    deployment = (chart / "templates" / "deployment.yaml").read_text(encoding="utf-8")

    assert (
        values["ingress"]["annotations"]["nginx.ingress.kubernetes.io/backend-protocol"]
        == "HTTP"
    )
    assert ".Values.image.digest" in deployment
    assert release["fullnameOverride"] == "korenet-akskoreneet-watchdog"
    assert release["helmInstance"] == "korenet-akskoreneet"
    assert release["replicaCount"] == 2
    assert release["autoscaling"]["enabled"] is False
    assert release["service"] == {
        "type": "ClusterIP",
        "port": 8080,
        "targetPort": 8080,
        "name": "http",
    }
    assert (
        release["ingress"]["annotations"][
            "nginx.ingress.kubernetes.io/backend-protocol"
        ]
        == "HTTP"
    )


def test_sentinel_live_monitor_ingress_uses_http_service_protocol() -> None:
    values = yaml.safe_load(
        (
            REPO
            / "Infrastructure"
            / "helm"
            / "korenet-umbrella"
            / "charts"
            / "sentinel-live-monitor"
            / "values.yaml"
        ).read_text(encoding="utf-8")
    )

    assert values["service"]["httpPort"] == 80
    assert values["service"]["httpTargetPort"] == 8080
    assert (
        values["ingress"]["annotations"]["nginx.ingress.kubernetes.io/backend-protocol"]
        == "HTTP"
    )


def test_prometheus_source_preserves_wal_replay_headroom() -> None:
    documents = load_documents(REPO / "kip" / "manifests" / "prometheus-stack.yaml")
    deployment = resource(documents, "Deployment", "prometheus")
    container = deployment["spec"]["template"]["spec"]["containers"][0]

    assert container["resources"] == {
        "requests": {"cpu": "200m", "memory": "4Gi"},
        "limits": {"cpu": "2", "memory": "16Gi"},
    }
    assert "--storage.tsdb.retention.time=7d" in container["args"]
    assert "--storage.tsdb.retention.size=6GB" in container["args"]
    storage = next(
        volume
        for volume in deployment["spec"]["template"]["spec"]["volumes"]
        if volume["name"] == "prometheus-storage"
    )
    assert storage["emptyDir"] == {"sizeLimit": "8Gi"}
    assert container["startupProbe"] == {
        "httpGet": {"path": "/-/ready", "port": 9090},
        "periodSeconds": 10,
        "failureThreshold": 150,
        "timeoutSeconds": 10,
    }


def test_inward_collector_maps_key_vault_secret_keys_explicitly() -> None:
    documents = load_documents(REPO / "deploy" / "inward-collector" / "k8s.yaml")
    deployment = resource(documents, "Deployment", "inward-collector")
    environment = {
        item["name"]: item
        for item in deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    }

    expected = {
        "INVESTEC_CLIENT_ID": "clientId",
        "INVESTEC_CLIENT_SECRET": "clientSecret",
        "INVESTEC_API_KEY": "apiKey",
    }
    for name, key in expected.items():
        assert environment[name]["valueFrom"]["secretKeyRef"] == {
            "name": "investec-pb-secrets",
            "key": key,
        }


def test_release_prerequisites_use_verified_runtime_contracts() -> None:
    umbrella = yaml.safe_load(
        (
            REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "values.yaml"
        ).read_text(encoding="utf-8")
    )
    teams_image = umbrella["teams-approval-integration"]["image"]
    assert teams_image["repository"] == "korenetsacr.azurecr.io/korenet/approvals-host"
    assert teams_image["digest"] == (
        "sha256:19e7dd459107dec8f7bcc444a5e8f0323c2a6f928950aeb4681925d19628dbff"
    )
    assert teams_image["tag"] == "076e4294f3fdc77c7a5143141156a0cfcd25267f"

    teams_chart = yaml.safe_load(
        (
            REPO
            / "Infrastructure"
            / "helm"
            / "korenet-umbrella"
            / "charts"
            / "teams-approval-integration"
            / "values.yaml"
        ).read_text(encoding="utf-8")
    )
    assert teams_chart["image"]["repository"] == teams_image["repository"]
    assert teams_chart["image"]["digest"] == teams_image["digest"]
    assert teams_chart["image"]["tag"] == "77.7.7"
    assert teams_chart["image"]["pullPolicy"] == teams_image["pullPolicy"]
    assert teams_chart["ingress"] == {
        "enabled": False,
        "className": "nginx",
        "annotations": {},
        "hosts": [],
        "tls": [],
    }

    persona_workloads = (
        REPO
        / "Infrastructure"
        / "helm"
        / "korenet-umbrella"
        / "charts"
        / "fleet-persona-modules"
        / "templates"
        / "workloads.yaml"
    ).read_text(encoding="utf-8")
    service_bus_binding = re.compile(
        r"- name: SERVICEBUS_CONNECTION_STRING\s+"
        r"valueFrom:\s+secretKeyRef:\s+"
        r"name: korenet-secrets\s+key: SERVICEBUS_CONNECTION_STRING"
    )
    assert service_bus_binding.search(persona_workloads)

    dockerfile = (REPO / "KoreAudit.Module" / "Dockerfile").read_text(encoding="utf-8")
    assert (
        'COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", '
        '"src/KoreNet.Messaging/"]'
    ) in dockerfile


def test_payment_reconciliation_and_teams_render_validated_digests() -> None:
    charts = REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "charts"
    expected = {
        "payment-reconciliation": (
            "korenetsacr.azurecr.io/paymentreconciliation",
            "sha256:5445d54450af370659bf2f61d31a3eb4cb1516c854931f0a37345cc09bfd1d5e",
        ),
        "teams-approval-integration": (
            "korenetsacr.azurecr.io/korenet/approvals-host",
            "sha256:19e7dd459107dec8f7bcc444a5e8f0323c2a6f928950aeb4681925d19628dbff",
        ),
    }

    for chart_name, (repository, digest) in expected.items():
        chart = charts / chart_name
        values = yaml.safe_load((chart / "values.yaml").read_text(encoding="utf-8"))
        deployment = (chart / "templates" / "deployment.yaml").read_text(
            encoding="utf-8"
        )
        image = render_chart_image(chart)

        assert values["image"]["repository"] == repository
        assert values["image"]["digest"] == digest
        assert ".Values.image.digest" in deployment
        assert image == f"{repository}@{digest}"
        assert "korenet-api" not in image


def test_graph_workloads_use_dedicated_secret_contracts() -> None:
    charts = REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "charts"
    expected = {
        "teams-integration": (
            "teams-secrets",
            "tenant-id",
            "client-id",
            "client-secret",
        ),
        "sentinel-omniview": (
            "korenet-secrets",
            "MicrosoftGraph__TenantId",
            "MicrosoftGraph__ClientId",
            "MicrosoftGraph__ClientSecret",
        ),
        "topology": (
            "korenet-secrets",
            "MicrosoftGraph__TenantId",
            "MicrosoftGraph__ClientId",
            "MicrosoftGraph__ClientSecret",
        ),
        "transaction-gate": (
            "korenet-secrets",
            "MicrosoftGraph__TenantId",
            "MicrosoftGraph__ClientId",
            "MicrosoftGraph__ClientSecret",
        ),
        "cardportal": (
            "korenet-secrets",
            "MicrosoftGraph__TenantId",
            "MicrosoftGraph__ClientId",
            "MicrosoftGraph__ClientSecret",
        ),
        "cryptohost": (
            "korenet-secrets",
            "MicrosoftGraph__TenantId",
            "MicrosoftGraph__ClientId",
            "MicrosoftGraph__ClientSecret",
        ),
        "payment-reconciliation": (
            "korenet-secrets",
            "MicrosoftGraph__TenantId",
            "MicrosoftGraph__ClientId",
            "MicrosoftGraph__ClientSecret",
        ),
        "tokenization": (
            "korenet-secrets",
            "MicrosoftGraph__TenantId",
            "MicrosoftGraph__ClientId",
            "MicrosoftGraph__ClientSecret",
        ),
        "ucc": (
            "korenet-secrets",
            "MicrosoftGraph__TenantId",
            "MicrosoftGraph__ClientId",
            "MicrosoftGraph__ClientSecret",
        ),
        "vip-portal": (
            "korenet-secrets",
            "MicrosoftGraph__TenantId",
            "MicrosoftGraph__ClientId",
            "MicrosoftGraph__ClientSecret",
        ),
    }

    for chart, (
        secret_name,
        tenant_key,
        client_key,
        client_secret_key,
    ) in expected.items():
        deployment = (charts / chart / "templates" / "deployment.yaml").read_text(
            encoding="utf-8"
        )
        for env_name, key in (
            ("MicrosoftGraph__TenantId", tenant_key),
            ("MicrosoftGraph__ClientId", client_key),
            ("MicrosoftGraph__ClientSecret", client_secret_key),
        ):
            binding = re.compile(
                rf"- name: {re.escape(env_name)}\s+"
                rf"valueFrom:\s+secretKeyRef:\s+"
                rf"name: {re.escape(secret_name)}\s+"
                rf"key: {re.escape(key)}"
            )
            assert binding.search(deployment)


def test_banking_portal_uses_domain_email_policy_without_ip_restrictions() -> None:
    chart = REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "banking"
    values = yaml.safe_load((chart / "values.yaml").read_text(encoding="utf-8"))
    deployment = (chart / "templates" / "deployment.yaml").read_text(encoding="utf-8")
    ingress = (chart / "templates" / "ingress.yaml").read_text(encoding="utf-8")
    secret_provider = (chart / "templates" / "secret-provider-policy.yaml").read_text(
        encoding="utf-8"
    )
    standalone = (REPO / "services" / "banking-portal" / "k8s.yaml").read_text(
        encoding="utf-8"
    )

    assert values["bankingPortal"]["authorizedEmails"] == "@korenet.cloud,@korenet.vip"
    assert "whitelistedIps" not in values["bankingPortal"]
    assert values["bankingPortal"]["canonicalHost"] == "banking.korenet.cloud"
    policy = values["securityPolicy"]
    assert policy["secretName"] == "banking-portal-access-policy"
    assert policy["teamsWebhookKey"] == "TEAMS_WEBHOOK_URL"
    # CSI stays disabled until the two referenced Key Vault object names
    # (authorizedEmailsObjectName / whitelistedIpsObjectName) actually exist;
    # enabling it makes the chart unrenderable.
    assert policy["keyVaultCsi"]["enabled"] is False
    for name in (
        "LICK_HMAC_KEY",
        "BANKING_AUTHORIZED_EMAILS",
        "KOREBANK_CANONICAL_HOST",
        "SERVICE_BUS_CONNECTION_STRING",
        "TEAMS_WEBHOOK_URL",
    ):
        assert f"- name: {name}" in deployment
    assert "driver: secrets-store.csi.k8s.io" in deployment
    assert "secretProviderClass:" in deployment
    assert "mountPath: /mnt/banking-policy" in deployment
    assert policy["keyVaultCsi"]["teamsWebhookObjectName"] == "teams-webhook-url"
    assert (
        ".Values.securityPolicy.keyVaultCsi.teamsWebhookObjectName" in secret_provider
    )
    assert ".Values.securityPolicy.teamsWebhookKey" in secret_provider
    assert "BANKING-WHITELISTED-IPS" not in secret_provider
    assert "BANKING_WHITELISTED_IPS" not in deployment
    assert "BANKING_WHITELISTED_IPS" not in standalone
    assert 'value: "@korenet.cloud,@korenet.vip"' in standalone
    assert "{{- if .Values.ingress.enabled -}}" in ingress
    assert 'more_set_input_headers "X-Forwarded-For: $remote_addr";' in ingress
    assert 'more_set_input_headers "X-Real-IP: $remote_addr";' in ingress
    assert '.Release.Name "banking-portal"' not in ingress
    assert "0.0.0.0/0" not in deployment


def test_sentinel_omniview_is_digest_ready_and_build_only() -> None:
    chart = (
        REPO
        / "Infrastructure"
        / "helm"
        / "korenet-umbrella"
        / "charts"
        / "sentinel-omniview"
    )
    values = yaml.safe_load((chart / "values.yaml").read_text(encoding="utf-8"))
    deployment = (chart / "templates" / "deployment.yaml").read_text(encoding="utf-8")
    workflow = (
        REPO / ".github" / "workflows" / "sentinel-omniview-console-ci.yml"
    ).read_text(encoding="utf-8")

    assert values["image"]["digest"].startswith("sha256:")
    assert ".Values.image.digest" in deployment
    assert values["livenessProbe"]["httpGet"]["path"] == "/health/live"
    assert values["readinessProbe"]["httpGet"]["path"] == "/health/ready"
    assert values["startupProbe"]["httpGet"]["path"] == "/health/live"
    for probe in ("livenessProbe:", "readinessProbe:", "startupProbe:"):
        assert probe in deployment
    assert "helm upgrade" not in workflow
    assert "kubectl " not in workflow
    assert "continue-on-error: true\n        run: dotnet test" not in workflow
    assert "deploymentPerformed:false" in workflow


def test_kcm1_launch_is_persistent_and_digest_ready() -> None:
    chart = (
        REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "kcm1-launch"
    )
    values = yaml.safe_load((chart / "values.yaml").read_text(encoding="utf-8"))
    production_values = yaml.safe_load(
        (
            REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "values-prod.yaml"
        ).read_text(encoding="utf-8")
    )
    deployment = (chart / "templates" / "deployment.yaml").read_text(encoding="utf-8")
    server = (REPO / "KCM1_LAUNCH" / "app" / "server.js").read_text(encoding="utf-8")

    assert production_values["kcm1-launch"]["enabled"] is True
    assert values["image"]["digest"].startswith("sha256:")
    assert ".Values.image.digest" in deployment
    assert 'app.get("/health"' in server
    assert "if (require.main === module)" in server
    assert "process.exitCode = 1" not in server


def test_fleet_persona_modules_use_private_registry_pull_secret() -> None:
    chart = (
        REPO
        / "Infrastructure"
        / "helm"
        / "korenet-umbrella"
        / "charts"
        / "fleet-persona-modules"
    )
    values = yaml.safe_load((chart / "values.yaml").read_text(encoding="utf-8"))
    workloads = (chart / "templates" / "workloads.yaml").read_text(encoding="utf-8")

    assert values["imagePullSecrets"] == [{"name": "acr-secret"}]
    assert "imagePullSecrets:" in workloads
    assert "$.Values.imagePullSecrets" in workloads


def test_omegafinal_recovery_images_are_digest_pinned() -> None:
    charts = REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "charts"
    expected = {
        "kcm1-launch": "sha256:ba13189ed31c818e561d85daf6dc68d64a1e7935908bee15cff361544574f292",
        "sentinel-omniview": "sha256:9d6a6cab12471e83d502b13c79c2665cdee36675b0c5d4e5ad59ccd7d91630cc",
        # Repinned by #8015: the earlier 11ef59c9 digest does not exist in ACR.
        "banking": "sha256:896a09a8358c82c9404be1d8045ef85c56d590c3e917f108bdec2656ab252703",
    }
    for chart, digest in expected.items():
        values = yaml.safe_load(
            (charts / chart / "values.yaml").read_text(encoding="utf-8")
        )
        deployment = (charts / chart / "templates" / "deployment.yaml").read_text(
            encoding="utf-8"
        )
        assert values["image"]["digest"] == digest
        assert ".Values.image.digest" in deployment

    # banking carries a deliberate digest pin built from current source; the
    # template still honours a digest when one is set.
    banking = yaml.safe_load(
        (charts / "banking" / "values.yaml").read_text(encoding="utf-8")
    )
    assert banking["image"].get("digest") == (
        "sha256:f93645d1690f8e94e2a09d062d25fd019949318f01760e17b2466e1ebd9e0fe3"
    )
    assert banking["image"]["tag"] not in ("", "77.7.7")
    assert ".Values.image.digest" in (
        charts / "banking" / "templates" / "deployment.yaml"
    ).read_text(encoding="utf-8")
