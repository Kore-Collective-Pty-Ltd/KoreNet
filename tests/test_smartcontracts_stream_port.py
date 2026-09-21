from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
VALUES = ROOT / "Infrastructure/helm/korenet-umbrella/charts/smartcontracts/values.yaml"


def test_smartcontracts_service_targets_http_health_listener() -> None:
    values = yaml.safe_load(VALUES.read_text(encoding="utf-8"))

    assert values["service"]["port"] == 5031
    assert values["service"]["targetPort"] == 8080
    assert values["ingress"]["backend"]["service"]["port"]["number"] == 8080