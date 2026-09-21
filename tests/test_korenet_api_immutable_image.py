from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "korenet-api"
READY_POD_DIGEST = (
    "sha256:7a1111e8ae6dd63a5fcf34e23f4120ce61d929200ee65916c75c559a7931e93c"
)


def test_korenet_api_defaults_to_ready_pod_attested_digest() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    deployment = (CHART / "templates" / "deployment.yaml").read_text(
        encoding="utf-8"
    )

    assert values["image"]["digest"] == READY_POD_DIGEST
    assert "if .Values.image.digest" in deployment
    assert "@{{ .Values.image.digest }}" in deployment
