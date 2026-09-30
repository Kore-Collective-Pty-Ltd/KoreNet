from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "korenet-api"
READY_POD_DIGEST = (
    "sha256:e361a1c342f96ccd000bc98c884455f588c90bb09789c6c1edb3655f454570b4"
)


def test_korenet_api_defaults_to_ready_pod_attested_digest() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    deployment = (CHART / "templates" / "deployment.yaml").read_text(encoding="utf-8")

    assert values["image"]["digest"] == READY_POD_DIGEST
    assert "if .Values.image.digest" in deployment
    assert "@{{ .Values.image.digest }}" in deployment
