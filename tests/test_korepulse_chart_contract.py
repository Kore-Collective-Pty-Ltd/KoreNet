from pathlib import Path
import re
import subprocess

import yaml

REPO = Path(__file__).resolve().parents[1]
CHART = REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "korepulse"


def render_image(*extra_args: str) -> str:
    rendered = subprocess.run(
        ["helm", "template", "korepulse-contract", str(CHART), *extra_args],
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


def test_korepulse_listener_service_and_probes_use_port_8081() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    deployment = (CHART / "templates" / "deployment.yaml").read_text(encoding="utf-8")
    service = (CHART / "templates" / "service.yaml").read_text(encoding="utf-8")

    environment = {item["name"]: item for item in values["env"]}
    assert environment["ASPNETCORE_URLS"]["value"] == "http://+:8081"
    assert values["service"]["http"] == {"port": 8080, "targetPort": 8081}
    assert "containerPort: {{ .Values.service.http.targetPort }}" in deployment
    assert deployment.count("path: /health") == 3
    assert deployment.count("port: http") == 3
    assert "targetPort: http" in service


def test_korepulse_health_probes_are_startup_readiness_and_liveness_gates() -> None:
    deployment = (CHART / "templates" / "deployment.yaml").read_text(encoding="utf-8")

    assert "startupProbe:" in deployment
    assert "readinessProbe:" in deployment
    assert "livenessProbe:" in deployment


def test_korepulse_uses_dedicated_digest_aware_image_contract() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    digest = "sha256:" + "a" * 64

    assert values["image"]["repository"] == "korenetsacr.azurecr.io/korepulse"
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", values["image"]["digest"])
    assert "korenet-api" not in values["image"]["repository"]
    assert render_image() == f"korenetsacr.azurecr.io/korepulse@{values['image']['digest']}"
    assert render_image("--set-string", "image.digest=", "--set-string", "image.tag=test-tag") == "korenetsacr.azurecr.io/korepulse:test-tag"
    assert render_image("--set-string", f"image.digest={digest}") == (
        f"korenetsacr.azurecr.io/korepulse@{digest}"
    )


def test_korepulse_public_ingress_has_one_canonical_namespace_owner() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    ingress = (CHART / "templates" / "ingress.yaml").read_text(encoding="utf-8")

    assert values["ingress"]["ownerNamespace"] == "korenet"
    assert values["ingress"]["ownerRelease"] == "korenet-akskoreneet"
    assert '.Values.ingress.ownerNamespace' in ingress
    assert '.Values.ingress.ownerRelease' in ingress
    assert '.Release.Namespace' in ingress
    assert '.Release.Name' in ingress


def test_korepulse_service_monitor_targets_named_http_port() -> None:
    service = (CHART / "templates" / "service.yaml").read_text(encoding="utf-8")
    service_monitor = (CHART / "templates" / "servicemonitor.yaml").read_text(encoding="utf-8")

    assert "name: http" in service
    assert "- port: http" in service_monitor
    assert "- port: metrics" not in service_monitor