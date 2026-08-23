from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
CHART = REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "korepulse"


def test_korepulse_listener_service_and_probes_use_port_8080() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    deployment = (CHART / "templates" / "deployment.yaml").read_text(encoding="utf-8")
    service = (CHART / "templates" / "service.yaml").read_text(encoding="utf-8")

    environment = {item["name"]: item for item in values["env"]}
    assert environment["ASPNETCORE_URLS"]["value"] == "http://+:8080"
    assert values["service"]["http"] == {"port": 8080, "targetPort": 8080}
    assert "containerPort: 8080" in deployment
    assert deployment.count("path: /health") == 3
    assert deployment.count("port: http") == 3
    assert "targetPort: http" in service


def test_korepulse_health_probes_are_startup_readiness_and_liveness_gates() -> None:
    deployment = (CHART / "templates" / "deployment.yaml").read_text(encoding="utf-8")

    assert "startupProbe:" in deployment
    assert "readinessProbe:" in deployment
    assert "livenessProbe:" in deployment