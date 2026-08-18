import json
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

    assert (
        servers["apex-elite"]["defaultBaseUrl"]
        == "https://apex.korenet.cloud"
    )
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
    ):
        assert endpoint in compiled_registry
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
        "port": 80,
        "targetPort": 8080,
        "name": "http",
    }
    assert (
        release["ingress"]["annotations"][
            "nginx.ingress.kubernetes.io/backend-protocol"
        ]
        == "HTTP"
    )
