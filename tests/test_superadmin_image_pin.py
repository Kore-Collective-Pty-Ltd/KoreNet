from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SOURCE_SHA = "c8a8f9a55e379bc5b5ecbcd671d43e3346cad704"
IMAGE = f"korenetsacr.azurecr.io/superadmin-dashboard:{SOURCE_SHA}"


def test_superadmin_image_is_pinned_consistently():
    chart_values = yaml.safe_load(
        (
            ROOT
            / "Infrastructure/helm/korenet-umbrella/charts/superadmin-dashboard/values.yaml"
        ).read_text(encoding="utf-8")
    )
    umbrella_values = yaml.safe_load(
        (ROOT / "Infrastructure/helm/korenet-umbrella/values.yaml").read_text(
            encoding="utf-8"
        )
    )
    manifests = list(
        yaml.safe_load_all(
            (ROOT / "services/superadmin-dashboard/k8s.yaml").read_text(
                encoding="utf-8"
            )
        )
    )
    deployment = next(item for item in manifests if item.get("kind") == "Deployment")
    container = next(
        item
        for item in deployment["spec"]["template"]["spec"]["containers"]
        if item["name"] == "superadmin-dashboard"
    )

    assert chart_values["image"]["tag"] == SOURCE_SHA
    assert umbrella_values["superadmin-dashboard"]["image"]["tag"] == SOURCE_SHA
    assert container["image"] == IMAGE