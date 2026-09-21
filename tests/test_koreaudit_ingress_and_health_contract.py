import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
CHART = REPO_ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "koreaudit"


def render(release: str) -> str:
    result = subprocess.run(
        ["helm", "template", release, str(CHART)],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def test_only_the_gitops_release_renders_public_ingress():
    gitops = render("korenet-akskoreneet")
    standalone = render("koreaudit")

    assert "host: \"koreaudit.korenet.cloud\"" in gitops
    assert "host: \"koreaudit-grpc.korenet.cloud\"" in gitops
    assert "kind: Ingress" not in standalone


def test_koreaudit_has_real_http_health_probes():
    rendered = render("korenet-akskoreneet")

    deployments = [document for document in yaml.safe_load_all(rendered) if document and document.get("kind") == "Deployment"]
    assert len(deployments) == 1
    containers = deployments[0]["spec"]["template"]["spec"]["containers"]
    container = next(item for item in containers if item["name"] == "koreaudit")
    for probe_name, expected_path in (
        ("startupProbe", "/health/live"),
        ("livenessProbe", "/health/live"),
        ("readinessProbe", "/health/ready"),
    ):
        probe = container[probe_name]
        assert probe["httpGet"]["path"] == expected_path
        assert probe["httpGet"]["port"] == "http"
        assert "exec" not in probe


def test_umbrella_override_keeps_the_8082_binding():
    values = (REPO_ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "values.yaml").read_text(
        encoding="utf-8"
    )

    koreaudit = values.split("# KoreAudit - Approval, Compliance, and Stamp Service", 1)[1]
    assert "ownerRelease: korenet-akskoreneet" in koreaudit
    assert "name: ASPNETCORE_URLS" in koreaudit
    assert 'value: "http://+:8082;http://+:50051"' in koreaudit