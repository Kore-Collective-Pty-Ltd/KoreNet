from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]
MANIFEST = ROOT / "Infrastructure" / "blockchain" / "universal-validator-deployment.yaml"


def documents():
    return [item for item in yaml.safe_load_all(MANIFEST.read_text()) if item]


def test_validator_is_three_member_internal_quorum():
    items = documents()
    stateful_set = next(item for item in items if item["kind"] == "StatefulSet")
    spec = stateful_set["spec"]
    pod_spec = spec["template"]["spec"]

    assert spec["replicas"] == 3
    assert pod_spec["affinity"]["podAntiAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"]
    assert {rule["topologyKey"] for rule in pod_spec["topologySpreadConstraints"]} == {
        "kubernetes.io/hostname",
        "topology.kubernetes.io/zone",
    }
    assert not any(item["kind"] == "Ingress" for item in items)


def test_rpc_secret_is_csi_projected_and_not_hardcoded():
    text = MANIFEST.read_text()
    items = documents()
    secret_provider = next(item for item in items if item["kind"] == "SecretProviderClass")
    stateful_set = next(item for item in items if item["kind"] == "StatefulSet")
    env = stateful_set["spec"]["template"]["spec"]["containers"][0]["env"]

    assert "KOREBTC-RPC-PASSWORD" in secret_provider["spec"]["parameters"]["objects"]
    password = next(item for item in env if item["name"] == "BITCOIN_RPC_PASSWORD")
    assert password["valueFrom"]["secretKeyRef"]["name"] == "universal-validator-rpc"
    assert "S!exy" not in text
    assert ":7.7.7" not in text


def test_disruption_budget_preserves_quorum():
    budget = next(item for item in documents() if item["kind"] == "PodDisruptionBudget")
    assert budget["spec"]["minAvailable"] == 2