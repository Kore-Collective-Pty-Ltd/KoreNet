"""Tests for the KoreNet Live Certificate Registry validation & enforcement engine."""

import json
import os
import sys
from datetime import datetime, timezone

import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from korenet_infrastructure.services.certificate_registry import (  # noqa: E402
    COMPLIANCE_BLOCKED,
    COMPLIANCE_COMPLIANT,
    STATUS_ACTIVE,
    STATUS_EXPIRED,
    STATUS_INVALID_CHAIN,
    STATUS_MISSING,
    STATUS_PENDING,
    CertificateRegistryError,
    CertificateRegistryValidator,
    validate_registry,
)

REGISTRY_PATH = os.path.join(
    REPO_ROOT, "config", "certificates", "certificate-registry.json"
)

NOW = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


class _Capture:
    """A publish_fn stub that records every emitted (topic, payload)."""

    def __init__(self):
        self.events = []

    def __call__(self, topic, payload):
        self.events.append((topic, payload))

    def by_type(self, event_type):
        return [p for _, p in self.events if p.get("event_type") == event_type]

    def topics_for(self, event_type):
        return {t for t, p in self.events if p.get("event_type") == event_type}


def _base_registry():
    """Minimal registry with one entity/license requiring a single CLIENT_AUTH cert."""
    return {
        "governance": {
            "block_on_missing_certificate": True,
            "block_on_expired_certificate": True,
            "block_on_invalid_chain": True,
            "legal_authority": "QUANTUM_LEGAL",
        },
        "eventbus": {
            "topics": {
                "certificate_events": "korenet-certificate-events",
                "compliance_events": "korenet-compliance-events",
                "vault_errors": "korenet-vault-errors",
                "payment_errors": "korenet-payment-errors",
            },
            "routing_rules": {
                "missing_certificate": "korenet-compliance-events",
                "expired_certificate": "korenet-compliance-events",
                "invalid_certificate_chain": "korenet-vault-errors",
                "certificate_runtime_failure": "korenet-vault-errors",
            },
        },
        "teams_channels": {
            "compliance_errors": "Compliance Errors",
            "vault_errors": "Vault Errors",
            "payment_errors": "Payment Errors",
        },
        "entities": {
            "BANK_A": {
                "licenses": {
                    "RTP_ENABLEMENT": {
                        "required_certificate_types": ["CLIENT_AUTH"],
                        "certificates": [],
                        "compliance_status": "MISSING_CERT_DATA",
                    }
                }
            }
        },
        "certificate_inventory": [],
    }


def _cert(**overrides):
    base = {
        "certificate_id": "CERT-1",
        "entity": "BANK_A",
        "license_type": "RTP_ENABLEMENT",
        "certificate_type": "CLIENT_AUTH",
        "expiry_date": "2027-07-04T00:00:00Z",
        "status": "ACTIVE",
        "auto_renew": True,
        "legal_approval_required": False,
        "legal_approval_granted": False,
        "chain_valid": True,
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Rule 1 — NO_CERTIFICATE_NO_LICENSE
# ---------------------------------------------------------------------------
def test_missing_certificate_blocks_license_and_emits_compliance_event():
    cap = _Capture()
    report = CertificateRegistryValidator(
        _base_registry(), publish_fn=cap, now=NOW
    ).validate()

    lic = report.licenses[0]
    assert lic.compliance_status == COMPLIANCE_BLOCKED
    assert lic.activation_allowed is False
    missing = cap.by_type("CERTIFICATE_MISSING")
    assert len(missing) == 1
    assert cap.topics_for("CERTIFICATE_MISSING") == {"korenet-compliance-events"}
    assert missing[0]["required_certificate_type"] == "CLIENT_AUTH"
    assert missing[0]["teams_channel"] == "Compliance Errors"
    assert missing[0]["correlationId"]


# ---------------------------------------------------------------------------
# Happy path — fully compliant
# ---------------------------------------------------------------------------
def test_active_certificate_makes_license_compliant():
    reg = _base_registry()
    reg["certificate_inventory"].append(_cert())
    cap = _Capture()
    report = CertificateRegistryValidator(reg, publish_fn=cap, now=NOW).validate()

    lic = report.licenses[0]
    assert lic.compliance_status == COMPLIANCE_COMPLIANT
    assert lic.activation_allowed is True
    assert lic.requirements[0].status == STATUS_ACTIVE
    assert report.all_compliant is True
    assert cap.by_type("CERTIFICATE_REGISTERED")


# ---------------------------------------------------------------------------
# Rule 2 — EXPIRED_CERTIFICATE_BLOCK
# ---------------------------------------------------------------------------
def test_expired_certificate_blocks_and_routes_to_compliance():
    reg = _base_registry()
    reg["certificate_inventory"].append(_cert(expiry_date="2026-01-01T00:00:00Z"))
    cap = _Capture()
    report = CertificateRegistryValidator(reg, publish_fn=cap, now=NOW).validate()

    lic = report.licenses[0]
    assert lic.compliance_status == COMPLIANCE_BLOCKED
    assert lic.requirements[0].status == STATUS_EXPIRED
    assert cap.topics_for("CERTIFICATE_EXPIRED") == {"korenet-compliance-events"}


# ---------------------------------------------------------------------------
# Rule 3 — INVALID_CHAIN_BLOCK
# ---------------------------------------------------------------------------
def test_invalid_chain_blocks_and_routes_to_vault_errors():
    reg = _base_registry()
    reg["certificate_inventory"].append(_cert(chain_valid=False))
    cap = _Capture()
    report = CertificateRegistryValidator(reg, publish_fn=cap, now=NOW).validate()

    lic = report.licenses[0]
    assert lic.compliance_status == COMPLIANCE_BLOCKED
    assert lic.requirements[0].status == STATUS_INVALID_CHAIN
    inv = cap.by_type("CERTIFICATE_INVALID_CHAIN")
    assert inv and inv[0]["severity"] == "CRITICAL"
    assert cap.topics_for("CERTIFICATE_INVALID_CHAIN") == {"korenet-vault-errors"}
    assert inv[0]["teams_channel"] == "Vault Errors"


def test_no_pem_and_unattested_chain_fails_closed():
    """No PEM to verify + chain_valid unset (None) must block (no trust-by-absence)."""
    reg = _base_registry()
    reg["certificate_inventory"].append(_cert(chain_valid=None))
    cap = _Capture()
    report = CertificateRegistryValidator(reg, publish_fn=cap, now=NOW).validate()

    lic = report.licenses[0]
    assert lic.compliance_status == COMPLIANCE_BLOCKED
    assert lic.requirements[0].status == STATUS_INVALID_CHAIN
    inv = cap.by_type("CERTIFICATE_INVALID_CHAIN")
    assert inv and "unverifiable" in inv[0]["reason"]


def test_no_pem_but_explicitly_attested_chain_valid_passes():
    """No PEM but chain_valid=true attested → chain check passes."""
    reg = _base_registry()
    reg["certificate_inventory"].append(_cert(chain_valid=True))
    report = CertificateRegistryValidator(
        reg, publish_fn=_Capture(), now=NOW
    ).validate()
    assert report.licenses[0].compliance_status == COMPLIANCE_COMPLIANT


# ---------------------------------------------------------------------------
# Rule 4 — LEGAL_OVERRIDE_REQUIRED
# ---------------------------------------------------------------------------
def test_legal_approval_pending_blocks_activation():
    reg = _base_registry()
    reg["certificate_inventory"].append(
        _cert(legal_approval_required=True, legal_approval_granted=False)
    )
    cap = _Capture()
    report = CertificateRegistryValidator(reg, publish_fn=cap, now=NOW).validate()

    lic = report.licenses[0]
    assert lic.compliance_status == COMPLIANCE_BLOCKED
    assert lic.requirements[0].status == STATUS_PENDING
    ev = cap.by_type("CERTIFICATE_LEGAL_APPROVAL_REQUIRED")
    assert ev and ev[0]["legal_authority"] == "QUANTUM_LEGAL"


def test_legal_approval_granted_allows_activation():
    reg = _base_registry()
    reg["certificate_inventory"].append(
        _cert(legal_approval_required=True, legal_approval_granted=True)
    )
    report = CertificateRegistryValidator(
        reg, publish_fn=_Capture(), now=NOW
    ).validate()
    assert report.licenses[0].compliance_status == COMPLIANCE_COMPLIANT


# ---------------------------------------------------------------------------
# Rule 5 — AUTO_RENEW_ENFORCEMENT
# ---------------------------------------------------------------------------
def test_expiring_soon_with_auto_renew_initiates_renewal_but_not_blocked():
    reg = _base_registry()
    reg["certificate_inventory"].append(
        _cert(expiry_date="2026-07-20T00:00:00Z", auto_renew=True)
    )
    cap = _Capture()
    report = CertificateRegistryValidator(reg, publish_fn=cap, now=NOW).validate()

    lic = report.licenses[0]
    assert lic.compliance_status == COMPLIANCE_COMPLIANT  # non-blocking
    renew = cap.by_type("CERTIFICATE_RENEWAL_INITIATED")
    assert renew
    assert "korenet-certificate-events" in cap.topics_for(
        "CERTIFICATE_RENEWAL_INITIATED"
    )


# ---------------------------------------------------------------------------
# Fail-closed — malformed cert record
# ---------------------------------------------------------------------------
def test_malformed_expiry_is_runtime_failure_and_blocks():
    reg = _base_registry()
    reg["certificate_inventory"].append(_cert(expiry_date="not-a-date"))
    cap = _Capture()
    report = CertificateRegistryValidator(reg, publish_fn=cap, now=NOW).validate()

    lic = report.licenses[0]
    assert lic.compliance_status == COMPLIANCE_BLOCKED
    assert lic.requirements[0].status == STATUS_MISSING
    fail = cap.by_type("CERTIFICATE_RUNTIME_FAILURE")
    assert fail and fail[0]["severity"] == "CRITICAL"
    assert cap.topics_for("CERTIFICATE_RUNTIME_FAILURE") == {"korenet-vault-errors"}


# ---------------------------------------------------------------------------
# Every emitted event carries mandatory audit fields
# ---------------------------------------------------------------------------
def test_all_events_carry_correlation_severity_source_timestamp():
    cap = _Capture()
    CertificateRegistryValidator(_base_registry(), publish_fn=cap, now=NOW).validate()
    assert cap.events
    for _, payload in cap.events:
        assert payload["correlationId"]
        assert payload["severity"]
        assert payload["source"] == "certificate-registry-engine"
        assert payload["timestamp"]


def test_correlation_id_is_stable_across_a_pass():
    cap = _Capture()
    v = CertificateRegistryValidator(
        _base_registry(), publish_fn=cap, now=NOW, correlation_id="FIXED-CID"
    )
    v.validate()
    assert all(p["correlationId"] == "FIXED-CID" for _, p in cap.events)


# ---------------------------------------------------------------------------
# Load from the shipped registry config
# ---------------------------------------------------------------------------
def test_shipped_registry_loads_and_all_templates_block():
    assert os.path.exists(REGISTRY_PATH)
    cap = _Capture()
    report = validate_registry(REGISTRY_PATH, publish_fn=cap, now=NOW)
    # The LIVE_READY_TEMPLATE ships with an empty inventory: every license blocks.
    assert report.licenses
    assert report.all_compliant is False
    assert all(not lr.activation_allowed for lr in report.licenses)


def test_load_bad_path_fails_closed():
    with pytest.raises(CertificateRegistryError):
        CertificateRegistryValidator.load(
            os.path.join(REPO_ROOT, "no-such-registry.json")
        )


def test_report_to_dict_is_json_serializable():
    report = validate_registry(REGISTRY_PATH, publish_fn=_Capture(), now=NOW)
    json.dumps(report.to_dict())  # must not raise


def test_packaged_registry_matches_source_no_drift():
    """The in-image packaged copy must stay identical to the config source."""
    packaged = os.path.join(
        REPO_ROOT,
        "korenet_infrastructure",
        "config",
        "certificates",
        "certificate-registry.json",
    )
    assert os.path.exists(packaged), "packaged registry must ship inside the image"
    with open(REGISTRY_PATH, encoding="utf-8") as fh:
        source = json.load(fh)
    with open(packaged, encoding="utf-8") as fh:
        bundled = json.load(fh)
    assert source == bundled, "packaged registry has drifted from config/ source"


def test_default_path_resolves_to_an_existing_registry():
    from korenet_infrastructure.services.certificate_registry import (
        _resolve_registry_path,
    )

    assert os.path.exists(_resolve_registry_path())
