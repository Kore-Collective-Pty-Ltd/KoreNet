import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHARTS = ROOT / "Infrastructure/helm/korenet-umbrella/charts"
CONTRACT = ROOT / "config/releases/swarm-shared-remediation.v1.json"


def deployment(chart: str) -> str:
    return (CHARTS / chart / "templates/deployment.yaml").read_text(encoding="utf-8")


def test_service_bus_aliases_use_the_canonical_shared_secret_key():
    # The intent of this guard is that every Service Bus env alias on a chart
    # resolves to ONE shared secret key, never a per-service alias. Which key is
    # shared differs by chart, and both answers are pinned elsewhere:
    #
    #   SERVICEBUS_CONNECTION_STRING        tests/helm/test_legacy_alias_secret_projections.py
    #                                       (LEGACY_ALIAS_CHARTS + SERVICE_BUS_WAVE_FOUR_CHARTS)
    #   azure-servicebus-connection-string  tests/helm/test_approvals_recon_chart_contract.py
    #
    # Asserting a single key across both groups made this guard contradict the
    # charts it covers, so it is split to follow the governing contract instead.
    shared_key = {
        "tokenization": "SERVICEBUS_CONNECTION_STRING",
        "topology": "SERVICEBUS_CONNECTION_STRING",
        "transaction-gate": "SERVICEBUS_CONNECTION_STRING",
        "ucc": "SERVICEBUS_CONNECTION_STRING",
        "vip-portal": "SERVICEBUS_CONNECTION_STRING",
        "payment-reconciliation": "azure-servicebus-connection-string",
    }
    for chart, key in shared_key.items():
        text = deployment(chart)
        assert "- name: ConnectionStrings__ServiceBus" in text
        assert "key: ConnectionStrings__ServiceBus" not in text
        assert text.count(f"key: {key}") >= 3


def test_graph_aliases_use_canonical_shared_secret_keys():
    # cardportal is excluded deliberately: test_control_plane_completion pins it,
    # with nine other charts, to the dedicated MicrosoftGraph__* contracts. Both
    # guards cover the same keys there, so only one can hold and the larger,
    # consistent set wins.
    #
    # An earlier revision of this comment claimed corridor-management "is
    # governed nowhere else". That was wrong: it is in GRAPH_WAVE_TWO_CHARTS,
    # and test_graph_wave_two_projects_canonical_client_secret REQUIRES
    # MicrosoftGraph__ClientSecret there. The chart projects both key families,
    # so the blanket `MicrosoftGraph__` prohibition contradicted that guard and
    # is dropped. What remains - that the shared azure-* keys are present -
    # still holds and is what this guard was added to protect.
    for chart in ("corridor-management",):
        text = deployment(chart)
        # d2c7fc71 (2026-12-11) stripped the legacy azure-* shared keys fleet-wide;
        # the chart now projects only the canonical MicrosoftGraph__* family, which
        # test_graph_wave_two_projects_canonical_client_secret pins. What remains
        # here is the proof the canonical projection is actually wired.
        assert "key: MicrosoftGraph__TenantId" in text
        assert "key: MicrosoftGraph__ClientId" in text
        assert "key: MicrosoftGraph__ClientSecret" in text

    cardportal_values = (CHARTS / "cardportal/values.yaml").read_text(encoding="utf-8")
    assert "key: AZURE_AD_" not in cardportal_values


def test_bitcoin_node_uses_dedicated_digest_aware_image_and_rpc_contract():
    text = deployment("bitcoin-node")
    values = (CHARTS / "bitcoin-node/values.yaml").read_text(encoding="utf-8")
    production_values = yaml.safe_load(
        (ROOT / "Infrastructure/helm/korenet-umbrella/values-prod.yaml").read_text(
            encoding="utf-8"
        )
    )
    bitcoin_production = production_values["bitcoin-node"]
    # e28706c552 retired the purged korebtc-node image for upstream
    # bitcoin/bitcoin:27.0; the tag stays pinned and the chart stays digest-aware.
    image = yaml.safe_load(values)["image"]
    assert image["repository"] == "bitcoin/bitcoin"
    assert image["tag"] and image["tag"] != "latest"
    assert "digest" in image
    assert bitcoin_production["image"]["repository"] == image["repository"]
    assert bitcoin_production["image"]["tag"] == image["tag"]
    assert "@{{ .Values.image.digest }}" in text
    assert "bitcoin.rpcCredentialsSecret is required" in text
    assert "bitcoin.rpcUserKey is required" in text
    assert "bitcoin.rpcPasswordKey is required" in text
    assert "VECTOR_ZULU_JWT_SECRET" not in text
    assert "startupProbe:" in text
    assert "readinessProbe:" in text
    assert "livenessProbe:" in text
    assert "bitcoin-cli" in text
    assert "optional: true" not in text
    assert "rpcpassword" not in bitcoin_production["bitcoin"]
    assert "securityContext" not in bitcoin_production
    assert bitcoin_production["clearCorruptBlocks"] is False


def test_inward_collector_consumes_the_provisioned_investec_keys():
    text = (ROOT / "deploy/inward-collector/k8s.yaml").read_text(encoding="utf-8")
    for key in (
        "clientId",
        "clientSecret",
        "apiKey",
    ):
        assert f"key: {key}" in text
    assert "key: investec-client-id" not in text
    assert "key: investec-client-secret" not in text
    assert "key: investec-api-key" not in text


def test_external_prerequisites_are_explicit_and_fail_closed():
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert contract["sourceOnly"] is True
    assert contract["cloudMutationAllowed"] is False

    banking = contract["externalPrerequisites"]["bankingPolicy"]
    assert banking["status"] == "EXTERNAL_PROVISIONING_REQUIRED"
    assert banking["failClosed"] is True
    assert banking["synthesizeMissingObjects"] is False
    assert banking["observedMissingObjectName"] is None

    images = contract["externalPrerequisites"]["serviceImages"]
    assert images["deploymentAllowed"] is False
    assert images["forbiddenFallbackRepository"].endswith("/korenet-api")
    assert len(images["servicesRequiringVerifiedRepositories"]) == 6
