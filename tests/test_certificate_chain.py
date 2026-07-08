"""Tests for real X.509 chain verification backing Rule 3 of the cert registry."""

import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

cryptography = pytest.importorskip("cryptography")
from cryptography import x509  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
from cryptography.x509.oid import NameOID  # noqa: E402

from korenet_infrastructure.services.certificate_chain import (  # noqa: E402
    verify_chain,
)
from korenet_infrastructure.services.certificate_registry import (  # noqa: E402
    COMPLIANCE_BLOCKED,
    COMPLIANCE_COMPLIANT,
    STATUS_INVALID_CHAIN,
    CertificateRegistryValidator,
)

NOW = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _name(cn):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])


def _self_signed_ca(key, cn="KoreNet Test Root CA", not_before=None, not_after=None):
    nb = not_before or (NOW - timedelta(days=10))
    na = not_after or (NOW + timedelta(days=3650))
    return (
        x509.CertificateBuilder()
        .subject_name(_name(cn))
        .issuer_name(_name(cn))
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(nb)
        .not_valid_after(na)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )


def _leaf(
    leaf_key,
    issuer_cert,
    issuer_key,
    cn="bank-a.swift.korenet.cloud",
    not_before=None,
    not_after=None,
):
    nb = not_before or (NOW - timedelta(days=1))
    na = not_after or (NOW + timedelta(days=365))
    return (
        x509.CertificateBuilder()
        .subject_name(_name(cn))
        .issuer_name(issuer_cert.subject)
        .public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(nb)
        .not_valid_after(na)
        .sign(issuer_key, hashes.SHA256())
    )


def _pem(cert):
    return cert.public_bytes(serialization.Encoding.PEM).decode()


def _bundle(*certs):
    return "".join(_pem(c) for c in certs)


def test_valid_chain_verifies_true():
    ca_key = _key()
    ca = _self_signed_ca(ca_key)
    lk = _key()
    leaf = _leaf(lk, ca, ca_key)
    res = verify_chain({"pem_bundle": _bundle(leaf, ca)}, NOW)
    assert res.verified is True
    assert res.reason is None
    assert res.thumbprint_sha256 == leaf.fingerprint(hashes.SHA256()).hex()


def test_no_pem_returns_none():
    res = verify_chain({"certificate_id": "X"}, NOW)
    assert res.verified is None


def test_broken_chain_wrong_issuer_key_is_false():
    ca_key = _key()
    ca = _self_signed_ca(ca_key)
    other_key = _key()
    other_ca = _self_signed_ca(other_key, cn="Impostor Root")
    lk = _key()
    leaf = _leaf(lk, ca, ca_key)  # signed by ca, but we present other_ca as the issuer
    res = verify_chain({"pem_bundle": _bundle(leaf, other_ca)}, NOW)
    assert res.verified is False
    assert "broken chain" in res.reason or "anchor" in res.reason


def test_expired_leaf_is_false():
    ca_key = _key()
    ca = _self_signed_ca(ca_key)
    lk = _key()
    leaf = _leaf(
        lk,
        ca,
        ca_key,
        not_before=NOW - timedelta(days=400),
        not_after=NOW - timedelta(days=10),
    )
    res = verify_chain({"pem_bundle": _bundle(leaf, ca)}, NOW)
    assert res.verified is False
    assert "expired" in res.reason


def test_thumbprint_mismatch_is_false():
    ca_key = _key()
    ca = _self_signed_ca(ca_key)
    lk = _key()
    leaf = _leaf(lk, ca, ca_key)
    res = verify_chain(
        {"pem_bundle": _bundle(leaf, ca), "thumbprint": "deadbeef" * 5}, NOW
    )
    assert res.verified is False
    assert "thumbprint" in res.reason


def test_matching_declared_thumbprint_passes():
    ca_key = _key()
    ca = _self_signed_ca(ca_key)
    lk = _key()
    leaf = _leaf(lk, ca, ca_key)
    tp = leaf.fingerprint(hashes.SHA1()).hex()
    res = verify_chain({"pem_bundle": _bundle(leaf, ca), "thumbprint": tp}, NOW)
    assert res.verified is True


def test_incomplete_chain_no_anchor_is_false():
    ca_key = _key()
    ca = _self_signed_ca(ca_key)
    lk = _key()
    leaf = _leaf(lk, ca, ca_key)
    # leaf only, no self-signed anchor
    res = verify_chain({"pem_bundle": _pem(leaf)}, NOW)
    assert res.verified is False


def test_unparseable_pem_is_false():
    res = verify_chain(
        {"pem_bundle": "-----BEGIN CERTIFICATE-----\nnope\n-----END CERTIFICATE-----"},
        NOW,
    )
    assert res.verified is False


# --- registry integration: PEM material drives Rule 3 -------------------------
def _registry_with_cert(cert_extra):
    cert = {
        "certificate_id": "CERT-CHAIN-1",
        "entity": "BANK_A",
        "license_type": "RTP_ENABLEMENT",
        "certificate_type": "CLIENT_AUTH",
        "expiry_date": "2027-07-04T00:00:00Z",
        "status": "ACTIVE",
        "auto_renew": False,
        "legal_approval_required": False,
    }
    cert.update(cert_extra)
    return {
        "governance": {"block_on_invalid_chain": True},
        "eventbus": {
            "topics": {
                "certificate_events": "korenet-certificate-events",
                "vault_errors": "korenet-vault-errors",
            },
            "routing_rules": {
                "missing_certificate": "korenet-compliance-events",
                "invalid_certificate_chain": "korenet-vault-errors",
                "certificate_runtime_failure": "korenet-vault-errors",
            },
        },
        "teams_channels": {"vault_errors": "Vault Errors"},
        "entities": {
            "BANK_A": {
                "licenses": {
                    "RTP_ENABLEMENT": {
                        "required_certificate_types": ["CLIENT_AUTH"],
                        "certificates": [],
                    }
                }
            }
        },
        "certificate_inventory": [cert],
    }


def test_registry_valid_pem_chain_is_compliant():
    ca_key = _key()
    ca = _self_signed_ca(ca_key)
    lk = _key()
    leaf = _leaf(lk, ca, ca_key)
    reg = _registry_with_cert({"pem_bundle": _bundle(leaf, ca)})
    report = CertificateRegistryValidator(
        reg, publish_fn=lambda t, p: None, now=NOW
    ).validate()
    assert report.licenses[0].compliance_status == COMPLIANCE_COMPLIANT


def test_registry_tampered_pem_chain_blocks():
    ca_key = _key()
    ca = _self_signed_ca(ca_key)
    other = _self_signed_ca(_key(), cn="Impostor Root")
    lk = _key()
    leaf = _leaf(lk, ca, ca_key)
    reg = _registry_with_cert({"pem_bundle": _bundle(leaf, other)})
    events = []
    report = CertificateRegistryValidator(
        reg, publish_fn=lambda t, p: events.append((t, p)), now=NOW
    ).validate()
    lic = report.licenses[0]
    assert lic.compliance_status == COMPLIANCE_BLOCKED
    assert lic.requirements[0].status == STATUS_INVALID_CHAIN
    inv = [p for t, p in events if p.get("event_type") == "CERTIFICATE_INVALID_CHAIN"]
    assert inv and inv[0]["reason"]
    assert {
        t for t, p in events if p.get("event_type") == "CERTIFICATE_INVALID_CHAIN"
    } == {"korenet-vault-errors"}
