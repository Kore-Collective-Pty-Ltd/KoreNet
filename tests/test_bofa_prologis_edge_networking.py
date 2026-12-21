from ipaddress import ip_address
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
EDGE_MANIFEST = ROOT / "deploy" / "k8s" / "bofa-prologis-edge.yaml"
API_VALUES = (
    ROOT
    / "Infrastructure"
    / "helm"
    / "korenet-umbrella"
    / "charts"
    / "korenet-api"
    / "values.yaml"
)
HOST = "prologis.bank.korenet.cloud"


def _documents():
    return {
        document["kind"]: document
        for document in yaml.safe_load_all(EDGE_MANIFEST.read_text(encoding="utf-8"))
    }


def test_prologis_host_has_one_dedicated_source_owner():
    values = yaml.safe_load(API_VALUES.read_text(encoding="utf-8"))
    generic_hosts = {entry["host"] for entry in values["ingress"]["hosts"]}
    generic_tls_hosts = {
        host for entry in values["ingress"]["tls"] for host in entry["hosts"]
    }

    assert HOST not in generic_hosts
    assert HOST not in generic_tls_hosts

    ingress = _documents()["Ingress"]
    assert ingress["metadata"]["name"] == "bofa-prologis-edge"
    assert [rule["host"] for rule in ingress["spec"]["rules"]] == [HOST]
    assert ingress["spec"]["tls"] == [
        {"hosts": [HOST], "secretName": "bank-wildcard-korenet-cloud-tls"}
    ]
    backend = ingress["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]
    assert backend == {"name": "korenet-api", "port": {"number": 8080}}
    assert ingress["metadata"]["annotations"][
        "nginx.ingress.kubernetes.io/auth-tls-verify-client"
    ] == "off"


def test_bank_certificate_covers_two_level_host():
    certificate = _documents()["Certificate"]
    assert certificate["spec"]["secretName"] == "bank-wildcard-korenet-cloud-tls"
    assert "*.bank.korenet.cloud" in certificate["spec"]["dnsNames"]
    assert certificate["spec"]["issuerRef"] == {
        "name": "azure-sp-issuer",
        "kind": "ClusterIssuer",
    }


def test_egress_contract_declares_bofa_hosts_and_current_aks_ips():
    contract = _documents()["ConfigMap"]["data"]
    assert contract["egressHosts"] == "api.bankofamerica.com"
    assert contract["egressPort"] == "443"
    assert contract["oauthEndpointStatus"] == "PENDING_BANK_ISSUED_METADATA"
    assert contract["aksOutboundType"] == "loadBalancer"

    outbound_ips = contract["bankAllowlistIps"].split(",")
    assert len(outbound_ips) == 6
    assert all(ip_address(value).version == 4 for value in outbound_ips)
