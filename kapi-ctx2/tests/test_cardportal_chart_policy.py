import shutil
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "Infrastructure/helm/korenet-umbrella"


def _render(*extra_args: str) -> str:
    helm = shutil.which("helm")
    assert helm is not None, "helm is required for chart policy tests"
    chart = CHART / "charts/cardportal"
    return subprocess.run(
        [helm, "template", "korenet-akskoreneet", str(chart), *extra_args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def test_umbrella_keeps_cardportal_routing_without_duplicate_controller() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    assert values["cardportal"] == {"enabled": True, "workloadEnabled": False}

    rendered = _render("--set", "workloadEnabled=false")
    assert "kind: Service" in rendered
    assert "kind: Ingress" in rendered
    assert "name: cardportal" in rendered
    assert "kind: Deployment" not in rendered
    assert "kind: HorizontalPodAutoscaler" not in rendered
    documents = [document for document in yaml.safe_load_all(rendered) if document]
    assert documents
    assert all(
        "apiVersion" in document and "kind" in document for document in documents
    )


def test_standalone_cardportal_still_renders_its_workload() -> None:
    helm = shutil.which("helm")
    assert helm is not None, "helm is required for chart policy tests"
    chart = CHART / "charts/cardportal"
    rendered = subprocess.run(
        [helm, "template", "korenet-akskoreneet-cardportal", str(chart)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "kind: Deployment" in rendered
    assert "kind: HorizontalPodAutoscaler" in rendered
