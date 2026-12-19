from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "korenet-api"
READY_POD_DIGEST = (
    "sha256:077df4acf411b19798fbc54f40183b3d1e16891b79219b3669680d9f725e64e4"
)


def test_korenet_api_defaults_to_ready_pod_attested_digest() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    deployment = (CHART / "templates" / "deployment.yaml").read_text(encoding="utf-8")

    assert values["image"]["digest"] == READY_POD_DIGEST
    assert "if .Values.image.digest" in deployment
    assert "@{{ .Values.image.digest }}" in deployment
