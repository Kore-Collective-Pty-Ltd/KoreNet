from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
DOMAIN_MAP = ROOT / "config" / "pipeline-project-domain-map.yaml"


def test_pipeline_project_has_eight_core_domains_and_ncd_support() -> None:
    payload = yaml.safe_load(DOMAIN_MAP.read_text(encoding="utf-8"))

    assert payload["coreDomains"] == [
        "CRM",
        "Treasury",
        "SWIFT",
        "KCM1",
        "KCM2",
        "Trading",
        "Fabric",
        "Compliance",
    ]
    assert payload["supportDomains"] == ["NCD"]
    assert payload["domains"] == payload["coreDomains"] + payload["supportDomains"]
