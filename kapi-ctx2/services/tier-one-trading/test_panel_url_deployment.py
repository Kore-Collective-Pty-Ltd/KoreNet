from pathlib import Path

import yaml

MANIFEST = Path(__file__).parents[2] / "deploy/k8s/tier-one-trading/deployment.yaml"


def test_authoritative_node_urls_are_synced_from_koreconfigsa() -> None:
    resources = list(yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8")))
    secret_provider = next(item for item in resources if item["kind"] == "SecretProviderClass")
    deployment = next(item for item in resources if item["kind"] == "Deployment")

    assert secret_provider["spec"]["parameters"]["keyvaultName"] == "koreconfigsa"
    panel_secret = next(
        item
        for item in secret_provider["spec"]["secretObjects"]
        if item["secretName"] == "tier-one-trading-panel-urls"
    )
    secret_keys = {item["key"] for item in panel_secret["data"]}
    expected_keys = {"TIER_ONE_MARKET_DATA_URL", "TIER_ONE_DATA_SOURCES_URL"}
    assert secret_keys == expected_keys

    container = deployment["spec"]["template"]["spec"]["containers"][0]
    assert {
        "secretRef": {
            "name": "tier-one-trading-panel-urls",
            "optional": False,
        }
    } in container["envFrom"]
    text = MANIFEST.read_text(encoding="utf-8")
    assert "tier-one-trading-upstreams" not in text
    assert "tier-one-orders-url" not in text