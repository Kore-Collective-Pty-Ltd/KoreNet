import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CHARTS = ROOT / "Infrastructure/helm/korenet-umbrella/charts"
CONTRACT = ROOT / "config/releases/swarm-shared-remediation.v1.json"


def deployment(chart: str) -> str:
    return (CHARTS / chart / "templates/deployment.yaml").read_text(
        encoding="utf-8"
    )


def test_service_bus_aliases_use_the_canonical_shared_secret_key():
    for chart in (
        "tokenization",
        "topology",
        "transaction-gate",
        "ucc",
        "vip-portal",
        "payment-reconciliation",
    ):
        text = deployment(chart)
        assert "- name: ConnectionStrings__ServiceBus" in text
        assert "key: ConnectionStrings__ServiceBus" not in text
        assert text.count("key: azure-servicebus-connection-string") >= 3


def test_graph_aliases_use_canonical_shared_secret_keys():
    # cardportal is excluded deliberately: test_control_plane_completion pins it,
    # with nine other charts, to the dedicated MicrosoftGraph__* contracts. Both
    # guards cover the same keys there, so only one can hold and the larger,
    # consistent set wins. corridor-management is governed nowhere else.
    for chart in ("corridor-management",):
        text = deployment(chart)
        assert "key: MicrosoftGraph__" not in text
        assert "key: azure-tenant-id" in text
        assert "key: azure-client-id" in text
        assert "key: azure-client-secret" in text

    cardportal_values = (CHARTS / "cardportal/values.yaml").read_text(
        encoding="utf-8"
    )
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
    assert "korenetsacr.azurecr.io/korebtc-node" in values
    assert "digest:" in values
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
        "investec-client-id",
        "investec-client-secret",
        "investec-api-key",
    ):
        assert f"key: {key}" in text
    assert "key: clientId" not in text
    assert "key: clientSecret" not in text
    assert "key: apiKey" not in text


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