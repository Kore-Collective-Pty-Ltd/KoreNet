from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "Infrastructure" / "k8s" / "ingress" / "api-health-fastapi-routes.yaml"


def test_api_v1_health_routes_to_live_dotnet_api() -> None:
    documents = list(yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8")))
    health_ingress = next(
        doc for doc in documents
        if doc["metadata"]["name"] == "korenet-api-health-fastapi"
    )

    path = health_ingress["spec"]["rules"][0]["http"]["paths"][0]
    assert path["path"] == "/api/v1/health"
    assert path["backend"]["service"]["name"] == "korenet-korenet-api"
    assert path["backend"]["service"]["port"]["number"] == 8080
