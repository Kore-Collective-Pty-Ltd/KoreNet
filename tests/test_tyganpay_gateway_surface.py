"""Surface coverage tests for the TyganPay tenant gateway manifest.

The tenant onboarding pack declares a fixed set of paths on
tyganpay.korenet.cloud. Every declared path must have an nginx location in
the gateway ConfigMap, and every upstream must be reachable under the
NetworkPolicy egress rules.
"""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
MANIFEST = ROOT / "deploy" / "k8s" / "tyganpay-tenant.yaml"

DECLARED_PATHS = [
    "/",
    "/health",
    "/status",
    "/verify",
    "/upload",
    "/apply",
    "/api/onboard",
    "/api/bankconnector",
    "/api/banking/",
    "/api/rails/",
    "/api/settlement/",
    "/api/vector-zulu/",
    "/api/tenant/",
    "/api/settlement-control/",
    "/.well-known/openid-configuration",
]

EXPECTED_UPSTREAMS = [
    "korenet-api",
    "tenant-platform",
    "koreid-bank-settlement-control",
    "bank-onboarding",
    "auth-dashboard",
]


def load_docs():
    return [d for d in yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8")) if d]


def gateway_nginx_conf(docs):
    for doc in docs:
        if doc.get("kind") == "ConfigMap" and doc.get("metadata", {}).get("name") == "tyganpay-gateway-config":
            return doc["data"]["nginx.conf"]
    raise AssertionError("tyganpay-gateway-config ConfigMap missing")


def declared_locations(nginx_conf):
    locations = set()
    for match in re.finditer(r"location\s+(=\s+)?(\S+)\s*\{", nginx_conf):
        locations.add(match.group(2))
    return locations


def network_policy(docs):
    for doc in docs:
        if doc.get("kind") == "NetworkPolicy" and doc.get("metadata", {}).get("name") == "tyganpay-gateway":
            return doc
    raise AssertionError("tyganpay-gateway NetworkPolicy missing")


def egress_label_values(policy):
    values = set()
    for rule in policy["spec"]["egress"]:
        for peer in rule.get("to", []):
            selector = peer.get("podSelector") or {}
            for expr in selector.get("matchExpressions", []):
                values.update(expr.get("values", []))
    return values


@pytest.mark.parametrize("path", DECLARED_PATHS)
def test_declared_path_has_gateway_location(path):
    locations = declared_locations(gateway_nginx_conf(load_docs()))
    assert path in locations, f"declared path {path} has no gateway location"


@pytest.mark.parametrize("upstream", EXPECTED_UPSTREAMS)
def test_egress_policy_permits_upstream(upstream):
    values = egress_label_values(network_policy(load_docs()))
    assert upstream in values, f"egress policy does not permit {upstream}"


def test_egress_matches_modern_label_key():
    policy = network_policy(load_docs())
    keys = set()
    for rule in policy["spec"]["egress"]:
        for peer in rule.get("to", []):
            selector = peer.get("podSelector") or {}
            for expr in selector.get("matchExpressions", []):
                keys.add(expr["key"])
    # korenet-api and bank-onboarding pods carry app.kubernetes.io/name, not app
    assert "app.kubernetes.io/name" in keys


def test_manifest_has_single_unresolved_placeholder():
    raw = MANIFEST.read_text(encoding="utf-8")
    assert raw.count("__TYGANPAY_WORKLOAD_IDENTITY_CLIENT_ID__") == 2


def test_health_and_root_return_json():
    conf = gateway_nginx_conf(load_docs())
    assert 'tenant":"tyganpay' in conf.replace("'", '"')
    assert re.search(r"location\s*=\s*/\s*\{[^}]*return 200", conf), "root landing missing"
