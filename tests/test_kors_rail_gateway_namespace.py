from pathlib import Path

import yaml


def test_gateway_and_connector_resolve_to_observed_default_namespace():
    root = Path(__file__).resolve().parents[1]
    values = yaml.safe_load(
        (root / "Infrastructure/helm/korenet-umbrella/charts/kors-golive/values.yaml")
        .read_text(encoding="utf-8")
    )
    for rail in ("PASA", "RTGS"):
        for name in (f"MessagingRails__{rail}__GatewayUrl", f"{rail}_GATEWAY_URL"):
            entries = [entry for entry in values["env"] if entry["name"] == name]
            assert len(entries) == 1
            assert entries[0]["value"] == (
                "http://kors-golive.default.svc.cluster.local:8080"
                f"/api/v1/gateway/messaging-rail/{rail}"
            )
        upstream = [entry for entry in values["env"] if entry["name"] == f"MessagingRails__{rail}__UpstreamGatewayUrl"]
        assert len(upstream) == 1
        assert upstream[0]["value"] == "http://rtgs-connector.default.svc.cluster.local:8080"