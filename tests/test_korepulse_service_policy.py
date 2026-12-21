import shutil
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "Infrastructure/helm/korenet-umbrella/charts/korepulse"


def test_korepulse_preserves_service_port_identity() -> None:
    helm = shutil.which("helm")
    assert helm is not None, "helm is required for chart policy tests"
    rendered = subprocess.run(
        [helm, "template", "korenet-akskoreneet", str(CHART)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    documents = [document for document in yaml.safe_load_all(rendered) if document]
    service = next(document for document in documents if document["kind"] == "Service")
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))

    ports = service["spec"]["ports"]
    assert len({port["name"] for port in ports}) == len(ports)
    assert next(port for port in ports if port["name"] == "http") == {
        "port": 8080,
        "targetPort": "http",
        "protocol": "TCP",
        "name": "http",
    }
    assert values["ingress"]["backend"]["service"]["port"]["number"] == 8080
