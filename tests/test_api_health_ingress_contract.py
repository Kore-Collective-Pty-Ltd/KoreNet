from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
VALUES = (
    ROOT
    / "Infrastructure"
    / "helm"
    / "korenet-umbrella"
    / "charts"
    / "korenet-api"
    / "values.yaml"
)


def test_api_v1_health_routes_to_live_dotnet_api() -> None:
    # G-P1-006 consolidated the api.korenet.cloud route-split ingresses into the
    # chart's edgeFanout values; the standalone api-health-fastapi-routes.yaml
    # manifest no longer exists. The contract survives: /api/v1/health must be
    # an explicitly routed Exact path with a concrete service backend, never
    # shadowed by or fallen through to a catch-all.
    values = yaml.safe_load(VALUES.read_text(encoding="utf-8"))
    fanout = values["edgeFanout"]["paths"]

    health = [p for p in fanout if p.get("path") == "/api/v1/health"]
    assert len(health) == 1, "exactly one explicit /api/v1/health route must exist"
    entry = health[0]
    assert entry["pathType"] == "Exact"
    assert entry["service"] == "korenet-fastapi"
    assert entry["port"] == 8080
