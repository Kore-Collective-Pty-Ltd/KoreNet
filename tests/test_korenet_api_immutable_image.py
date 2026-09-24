from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "korenet-api"
READY_POD_DIGEST = (
    "sha256:b375ae3d62c441064f118d797cb2302d58ce96b9f0da22648c23e2ea460e730a"
)


def test_korenet_api_defaults_to_ready_pod_attested_digest() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    deployment = (CHART / "templates" / "deployment.yaml").read_text(
        encoding="utf-8"
    )

    assert values["image"]["digest"] == READY_POD_DIGEST
    assert "if .Values.image.digest" in deployment
    assert "@{{ .Values.image.digest }}" in deployment