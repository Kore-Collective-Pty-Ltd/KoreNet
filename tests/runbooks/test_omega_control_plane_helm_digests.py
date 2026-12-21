from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
CHARTS = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts"


def render(chart: str, *values: str) -> str:
    command = ["helm", "template", "omega-test", str(CHARTS / chart)]
    for value in values:
        command.extend(["--set", value])
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0 and "not recognized" in result.stderr.lower():
        pytest.skip("helm is unavailable")
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.mark.parametrize("chart", ["koreorchestrator", "koreaudit"])
def test_tag_remains_the_default(chart: str):
    output = render(
        chart,
        "image.repository=registry.example/omega",
        "image.tag=release-tag",
        "image.digest=",
    )
    assert 'image: "registry.example/omega:release-tag"' in output


@pytest.mark.parametrize("chart", ["koreorchestrator", "koreaudit"])
def test_digest_overrides_mutable_tag(chart: str):
    digest = "sha256:" + "a" * 64
    output = render(
        chart,
        "image.repository=registry.example/omega",
        "image.tag=ignored-tag",
        f"image.digest={digest}",
    )
    assert f'image: "registry.example/omega@{digest}"' in output
    assert "ignored-tag" not in output


def test_orchestrator_renders_probes_on_the_container_http_port():
    documents = list(yaml.safe_load_all(render("koreorchestrator")))
    deployment = next(item for item in documents if item and item["kind"] == "Deployment")
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    assert next(port for port in container["ports"] if port["name"] == "http")["containerPort"] == 8080
    for name in ("startupProbe", "livenessProbe", "readinessProbe"):
        probe = container[name]
        assert probe["httpGet"]["port"] == "http"
        assert probe["timeoutSeconds"] == 5
        assert probe["periodSeconds"] == 10
    assert container["startupProbe"]["httpGet"]["path"] == "/health/live"
    assert container["livenessProbe"]["httpGet"]["path"] == "/health/live"
    assert container["readinessProbe"]["httpGet"]["path"] == "/health"
    assert container["startupProbe"]["failureThreshold"] == 30


def test_orchestrator_probe_settings_remain_configurable():
    documents = list(yaml.safe_load_all(render("koreorchestrator", "healthCheck.enabled=false")))
    deployment = next(item for item in documents if item and item["kind"] == "Deployment")
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    assert not any(name in container for name in ("startupProbe", "livenessProbe", "readinessProbe"))


def test_readiness_probe_has_one_health_route_registration():
    source = (ROOT / "KoreOrchestrator.Module" / "Program.cs").read_text(encoding="utf-8-sig")
    assert source.count('app.MapHealthChecks("/health")') == 1
    assert 'app.MapGet("/health",' not in source
    assert 'app.MapGet("/health/live",' in source