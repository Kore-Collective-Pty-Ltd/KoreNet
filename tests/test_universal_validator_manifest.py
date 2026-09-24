from pathlib import Path
import re

import yaml


ROOT = Path(__file__).parents[1]
MANIFEST = ROOT / "Infrastructure" / "blockchain" / "universal-validator-deployment.yaml"


def documents():
    return [item for item in yaml.safe_load_all(MANIFEST.read_text()) if item]


def resource(kind):
    return next(item for item in documents() if item["kind"] == kind)


def parse_cpu(value):
    text = str(value)
    return float(text[:-1]) / 1000 if text.endswith("m") else float(text)


def parse_memory_gib(value):
    match = re.fullmatch(r"([0-9.]+)(Mi|Gi)", str(value))
    assert match
    amount = float(match.group(1))
    return amount / 1024 if match.group(2) == "Mi" else amount


def test_canary_is_internal_three_replica_non_signing_gateway():
    items = documents()
    stateful_set = resource("StatefulSet")
    container = stateful_set["spec"]["template"]["spec"]["containers"][0]
    env = {item["name"]: item for item in container["env"]}

    assert stateful_set["spec"]["replicas"] == 3
    assert env["VALIDATOR_MODE"]["value"] == "NON_SIGNING_VALIDATION_GATEWAY"
    assert env["ACTIVATION_STATE"]["value"] == "BLOCKED"
    assert env["SUPERSONIC_ENABLED"]["value"] == "true"
    assert env["SIGNING_ENABLED"]["value"] == "false"
    assert env["SIGNING_FAIL_CLOSED"]["value"] == "true"
    assert "@sha256:__IMMUTABLE_IMAGE_DIGEST__" in container["image"]
    assert not any(item["kind"] == "Ingress" for item in items)
    assert all(port["name"] == "health" for port in resource("Service")["spec"]["ports"])


def test_secrets_use_workload_identity_and_csi_without_plaintext():
    text = MANIFEST.read_text()
    service_account = resource("ServiceAccount")
    secret_provider = resource("SecretProviderClass")
    pod_spec = resource("StatefulSet")["spec"]["template"]["spec"]
    env = {item["name"]: item for item in pod_spec["containers"][0]["env"]}

    assert service_account["metadata"]["labels"]["azure.workload.identity/use"] == "true"
    assert "azure.workload.identity/client-id" in service_account["metadata"]["annotations"]
    assert service_account["automountServiceAccountToken"] is False
    assert pod_spec["automountServiceAccountToken"] is False
    assert "KOREBTC-RPC-USER" in secret_provider["spec"]["parameters"]["objects"]
    assert "KOREBTC-RPC-PASSWORD" in secret_provider["spec"]["parameters"]["objects"]
    assert "KOREVALIDATOR-SIGNER-KEY-REFERENCE" in secret_provider["spec"]["parameters"]["objects"]
    assert env["BITCOIN_RPC_USER"]["valueFrom"]["secretKeyRef"]
    assert env["BITCOIN_RPC_PASSWORD"]["valueFrom"]["secretKeyRef"]
    assert env["SIGNER_KEY_REFERENCE"]["valueFrom"]["secretKeyRef"]
    assert "S!exy" not in text
    assert not re.search(r"(?i)(password|secret|private.?key):\s+[^_\s{]", text)


def test_security_scheduling_disruption_and_network_policy():
    stateful_set = resource("StatefulSet")
    pod_spec = stateful_set["spec"]["template"]["spec"]
    container = pod_spec["containers"][0]
    security = container["securityContext"]
    requests = container["resources"]["requests"]
    limits = container["resources"]["limits"]

    assert pod_spec["securityContext"]["runAsNonRoot"] is True
    assert pod_spec["securityContext"]["seccompProfile"]["type"] == "RuntimeDefault"
    assert security["allowPrivilegeEscalation"] is False
    assert security["readOnlyRootFilesystem"] is True
    assert security["capabilities"]["drop"] == ["ALL"]
    assert parse_cpu(requests["cpu"]) <= 1
    assert parse_memory_gib(requests["memory"]) <= 2
    assert parse_cpu(limits["cpu"]) <= 1
    assert parse_memory_gib(limits["memory"]) <= 2
    assert pod_spec["affinity"]["podAntiAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"]
    assert {rule["topologyKey"] for rule in pod_spec["topologySpreadConstraints"]} == {
        "kubernetes.io/hostname",
        "topology.kubernetes.io/zone",
    }
    assert all(rule["whenUnsatisfiable"] == "DoNotSchedule" for rule in pod_spec["topologySpreadConstraints"])
    assert resource("PodDisruptionBudget")["spec"]["minAvailable"] == 2
    policy = resource("NetworkPolicy")["spec"]
    assert policy["policyTypes"] == ["Ingress", "Egress"]
    assert policy["ingress"] == []
    assert policy["egress"]


def test_canary_storage_is_bounded_and_not_shared_per_chain():
    stateful_set = resource("StatefulSet")
    claims = stateful_set["spec"]["volumeClaimTemplates"]
    assert len(claims) == 1
    assert claims[0]["metadata"]["name"] == "canary-state"
    assert claims[0]["spec"]["resources"]["requests"]["storage"] == "32Gi"
    text = MANIFEST.read_text()
    assert "per-chain volumes" in text
    assert "must never be shared" in text