from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]
PRODUCTION_VALUES = (
    ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "values-prod.yaml"
)


def test_obsolete_korebank_ingress_owners_are_disabled_in_production() -> None:
    values = yaml.safe_load(PRODUCTION_VALUES.read_text(encoding="utf-8"))

    assert values["compliance"]["enabled"] is False
    assert values["treasury"]["enabled"] is False