"""Guards for the KoreNet mTLS PKI (G3) manifests.

G2 and the SuperAdmin Universal CA were lost because their keys lived outside the estate.
These tests pin the properties that keep G3 operable and its trust chain intact.
"""

from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

REPO_ROOT = Path(__file__).resolve().parents[1]
PKI_DIR = REPO_ROOT / "Infrastructure" / "k8s" / "pki"

BOOTSTRAP = PKI_DIR / "00-bootstrap-selfsigned-issuer.yaml"
ROOT_CA = PKI_DIR / "10-root-ca.yaml"
ISSUER = PKI_DIR / "20-clusterissuer-korenet-mtls-ca-g3.yaml"
LEAF = PKI_DIR / "30-client-certificate-shaun-johannes.yaml"

ALL_MANIFESTS = [BOOTSTRAP, ROOT_CA, ISSUER, LEAF]


def load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("path", ALL_MANIFESTS, ids=lambda p: p.name)
def test_manifest_exists_and_parses(path):
    assert path.is_file(), f"missing manifest: {path}"
    assert load(path), f"empty or unparseable: {path}"


def test_root_ca_is_a_ca_that_can_sign():
    doc = load(ROOT_CA)
    spec = doc["spec"]
    assert doc["kind"] == "Certificate"
    assert spec["isCA"] is True
    assert set(spec["usages"]) >= {"cert sign", "crl sign"}


def test_root_ca_lives_in_the_cluster_resource_namespace():
    # cert-manager runs with --cluster-resource-namespace=$(POD_NAMESPACE); a ClusterIssuer
    # of kind `ca` resolves secretName ONLY there, so anywhere else silently fails to issue.
    assert load(ROOT_CA)["metadata"]["namespace"] == "cert-manager"


def test_root_ca_key_is_not_rotated_on_renewal():
    # Rotating the CA key on renewal orphans every issued leaf and forces a simultaneous
    # swap of every trust bundle.
    assert load(ROOT_CA)["spec"]["privateKey"]["rotationPolicy"] == "Never"


def test_issuer_points_at_the_root_ca_secret():
    assert (
        load(ISSUER)["spec"]["ca"]["secretName"] == load(ROOT_CA)["spec"]["secretName"]
    )


def test_bootstrap_issuer_is_referenced_only_by_the_root_ca():
    name = load(BOOTSTRAP)["metadata"]["name"]
    referrers = [
        p.name
        for p in ALL_MANIFESTS
        if (load(p).get("spec", {}).get("issuerRef", {}) or {}).get("name") == name
    ]
    assert referrers == [ROOT_CA.name], (
        "the self-signed bootstrap issuer must mint the root and nothing else; "
        f"also referenced by: {referrers}"
    )


def test_leaf_is_a_client_cert_from_g3_not_a_ca():
    spec = load(LEAF)["spec"]
    assert spec.get("isCA") is not True
    assert "client auth" in spec["usages"]
    assert "server auth" not in spec["usages"]
    assert "cert sign" not in spec["usages"]
    assert spec["issuerRef"]["name"] == load(ISSUER)["metadata"]["name"]
    assert spec["issuerRef"]["kind"] == "ClusterIssuer"


def test_leaf_renews_well_before_expiry():
    spec = load(LEAF)["spec"]
    assert spec["duration"] == "8760h"
    assert int(spec["renewBefore"].rstrip("h")) >= 168


@pytest.mark.parametrize("path", ALL_MANIFESTS, ids=lambda p: p.name)
def test_no_key_material_is_committed(path):
    body = path.read_text(encoding="utf-8")
    assert "PRIVATE KEY" not in body
    assert "BEGIN CERTIFICATE" not in body
