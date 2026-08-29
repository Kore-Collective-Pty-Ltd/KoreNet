import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CHART = (
    ROOT
    / "Infrastructure"
    / "helm"
    / "korenet-umbrella"
    / "charts"
    / "fleet-persona-modules"
)


def test_eternal_dragon_runtime_installs_gssapi() -> None:
    dockerfile = (ROOT / "EternalDragon.Module" / "Dockerfile").read_text(
        encoding="utf-8"
    )

    assert "apt-get install -y --no-install-recommends libgssapi-krb5-2" in dockerfile
    assert "USER app" in dockerfile


def test_eternal_dragon_alone_uses_database_health_timeout() -> None:
    rendered = subprocess.run(
        ("helm", "template", "test", str(CHART)),
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    deployments = {
        document["metadata"]["name"]: document
        for document in yaml.safe_load_all(rendered)
        if document and document.get("kind") == "Deployment"
    }

    eternal_dragon = deployments["eternal-dragon"]["spec"]["template"]["spec"][
        "containers"
    ][0]
    assert eternal_dragon["readinessProbe"]["timeoutSeconds"] == 20
    assert eternal_dragon["livenessProbe"]["timeoutSeconds"] == 20

    bryan = deployments["bryan-module"]["spec"]["template"]["spec"]["containers"][0]
    assert bryan["readinessProbe"]["timeoutSeconds"] == 1
    assert bryan["livenessProbe"]["timeoutSeconds"] == 1