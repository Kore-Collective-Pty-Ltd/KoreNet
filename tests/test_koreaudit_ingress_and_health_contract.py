import subprocess
from pathlib import Path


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

    assert "livenessProbe:" in rendered
    assert "readinessProbe:" in rendered
    assert rendered.count("path: /health") == 2
    assert rendered.count("port: http") >= 2


def test_umbrella_override_keeps_the_8082_binding():
    values = (REPO_ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "values.yaml").read_text(
        encoding="utf-8"
    )

    koreaudit = values.split("# KoreAudit - Approval, Compliance, and Stamp Service", 1)[1]
    assert "ownerRelease: korenet-akskoreneet" in koreaudit
    assert "name: ASPNETCORE_URLS" in koreaudit
    assert 'value: "http://+:8082;http://+:50051"' in koreaudit