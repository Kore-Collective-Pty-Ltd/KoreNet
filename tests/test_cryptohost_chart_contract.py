from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
CHART = REPO / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "cryptohost"
EXPECTED_IMAGE = (
    "korenetsacr.azurecr.io/korenet/cryptohostservice@"
    "sha256:a32acfa17f0c0989f2715de265ca7162cee7de8145f04ebcec375829f22825ad"
)


def test_cryptohost_uses_real_immutable_service_image() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    deployment = (CHART / "templates" / "deployment.yaml").read_text(encoding="utf-8")

    assert values["image"] == {
        "repository": "korenetsacr.azurecr.io/korenet/cryptohostservice",
        "pullPolicy": "Always",
        "tag": "a32acfa17f0c0989f2715de265ca7162cee7de8145f04ebcec375829f22825ad",
        "digest": "sha256:a32acfa17f0c0989f2715de265ca7162cee7de8145f04ebcec375829f22825ad",
    }
    assert ".Values.image.digest" in deployment
    assert "korenet-api" not in values["image"]["repository"]


def test_cryptohost_health_and_workload_identity_contract() -> None:
    values = yaml.safe_load((CHART / "values.yaml").read_text(encoding="utf-8"))
    deployment = (CHART / "templates" / "deployment.yaml").read_text(encoding="utf-8")

    assert values["serviceAccount"]["annotations"] == {
        "azure.workload.identity/client-id": "806affba-91cf-427b-b5bd-2442e24b4961"
    }
    assert 'azure.workload.identity/use: "true"' in deployment
    assert deployment.count("path: /health") == 3
    assert deployment.count("port: http") == 3
